"""Train a LoRA on the instance. SDXL-family models train with kohya's sd-scripts (kohya.py); the flow
models (Z-Image, Krea 2) with ComfyUI's own training nodes, described here.

A dataset is a folder of pictures with a caption file each, kept in ComfyUI's input folder
(input/train-<name>/photo.png + photo.txt), where the core "Load Image-Text (from Folder)" node reads
it. Pictures are sized on upload (about `resolution` squared, sides a multiple of 32) so nothing has to
be resized in the graph. A run is one ComfyUI job:

    load pictures + captions -> encode with the model's VAE and text encoder -> group by size
    -> Train LoRA -> Save LoRA Weights (+ the loss curve)

queued like any other job, so the progress bar, cancel and the queue work as usual. When it finishes
the file moves from ComfyUI's output folder into models/loras, ready for the LoRA picker.

The LoRA pipeline's datasets come as training bundles instead (bundles.py: subsets, alpha masks, a
validation block, sample prompts, the manifest), trained with sd-scripts only. A run can pin the base
checkpoint and the bundle by SHA256 and is refused if either differs; the hashes are recorded in the run
and in the LoRA.
"""
import asyncio
import io
import json
import math
import os
import re
import shutil
import time
import zipfile
from pathlib import Path

from . import bundles, config, create, kohya, serene
from .events import bus
from .util import contained, log, model_path, safe_filename

INPUT_DIR = config.COMFY_DIR / "input"
RUNS_FILE = config.DATA_DIR / "train.json"
PREFIX = "train-"
_lock = asyncio.Lock()  # one writer of train.json at a time: the screen, the pipeline and stops can overlap
_starting = False  # an sd-scripts run is being set up (hashing the checkpoint can take a while)
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
# Starting points, not laws: a character or style from 15-40 pictures. `hint` is shown next to the model.
DEFAULTS = {
    # SDXL-family models train with kohya's sd-scripts (kohya.py says why); the rest with ComfyUI's nodes.
    "sdxl": {**kohya.DEFAULTS, "engine": "kohya",
             "hint": f"Trains with kohya's sd-scripts {kohya.SD_SCRIPTS[0]}. The first run installs it (about 5 minutes)."},
    "zimage": {"steps": 1500, "rank": 16, "learning_rate": 1e-4, "resolution": 1024,
               "hint": "Z-Image Turbo is distilled: a LoRA trained on it directly can lose the 8-step speed-up. Prefer a base (non-turbo) file when you have one."},
    "krea2": {"steps": 1500, "rank": 16, "learning_rate": 1e-4, "resolution": 1024,
              "hint": "Krea 2 Turbo is distilled: train on Krea 2 Raw / base when you have it."},
}
# The character LoRA pipeline's run (rig2lora's instance/train_all.py, Krixi run 1's settings), offered on the Train
# screen for training bundles. The pin is sent only when the chosen checkpoint is `model`.
PIPELINE = {"model": "amanatsuIllustrious_v11.safetensors",
            "model_sha256": "0842c2a1d8b8982d042169a8646fe675c4be7ff3374d5b32c775beda71ded935",
            "views": 20, "rank": 32, "alpha": 16, "network_args": {"conv_dim": 16, "conv_alpha": 8}, "learning_rate": 2e-4,
            "batch_size": 4, "optimizer": "AdamW8bit", "lr_scheduler": "cosine", "lr_warmup": 0.05, "max_token_length": 225,
            "save_every": 250, "ema": {"sigma_rel": 0.2}, "loss": "min_snr"}
