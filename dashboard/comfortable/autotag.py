"""Auto-tag a Train-screen dataset: Danbooru tags for every picture from a WD tagger (SmilingWolf's v3 models,
EVA02-Large by default), written into the captions, and bulk edits of those tags.

The tagger runs on the CPU in an environment of its own (lib/tagger-setup.sh, about half a minute the first time;
the model, about 1.2 GB, is downloaded once into /workspace/.comfortable/tagger-models), so tagging never takes the
GPU from a generation or a training. lib/wd_tagger.py does the tagging and prints one JSON line per picture; each
caption is written as its line arrives, so a stopped job keeps what it finished.

Captions are written the way prompts are typed: `trigger, tag, tag, ...`, underscores as spaces (except in
kaomoji such as ^_^), best tag first. Modes: `replace` (trigger and the tags), `add` (the tags a caption doesn't
have yet go after it), `empty` (only captions that are empty). Rating tags are never written; character tags
(names of existing characters) only when asked. `leave_out` tags are never written: the character's own fixed
traits (hair and eye colour, ...) belong to the trigger word, not to every caption.

One job at a time, for the whole dashboard.
"""
import asyncio
import json
import os
import re
import time
from pathlib import Path

from . import config, trainer
from .util import log

ROOT = Path(__file__).resolve().parents[2]
SETUP = ROOT / "lib" / "tagger-setup.sh"
WORKER = ROOT / "lib" / "wd_tagger.py"
VENV = config.DATA_DIR / "tagger"
MODELS = config.DATA_DIR / "tagger-models"
REPO = os.environ.get("TAGGER_REPO", "SmilingWolf/wd-eva02-large-tagger-v3")
THRESHOLD = 0.35
CHARACTER_THRESHOLD = 0.85
MODES = ("replace", "add", "empty")
KAOMOJI = {"0_0", "(o)_(o)", "+_+", "+_-", "._.", "<o>_<o>", "<|>_<|>", "=_=", ">_<", "3_3", "6_9", ">_o", "@_@",
           "^_^", "o_o", "u_u", "x_x", "|_|", "||_||"}
_job = None   # {"dataset", "state", "done", "total", "failed", "note", "error", "at", "ended"}
_proc = None  # the running process, to stop it


def tag_text(name):
    """A tagger tag as it is typed in a prompt: `long_hair` -> `long hair`, kaomoji kept."""
    return name if name in KAOMOJI else name.replace("_", " ")


def key(tag):
    return re.sub(r"\s+", " ", str(tag).replace("_", " ")).strip().lower()


def split(caption):
    return [t.strip() for t in str(caption or "").replace("\n", ",").split(",") if t.strip()]


def leave_out_keys(raw):
    items = split(raw) if isinstance(raw, str) else [str(t) for t in (raw or [])]
    return {key(t) for t in items if key(t)}


def caption(current, tags, trigger="", mode="replace", leave_out=()):
    """The new caption of one picture. `tags` are typed-form tags, best first; `leave_out` holds key()s."""
    current, trigger = str(current or "").strip(), str(trigger or "").strip()
    if mode == "empty" and current:
        return current
    skip = set(leave_out) | ({key(trigger)} if trigger else set())
    tags = [t for t in tags if key(t) not in skip]
    if mode == "add" and current:
        have = {key(t) for t in split(current)}
        extra = [t for t in tags if key(t) not in have]
        return ", ".join([current] + extra) if extra else current
    return ", ".join(dict.fromkeys(([trigger] if trigger else []) + tags))


def remove_tags(name, tags):
    """Take tags out of every caption of a dataset (the trigger word too, if it is named). Returns how many
    captions changed."""
    drop = leave_out_keys(tags)
    if not drop:
        raise ValueError("Which tags?")
    folder, n = trainer._folder(name), 0
    for item in trainer.dataset(name)["items"]:
        parts = split(item["caption"])
        kept = [t for t in parts if key(t) not in drop]
        if len(kept) != len(parts):
            (folder / item["file"]).with_suffix(".txt").write_text(", ".join(kept), encoding="utf-8")
            n += 1
    return {"changed": n}


def status(name=None):
    if _job and (name is None or _job["dataset"] == trainer.slug(name)):
        return dict(_job)
    return {"state": "idle"}


