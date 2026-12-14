"""Retouch: redraw parts of a finished picture, in a browser tab of its own (RetouchView.vue). The original is
never written to: work goes on in copies, and Save makes a new file next to it.

The way it works is cosketch's Redo. Each painted spot is cut out of the picture with some of what surrounds it,
enlarged to a size the model draws well at, and redrawn there with the model, LoRAs and prompt the picture was made
with. So a 60 px face gets about a million pixels instead of sixty. The sampler changes only what is inside a
soft-edged mask (serene.py: SetLatentNoiseMask and DifferentialDiffusion), and the version you pick is blended back
here through the same mask: pixels outside it are the picture's own, not a decoded copy.

The steps, each a route in api_serene.py:
  start   a picture (a gallery path, a result or an upload) -> a working copy and the settings it was made with
  find    faces or hands found by a detector, as a mask to start from (Impact Pack, like Serene's face detailer)
  run     one job per spot, each giving a few versions (ComfyUI's temp folder: nothing lands in the gallery)
  apply   the versions picked, blended into the working copy -> the next working copy
  save    a working copy -> a new picture in output/serene, with the original's settings still in it
Working copies and masks are in ComfyUI's input folder under FOLDER; ones older than KEEP_DAYS are removed.
"""
import asyncio
import base64
import binascii
import io
import random
import re
import time
import uuid
from pathlib import Path

import aiohttp

from . import config, create, gallery, picture_settings, serene
from .util import log

FOLDER = "serene-retouch"
KEEP_DAYS = 7
MAX_SPOTS = 24
MAX_VERSIONS = 4
MAX_SIDE = 16384
SETTINGS_KEYS = ("serene", "prompt", "workflow", "parameters")  # what says how a picture was made: carried to every copy
PATCH_FROM = 0.8  # Anima's inpainting patch draws the spot from nothing: used from this much change up
FIND_NODES = ("UltralyticsDetectorProvider", "BboxDetectorSEGS", "SegmDetectorSEGS", "SegsToCombinedMask")


def _image():
    from PIL import Image
    return Image


def _read(data):
    """A picture's bytes as upright RGB (transparency on white)."""
    from PIL import Image, ImageOps
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
            im = im.convert("RGBA")
            flat = Image.new("RGB", im.size, "white")
            flat.paste(im, mask=im.getchannel("A"))
            return flat
        return im.convert("RGB")
    except Exception:
        raise ValueError("This file isn't a picture this can open") from None


def _carried(data):
    return {k: v for k, v in picture_settings.texts(data).items() if k in SETTINGS_KEYS}


def _png(im, texts=None, level=1):
    from PIL.PngImagePlugin import PngInfo
    info = PngInfo()
    for k, v in (texts or {}).items():
        info.add_itxt(k, v) if not v.isascii() else info.add_text(k, v)
    out = io.BytesIO()
    im.save(out, "PNG", pnginfo=info, compress_level=level)
    return out.getvalue()


def _view(value):
    """An input file's name, as its loaders take it, as the query of ComfyUI's /view."""
    sub, _, name = str(value or "").rpartition("/")
    if not name:
        raise ValueError("Open a picture first")
    return {"filename": name, "subfolder": sub, "type": "input"}


async def _fetch(value):
    _, data = await create.view(_view(value))
    return data


async def _store(data, stem):
    """A PNG into ComfyUI's input folder, under FOLDER; returns the name its loaders use."""
    form = aiohttp.FormData()
    form.add_field("image", data, filename=f"{stem[:60]}-{uuid.uuid4().hex[:8]}.png", content_type="image/png")
    form.add_field("type", "input")
    form.add_field("subfolder", FOLDER)
    status, body = await create.comfy("POST", "/upload/image", data=form, timeout=300)
    if status != 200 or not isinstance(body, dict) or not body.get("name"):
        raise ValueError(f"ComfyUI didn't take the picture ({status})")
    sub = body.get("subfolder") or ""
    return f"{sub}/{body['name']}" if sub else body["name"]


def stem_of(name):
    """A file's own name: without its extension, the copy mark _store adds, or a "-retouched-3" from an earlier Save."""
    stem = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", str(name or "").replace("\\", "/").split("/")[-1])
    stem = re.sub(r"^(phone|serene)-[0-9a-f]{8}-", "", stem)
    stem = re.sub(r"-retouched(-\d+)?$", "", stem)
    return re.sub(r"[^\w\- ().]+", "_", stem).strip(" ._") or "picture"