# Starting points for an SDXL-family dataset run by what it should learn, shown as choices on the Train screen.
# Length is in views (how often each picture is seen), so it scales with the dataset. These are the usual
# community settings, not measured on this project: the one measured set is PIPELINE above (character bundles).
PRESETS = {
    "character": {"label": "Character", "hint": "A person or character: face, hair, body, usual outfit. Keeps the trigger word first and shuffles the other tags.",
                  "settings": {"views": 80, "batch_size": 2, "network": "lora", "rank": 32, "alpha": 16,
                               "network_args": {"conv_dim": 16, "conv_alpha": 8}, "learning_rate": 1e-4, "optimizer": "AdamW8bit",
                               "lr_scheduler": "cosine", "shuffle_caption": True, "keep_tokens": 1, "max_token_length": 225,
                               "checkpoints": 10, "ema": True}},
    "style": {"label": "Art style", "hint": "A look across many subjects (50+ varied pictures). Mirrors the pictures and drops a few captions so the style shows without the trigger too.",
              "settings": {"views": 30, "batch_size": 4, "network": "lora", "rank": 32, "alpha": 16,
                           "network_args": {"conv_dim": 16, "conv_alpha": 8}, "learning_rate": 1e-4, "optimizer": "AdamW8bit",
                           "lr_scheduler": "cosine", "shuffle_caption": True, "keep_tokens": 1, "caption_dropout_rate": 0.05,
                           "flip_aug": True, "max_token_length": 225, "checkpoints": 10, "ema": True}},
    "concept": {"label": "Outfit or object", "hint": "One thing that appears on different people or in different places: clothes, a prop, a pose.",
                "settings": {"views": 60, "batch_size": 2, "network": "lora", "rank": 16, "alpha": 8, "learning_rate": 1e-4,
                             "optimizer": "AdamW8bit", "lr_scheduler": "cosine", "shuffle_caption": True, "keep_tokens": 1,
                             "max_token_length": 225, "checkpoints": 10}},
    "prodigy": {"label": "Hands-off (Prodigy)", "hint": "Prodigy finds the learning rate by itself: a good choice when you don't want to tune it.",
                "settings": {"views": 80, "batch_size": 2, "network": "lora", "rank": 32, "alpha": 16, "learning_rate": 1.0,
                             "optimizer": "Prodigy", "lr_scheduler": "cosine", "shuffle_caption": True, "keep_tokens": 1,
                             "max_token_length": 225, "checkpoints": 10}},
    "quick": {"label": "Quick test", "hint": "A short run to see whether the pictures and captions work before a long one.",
              "settings": {"views": 25, "batch_size": 2, "network": "lora", "rank": 16, "alpha": 8, "learning_rate": 2e-4,
                           "optimizer": "AdamW8bit", "lr_scheduler": "cosine", "checkpoints": 0}},
}
# The request keys a run remembers, so "Train again" can bring its settings back.
SETTING_KEYS = ("model", "family", "folder", "name", "trigger", "views", "steps", "batch_size", "network", "rank", "alpha", "network_args",
                "learning_rate", "optimizer", "lr_scheduler", "lr_warmup", "lr_restarts", "max_token_length", "save_every", "checkpoints",
                "ema", "loss", "min_snr_gamma", "sample_every", "sample_prompts", "sample_first", "text_encoder", "text_encoder_lr",
                "noise_offset", "network_dropout", "scale_weight_norms", "network_weights", "resolution", "seed", "prediction",
                "gradient_checkpointing", *kohya.DATASET_OPTIONS)
# What a run may set on the Train LoRA node; everything else keeps the node's own default.
TRAIN_KEYS = ("batch_size", "grad_accumulation_steps", "steps", "learning_rate", "rank", "optimizer", "loss_function", "seed",
              "training_dtype", "lora_dtype", "quantized_backward", "algorithm", "gradient_checkpointing", "checkpoint_depth",
              "offloading", "existing_lora", "bypass_mode")


def slug(name):
    s = re.sub(r"[^a-z0-9_-]+", "-", str(name or "").strip().lower()).strip("-")[:48]
    if not s:
        raise ValueError("Give it a name (letters and numbers)")
    return s


def _folder(name):
    return INPUT_DIR / f"{PREFIX}{slug(name)}"


# ---- datasets ------------------------------------------------------------------------------------------
def _size(p):
    try:
        from PIL import Image
        with Image.open(p) as im:  # reads the header only
            return im.size
    except Exception:
        return (0, 0)


def _items(folder):
    out = []
    for p in sorted(folder.iterdir(), key=lambda x: x.name.lower()):
        if p.suffix.lower() in IMAGE_EXTS and p.is_file():
            cap = p.with_suffix(".txt")
            w, h = _size(p)
            out.append({"file": p.name, "caption": cap.read_text(encoding="utf-8").strip() if cap.is_file() else "",
                        "width": w, "height": h, "view": {"filename": p.name, "subfolder": folder.name, "type": "input"}})
    return out


def datasets():
    if not INPUT_DIR.is_dir():
        return []
    out = []
    for d in sorted(INPUT_DIR.iterdir(), key=lambda x: x.name.lower()):
        if d.is_dir() and d.name.startswith(PREFIX):
            items = _items(d)
            out.append({"name": d.name[len(PREFIX):], "folder": d.name, "count": len(items),
                        "captioned": sum(1 for i in items if i["caption"]), "cover": items[0]["view"] if items else None})
    return out


