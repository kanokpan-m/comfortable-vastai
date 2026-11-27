"""LoRA dataset review: the one human step of the character-LoRA pipeline (report section 7).

The phone hub (tools/comfortable_hub.py) serves it on the PC, so reviewing costs no GPU time and works from
the phone. A dataset is a folder laid out the way the pipeline packs a training bundle (docs/training.md):

  <dataset>/
    dataset/                bundle.json, manifest.json, sample_prompts.txt, captions.jsonl,
                            and one folder per subset (full/, closeups/, others/, val/): <name>.png + <name>.txt
    raw/<block>/<name>/     the renderer's record (camera, pieces), visibility.jsonl, pieces.json,
                            the ids and OpenPose passes (optional; shown when there)
    review/                 written here: events.jsonl (append-only), approval.json, thumbs are not kept here
    <name>-approved.zip     written on approval: the bundle as it will be uploaded

Nothing in dataset/ or raw/ is ever changed. Every decision and every tag edit is one line appended to
review/events.jsonl; the current state is that log folded in order. Approval builds the bundle with the
decisions applied (rejected pictures left out, edited captions written in place of the .txt files), hashes it
exactly as the trainer does (bundle_sha256, docs/training.md "Hashes"), writes the zip and records both hashes.
A run pinned to that bundle_sha256 refuses anything else, and the review shows the approval as out of date as
soon as a decision or a file changes the hash.

Captions are FIXED-A ||| DROPPABLE ||| FIXED-B (sd-scripts' keep_tokens_separator). Edits may change the middle
freely; changing a fixed part needs an explicit unlock and is recorded as such.
"""
import hashlib
import io
import json
import os
import re
import threading
import time
import zipfile
from pathlib import Path

SEP = "|||"
PICTURE = (".png", ".jpg", ".jpeg", ".webp")
STATES = ("accept", "reject", "undecided")
JUNK = ("__MACOSX", "Thumbs.db", "desktop.ini")
VIEW_TAGS = ("from side", "from behind", "from above", "from below")
FACTS = ("block", "look", "framing", "azimuth", "elevation", "clip", "time", "hide", "focus", "skin", "hero",
         "concepts", "eyes")
ZIP_DATE = (2020, 1, 1, 0, 0, 0)  # fixed, so the same content always gives the same zip bytes
_TAG = re.compile(r"^[^,\n\r|]{1,80}$")
_locks = {}
_hash_cache = {}  # path -> (size, mtime_ns, sha256)


class ReviewError(ValueError):
    """A request the review refuses; the message is shown to the user."""


# ---- hashing ---------------------------------------------------------------------------------------------
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def file_sha256(p):
    """SHA256 of a file, remembered by path, size and modification time (a dataset is hashed on every look)."""
    p = Path(p)
    st = p.stat()
    key = str(p.resolve())
    hit = _hash_cache.get(key)
    if hit and hit[0] == st.st_size and hit[1] == st.st_mtime_ns:
        return hit[2]
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    _hash_cache[key] = (st.st_size, st.st_mtime_ns, h.hexdigest())
    return h.hexdigest()


def bundle_hash(shas):
    """The trainer's bundle_sha256 (dashboard/comfortable/bundles.py): SHA256 of one "<path>\\t<sha256>\\n" line
    per file, sorted by path. shas: {path: sha256}."""
    return sha256_bytes("".join(f"{p}\t{shas[p]}\n" for p in sorted(shas)).encode("utf-8"))


# ---- captions ----------------------------------------------------------------------------------------------
def split_caption(text):
    """{"fixed_a", "droppable", "fixed_b"} lists of tags; a caption without two separators is all fixed."""
    parts = [[t.strip() for t in p.split(",") if t.strip()] for p in str(text).strip().split(SEP)]
    if len(parts) == 3:
        return {"fixed_a": parts[0], "droppable": parts[1], "fixed_b": parts[2], "form": "kept"}
    return {"fixed_a": [t for p in parts for t in p], "droppable": [], "fixed_b": [], "form": "flat"}