def clean(now=None):
    """Removes Retouch's own working files that are older than KEEP_DAYS."""
    folder, gone = config.COMFY_DIR / "input" / FOLDER, 0
    if not folder.is_dir():
        return 0
    for p in folder.glob("*.png"):
        try:
            if p.stat().st_mtime < (now or time.time()) - KEEP_DAYS * 86400:
                p.unlink()
                gone += 1
        except OSError:
            pass
    return gone


async def start(b, library=()):
    """{path: a gallery picture} or {view: a result or an upload} -> its working copy, and its settings when it
    carries any (as Load settings reads them)."""
    if b.get("path"):
        path = gallery.file_path(str(b["path"]))
        data, name = await asyncio.to_thread(path.read_bytes), path.name
    elif isinstance(b.get("view"), dict):
        view = {k: str(b["view"].get(k) or "") for k in ("filename", "subfolder", "type")}
        _, data = await create.view(view)
        name = view["filename"]
    else:
        raise ValueError("Pick a picture to open")

    def work():
        clean()
        im = _read(data)
        if max(im.size) > MAX_SIDE:
            raise ValueError(f"{im.width} × {im.height} is too large to open here")
        try:
            made = picture_settings.read(data, name, serene._installed(), library)
        except ValueError:
            made = None  # nothing saved in it: the model is picked on the screen
        return im.size, _png(im, _carried(data)), made
    (w, h), png, made = await asyncio.to_thread(work)
    stem = stem_of(name)
    return {"value": await _store(png, stem), "name": stem, "width": w, "height": h, "settings": made and made["settings"],
            "source": made and made["source"], "notes": made["notes"] if made else [], "missing": made["missing"] if made else []}


# ---- find: a mask to start from --------------------------------------------------------------------------
def find_graph(value, detector, threshold=0.5):
    det = str(detector or "").strip()
    if ".." in det or det.startswith(("/", "\\")) or not det.endswith(".pt"):
        raise ValueError(f"Not a detector: {det}")
    segm = det.startswith("segm/")  # these give the outline; bbox detectors a rectangle, which the screen rounds
    g = serene.Graph()
    img = g.add("image", "LoadImage", image=value)
    g.add("detector", "UltralyticsDetectorProvider", model_name=det)
    g.add("found", "SegmDetectorSEGS" if segm else "BboxDetectorSEGS", image=img, threshold=serene._num(threshold, 0.5, 0.05, 1.0), dilation=4,
          crop_factor=1.0, drop_size=8, labels="all", **({"segm_detector": ["detector", 1]} if segm else {"bbox_detector": ["detector", 0]}))
    g.add("mask", "SegsToCombinedMask", segs=["found", 0])
    g.add("as-image", "MaskToImage", mask=["mask", 0])
    g.add("save", "PreviewImage", images=["as-image", 0])
    return g


async def find(b):
    _view(b.get("value"))
    graph = find_graph(str(b["value"]), b.get("detector"), b.get("threshold"))
    missing = serene.check_nodes(graph, await create.object_info())
    if missing:
        raise ValueError("Finding faces and hands needs the face detailer (Suggested: face detailer kit)")
    return {"prompt_id": await _queue(graph)}


async def _queue(graph):
    status, resp = await create.comfy("POST", "/prompt", json={
        "prompt": graph, "client_id": create.CLIENT_ID, "extra_data": {"preview_method": "auto", "comfortable": {"workflow": "retouch"}}})
    if status != 200 or not (resp or {}).get("prompt_id"):
        raise ValueError(create._comfy_error(resp))
    create._jobs[resp["prompt_id"]] = {"workflow": "retouch", "at": time.time()}
    return resp["prompt_id"]


# ---- run: each spot redrawn at full size ------------------------------------------------------------------
def _rect(v, w, h):
    """{x, y, w, h} in picture pixels, kept inside a picture of w × h: (left, top, right, bottom)."""
    try:
        x, y, bw, bh = (int(round(float(v[k]))) for k in ("x", "y", "w", "h"))
    except (TypeError, ValueError, KeyError, OverflowError):
        raise ValueError("A spot without its place in the picture") from None
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + bw), min(h, y + bh)
    if x1 - x0 < 1 or y1 - y0 < 1:
        raise ValueError("A spot lies outside the picture")
    return x0, y0, x1, y1