def dataset(name):
    d = _folder(name)
    if not d.is_dir():
        raise KeyError(f"No dataset called {name}")
    return {"name": d.name[len(PREFIX):], "folder": d.name, "items": _items(d)}


def create_dataset(name):
    d = _folder(name)
    d.mkdir(parents=True, exist_ok=True)
    return dataset(name)


def delete_dataset(name):
    d = _folder(name)
    if d.is_dir():
        shutil.rmtree(d)
    return {"deleted": slug(name)}


def fit(width, height, resolution=1024, multiple=32):
    """The size a picture is stored at: about resolution x resolution pixels in its own shape, never
    enlarged, sides a multiple of `multiple` (the rest is cut from the middle)."""
    scale = min(1.0, math.sqrt(resolution * resolution / float(width * height)))
    w = max(multiple, int(width * scale) // multiple * multiple)
    h = max(multiple, int(height * scale) // multiple * multiple)
    return w, h


def _store_picture(folder, filename, data, resolution, caption):
    from PIL import Image, ImageOps
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):  # a cut-out: put it on white, not on whatever hides under the transparency
            im = im.convert("RGBA")
            im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im)
        im = im.convert("RGB")
        w, h = fit(im.width, im.height, resolution)
        im = ImageOps.fit(im, (w, h), Image.LANCZOS)
        stem = re.sub(r"[^A-Za-z0-9_-]+", "_", filename.rsplit(".", 1)[0])[:40] or "picture"
        target, n = folder / f"{stem}.png", 1
        while target.exists():
            n += 1
            target = folder / f"{stem}-{n}.png"
        im.save(target, "PNG")
    if caption:
        target.with_suffix(".txt").write_text(caption, encoding="utf-8")
    return target.name


CAPTION_EXTS = (".txt", ".caption")
MAX_ZIP_FILES = 5000


def _unpack(files, zip_paths=()):
    """Uploaded files with any .zip opened up (sent in the request, or streamed to disk first: `zip_paths`):
    [(filename, bytes)] of pictures, and {picture stem: caption} from the .txt / .caption files next to them (a
    kohya-style dataset folder, zipped or picked as loose files)."""
    pictures, captions = [], {}

    def take(filename, data):
        base = filename.replace("\\", "/").rsplit("/", 1)[-1]
        stem, ext = (base.rsplit(".", 1) + [""])[:2]
        ext = f".{ext.lower()}"
        if base.startswith(".") or "__MACOSX" in filename:
            return
        if ext in CAPTION_EXTS:
            captions[stem] = data.decode("utf-8", "replace").strip().splitlines()[0].strip() if data.strip() else ""
        elif ext in IMAGE_EXTS + (".bmp", ".gif", ".avif"):
            pictures.append((base, data))

    def unzip(source):
        try:
            with zipfile.ZipFile(source) as z:
                members = [m for m in z.infolist() if not m.is_dir()]
                if len(members) > MAX_ZIP_FILES:
                    raise ValueError(f"The zip has more than {MAX_ZIP_FILES} files")
                for m in members:
                    take(m.filename, z.read(m))
        except zipfile.BadZipFile:
            raise ValueError("That is not a zip file (or it is damaged)")

    for filename, data in files:
        if str(filename).lower().endswith(".zip"):
            unzip(io.BytesIO(data))
        else:
            take(str(filename or "picture"), data)
    for path in zip_paths:
        unzip(path)
    return pictures, captions


async def add_pictures(name, files, resolution=1024, caption="", zip_paths=()):
    """files: [(filename, bytes)]: pictures, their caption files, or zips of both. A picture with a caption file of
    the same name gets that caption; the others get `caption` (the trigger word). Returns the dataset; pictures
    Pillow can't read are reported, not fatal."""
    d = _folder(name)
    d.mkdir(parents=True, exist_ok=True)
    resolution = max(256, min(2048, int(resolution or 1024)))
    pictures, captions = await asyncio.to_thread(_unpack, files, zip_paths)
    added, failed = [], []
    for filename, data in pictures:
        own = captions.get(filename.rsplit(".", 1)[0])
        try:
            added.append(await asyncio.to_thread(_store_picture, d, filename or "picture", data, resolution,
                                                 (own if own is not None else caption).strip()))
        except Exception as exc:
            failed.append({"file": filename, "error": str(exc)[:120]})
    if not pictures and captions:
        failed.append({"file": "captions", "error": "Caption files came without their pictures: send both together (or in one zip)"})
    return {**dataset(name), "added": added, "failed": failed}