def join_caption(parts):
    return f" {SEP} ".join(", ".join(parts[k]) for k in ("fixed_a", "droppable", "fixed_b"))


def tags_of(text):
    p = split_caption(text)
    return p["fixed_a"] + p["droppable"] + p["fixed_b"]


def clean_parts(parts):
    """Checks an edited caption: three lists of tags, each tag one Danbooru-style tag (no commas, separators
    or line breaks), no tag twice."""
    if not isinstance(parts, dict):
        raise ReviewError("caption: fixed_a, droppable and fixed_b lists are needed")
    out, seen = {}, set()
    for k in ("fixed_a", "droppable", "fixed_b"):
        tags = parts.get(k)
        if not isinstance(tags, list):
            raise ReviewError(f"caption: {k} must be a list of tags")
        out[k] = []
        for t in tags:
            t = " ".join(str(t).split())
            if not _TAG.match(t):
                raise ReviewError(f"Not a tag: {t!r} (one tag per chip: no commas, '|' or line breaks, at most 80 characters)")
            if t in seen:
                raise ReviewError(f"{t!r} is in the caption twice")
            seen.add(t)
            out[k].append(t)
    if not out["fixed_a"] and not out["fixed_b"]:
        raise ReviewError("A caption needs its fixed tags")
    return out


# ---- the dataset -----------------------------------------------------------------------------------------
def _json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _jsonl(p):
    try:
        lines = Path(p).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue  # a torn last line (the PC lost power mid-write) is skipped, never fatal
    return out


def is_dataset(folder):
    return (Path(folder) / "dataset" / "bundle.json").is_file()


def find_datasets(roots, depth=3):
    """Datasets under the review folders: {id: path}. The id is the path below its review folder with "/"
    (the folder's own name when a review folder is itself a dataset)."""
    found = {}
    for root in roots:
        root = Path(root).expanduser()
        if not root.is_dir():
            continue
        if is_dataset(root):
            found.setdefault(root.name, root)
            continue
        stack = [(root, 0)]
        while stack:
            d, level = stack.pop()
            try:
                subs = sorted(p for p in d.iterdir() if p.is_dir() and not p.name.startswith((".", "_")))
            except OSError:
                continue
            for s in subs:
                if is_dataset(s):
                    found.setdefault(s.relative_to(root).as_posix(), s)
                elif level + 1 < depth:
                    stack.append((s, level + 1))
    return found