def soft_mask(mask, area, box, size, soft):
    """One spot's mask at the size it is redrawn at. `mask` (L, the picture's size) counts only inside `area`, so
    another spot that shows in this one's surroundings is left alone. What was painted is fully redrawn; the change
    then fades out over about `soft` pixels around it."""
    from PIL import ImageChops, ImageFilter
    Image = _image()
    only = Image.new("L", mask.size, 0)
    only.paste(mask.crop(area), area[:2])
    m = only.crop(box).resize(size, Image.BILINEAR)
    if soft <= 0:
        return m
    wide = m.filter(ImageFilter.GaussianBlur(soft / 2)).point(lambda v: min(255, v * 2))
    return ImageChops.lighter(wide, m)


def spot_graph(request, crop, mask, size, count, seed, hold=None, have=None):
    """Serene's own graph on the cut-out, so every model family, LoRA and speed setting works as it does there.
    The versions come back whole, unblended, as temp files: apply() does the blending."""
    drop = ("edit", "references", "modifiers", "draft", "quick", "upscaler", "upscaled", "detailers", "controls", "replace", "runs", "batch", "source")
    r = {k: v for k, v in (request or {}).items() if k not in drop and v not in (None, "")}
    change = serene._num(r.get("denoise"), 0.6, 0.05, 1.0)
    r.update(image=crop, mask=mask, mask_grow=0, width=size[0], height=size[1], count=count, seed=seed, denoise=change,
             inpaint_patch=change >= PATCH_FROM)
    if hold and hold.get("model"):  # a ControlNet reads the cut-out itself: its shapes stay while it is redrawn
        r["controls"] = [{"image": crop, "model": hold["model"], "preprocessor": hold.get("preprocessor") or "canny",
                          "strength": hold.get("strength"), "start": 0, "end": hold.get("end", 0.7)}]
    g, used = serene.build(r, have)
    g.pop("paste", None)
    g.pop("paste-onto", None)
    g["save"] = {"class_type": "PreviewImage", "inputs": {"images": ["decode", 0]}, "_meta": {"title": "save"}}
    return g, used, r