def zip_dataset(name):
    """The dataset as a zip (pictures and .txt captions, as sd-scripts and other trainers read them): a copy to keep
    before the instance goes, or to upload on the next one. Written to <data>/exports/<name>.zip, replacing the
    last export of the same dataset. Returns its path."""
    d = _folder(name)
    if not d.is_dir():
        raise KeyError(f"No dataset called {name}")
    out = config.DATA_DIR / "exports" / f"{slug(name)}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:  # PNGs don't shrink: storing is as small and much faster
        for p in sorted(d.iterdir()):
            if p.is_file() and p.suffix.lower() in IMAGE_EXTS + (".txt",):
                z.write(p, f"{slug(name)}/{p.name}")
    os.replace(tmp, out)
    return out


def _picture(name, file):
    p = _folder(name) / safe_filename(file)
    if p.suffix.lower() not in IMAGE_EXTS or not p.is_file():
        raise FileNotFoundError(file)
    return p


def set_caption(name, file, caption):
    _picture(name, file).with_suffix(".txt").write_text(str(caption or "").strip(), encoding="utf-8")
    return {"file": file, "caption": str(caption or "").strip()}


def caption_all(name, text, mode="prefix"):
    """Write `text` into every caption: replace it, put it in front (a trigger word), or only fill empty ones."""
    text, n = str(text or "").strip(), 0
    for i in _items(_folder(name)):
        cur = i["caption"]
        new = text if mode == "replace" else (cur or text) if mode == "empty" else (cur if cur.startswith(text) else f"{text}, {cur}".rstrip(", "))
        if new != cur:
            (_folder(name) / i["file"]).with_suffix(".txt").write_text(new, encoding="utf-8")
            n += 1
    return {"changed": n}


def edit_captions(name, find="", replace="", add="", where="end"):
    """Bulk caption edits: put the tags in `add` into every caption that lacks them (at the end, or after the first
    tag, the trigger word), and/or swap the tag `find` for `replace` (empty: take it out). Tags are compared as the
    tagger writes them (underscores = spaces, any case). Returns how many captions changed."""
    from . import autotag
    adds = autotag.split(add)
    old, new = autotag.key(find), str(replace or "").strip()
    if not adds and not old:
        raise ValueError("Say which tag to add or to change")
    n = 0
    for i in _items(_folder(name)):
        tags = autotag.split(i["caption"])
        if old:
            tags = [new if autotag.key(t) == old else t for t in tags]
            tags = [t for t in dict.fromkeys(tags) if t]
        have = {autotag.key(t) for t in tags}
        extra = [t for t in adds if autotag.key(t) not in have]
        if extra:
            tags = (tags[:1] + extra + tags[1:]) if where == "front" else tags + extra
        text = ", ".join(tags)
        if text != i["caption"]:
            (_folder(name) / i["file"]).with_suffix(".txt").write_text(text, encoding="utf-8")
            n += 1
    return {"changed": n}


def delete_picture(name, file):
    p = _picture(name, file)
    p.with_suffix(".txt").unlink(missing_ok=True)
    p.unlink()
    return {"deleted": file}


# ---- the training job ------------------------------------------------------------------------------------
def _node_inputs(info, cls, mine):
    """Every input the node has in this ComfyUI: ours where we set one, else the node's default (a list
    of choices: its first). Keeps the job valid when ComfyUI adds or renames a training option."""
    spec, out = (info.get(cls) or {}).get("input") or {}, {}
    for part in ("required", "optional"):
        for inp, s in (spec.get(part) or {}).items():
            if inp in mine:
                out[inp] = mine[inp]
                continue
            opts = s[1] if len(s) > 1 and isinstance(s[1], dict) else {}
            choices = s[0] if isinstance(s[0], list) else opts.get("options")
            if "default" in opts:
                out[inp] = opts["default"]
            elif choices and part == "required":
                out[inp] = choices[0]
    return out or dict(mine)