class Dataset:
    def __init__(self, root, ds_id=None):
        self.root = Path(root)
        self.id = ds_id or self.root.name
        self.data = self.root / "dataset"
        self.review = self.root / "review"
        self.events_file = self.review / "events.jsonl"
        self.approval_file = self.review / "approval.json"
        self.spec = _json(self.data / "bundle.json")
        if not isinstance(self.spec, dict):
            raise ReviewError(f"{self.data / 'bundle.json'} is missing or not JSON")
        self.manifest = _json(self.data / "manifest.json") or {}
        self.name = str(self.manifest.get("dataset") or self.root.name)
        self.lock = _locks.setdefault(str(self.root.resolve()), threading.Lock())
        self._load()

    # Subsets in bundle order, then the validation folders.
    def image_dirs(self):
        dirs = [s["image_dir"] for s in self.spec.get("subsets") or [] if s.get("image_dir")]
        dirs += [s["image_dir"] for s in (self.spec.get("validation") or {}).get("subsets") or [] if s.get("image_dir")]
        return list(dict.fromkeys(dirs))

    def training_dirs(self):
        return [s["image_dir"] for s in self.spec.get("subsets") or [] if s.get("image_dir")]

    def _load(self):
        rows = {r.get("name"): r for r in _jsonl(self.data / "captions.jsonl") if r.get("name")}
        ext = self.spec.get("caption_extension") or ".txt"
        self.items, self.by_name = [], {}
        for sub in self.image_dirs():
            folder = self.data / sub
            if not folder.is_dir():
                continue
            for p in sorted(folder.iterdir()):
                if not p.is_file() or p.suffix.lower() not in PICTURE:
                    continue
                cap = p.with_suffix(ext)
                text = cap.read_text(encoding="utf-8").strip() if cap.is_file() else ""
                row = rows.get(p.stem) or {}
                item = {"name": p.stem, "subset": sub, "file": p.name, "caption": text,
                        "caption_file": cap.name if cap.is_file() else None}
                item.update({k: row.get(k) for k in FACTS})
                item["block"] = item["block"] or p.stem.rsplit("_", 1)[0]
                if row.get("caption") is not None and row["caption"].strip() != text:
                    item["caption_record_differs"] = True  # the .txt is what trains; captions.jsonl is the record
                if p.stem in self.by_name:
                    raise ReviewError(f"Two pictures are named {p.stem} ({self.by_name[p.stem]['subset']} and {sub})")
                self.by_name[p.stem] = item
                self.items.append(item)

    def item(self, name):
        it = self.by_name.get(str(name))
        if not it:
            raise ReviewError(f"No picture named {name!r} in {self.id}")
        return it

    def picture_path(self, name):
        it = self.item(name)
        return self.data / it["subset"] / it["file"]

    # ---- the decision log -------------------------------------------------------------------------------
    def events(self):
        return _jsonl(self.events_file)

    def append(self, event):
        event = {"t": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "ts": round(time.time(), 3), **event}
        line = json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
        with self.lock:
            self.review.mkdir(parents=True, exist_ok=True)
            with open(self.events_file, "a", encoding="utf-8", newline="\n") as f:
                f.write(line)
                f.flush()
                os.fsync(f.fileno())
        return event

    def state(self, events=None):
        """The log folded in order: the last decision and the last caption per picture, the approvals."""
        decisions, captions, approvals, last = {}, {}, [], None
        for ev in self.events() if events is None else events:
            kind = ev.get("kind")
            if kind == "decide" and ev.get("state") in STATES:
                for n in ev.get("names") or []:
                    if n in self.by_name:
                        decisions[n] = ev["state"]
                last = ev.get("ts", last)
            elif kind == "caption" and ev.get("name") in self.by_name and isinstance(ev.get("caption"), str):
                if ev["caption"] == self.by_name[ev["name"]]["caption"]:
                    captions.pop(ev["name"], None)  # edited back to the original
                else:
                    captions[ev["name"]] = ev["caption"]
                last = ev.get("ts", last)
            elif kind == "approve":
                approvals.append(ev)
        decisions = {n: s for n, s in decisions.items() if s != "undecided"}
        return {"decisions": decisions, "captions": captions, "approvals": approvals, "last_change": last}

    def decide(self, names, state, by=None):
        if state not in STATES:
            raise ReviewError("state: accept, reject or undecided")
        if isinstance(names, str):
            names = [names]
        names = list(dict.fromkeys(str(n) for n in names or []))
        if not names:
            raise ReviewError("No pictures given")
        for n in names:
            self.item(n)
        return self.append({"kind": "decide", "state": state, "names": names, **({"by": by} if by else {})})

    def edit_caption(self, name, parts, unlock_fixed=False, by=None):
        it = self.item(name)
        new = clean_parts(parts)
        now = self.state()["captions"].get(name, it["caption"])
        old = split_caption(now)
        fixed_changed = new["fixed_a"] != old["fixed_a"] or new["fixed_b"] != old["fixed_b"]
        if fixed_changed and not unlock_fixed:
            raise ReviewError("The fixed parts of the caption are protected: unlock them to change them")
        orig = split_caption(it["caption"])
        if all(new[k] == orig[k] for k in ("fixed_a", "droppable", "fixed_b")):
            text = it["caption"]  # back to what the pipeline wrote, byte for byte
        elif old["form"] == "flat" and not fixed_changed and not new["droppable"]:
            text = ", ".join(new["fixed_a"])  # keep a flat caption flat
        else:
            text = join_caption(new)
        if text == now:
            return {"unchanged": True, "caption": now}
        ev = {"kind": "caption", "name": name, "caption": text, "was": now}
        if fixed_changed:
            ev["fixed_changed"] = True
        return self.append({**ev, **({"by": by} if by else {})})

    # ---- the bundle -------------------------------------------------------------------------------------
    def plan(self, st=None):
        """The bundle as approval would write it: {arcname: bytes or Path}, plus the counts. Rejected pictures
        (and their other files) are left out; edited captions replace their .txt files."""
        st = st or self.state()
        rejected = {n for n, s in st["decisions"].items() if s == "reject"}
        ext = self.spec.get("caption_extension") or ".txt"
        files = {"bundle.json": self.data / "bundle.json"}
        sp = self.spec.get("sample_prompts")
        if sp and (self.data / sp).is_file():
            files[sp] = self.data / sp
        counts, kept = {}, []
        for sub in self.image_dirs():
            folder = self.data / sub
            if not folder.is_dir():
                continue
            for p in sorted(folder.iterdir()):
                if not p.is_file() or p.name.startswith(".") or p.name in JUNK or p.stem in rejected:
                    continue
                arc = f"{sub}/{p.name}"
                if p.suffix == ext and p.stem in st["captions"] and p.stem in self.by_name:
                    files[arc] = (st["captions"][p.stem] + "\n").encode("utf-8")
                else:
                    files[arc] = p
                if p.suffix.lower() in PICTURE:
                    counts[sub] = counts.get(sub, 0) + 1
                    kept.append(p.stem)
        # A picture whose caption was edited but whose .txt was missing still gets its caption.
        for n, text in st["captions"].items():
            it = self.by_name[n]
            arc = f"{it['subset']}/{Path(it['file']).stem}{ext}"
            if n not in rejected and arc not in files:
                files[arc] = (text + "\n").encode("utf-8")
        mname = self.spec.get("manifest")
        if mname:
            files[mname] = self._manifest_bytes(st, rejected, counts, set(kept))
        return files, counts, sorted(rejected)

    def _manifest_bytes(self, st, rejected, counts, kept):
        """The pipeline's manifest with the review applied. Deterministic: the same decisions give the same
        bytes, so the hash can be checked again at any time."""
        m = dict(self.manifest)
        if isinstance(m.get("pictures"), list):
            pics = []
            for p in m["pictures"]:
                n = p.get("name") if isinstance(p, dict) else None
                if n in rejected or (n in self.by_name and n not in kept):
                    continue
                if n in st["captions"]:
                    p = {**p, "caption": st["captions"][n]}
                pics.append(p)
            m["pictures"] = pics
        if "counts" in m or counts:
            m["counts"] = counts
        accepted = sorted(n for n, s in st["decisions"].items() if s == "accept")
        m["review"] = {
            "program": "comfortable review (tools/lora_review.py)",
            "pictures_seen": len(self.items),
            "accepted": len(accepted),
            "rejected": sorted(rejected),
            "undecided_kept": len(kept) - len([n for n in accepted if n in kept]),
            "captions_edited": sorted(n for n in st["captions"] if n not in rejected),
        }
        return (json.dumps(m, indent=1, ensure_ascii=False) + "\n").encode("utf-8")

    @staticmethod
    def _sha(v):
        return sha256_bytes(v) if isinstance(v, bytes) else file_sha256(v)

    def hashes(self, files):
        shas = {arc: self._sha(v) for arc, v in files.items()}
        mname = self.spec.get("manifest")
        return {"bundle_sha256": bundle_hash(shas), "manifest_sha256": shas.get(mname) if mname else None}

    def preflight(self, st, counts):
        """What stops an approval (problems) and what is worth a look first (warnings)."""
        problems, warnings = [], []
        for sub in self.training_dirs():
            if not counts.get(sub):
                problems.append(f"Subset {sub} has no pictures left")
        for s in (self.spec.get("validation") or {}).get("subsets") or []:
            if not counts.get(s.get("image_dir")):
                warnings.append(f"Validation folder {s.get('image_dir')} has no pictures left")
        rejected = {n for n, s in st["decisions"].items() if s == "reject"}
        sep = (self.spec.get("general") or {}).get("keep_tokens_separator")
        for it in self.items:
            if it["name"] in rejected:
                continue
            text = st["captions"].get(it["name"], it["caption"])
            if not text:
                problems.append(f"{it['name']} has no caption")
            elif sep and split_caption(text)["form"] == "flat":
                warnings.append(f"{it['name']}: caption without the two {sep} separators (all of it stays fixed)")
        undecided = len([it for it in self.items if it["name"] not in st["decisions"]])
        if undecided:
            warnings.append(f"{undecided} pictures are undecided: they are kept")
        return problems, warnings

    def status(self):
        st = self.state()
        files, counts, rejected = self.plan(st)
        h = self.hashes(files)
        problems, warnings = self.preflight(st, counts)
        approval = _json(self.approval_file)
        current = bool(approval and approval.get("bundle_sha256") == h["bundle_sha256"])
        zip_ok = None
        if approval and approval.get("zip"):
            z = self.root / approval["zip"]
            zip_ok = z.is_file() and file_sha256(z) == approval.get("zip_sha256")
        return {"id": self.id, "name": self.name, **h, "counts": counts, "rejected": len(rejected),
                "edited": len(st["captions"]), "accepted": len([s for s in st["decisions"].values() if s == "accept"]),
                "undecided": len([it for it in self.items if it["name"] not in st["decisions"]]),
                "problems": problems, "warnings": warnings, "approval": approval,
                "approved": bool(current and zip_ok), "approval_stale": bool(approval and not current),
                "zip_ok": zip_ok}

    def approve(self, by=None, expected=None):
        """Writes <name>-approved.zip with the review applied, checks it against the planned hash, and records
        the approval (review/approval.json and an "approve" event). expected: the bundle_sha256 the person
        was shown; anything else is refused."""
        with self.lock:
            st = self.state()
            files, counts, rejected = self.plan(st)
            problems, warnings = self.preflight(st, counts)
            if problems:
                raise ReviewError("Not approved: " + "; ".join(problems))
            h = self.hashes(files)
            if expected and h["bundle_sha256"] != expected:
                raise ReviewError("The dataset changed since this dialog opened: look again")
            out = self.root / f"{self.name}-approved.zip"
            tmp = out.with_name(out.name + ".part")
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
                for arc in sorted(files):
                    v = files[arc]
                    info = zipfile.ZipInfo(arc, ZIP_DATE)
                    info.external_attr = 0o644 << 16
                    if isinstance(v, bytes):
                        z.writestr(info, v)
                    else:
                        with open(v, "rb") as src, z.open(info, "w") as dst:
                            for chunk in iter(lambda: src.read(4 * 1024 * 1024), b""):
                                dst.write(chunk)
            got = zip_hashes(tmp, self.spec.get("manifest"))
            if got["bundle_sha256"] != h["bundle_sha256"]:
                tmp.unlink(missing_ok=True)
                raise ReviewError("The written zip doesn't match the planned bundle (a file changed while writing): try again")
            os.replace(tmp, out)
            record = {"dataset": self.name, "id": self.id, **h, "zip": out.name, "zip_sha256": file_sha256(out),
                      "zip_bytes": out.stat().st_size, "counts": counts, "rejected": rejected,
                      "captions_edited": sorted(n for n in st["captions"] if n not in rejected),
                      "warnings": warnings, "approved_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                      "decisions_through": st["last_change"],
                      "upload": f"POST /api/train/bundles/{self.name} with the zip; start runs with "
                                f"bundle_sha256={h['bundle_sha256']} so nothing else trains"}
            if by:
                record["by"] = by
        self.review.mkdir(parents=True, exist_ok=True)
        tmpj = self.approval_file.with_suffix(".tmp")
        tmpj.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmpj, self.approval_file)
        self.append({"kind": "approve", **{k: record[k] for k in ("bundle_sha256", "manifest_sha256", "zip", "zip_sha256", "counts")},
                     "rejected": len(rejected), **({"by": by} if by else {})})
        return record

    # ---- one picture's provenance -------------------------------------------------------------------------
    def raw_dir(self, name):
        it = self.item(name)
        d = self.root / "raw" / str(it["block"]) / name
        return d if d.is_dir() else None

    def record(self, name):
        d = self.raw_dir(name)
        if not d:
            return None
        for p in sorted(d.glob("*.json")):
            if p.name != "pieces.json" and not p.name.endswith("_openpose.json"):
                r = _json(p)
                if isinstance(r, dict):
                    return r
        rows = _jsonl(d / "records.jsonl")
        return rows[0] if rows else None

    def raw_file(self, name, kind):
        """A render pass: picture, ids or openpose_picture (the names the record's "files" gives)."""
        if kind not in ("picture", "ids", "openpose_picture"):
            raise ReviewError("kind: picture, ids or openpose_picture")
        d, r = self.raw_dir(name), self.record(name)
        fname = ((r or {}).get("files") or {}).get(kind)
        if not d or not fname or "/" in fname or "\\" in fname:
            return None
        p = d / fname
        return p if p.is_file() else None

    def card(self, name):
        it = self.item(name)
        st = self.state()
        out = {**it, "caption_now": st["captions"].get(name, it["caption"]), "state": st["decisions"].get(name, "undecided"),
               "parts": split_caption(st["captions"].get(name, it["caption"])),
               "original_parts": split_caption(it["caption"]), "history": []}
        for ev in self.events():
            if (ev.get("kind") == "decide" and name in (ev.get("names") or [])) or ev.get("name") == name:
                out["history"].append({k: ev.get(k) for k in ("t", "kind", "state", "caption", "fixed_changed", "by") if ev.get(k) is not None}
                                      | ({"bulk": len(ev["names"])} if len(ev.get("names") or []) > 1 else {}))
        r = self.record(name)
        d = self.raw_dir(name)
        if not r:
            out["raw"] = None
            return out
        ids = (_json(d / "pieces.json") or {}).get("ids") or {}
        by_piece = {v.get("piece"): v for v in ids.values() if isinstance(v, dict)}

        def label(key):
            v = by_piece.get(key)
            if v:
                return {"piece": key, "part": v.get("part"), "joint": v.get("joint"), "triangles": v.get("triangles")}
            parts = sorted({x.get("part") for k, x in by_piece.items() if k and k.split(":")[0] == str(key)} - {None})
            return {"piece": key, "part": ", ".join(parts) or None, "joint": None, "whole_part": True}

        cam = r.get("camera") or {}
        pieces = []
        for key, v in (r.get("pieces") or {}).items():
            if not isinstance(v, dict):
                continue
            pieces.append({**label(key), "fraction": v.get("fraction"), "px": v.get("px"), "pixels": v.get("pixels"),
                           "box": v.get("box"), "visible": key in (r.get("visible") or [])})
        pieces.sort(key=lambda p: (-(p["pixels"] or 0), p["piece"]))
        files = r.get("files") or {}
        out["raw"] = {
            "name": r.get("name"),
            "size": r.get("size"),
            "camera": {k: cam.get(k) for k in ("azimuth", "elevation", "lens_mm", "fov_y", "distance", "view_tags")},
            "pose": r.get("pose"),
            "framing": r.get("framing"), "framing_tag": r.get("framing_tag"), "tags": r.get("tags"),
            "look": r.get("look"), "light_turn": r.get("light_turn"), "model": r.get("model"),
            "state": r.get("state"),
            "pieces": pieces,
            "hidden": [label(h) for h in (it.get("hide") or [])],
            "focus": label(it["focus"]) if it.get("focus") else None,
            "passes": [k for k in ("picture", "ids", "openpose_picture") if files.get(k) and (d / files[k]).is_file()],
        }
        return out

    def listing(self):
        st = self.state()
        items = []
        for it in self.items:
            text = st["captions"].get(it["name"], it["caption"])
            items.append({**it, "caption_now": text, "parts": split_caption(text), "edited": it["name"] in st["captions"],
                          "state": st["decisions"].get(it["name"], "undecided")})
        approval = _json(self.approval_file)
        return {"id": self.id, "name": self.name, "root": str(self.root), "items": items,
                "subsets": self.image_dirs(), "training": self.training_dirs(),
                "manifest": {k: self.manifest.get(k) for k in ("dataset", "hero", "skin", "model", "made", "renderer",
                                                               "captions", "target_checkpoint", "concept_tags")},
                "general": self.spec.get("general") or {}, "trigger": self.spec.get("trigger"),
                "approval": approval, "events": len(self.events())}