async def _painted(mask):
    """The painted mask: a PNG sent along as a data URL, or an input file."""
    if str(mask or "").startswith("data:image/png;base64,"):
        try:
            return base64.b64decode(str(mask).split(",", 1)[1], validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("The painted mask didn't arrive whole: try again") from None
    return await _fetch(mask)


async def run(b):
    """{value, mask, spots: [{area, box, width, height}], request, count, soft, hold} -> a job per spot. `mask` is a
    PNG as a data URL (or an input file), white where to redraw; `area` is the spot's own bounds and `box` what is cut out around it, both in picture
    pixels; width and height are the size it is redrawn at (lib/retouch.js works them out, and shows them)."""
    spots = [s for s in b.get("spots") or [] if isinstance(s, dict)]
    if not spots:
        raise ValueError("Paint over what to redraw first")
    if len(spots) > MAX_SPOTS:
        raise ValueError(f"{len(spots)} separate spots is a lot for one go: {MAX_SPOTS} at most")
    request = b.get("request") or {}
    count = serene._num(b.get("count"), 2, 1, MAX_VERSIONS, int)
    soft = serene._num(b.get("soft"), 12, 0, 64, int)
    seed = serene._num(request.get("seed"), None, 0, serene.SEED_RANGE, int)
    if seed is None:
        seed = random.randint(0, serene.SEED_RANGE)
    rng = random.Random(seed)
    request = {**request, "prompt": serene.vary(request.get("prompt"), rng), "negative": serene.vary(request.get("negative"), rng)}
    have = await asyncio.to_thread(serene._installed)
    sizes = [serene._size(s, serene.FAMILIES["sdxl"]) for s in spots]
    # a mistake in the settings is reported before anything is stored or queued
    g, _, _ = spot_graph(request, "x.png", "x.png", sizes[0], count, seed, b.get("hold"), have)
    missing = serene.check_nodes(g, await create.object_info())
    if missing:
        raise ValueError(f"This ComfyUI has no {', '.join(missing)} node: update ComfyUI or install the node pack (Fixer)")
    data, painted = await asyncio.gather(_fetch(b.get("value")), _painted(b.get("mask")))

    def cut():
        Image = _image()
        im = _read(data)
        mask = _read(painted).convert("L")
        if mask.size != im.size:
            mask = mask.resize(im.size, Image.BILINEAR)
        out = []
        for s, size in zip(spots, sizes):
            box, area = _rect(s.get("box"), *im.size), _rect(s.get("area"), *im.size)
            m = soft_mask(mask, area, box, size, soft)
            # grey, and as see-through as it is dark: ComfyUI reads the grey, the browser cuts versions with the rest
            out.append((box, _png(im.crop(box).resize(size, Image.LANCZOS)), _png(Image.merge("LA", (m, m)))))
        return out
    out = []
    for i, ((box, crop, m), size) in enumerate(zip(await asyncio.to_thread(cut), sizes)):
        crop_value, mask_value = await asyncio.gather(_store(crop, "spot"), _store(m, "mask"))
        s = (seed + i) % serene.SEED_RANGE
        graph, used, r = spot_graph(request, crop_value, mask_value, size, count, s, b.get("hold"), have)
        try:
            pid = await serene._post(graph, r, used, {})
        except ValueError:
            if out:
                break  # some are queued: those are reported
            raise
        out.append({"prompt_id": pid, "seed": s, "mask": mask_value, "width": size[0], "height": size[1],
                    "box": {"x": box[0], "y": box[1], "w": box[2] - box[0], "h": box[3] - box[1]}})
    log.info("retouch: %d spot(s), %d version(s) each", len(out), count)
    return {"spots": out, "seed": seed}


# ---- apply and save ---------------------------------------------------------------------------------------
def blend(im, patch, mask, box, opacity=1.0):
    """`patch` over `im` (in place) at `box`, through `mask`. Where the mask is black `im` isn't touched at all."""
    Image = _image()
    size = (box[2] - box[0], box[3] - box[1])
    m = mask.resize(size, Image.BILINEAR)
    if opacity < 1:
        m = m.point(lambda v: round(v * max(0.0, opacity)))
    im.paste(patch.resize(size, Image.LANCZOS), box[:2], m)
    return im


async def apply(b):
    """{value, patches: [{view, mask, box}], opacity} -> the next working copy. The one it came from stays."""
    patches = [p for p in b.get("patches") or [] if isinstance(p, dict)][:MAX_SPOTS]
    if not patches:
        raise ValueError("Pick a version first")
    opacity = serene._num(b.get("opacity"), 1.0, 0.0, 1.0)
    data = await _fetch(b.get("value"))
    files = await asyncio.gather(*(create.view(p.get("view") or {}) for p in patches))
    masks = await asyncio.gather(*(_fetch(p.get("mask")) for p in patches))

    def work():
        im = _read(data)
        for p, (_, patch), m in zip(patches, files, masks):
            grey = _image().open(io.BytesIO(m)).convert("LA").getchannel(0)
            blend(im, _read(patch), grey, _rect(p.get("box"), *im.size), opacity)
        return im.size, _png(im, _carried(data))
    (w, h), png = await asyncio.to_thread(work)
    return {"value": await _store(png, stem_of(b.get("name"))), "width": w, "height": h}


def _free_name(folder, stem):
    n = 1
    while (folder / f"{stem}-retouched-{n}.png").exists():
        n += 1
    return folder / f"{stem}-retouched-{n}.png"


async def save(b):
    """{value, name} -> a new file in output/serene. Nothing is ever overwritten."""
    data = await _fetch(b.get("value"))

    def work():
        png = _png(_read(data), _carried(data), level=6)
        folder = Path(config.OUTPUT_DIR) / "serene"
        folder.mkdir(parents=True, exist_ok=True)
        while True:
            path = _free_name(folder, stem_of(b.get("name")))
            try:
                with open(path, "xb") as f:
                    f.write(png)
                return path
            except FileExistsError:
                continue  # taken by another tab since it was looked up
    path = await asyncio.to_thread(work)
    return {"path": f"serene/{path.name}", "name": path.name, "size": path.stat().st_size}