def build(req, info=None, have=None):
    """The ComfyUI prompt that trains a LoRA. req: dataset, model (+ family), name, and any TRAIN_KEYS."""
    have = have if have is not None else serene._installed()
    name = str(req.get("model") or "").strip()
    fid = req.get("family") or serene.family_of(name, str(req.get("folder") or ""))
    fam = serene.FAMILIES.get(fid)
    if not name or not fam:
        raise ValueError("Pick the model to train on (and its type)")
    if not fam.get("train"):
        raise ValueError(f"Training isn't set up for {fam['label']}")
    out_name = slug(req.get("name") or req.get("dataset"))
    folder = _folder(req.get("dataset"))
    g = serene.Graph()
    model, clip, vae = serene.load_base(g, fam, name, req, have)
    if fam.get("shift") is not None:
        model = g.add("shift", "ModelSamplingAuraFlow", model=model, shift=fam["shift"], sampling="flow")
    g.add("dataset", "LoadImageTextDataSetFromFolder", folder=folder.name)
    g.add("encode", "MakeTrainingDataset", images=["dataset", 0], texts=["dataset", 1], vae=vae, clip=clip)
    g.add("buckets", "ResolutionBucket", latents=["encode", 0], conditioning=["encode", 1])
    d = DEFAULTS.get(fid, DEFAULTS["sdxl"])
    mine = {"model": model, "latents": ["buckets", 0], "positive": ["buckets", 1], "bucket_mode": True, "batch_size": 1,
            "steps": d["steps"], "rank": d["rank"], "learning_rate": d["learning_rate"], "seed": int(time.time()) % 2 ** 31}
    mine.update({k: req[k] for k in TRAIN_KEYS if req.get(k) not in (None, "")})
    mine["steps"] = max(1, min(100000, int(mine["steps"])))
    mine["rank"] = max(1, min(128, int(mine["rank"])))
    mine["learning_rate"] = max(1e-7, min(1.0, float(mine["learning_rate"])))
    mine["batch_size"] = max(1, min(64, int(mine["batch_size"])))
    g["train"] = {"class_type": "TrainLoraNode", "inputs": _node_inputs(info or {}, "TrainLoraNode", mine), "_meta": {"title": "train"}}
    g.add("save", "SaveLoRA", lora=["train", 0], prefix=f"loras/{out_name}", steps=["train", 2])
    g.add("loss", "LossGraphNode", loss=["train", 1], filename_prefix=f"loss_{out_name}")
    return g, {"name": out_name, "family": fid, "steps": mine["steps"], "rank": mine["rank"], "learning_rate": mine["learning_rate"]}