def zip_hashes(path, manifest=None):
    """bundle_sha256 / manifest_sha256 of a zip's members, the way the trainer computes them after extracting."""
    shas = {}
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            parts = [p for p in info.filename.replace("\\", "/").split("/") if p]
            if any(p.startswith(".") or p in JUNK for p in parts):
                continue
            h = hashlib.sha256()
            with z.open(info) as f:
                for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
                    h.update(chunk)
            shas["/".join(parts)] = h.hexdigest()
    return {"bundle_sha256": bundle_hash(shas), "manifest_sha256": shas.get(manifest) if manifest else None}


def ids_colored(src, cache_dir):
    """The renderer's piece-ID pass (16-bit, one number per piece, 0 = background) as a PNG with one colour per
    piece and the background transparent, so it can lie over the picture. None without Pillow."""
    try:
        from array import array
        import colorsys
        from PIL import Image
    except ImportError:
        return None
    src = Path(src)
    st = src.stat()
    out = Path(cache_dir) / (sha256_bytes(f"ids|{src.resolve()}|{st.st_size}|{st.st_mtime_ns}".encode())[:24] + ".png")
    if out.is_file():
        return out
    with Image.open(src) as im:
        size = im.size
        if im.mode in ("I;16", "I;16L"):
            values = array("H", im.tobytes())
        elif im.mode in ("L", "P"):
            values = array("B", im.tobytes())
        else:
            return None  # not an ID pass this knows: shown as it is
    index = bytes((v % 255) + 1 if v else 0 for v in values)
    pal = [0, 0, 0]
    for k in range(1, 256):
        r, g, b = colorsys.hsv_to_rgb((k * 0.61803398875) % 1.0, 0.75, 0.95)
        pal += [int(r * 255), int(g * 255), int(b * 255)]
    p = Image.frombytes("P", size, index)
    p.putpalette(pal)
    p.info["transparency"] = 0
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + f".{os.getpid()}.part")
    p.save(tmp, "PNG", transparency=0)
    os.replace(tmp, out)
    return out


def thumbnail(src, cache_dir, size=384):
    """A small WebP of a picture for the grid, kept in cache_dir (outside the dataset), or None without Pillow."""
    try:
        from PIL import Image
    except ImportError:
        return None
    src = Path(src)
    st = src.stat()
    key = sha256_bytes(f"{src.resolve()}|{st.st_size}|{st.st_mtime_ns}|{size}".encode())[:24]
    out = Path(cache_dir) / f"{key}.webp"
    if out.is_file():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im.thumbnail((size, size))
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA")
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=82, method=4)
    tmp = out.with_name(out.name + f".{os.getpid()}.part")
    tmp.write_bytes(buf.getvalue())
    os.replace(tmp, out)
    return out