def _commands(files, threshold, character_threshold):
    """The setup, then the tagger. (Tests swap this for a stand-in.)"""
    py = VENV / "bin" / "python"
    return [["bash", str(SETUP), str(VENV)],
            [str(py), str(WORKER), "--repo", REPO, "--models", str(MODELS), "--threshold", str(threshold),
             "--character-threshold", str(character_threshold), *map(str, files)]]


def _number(raw, default, low, high, what):
    if raw in (None, ""):
        return default
    value = float(raw)
    if not low <= value <= high:  # also refuses NaN
        raise ValueError(f"The {what} goes from {low} to {high}")
    return value


async def start(name, opts):
    """Tag a dataset's pictures (all of them, or opts["files"]) and write the captions. Returns the job."""
    global _job
    if _job and _job["state"] == "running":
        raise ValueError(f"Already tagging {_job['dataset']}: wait for it or stop it")
    ds = trainer.dataset(name)
    wanted = set(opts.get("files") or [])
    files = [i["file"] for i in ds["items"] if not wanted or i["file"] in wanted]
    if not files:
        raise ValueError("Add pictures first")
    mode = opts.get("mode") or "replace"
    if mode not in MODES:
        raise ValueError(f"mode is {', '.join(MODES)}")
    plan = {"mode": mode, "trigger": str(opts.get("trigger") or "").strip(), "leave_out": leave_out_keys(opts.get("leave_out")),
            "characters": bool(opts.get("characters")),
            "threshold": _number(opts.get("threshold"), THRESHOLD, 0.05, 0.95, "threshold"),
            "character_threshold": _number(opts.get("character_threshold"), CHARACTER_THRESHOLD, 0.05, 0.99, "character threshold")}
    _job = {"dataset": ds["name"], "state": "running", "done": 0, "total": len(files), "failed": [], "note": "Starting",
            "error": "", "at": int(time.time()), "ended": 0}
    folder = trainer._folder(ds["name"])
    asyncio.create_task(_run(_job, folder, [folder / f for f in files], plan))
    return dict(_job)


async def stop():
    if _job and _job["state"] == "running":
        _job["state"] = "stopped"
        if _proc and _proc.returncode is None:
            _proc.kill()
    return status()


async def _run(job, folder, files, plan):
    global _proc
    tail = []
    try:
        for i, cmd in enumerate(_commands(files, plan["threshold"], plan["character_threshold"])):
            _proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
                                                         stdin=asyncio.subprocess.DEVNULL)
            if i == 0:
                job["note"] = "Checking the tagger's install"
            async for raw in _proc.stdout:
                line = raw.decode("utf-8", "replace").strip()
                if not line:
                    continue
                msg = None
                if line.startswith("{"):
                    try:
                        msg = json.loads(line)
                    except ValueError:
                        msg = None
                if msg is None:
                    tail = (tail + [line])[-8:]
                    if line.startswith("[tagger]"):
                        job["note"] = line[len("[tagger]"):].strip().capitalize()
                    continue
                _handle(job, folder, msg, plan)
            code = await _proc.wait()
            if job["state"] != "running":
                return
            if code != 0:
                raise RuntimeError(f"exit {code}: {' | '.join(tail[-3:])[:400]}")
        job.update(state="done", note="")
        log.info("autotag: %s tagged (%d pictures, %d failed)", job["dataset"], job["done"], len(job["failed"]))
    except Exception as exc:
        if job["state"] == "running":
            job.update(state="failed", error=f"The tagger stopped ({exc})")
            log.warning("autotag: %s failed: %s", job["dataset"], exc)
    finally:
        job["ended"] = int(time.time())
        _proc = None


def _handle(job, folder, msg, plan):
    if msg.get("note"):
        job["note"] = str(msg["note"])[:200]
    if not msg.get("file"):
        return
    job["done"] += 1
    picture = folder / Path(str(msg["file"])).name
    if msg.get("error") or not picture.is_file():
        job["failed"].append({"file": msg["file"], "error": str(msg.get("error") or "gone")[:200]})
        return
    tags = [tag_text(t) for t, _ in (msg.get("character") or [])] if plan["characters"] else []
    tags += [tag_text(t) for t, _ in (msg.get("general") or [])]
    txt = picture.with_suffix(".txt")
    current = txt.read_text(encoding="utf-8").strip() if txt.is_file() else ""
    new = caption(current, tags, plan["trigger"], plan["mode"], plan["leave_out"])
    if new != current:
        txt.write_text(new, encoding="utf-8")
    job["note"] = f"Tagged {job['done']} of {job['total']}"