def _load_runs():
    try:
        return json.loads(RUNS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save_runs(runs):
    RUNS_FILE.parent.mkdir(parents=True, exist_ok=True)
    RUNS_FILE.write_text(json.dumps(runs[:50], indent=1), encoding="utf-8")


def kohya_run(req, ds, fid, taken=(), opts=None):
    """The record of an SDXL-family run: the options it will train with (kohya.train_options) and a LoRA name
    nothing has yet. ds is a dataset ({name, items}) or a bundle source ({name, pictures})."""
    o = opts or kohya.train_options(req)
    base = slug(req.get("name") or req.get("dataset") or req.get("bundle"))
    out, n = base, 1
    loras = config.MODELS_DIR / "loras"
    while (loras / f"{out}.safetensors").exists() or (loras / f"{out}-ema.safetensors").exists() or out in taken:
        n += 1
        out = f"{base}-v{n}"
    return {"id": f"kohya-{int(time.time())}-{out}", "engine": "kohya", "state": "running", "at": int(time.time()), "dataset": ds["name"],
            "pictures": ds.get("pictures", len(ds.get("items") or [])), "model": str(req.get("model") or "").strip(),
            "trigger": str(req.get("trigger") or ds.get("trigger") or "").strip(), "name": out, "output": out, "family": fid,
            **{k: o.get(k) for k in ("steps", "rank", "alpha", "learning_rate", "batch_size", "network", "network_args", "optimizer",
                                     "lr_scheduler", "lr_warmup", "lr_restarts", "max_token_length", "save_every", "sample_every", "ema",
                                     "loss", "seed", "text_encoder_lr", "noise_offset", "network_dropout", "scale_weight_norms")},
            "settings": {k: req[k] for k in SETTING_KEYS if req.get(k) not in (None, "")}}


def _views_to_steps(req, samples, batch_size):
    """Length given as views per picture (a picture with num_repeats 1 is seen that often), as the pipeline states
    it, turned into steps: views x samples per epoch / batch size. `checkpoints` (how many step files, evenly
    spread) becomes save_every once the steps are known."""
    views = req.get("views")
    if views not in (None, ""):
        views = max(0.1, min(10000.0, float(views)))
        req = {**req, "views": views, "steps": max(1, math.ceil(views * samples / max(1, batch_size)))}
    n = req.get("checkpoints")
    if n not in (None, "") and req.get("save_every") in (None, ""):
        n = max(0, min(100, int(n)))
        steps = int(req.get("steps") or kohya.DEFAULTS["steps"])
        req = {**req, "save_every": max(1, math.ceil(steps / n)) if n else 0}
        if not n:
            req["ema"] = False
    return req


async def _bundle_source(req):
    """A bundle checked for a run: its files exactly as uploaded, the request's pins matched, the run's overrides
    applied and its captions checked under them."""
    name = slug(req.get("bundle"))
    index = await asyncio.to_thread(bundles.verify, name)
    for key in ("bundle_sha256", "manifest_sha256"):
        pin = kohya.sha256_pin(req.get(key), key)
        if pin and pin != index.get(key):
            raise ValueError(f"bundle {name} has {key} {index.get(key)}, not the pinned {pin}: it is not the approved data")
    spec = kohya.with_overrides(index["spec"], req)
    problems = await asyncio.to_thread(bundles.captions, name, spec) if req.get("general") or req.get("subsets") else []
    if problems:
        raise ValueError("With these options sd-scripts would mishandle the captions:\n- " + "\n- ".join(problems))
    prompts = index["spec"].get("sample_prompts")
    return {"kind": "bundle", "name": name, "dir": bundles.path(name), "spec": spec, "counts": index["counts"],
            "trigger": index.get("trigger") or "", "sample_prompts": bundles.path(name) / prompts if prompts else None,
            "bundle_sha256": index["bundle_sha256"], "manifest_sha256": index.get("manifest_sha256")}


async def _start_kohya(req, fid, source):
    """An SDXL-family run: its own process (kohya.py), one at a time, with ComfyUI's models unloaded first."""
    global _starting
    kohya.train_options(req, source["kind"] == "bundle")  # a bad option is reported before anything slow happens
    name = str(req.get("model") or "").strip()
    path = model_path("checkpoints", name, subdirs=True)
    if not path.is_file():
        raise ValueError(f"checkpoints/{name} isn't installed")
    if _starting or any(r.get("engine") == "kohya" and r["state"] in ("queued", "running") for r in _load_runs()):
        raise ValueError("A training is already running: wait for it or stop it first")
    _starting = True
    try:
        return await _launch_kohya(req, fid, source, path)
    finally:
        _starting = False


async def _launch_kohya(req, fid, source, path):
    name = str(req.get("model") or "").strip()
    pin = kohya.sha256_pin(req.get("model_sha256"))
    if pin:
        digest = await asyncio.to_thread(kohya.file_sha256, path)
        if digest != pin:
            raise ValueError(f"checkpoints/{name} has SHA256 {digest}, not the pinned {pin}")
    pred = await asyncio.to_thread(kohya.prediction, path, req, pin, bool(pin))
    bundle = source["kind"] == "bundle"
    batch = kohya.train_options(req, bundle)["batch_size"]
    if bundle:
        source["plan"] = kohya.plan(source["spec"], source["counts"], batch)
        source["pictures"] = source["plan"]["pictures"]
    req = _views_to_steps(req, source["plan"]["samples_per_epoch"] if bundle else source["pictures"] * source["options"]["num_repeats"], batch)
    opts = kohya.train_options(req, bundle)
    run = kohya_run(req, source, fid, opts=opts)
    run.update(model_sha256=pin, prediction=pred, views=req.get("views"))
    if not bundle:
        run.update(dataset_options=source["options"], resolution=source.get("resolution") or kohya.DEFAULTS["resolution"],
                   network_weights=Path(source["network_weights"]).name if source.get("network_weights") else None,
                   sample_prompts=bool(kohya.sample_prompt_file(source.get("sample_prompts") or "")))
    if bundle:
        run.update(bundle=source["name"], bundle_sha256=source["bundle_sha256"], manifest_sha256=source["manifest_sha256"],
                   plan=source["plan"], validation=bool(source["spec"].get("validation")))
    try:
        await create.comfy("POST", "/free", json={"unload_models": True, "free_memory": True})  # the GPU is the trainer's now
    except Exception:
        pass
    await kohya.start(run, path, source, opts)
    async with _lock:
        _save_runs([run] + _load_runs())
    return run


async def start(req):
    folder = str(req.get("folder") or ("checkpoints" if req.get("bundle") else ""))  # sd-scripts trains from models/checkpoints
    fid = req.get("family") or serene.family_of(str(req.get("model") or ""), folder)
    if req.get("bundle"):
        if DEFAULTS.get(fid, {}).get("engine") != "kohya":
            raise ValueError("Training bundles train SDXL-family checkpoints (sd-scripts); pick one")
        return await _start_kohya(req, fid, await _bundle_source(req))
    ds = dataset(req.get("dataset"))
    if len(ds["items"]) < 2:
        raise ValueError("Add at least a few pictures first (10-30 is a good start)")
    if DEFAULTS.get(fid, {}).get("engine") == "kohya":
        weights = None
        if req.get("network_weights"):
            weights = model_path("loras", str(req["network_weights"]), subdirs=True)
            if not weights.is_file():
                raise ValueError(f"loras/{req['network_weights']} isn't installed")
        res = req.get("resolution")
        res = max(512, min(2048, int(res))) if res not in (None, "") else None
        kohya.sample_prompt_file(req.get("sample_prompts") or "")  # a bad prompt list is reported now
        return await _start_kohya(req, fid, {"kind": "dataset", "name": ds["name"], "folder": _folder(ds["name"]),
                                             "pictures": len(ds["items"]), "resolution": res, "options": kohya.dataset_options(req),
                                             "sample_prompts": req.get("sample_prompts"), "network_weights": weights})
    info = await create.object_info()
    graph, used = build(req, info)
    missing = serene.check_nodes(graph, info)
    if missing:
        raise ValueError(f"This ComfyUI has no {', '.join(missing)} node: training needs a recent ComfyUI (update it in Settings)")
    status, body = await create.comfy("POST", "/prompt", json={
        "prompt": graph, "client_id": create.CLIENT_ID, "extra_data": {"comfortable": {"workflow": "train", "name": used["name"]}}})
    if status != 200 or not (body or {}).get("prompt_id"):
        raise ValueError(create._comfy_error(body))
    run = {"id": body["prompt_id"], "state": "queued", "at": int(time.time()), "dataset": ds["name"], "pictures": len(ds["items"]),
           "model": req.get("model"), "trigger": str(req.get("trigger") or "").strip(), **used}
    _save_runs([run] + _load_runs())
    log.info("train: queued %s (%s, %d steps, rank %d)", used["name"], used["family"], used["steps"], used["rank"])
    return run


def collect(run):
    """Move a finished run's LoRA from ComfyUI's output folder into models/loras. Returns its file name."""
    made = sorted((config.OUTPUT_DIR / "loras").glob(f"{run['name']}_*.safetensors"), key=lambda p: p.stat().st_mtime)
    made = [p for p in made if p.stat().st_mtime >= run["at"] - 5]
    if not made:
        return None
    dest_dir = config.MODELS_DIR / "loras"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest, n = dest_dir / f"{run['name']}.safetensors", 1
    while dest.exists():
        n += 1
        dest = dest_dir / f"{run['name']}-v{n}.safetensors"
    shutil.move(str(made[-1]), str(dest))
    return dest.name


async def runs():
    """Every run, newest first; open ones are checked against ComfyUI and finished ones collected."""
    async with _lock:  # the screen and the pipeline may both be asking: one of them finishes a run
        return await _runs()


async def _runs():
    all_runs = _load_runs()
    mine = [r for r in all_runs if r.get("engine") == "kohya" and r["state"] in ("queued", "running")]
    for r in mine:
        await asyncio.to_thread(kohya.poll, r)
        if r["state"] != "running":
            r["ended"] = int(time.time())
            if r.get("lora"):
                bus.publish("models", {})
    if mine:
        _save_runs(all_runs)
    open_runs = [r for r in all_runs if r.get("engine") != "kohya" and r["state"] in ("queued", "running", "unknown")]
    if open_runs:
        try:
            states = {j["id"]: j for j in await create.jobs([r["id"] for r in open_runs])}
        except Exception:  # ComfyUI is restarting or busy: say what we knew
            return all_runs
        changed = False
        for r in open_runs:
            j = states.get(r["id"]) or {}
            state = j.get("state") or "unknown"
            if state == "unknown" and time.time() - r["at"] < 120:
                state = r["state"]  # just queued: ComfyUI may not list it yet
            elif state == "unknown":
                state = "cancelled"
            if state == "done":
                r["lora"] = await asyncio.to_thread(collect, r)
                r["loss_graph"] = next((f["view"] for f in j.get("files") or [] if f["filename"].lower().endswith(".png")), None)
                if not r["lora"]:
                    state, r["error"] = "failed", "ComfyUI finished but saved no LoRA file"
                else:
                    bus.publish("models", {})
            if state == "failed":
                r["error"] = r.get("error") or j.get("error") or "ComfyUI reported an error"
            if state != r["state"]:
                r["state"], changed = state, True
                r["ended"] = int(time.time()) if state in ("done", "failed", "cancelled") else None
        if changed:
            _save_runs(all_runs)
    return all_runs


async def forget(run_id, delete_files=False):
    """Take a run off the list; with delete_files, also its folder (checkpoints, samples, run-control files) and log.
    The LoRA files already in models/loras stay."""
    async with _lock:
        all_runs = _load_runs()
        run = next((r for r in all_runs if r["id"] == run_id), None)
        if run and delete_files:
            if run["state"] in ("queued", "running"):
                raise ValueError("The run is still going: stop it first")
            if run.get("run_dir"):
                shutil.rmtree(_run_dir(run), ignore_errors=True)
            kohya.log_path(run_id).unlink(missing_ok=True)
        _save_runs([r for r in all_runs if r["id"] != run_id])
    return {"removed": run_id, "files_deleted": bool(run and delete_files)}


def defaults():
    out = {fid: {**d, "label": serene.FAMILIES[fid]["label"]} for fid, d in DEFAULTS.items()}
    out["sdxl"]["installed"] = kohya.ready()  # sd-scripts at the pinned version, so no 5-minute install first
    return out


def options():
    """What the Train screen offers for sd-scripts runs: the presets and the allowed values."""
    return {"presets": PRESETS, "optimizers": list(kohya.OPTIMIZERS), "optimizer_lr": kohya.OPTIMIZER_LR,
            "schedulers": list(kohya.SCHEDULERS), "networks": {k: {"max_rank": v[2], "args": list(v[1])} for k, v in kohya.NETWORKS.items()}}


async def cancel(run_id):
    """Stop a run now. An sd-scripts run is killed without saving; POST .../command {"command": "stop"} saves the
    current weights first."""
    async with _lock:
        all_runs = _load_runs()
        run = next((r for r in all_runs if r["id"] == run_id), None)
        if not run:
            raise FileNotFoundError(run_id)
        if run.get("engine") == "kohya":
            kohya.cancel(run)
            run["ended"] = int(time.time())
            _save_runs(all_runs)
            return {"cancelled": run_id}
    await create.cancel(run_id)
    return {"cancelled": run_id}


# ---- sd-scripts runs: details, run-control commands, files ------------------------------------------------
def _run(run_id):
    run = next((r for r in _load_runs() if r["id"] == run_id), None)
    if not run:
        raise FileNotFoundError(run_id)
    return run


def _run_dir(run):
    """The run's folder, only if it is where kohya.py puts run folders."""
    return contained(kohya.RUN_DIR, Path(run["run_dir"]).name)


def run_details(run_id):
    """A run with its live status.json, last events, command results, files and log tail (sd-scripts runs)."""
    run = _run(run_id)
    return kohya.details(run) if run.get("engine") == "kohya" else run


def run_command(run_id, body):
    """A run-control command for a running sd-scripts training: sample, save, stop, pause, resume (kohya.send)."""
    run = _run(run_id)
    if run.get("engine") != "kohya" or not run.get("run_dir"):
        raise ValueError("Commands work for sd-scripts runs started with run control")
    if run["state"] not in ("queued", "running"):
        raise ValueError(f"The run is {run['state']}")
    return kohya.send(run, str(body.get("command") or ""), body)


def publish_checkpoint(run_id, file):
    """A step checkpoint of an sd-scripts run, copied into models/loras to try it."""
    run = _run(run_id)
    if run.get("engine") != "kohya" or not run.get("run_dir"):
        raise ValueError("Only sd-scripts runs keep step checkpoints")
    name = kohya.publish_checkpoint(run, str(file or ""))
    bus.publish("models", {})
    return {"lora": name}


def run_file(run_id, rel):
    """A file from a run's folder (step checkpoints, sample pictures, loss.jsonl, events.jsonl, status.json ...)."""
    run = _run(run_id)
    if not run.get("run_dir"):
        raise FileNotFoundError(rel)
    p = contained(_run_dir(run), rel)
    if not p.is_file():
        raise FileNotFoundError(rel)
    return p


# ---- training bundles --------------------------------------------------------------------------------------
def bundle_list():
    return bundles.listing()


def bundle_info(name):
    return bundles.info(slug(name))


async def bundle_delete(name):
    name = slug(name)
    if any(r.get("bundle") == name and r["state"] in ("queued", "running") for r in _load_runs()):
        raise ValueError(f"A training is using bundle {name}: stop it first")
    return await asyncio.to_thread(bundles.delete, name)
