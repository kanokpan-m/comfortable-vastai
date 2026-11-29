"""Tags for Serene's prompt box.

* The Danbooru tag list for autocomplete: the a1111 tag-autocomplete project's danbooru.csv (tag, category,
  post count, aliases; about 140,000 rows, 3.5 MB), fetched once into the data folder and served as it is.
* Preset tag lists (tag_presets.json): framing, poses, hair, outfits, places, lighting, styles and NSFW lists,
  every tag a Danbooru one; one click adds a tag, and a list can be a random-tag pool for a batch.
* The tags a LoRA was trained with, read from its safetensors header (kohya's ss_tag_frequency): the prompt
  box highlights them and can leave them out of the prompt. Captions written as `FIXED ||| REST` reach the
  header with the ||| inside a tag, so tags are split there too.
"""
import asyncio
import json
import re
import struct
from pathlib import Path

import aiohttp

from . import config

DANBOORU_URL = "https://raw.githubusercontent.com/DominikDoom/a1111-sd-webui-tagcomplete/main/tags/danbooru.csv"
TAGS_FILE = config.DATA_DIR / "danbooru_tags.csv"
PRESETS_FILE = Path(__file__).with_name("tag_presets.json")
MAX_HEADER = 64 << 20  # a safetensors header past this is not one
_lock = asyncio.Lock()
_presets = {}

# Never in a preset list: tags that make a character a child or child-like, school settings (they place a
# character at school age), and real people. A list holding one is not served at all.
NOT_IN_PRESETS = re.compile(
    r"\b(loli|lolicon|shota|shotacon|child|children|kid|kids|toddler|baby|infant|young|younger|teen|teenage|teenager|"
    r"underage|minor|aged[ _]down|petite|flat[ _]chest|small[ _]breasts|school|schoolgirl|schoolboy|serafuku|gakuran|"
    r"randoseru|kindergarten|elementary|middle[ _]school|high[ _]school|student|gym[ _]uniform|buruma|"
    r"real[ _]life|photo[ _]\(medium\)|celebrity|cosplay[ _]photo)\b", re.I)


def presets():
    """Serene's preset tag lists (tag_presets.json): [{id, label, group, nsfw, tags}], tags as Danbooru names."""
    mtime = PRESETS_FILE.stat().st_mtime
    if _presets.get("mtime") != mtime:
        lists = []
        for item in json.loads(PRESETS_FILE.read_text(encoding="utf-8"))["lists"]:
            tags = [str(t) for t in item.get("tags") or [] if str(t).strip()]
            if not tags or any(NOT_IN_PRESETS.search(t.replace("_", " ")) for t in tags):
                continue
            lists.append({"id": item["id"], "label": item["label"], "group": item.get("group") or "", "nsfw": bool(item.get("nsfw")),
                          "danbooru": item.get("danbooru", True), "tags": tags})
        _presets.update(mtime=mtime, lists=lists)
    return _presets["lists"]


def _have_list():
    return TAGS_FILE.is_file() and TAGS_FILE.stat().st_size > 100_000


async def danbooru_file():
    """The tag list on disk, fetched the first time it is asked for."""
    if _have_list():
        return TAGS_FILE
    async with _lock:
        if _have_list():
            return TAGS_FILE
        timeout = aiohttp.ClientTimeout(total=120)
        async with aiohttp.ClientSession(timeout=timeout, headers={"User-Agent": "Comfortable/2"}) as s:
            async with s.get(DANBOORU_URL) as r:
                r.raise_for_status()
                data = await r.read()
        if data.count(b"\n") < 1000 or not data.startswith(b"1girl,"):
            raise ValueError("The Danbooru tag list didn't download as expected; try again later.")
        TAGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        part = TAGS_FILE.with_suffix(".part")
        part.write_bytes(data)
        part.replace(TAGS_FILE)
    return TAGS_FILE


def _lora_path(name):
    root = (config.MODELS_DIR / "loras").resolve()
    path = (root / str(name)).resolve()
    if root not in path.parents or path.suffix.lower() != ".safetensors":
        raise ValueError(f"Not a LoRA file: {name}")
    if not path.is_file():
        raise FileNotFoundError(f"No LoRA called {name}")
    return path


def header_metadata(path):
    """The __metadata__ block of a safetensors file (strings only), {} when it has none."""
    with open(path, "rb") as fh:
        (size,) = struct.unpack("<Q", fh.read(8))
        if size > MAX_HEADER:
            raise ValueError(f"{path.name} is not a safetensors file")
        head = json.loads(fh.read(size))
    meta = head.get("__metadata__") or {}
    return {k: v for k, v in meta.items() if isinstance(v, str)}


def tag_counts(meta):
    """{tag: pictures} from kohya's ss_tag_frequency, summed over its folders."""
    try:
        freq = json.loads(meta.get("ss_tag_frequency") or "{}")
    except json.JSONDecodeError:
        return {}
    out = {}
    for folder in freq.values() if isinstance(freq, dict) else ():
        for tag, n in (folder or {}).items():
            for part in str(tag).split("|||"):
                part = part.strip()
                if part:
                    out[part] = out.get(part, 0) + int(n or 0)
    return out


def lora_tags(name, limit=300):
    """What a LoRA was trained on: its tags by how many pictures had them (the most common first),
    the number of pictures, and the base model's file name."""
    meta = header_metadata(_lora_path(name))
    counts = sorted(tag_counts(meta).items(), key=lambda kv: (-kv[1], kv[0]))
    return {"name": name, "tags": counts[:limit], "pictures": meta.get("ss_num_train_images"),
            "base": meta.get("ss_sd_model_name") or ""}
