"""Serene: one generation screen for every image model, with no workflow to pick.

The Create screen runs a starter somebody drew. Serene builds the graph itself from what the form says:
pick any installed model, any VAE, as many LoRAs as you like, and switch tools on (start picture, inpaint
mask, ControlNets, reference pictures, instruction edit). Each model family knows its loaders, text
encoder, VAE, latent, sampler defaults and how its tools are wired (taken from the catalog's starters,
which come from the official templates).

Speed comes from how the graph is built, not from extra software:
  * node ids are stable ("model", "lora1", "pos", ...), so ComfyUI's own cache skips everything that
    did not change between runs: models stay loaded, a prompt is encoded once, a ControlNet map is
    made once. Changing the seed re-runs only the sampler and the VAE decode.
  * several pictures are one batch in one job, not one job each (up to `batch` a job; more pictures are
    more jobs, so any number can be asked for without running out of GPU memory).
  * "fast" uses the family's distilled model or speed LoRA when it is installed (4-8 steps, CFG 1).
  * "draft" decodes with the family's tiny VAE and shows the picture without saving it.
  * a new Generate can drop the jobs still waiting from the last one (replace).
The instance-side half (models kept on the GPU, CPU threads capped at the container's quota) is speedup.py.

Batch modifiers (`modifiers`) make each picture of a press different: random tags from pools, big seed
jumps, a setting swept from one value to another, a random shape; {a|b|c} in the prompt picks anew for each
picture. Such pictures are one job each (a batch shares one prompt, one seed and one size).
Every picture carries the request that made it (a "serene" text chunk next to ComfyUI's "prompt"), so
Load settings (picture_settings.py) gives the form back exactly.
"""
import asyncio
import random
import re
import time
import uuid

import aiohttp

from . import config, create, models
from .util import log

# What a family's model needs besides the file itself, and how it likes to be sampled. `fast` is applied
# when the speed LoRA is installed (or the model file is itself a turbo build: `turbo_names`).
FAMILIES = {
    "sdxl": {
        "label": "SDXL · Illustrious · NoobAI · Pony", "loader": "checkpoint", "latent": "EmptyLatentImage",
        "steps": 25, "cfg": 6.0, "sampler": "euler_ancestral", "scheduler": "normal", "size": [832, 1216], "negative": "text",
        "default_negative": "bad quality, worst quality, worst detail, sketch, censor, watermark, signature, bad anatomy, bad hands",
        # DMD2 as measured in cosketch: 8 steps at CFG 1.5 keeps the negative prompt working (CFG 1 would switch it off).
        "fast": {"lora": "dmd2_sdxl_4step_lora.safetensors", "strength": 0.8, "steps": 8, "cfg": 1.5, "sampler": "euler", "scheduler": "simple"},
        "tiny_vae": "taesdxl", "control": "controlnet", "reference": "ipadapter", "train": True,
    },
    "anima": {
        "label": "Anima", "loader": "unet", "latent": "EmptyLatentImage",
        "clip": ("qwen_3_06b_base.safetensors", "stable_diffusion"), "vae": "qwen_image_vae.safetensors",
        "steps": 30, "cfg": 4.0, "sampler": "euler", "scheduler": "simple", "size": [832, 1216], "negative": "text",
        "default_negative": "worst quality, low quality, score_1, score_2, score_3, blurry, jpeg artifacts, sepia",
        "fast": {"lora": "anima-turbo-lora-v0.2.safetensors", "strength": 1.0, "steps": 8, "cfg": 1.0},
        "turbo_names": ("turbo",), "turbo": {"steps": 10, "cfg": 1.0},
        "control": "lllite", "inpaint_patch": "anima-lllite-inpainting-v2.safetensors",
        # No training: ComfyUI 0.46's train node can't backpropagate through Anima's attention (a comfy-kitchen
        # operation without a gradient), and with --use-ck-attention it "finishes" with a LoRA that is noise.
    },
    "zimage": {
        "label": "Z-Image", "loader": "unet", "latent": "EmptySD3LatentImage",
        "clip": ("qwen_3_4b.safetensors", "lumina2"), "vae": "ae.safetensors", "shift": 3.0,
        "steps": 8, "cfg": 1.0, "sampler": "res_multistep", "scheduler": "simple", "size": [1024, 1024], "negative": "zero",
        "control": "patch", "train": True,
    },
    "krea2": {
        "label": "Krea 2", "loader": "unet", "latent": "EmptyLatentImage",
        "clip": ("qwen3vl_4b_fp8_scaled.safetensors", "krea2"), "vae": "qwen_image_vae.safetensors",
        "steps": 8, "cfg": 1.0, "sampler": "euler", "scheduler": "simple", "size": [1024, 1024], "negative": "zero",
        "fast": {"lora": "krea2_turbo_4step_rank_64_lora_comfyui.safetensors", "strength": 1.0, "steps": 4, "cfg": 1.0},
        "reference": "krea2", "reference_lora": "krea2_style_reference.safetensors", "train": True,
    },
    "moss": {
        "label": "MOSS-Image", "loader": "unet", "latent": "EmptyFlux2LatentImage",
        "clip": ("qwen3.5_9b_w4a8_gptq.safetensors", "moss_image"), "vae": "flux2-vae_small.safetensors",
        "steps": 25, "cfg": 2.5, "sampler": "er_sde", "scheduler": "simple", "size": [1024, 1024], "negative": "text",
        "default_negative": "worst quality, bad anatomy, watermark, jpeg artifact",
        "reference": "moss", "reference_lora": "moss_image_edit_lora_rank_64_bf16.safetensors", "edit": True,
        "edit_sampling": {"steps": 30, "cfg": 4.0, "sampler": "euler", "scheduler": "normal"},
    },
    "qwen21": {
        "label": "Qwen-Image 2.1", "loader": "unet", "latent": "EmptyLatentImage",
        "clip": ("qwen3vl_8b_int8_convrot.safetensors", "qwen_image"), "vae": "qwen_image_2.1_vae_bf16.safetensors",
        "steps": 8, "cfg": 1.0, "sampler": "euler", "scheduler": "manual", "size": [1024, 1024], "negative": "builtin",
        "sigmas": "1.0, 0.978453, 0.95418, 0.926626, 0.89508, 0.845148, 0.704534, 0.414568, 0",
        "reference": "qwen21", "edit": True, "max_references": 10,
    },
}
# Best edit tool first: Qwen-Image 2.1 (one model for edits with up to 10 reference pictures), then MOSS.
EDIT_ORDER = ("qwen21", "moss")
PREPROCESSORS = ("none", "canny", "lineart", "pose")
POSE_MODEL = "sdpose_wholebody_fp16.safetensors"
IPADAPTER_PRESETS = ("PLUS (high strength)", "STANDARD (medium strength)", "VIT-G (medium strength)", "PLUS FACE (portraits)")
MAX_LORAS = 64  # a typing mistake guard, not a design limit
BATCH = 8           # pictures in one job when a press makes more: what a GPU takes at once (a request's `batch` raises it)
MAX_BATCH = 64
MAX_COUNT = 10000   # pictures in one press: a typing mistake guard (turbo is for nonstop runs)
SEED_RANGE = 2 ** 50
JUMP = (10 ** 12, 2 ** 49)  # the extreme seed jumper: each picture this far (at random) from the one before

# Quality tags, as the catalog's starters and model pages write them (illustrious-* starters; the anima-turbo
# and cyberrealistic-pony pack notes). Natural-language models (Z-Image, Krea 2, MOSS, Qwen) take none.
QUALITY = {
    "illustrious": "masterpiece, best quality, amazing quality, very aesthetic, absurdres, newest",
    "pony": "score_9, score_8_up, score_7_up",
    "anima": "masterpiece, best quality, score_7",
}

# The detailer: Impact Pack's FaceDetailer finds each face (or hand, ...) with an Ultralytics detector and
# redraws it at full size. Its settings are the illustrious-hentai starter's (catalog/workflows).
DETAIL_NODES = ("FaceDetailer", "UltralyticsDetectorProvider")
DETAIL_PACK = "face-detailer-kit"  # the catalog pack with the detectors and both node packs
DETECTOR = "bbox/face_yolov8m.pt"
DETAIL_SETTINGS = {
    "guide_size": 512, "guide_size_for": True, "max_size": 1024, "feather": 5, "noise_mask": True, "force_inpaint": True,
    "bbox_threshold": 0.5, "bbox_dilation": 10, "bbox_crop_factor": 3, "sam_detection_hint": "center-1", "sam_dilation": 0,
    "sam_threshold": 0.93, "sam_bbox_expansion": 0, "sam_mask_hint_threshold": 0.7, "sam_mask_hint_use_negative": "False",
    "drop_size": 10, "wildcard": "", "cycle": 1, "inpaint_model": False, "noise_mask_feather": 20, "tiled_encode": False,
    "tiled_decode": False,
}


def quality_of(name, family, base_model=""):
    """Which QUALITY set a model takes: Pony and Illustrious/NoobAI checkpoints differ, Anima has its own."""
    t = f"{base_model} {name}".lower()
    if family == "anima":
        return "anima"
    if family == "sdxl":
        if "pony" in t:
            return "pony"
        if re.search(r"illustrious|noob|\bwai\b|wai[-_]", t):
            return "illustrious"
    return ""


def family_of(name, folder="", base_model=""):
    """Which family a model file belongs to, from its library entry's base model or its name."""
    t = f"{base_model} {name}".lower()
    if re.search(r"anima", t):
        return "anima"
    if re.search(r"z[-_ ]?image|zimage", t):
        return "zimage"
    if re.search(r"krea[-_ ]?2|krea2", t):
        return "krea2"
    if re.search(r"moss", t):
        return "moss"
    if re.search(r"qwen[-_ ]?image[-_ ]?2\.1|qwen 2\.1|qwen21", t):
        return "qwen21"
    if folder == "checkpoints" or re.search(r"sdxl|illustrious|noob|pony", t):
        return "sdxl"
    return None


def _installed():
    """{folder: {file name as ComfyUI lists it}} with the old folder names merged in."""
    out = {}
    for cat, files in models.scan().items():
        out.setdefault(config.SAME_FOLDER.get(cat, cat), set()).update(f["name"] for f in files)
    return out


def _find(names, wanted):
    """The installed file called `wanted`, whatever sub-folder it sits in."""
    if not wanted:
        return None
    if wanted in names:
        return wanted
    low = wanted.lower()
    return next((n for n in sorted(names) if n.lower().split("/")[-1] == low), None)


def options(info=None, library=()):
    """Everything the screen needs to draw itself: families, the models found for each, what is
    installed for the tools, and which optional nodes this ComfyUI has."""
    have = _installed()
    base = {str(i.get("filename") or "").split("/")[-1].lower(): i.get("base_model") or "" for i in library}
    found = []
    for folder in ("checkpoints", "diffusion_models"):
        for name in sorted(have.get(folder, ()), key=str.lower):
            if name == POSE_MODEL or "rt_detr" in name.lower():
                continue
            b = base.get(name.split("/")[-1].lower(), "")
            fid = family_of(name, folder, b)
            found.append({"name": name, "folder": folder, "family": fid, "quality": quality_of(name, fid, b)})
    info = info or {}
    fams = []
    for fid, f in FAMILIES.items():
        missing = []
        if f.get("clip") and not _find(have.get("text_encoders", ()), f["clip"][0]):
            missing.append(f"text_encoders/{f['clip'][0]}")
        if f.get("vae") and not _find(have.get("vae", ()), f["vae"]):
            missing.append(f"vae/{f['vae']}")
        fast = f.get("fast")
        fams.append({
            "id": fid, "label": f["label"], "steps": f["steps"], "cfg": f["cfg"], "sampler": f["sampler"], "scheduler": f["scheduler"],
            "size": f["size"], "negative": f["negative"], "default_negative": f.get("default_negative", ""),
            "fixed_sampling": f["scheduler"] == "manual", "missing": missing,
            "fast": bool(fast and _find(have.get("loras", ()), fast["lora"])), "fast_lora": fast and fast["lora"],
            "lora_clip": f["loader"] == "checkpoint", "vae_baked": f["loader"] == "checkpoint",
            "img2img": f["scheduler"] != "manual", "inpaint": f["scheduler"] != "manual",
            "control": f.get("control"), "reference": f.get("reference"), "edit": bool(f.get("edit")),
            "max_references": f.get("max_references", 4 if f.get("reference") else 0),
            "reference_ready": _reference_ready(f, have, info), "train": bool(f.get("train")),
            "draft": bool(f.get("tiny_vae") and _tiny_vae(f, have)),
        })
    sampler = (((info.get("KSampler") or {}).get("input") or {}).get("required") or {})

    detectors = _combo(((info.get("UltralyticsDetectorProvider") or {}).get("input") or {}).get("required", {}).get("model_name"))
    if not detectors:  # ComfyUI not answering (or the node pack missing): what is on disk
        detectors = sorted((n for n in have.get("ultralytics", ()) if n.split("/")[0] in ("bbox", "segm")), key=str.lower)
    from . import prompt_tags
    return {
        "families": fams, "models": found,
        "vaes": sorted(have.get("vae", ()), key=str.lower), "loras": sorted(have.get("loras", ()), key=str.lower),
        "controlnets": sorted(have.get("controlnet", ()), key=str.lower), "patches": sorted(have.get("model_patches", ()), key=str.lower),
        "upscalers": sorted(have.get("upscale_models", ()), key=str.lower),
        "samplers": _combo(sampler.get("sampler_name")), "schedulers": _combo(sampler.get("scheduler")),
        "preprocessors": [p for p in PREPROCESSORS if p != "pose" or _find(have.get("checkpoints", ()), POSE_MODEL)],
        "edit_model": next((m for fid in EDIT_ORDER for m in found if m["family"] == fid), None),
        "comfy": bool(info), "pixel_cleanup": True,
        # nodes: the detailer's nodes this ComfyUI lacks (None: ComfyUI not answering, so not known)
        "detail": {"nodes": [n for n in DETAIL_NODES if n not in info] if info else None, "detectors": detectors,
                   "default": next((d for d in detectors if "face" in d.lower()), detectors[0] if detectors else DETECTOR), "pack": DETAIL_PACK},
        "quality": QUALITY, "presets": prompt_tags.presets(),
        "limits": {"batch": BATCH, "max_batch": MAX_BATCH, "max_count": MAX_COUNT},
    }


def _combo(spec):
    """A combo input's choices: ["a", "b"] in old ComfyUI, ["COMBO", {"options": [...]}] in new."""
    if not spec:
        return []
    return spec[0] if isinstance(spec[0], list) else ((spec[1] if len(spec) > 1 else {}).get("options") or [])


def _tiny_vae(f, have):
    """ComfyUI lists a tiny VAE ("taesdxl") once its encoder and decoder files are in models/vae_approx."""
    name = f.get("tiny_vae")
    files = {n.lower().split("/")[-1].rsplit(".", 1)[0] for n in have.get("vae_approx", ())}
    return name if name and {f"{name}_encoder", f"{name}_decoder"} <= files else None


def _reference_ready(f, have, info):
    kind = f.get("reference")
    if kind == "ipadapter":
        return "IPAdapterUnifiedLoader" in info and bool(have.get("ipadapter"))
    if kind in ("krea2", "moss"):
        return bool(_find(have.get("loras", ()), f["reference_lora"]))
    return bool(kind)


# ---- the graph -----------------------------------------------------------------------------------------
class Graph(dict):
    """An API-format prompt. Ids are names, the same from run to run, so ComfyUI reuses what it has."""

    def add(self, nid, cls, **inputs):
        self[nid] = {"class_type": cls, "inputs": inputs, "_meta": {"title": nid}}
        return [nid, 0]


def _num(v, default, lo, hi, kind=float):
    try:
        return max(lo, min(hi, kind(v)))
    except (TypeError, ValueError):
        return default


def _size(req, fam):
    w = _num(req.get("width"), fam["size"][0], 256, 4096, int)
    h = _num(req.get("height"), fam["size"][1], 256, 4096, int)
    return w // 16 * 16, h // 16 * 16


def _picture(g, nid, name, w, h, upscaler=None, pixel=False):
    """An uploaded picture, cut and scaled to the size being generated. With `upscaler` (a file in
    models/upscale_models) it is enlarged by that model first, which keeps edges and texture that a plain
    resize would blur: the upscale-and-redraw pass (Upscale on a result) starts from it."""
    img = g.add(f"{nid}-file", "LoadImage", image=name)
    if pixel:
        return g.add(nid, "ImageScale", image=img, upscale_method="nearest-exact", width=w, height=h, crop="disabled")
    if upscaler:
        g.add(f"{nid}-upscaler", "UpscaleModelLoader", model_name=upscaler)
        img = g.add(f"{nid}-upscaled", "ImageUpscaleWithModel", upscale_model=[f"{nid}-upscaler", 0], image=img)
    return g.add(nid, "ImageScale", image=img, upscale_method="lanczos", width=w, height=h, crop="center")


def _pixel_cleanup(g, src, redraw, w, h):
    """Detect contours before enlargement. Keep the original pixels on those lines and let the
    low-strength redraw add detail inside them. Both the picture and its mask use the same grid."""
    edges = g.add("pixel-edges", "Canny", image=["image-file", 0], low_threshold=0.2, high_threshold=0.5)
    edges = g.add("pixel-grid", "ImageScale", image=edges, upscale_method="nearest-exact", width=w, height=h, crop="disabled")
    mask = g.add("pixel-lines", "ImageToMask", image=edges, channel="red")
    # Canny sees both sides of a thick stroke. Close the gap between them, then shrink back
    # to a two-pixel margin so a single edge doesn't hide the shading around it.
    mask = g.add("pixel-strokes", "GrowMask", mask=mask, expand=7, tapered_corners=True)
    mask = g.add("pixel-border", "GrowMask", mask=mask, expand=-5, tapered_corners=True)
    detail = g.add("pixel-detail", "ImageBlend", image1=src, image2=redraw, blend_factor=0.6, blend_mode="normal")
    return g.add("pixel-finish", "ImageCompositeMasked", destination=detail, source=src, mask=mask, x=0, y=0, resize_source=False)


def _detailers(req, fam, edit):
    """The detail passes asked for: [{detector, denoise, steps, prompt}], checked. A face pass is
    {"detector": "bbox/face_yolov8m.pt"}; a hand pass names a hand detector; segm/ detectors also give masks."""
    out = []
    for d in req.get("detailers") or []:
        if not isinstance(d, dict) or d.get("on") is False:
            continue
        det = str(d.get("detector") or DETECTOR).strip()
        if ".." in det or det.startswith(("/", "\\")) or not det.endswith(".pt"):
            raise ValueError(f"Not a detector: {det}")
        out.append({"detector": det, "denoise": _num(d.get("denoise"), 0.4, 0.05, 1.0), "steps": _num(d.get("steps"), 0, 0, 200, int),
                    "prompt": str(d.get("prompt") or "").strip()})
    if out and fam["scheduler"] == "manual":
        raise ValueError(f"{fam['label']} runs its own fixed steps: the face detailer can't redraw with it")
    if out and edit:
        raise ValueError("Fix faces works when generating, not in Edit")
    return out[:8]


def _control_map(g, nid, c, w, h):
    pre = str(c.get("preprocessor") or "none")
    if pre not in PREPROCESSORS:
        raise ValueError(f"Unknown ControlNet preprocessor: {pre}")
    img = _picture(g, f"{nid}-img", str(c["image"]), w, h)
    if pre in ("canny", "lineart"):
        img = g.add(f"{nid}-canny", "Canny", image=img, low_threshold=_num(c.get("low"), 0.15, 0.01, 0.99),
                    high_threshold=_num(c.get("high"), 0.4, 0.01, 0.99))
        if pre == "lineart":  # dark lines on white, what line-art controls are trained on
            img = g.add(f"{nid}-invert", "ImageInvert", image=img)
    elif pre == "pose":
        g.add("pose-model", "CheckpointLoaderSimple", ckpt_name=c.get("pose_model") or POSE_MODEL)
        g.add(f"{nid}-keypoints", "SDPoseKeypointExtractor", model=["pose-model", 0], vae=["pose-model", 2], image=img, batch_size=16)
        img = g.add(f"{nid}-pose", "SDPoseDrawKeypoints", keypoints=[f"{nid}-keypoints", 0], draw_body=True, draw_hands=True,
                    draw_face=True, draw_feet=True, draw_head=True, stick_width=4, face_point_size=2, score_threshold=0.5)
    return img


def load_base(g, fam, name, req, have):
    """The model, its text encoder and its VAE (the user's choice, the family's, or the one baked in)."""
    if fam["loader"] == "checkpoint":
        g.add("model", "CheckpointLoaderSimple", ckpt_name=name)
        model, clip, vae = ["model", 0], ["model", 1], ["model", 2]
    else:
        model = g.add("model", "UNETLoader", unet_name=name, weight_dtype=str(req.get("weight_dtype") or "default"))
        clip_file = req.get("clip") or _find(have.get("text_encoders", ()), fam["clip"][0]) or fam["clip"][0]
        clip = g.add("clip", "CLIPLoader", clip_name=clip_file, type=fam["clip"][1], device="default")
        vae = None
    if req.get("vae") or vae is None:
        vae = g.add("vae", "VAELoader", vae_name=req.get("vae") or _find(have.get("vae", ()), fam["vae"]) or fam["vae"])
    return model, clip, vae


def build(req, have=None):
    """The ComfyUI prompt for one Serene request. Raises ValueError with words for the user.
    `have` ({folder: names}) resolves the family's fixed files to where they are installed."""
    have = have if have is not None else _installed()
    name = str(req.get("model") or "").strip()
    if not name:
        raise ValueError("Pick a model first")
    fid = req.get("family") or family_of(name, str(req.get("folder") or ""))
    if fid not in FAMILIES:
        raise ValueError(f"Can't tell what kind of model {name} is: choose its type")
    fam = FAMILIES[fid]
    w, h = _size(req, fam)
    count = _num(req.get("count"), 1, 1, MAX_BATCH, int)  # this job's batch; run() splits bigger asks into jobs
    prompt = str(req.get("prompt") or "")
    negative = str(req.get("negative") or "")
    image, mask = req.get("image") or None, req.get("mask") or None
    refs = [str(r) for r in req.get("references") or [] if r]
    controls = [c for c in req.get("controls") or [] if c and c.get("image")]
    loras = [l for l in req.get("loras") or [] if l and str(l.get("name") or "").strip()]
    edit = bool(req.get("edit"))
    pixel = bool(req.get("upscaled") and req.get("pixel_cleanup"))
    if pixel and (not image or mask or edit or count != 1 or req.get("draft")):
        raise ValueError("Pixel art cleanup needs one full-quality start picture without a mask or edit.")
    if len(loras) > MAX_LORAS:
        raise ValueError(f"{len(loras)} LoRAs is more than a model can take in")
    if edit and not fam.get("edit"):
        raise ValueError(f"{fam['label']} can't edit by instruction: use Qwen-Image 2.1 or MOSS-Image")
    if edit and not image:
        raise ValueError("Add the picture to edit")
    if mask and not image:
        raise ValueError("A mask needs a picture to paint on")
    if fam["scheduler"] == "manual" and not edit and (image or mask):
        raise ValueError(f"{fam['label']} changes a picture by instruction: switch Edit on")
    if controls and not fam.get("control"):
        raise ValueError(f"No ControlNet is set up for {fam['label']}")
    if refs and not fam.get("reference"):
        raise ValueError(f"{fam['label']} has no reference-picture tool")
    if len(refs) > fam.get("max_references", 4):
        raise ValueError(f"{fam['label']} takes at most {fam.get('max_references', 4)} reference pictures")

    g = Graph()
    model, clip, vae = load_base(g, fam, name, req, have)

    # -- sampling numbers: the family's, or the fast ones --------------------------------------------------
    s = {k: fam[k] for k in ("steps", "cfg", "sampler", "scheduler")}
    if edit and fam.get("edit_sampling"):
        s.update(fam["edit_sampling"])
    if any(t in name.lower() for t in fam.get("turbo_names", ())):
        s.update(fam.get("turbo", {}))
    fast = fam.get("fast") if req.get("fast") else None
    fast_file = fast and _find(have.get("loras", ()), fast["lora"])
    if fast and not fast_file:
        raise ValueError(f"Fast mode needs {fast['lora']} (in Suggested: speed LoRAs)")
    if fast:
        s.update({k: fast[k] for k in ("steps", "cfg", "sampler", "scheduler") if k in fast})
    steps = _num(req.get("steps"), s["steps"], 1, 200, int)
    cfg = _num(req.get("cfg"), s["cfg"], 0.0, 30.0)
    sampler, scheduler = str(req.get("sampler") or s["sampler"]), str(req.get("scheduler") or s["scheduler"])
    seed = _num(req.get("seed"), None, -1, 2 ** 63, int)
    if seed is None or seed < 0:
        seed = random.randint(0, 2 ** 50)

    # -- LoRAs: the speed one, a tool's own, then every one the user added, in order ------------------------
    chain = []
    if fast:
        chain.append((fast_file, fast["strength"], fast["strength"]))
    ref_kind = fam.get("reference") if (refs or (edit and fid == "moss")) else None
    if ref_kind in ("krea2", "moss"):
        chain.append((_find(have.get("loras", ()), fam["reference_lora"]) or fam["reference_lora"], 1.0, 1.0))
    for l in loras:
        strength = _num(l.get("strength"), 1.0, -10.0, 10.0)
        chain.append((str(l["name"]).strip(), strength, _num(l.get("strength_clip"), strength, -10.0, 10.0)))
    for i, (lora, sm, sc) in enumerate(chain, 1):
        if fam["loader"] == "checkpoint":
            g.add(f"lora{i}", "LoraLoader", model=model, clip=clip, lora_name=lora, strength_model=sm, strength_clip=sc)
            model, clip = [f"lora{i}", 0], [f"lora{i}", 1]
        else:
            model = g.add(f"lora{i}", "LoraLoaderModelOnly", model=model, lora_name=lora, strength_model=sm)
    detailers = [] if pixel else _detailers(req, fam, edit)

    # -- pictures brought in ------------------------------------------------------------------------------
    upscaler = None if pixel else str(req.get("upscaler") or "").strip() or None
    if upscaler and not _find(have.get("upscale_models", ()), upscaler):
        raise ValueError(f"The upscale model {upscaler} isn't installed")
    src = _picture(g, "image", str(image), w, h, upscaler and _find(have.get("upscale_models", ()), upscaler), pixel=pixel) if image else None
    mask_out = None
    if mask:
        _picture(g, "mask-image", str(mask), w, h)
        mask_out = g.add("mask", "ImageToMask", image=["mask-image", 0], channel="red")
        grow = _num(req.get("mask_grow"), 8, 0, 256, int)
        if grow:
            mask_out = g.add("mask-grow", "GrowMask", mask=mask_out, expand=grow, tapered_corners=True)
    ref_imgs = [g.add(f"ref{i}", "LoadImage", image=r) for i, r in enumerate(refs, 1)]

    # -- model patches: sampling shift, ControlNets that patch the model, IP-Adapter ------------------------
    if fam.get("shift") is not None:
        model = g.add("shift", "ModelSamplingAuraFlow", model=model, shift=_num(req.get("shift"), fam["shift"], 0.0, 100.0), sampling="flow")
    # the detailer redraws small crops: the model with its LoRAs, without the patches made for the whole picture
    detail_model, detail_clip = model, clip
    if ref_kind == "krea2":
        model = g.add("flux-shift", "ModelSamplingFlux", model=model, max_shift=1.15, base_shift=0.5, width=w, height=h)
    if ref_kind == "ipadapter":
        preset = str(req.get("reference_preset") or IPADAPTER_PRESETS[0])
        g.add("ipadapter", "IPAdapterUnifiedLoader", model=model, preset=preset)
        for i, img in enumerate(ref_imgs, 1):
            model = g.add(f"ipadapter{i}", "IPAdapter", model=model if i > 1 else ["ipadapter", 0], ipadapter=["ipadapter", 1], image=img,
                          weight=_num(req.get("reference_strength"), 0.8, 0.0, 3.0), start_at=0.0, end_at=1.0,
                          weight_type=str(req.get("reference_type") or "standard"))
    inpaint_patch = mask_out and req.get("inpaint_patch") is not False and fam.get("inpaint_patch") and _find(have.get("model_patches", ()), fam["inpaint_patch"])
    if inpaint_patch:  # Anima redraws a masked area with its own inpainting patch
        g.add("inpaint-patch", "ModelPatchLoader", name=inpaint_patch)
        model = g.add("inpaint-apply", "AnimaLLLiteApply", model=model, model_patch=["inpaint-patch", 0], image=src, mask=mask_out,
                      strength=1.0, start_percent=0.0, end_percent=1.0)
    maps = []
    for i, c in enumerate(controls, 1):
        cmap = _control_map(g, f"control{i}", c, w, h)
        cname = str(c.get("model") or "").strip()
        if not cname:
            raise ValueError("Choose a ControlNet model for each control picture")
        strength = _num(c.get("strength"), 1.0 if fam["control"] != "controlnet" else 0.85, 0.0, 3.0)
        start, end = _num(c.get("start"), 0.0, 0.0, 1.0), _num(c.get("end"), 1.0, 0.0, 1.0)
        if fam["control"] == "controlnet":
            maps.append((i, cmap, cname, strength, start, end))  # applied to the conditioning, below
            continue
        g.add(f"control{i}-model", "ModelPatchLoader", name=cname)
        if fam["control"] == "lllite":
            model = g.add(f"control{i}", "AnimaLLLiteApply", model=model, model_patch=[f"control{i}-model", 0], image=cmap,
                          strength=strength, start_percent=start, end_percent=end)
        else:
            model = g.add(f"control{i}", "QwenImageDiffsynthControlnet", model=model, model_patch=[f"control{i}-model", 0], vae=vae, image=cmap,
                          strength=strength, start_percent=start, end_percent=end)

    # -- the prompt ----------------------------------------------------------------------------------------
    latent, detail_cond = None, None
    if fid == "qwen21":
        imgs = ([src] if src and edit else []) + ref_imgs
        enc = {f"images.image_{i}": img for i, img in enumerate(imgs, 1)}
        g.add("pos", "TextEncodeQwenImage21", prompt=prompt, negative_prompt=negative, resolution=0, clip=clip, vae=vae, **enc)
        pos, neg = ["pos", 0], ["pos", 1]
        if edit:
            latent = ["pos", 2]  # the edit keeps the picture's own size
        model = g.add("cache", "QwenImage21Cache", model=model, device="auto", dtype="default")
    elif fid == "moss" and (edit or refs):
        imgs = ([g.add("edit-size", "ImageScaleToTotalPixels", image=["image-file", 0], upscale_method="lanczos", megapixels=1.0,
                       resolution_steps=16)] if edit else []) + ref_imgs
        enc = {f"images.image_{i}": img for i, img in enumerate(imgs)}
        common = {"edit_format": "Moss-Image-Edit", "image_strength": _num(req.get("reference_strength"), 1.0, 0.0, 2.0), "clip": clip, "vae": vae}
        pos = g.add("pos", "TextEncodeMOSSImageEdit", prompt=prompt, **common, **enc)
        neg = g.add("neg", "TextEncodeMOSSImageEdit", prompt=negative or fam["default_negative"], **common, **enc)
        model = g.add("slg", "SkipLayerGuidanceDiTSimple", model=model, double_layers="", single_layers="22", start_percent=0.0, end_percent=1.0)
        if edit:
            g.add("edit-dims", "GetImageSize", image=["edit-size", 0])
            w, h = ["edit-dims", 0], ["edit-dims", 1]
    else:
        if ref_kind == "krea2":
            enc = {f"image{i}": img for i, img in enumerate(ref_imgs, 1)}
            g.add("pos-text", "TextEncodeQwenImageEditPlus", prompt=prompt, clip=clip, vae=vae, **enc)
            pos = g.add("pos", "FluxKontextMultiReferenceLatentMethod", conditioning=["pos-text", 0], reference_latents_method="index_timestep_zero")
        else:
            pos = g.add("pos", "CLIPTextEncode", text=prompt, clip=clip)
        if fam["negative"] == "zero":
            neg = g.add("neg", "ConditioningZeroOut", conditioning=pos)
        else:
            neg = g.add("neg", "CLIPTextEncode", text=negative, clip=clip)
        if ref_kind != "krea2":
            detail_cond = (pos, neg)  # plain text, before any ControlNet: what the detailer redraws with
    for i, cmap, cname, strength, start, end in maps:
        g.add(f"control{i}-model", "ControlNetLoader", control_net_name=cname)
        g.add(f"control{i}", "ControlNetApplyAdvanced", positive=pos, negative=neg, control_net=[f"control{i}-model", 0], image=cmap, vae=vae,
              strength=strength, start_percent=start, end_percent=end)
        pos, neg = [f"control{i}", 0], [f"control{i}", 1]

    # -- the latent: empty, or the start picture (with the mask) -------------------------------------------
    denoise = 1.0
    if latent is None and src and not edit and not inpaint_patch:
        latent = g.add("encode", "VAEEncode", pixels=src, vae=vae)
        denoise = _num(req.get("denoise"), 0.18, 0.01, 0.28) if pixel else _num(req.get("denoise"), 0.85 if mask_out else 0.6, 0.01, 1.0)
        if mask_out:
            latent = g.add("masked", "SetLatentNoiseMask", samples=latent, mask=mask_out)
            model = g.add("soft-mask", "DifferentialDiffusion", model=model)  # the mask's soft edge blends in
        if count > 1:
            latent = g.add("batch", "RepeatLatentBatch", samples=latent, amount=count)
    elif latent is None:
        latent = g.add("latent", fam["latent"], width=w, height=h, batch_size=count)
    elif count > 1:
        latent = g.add("batch", "RepeatLatentBatch", samples=latent, amount=count)

    # -- sample, decode, save ------------------------------------------------------------------------------
    if scheduler == "manual":
        g.add("sigmas", "ManualSigmas", sigmas=str(req.get("sigmas") or fam["sigmas"]))
        g.add("sampler", "KSamplerSelect", sampler_name=sampler)
        g.add("noise", "RandomNoise", noise_seed=seed)
        g.add("guider", "CFGGuider", model=model, positive=pos, negative=neg, cfg=cfg)
        out = g.add("sample", "SamplerCustomAdvanced", noise=["noise", 0], guider=["guider", 0], sampler=["sampler", 0], sigmas=["sigmas", 0],
                    latent_image=latent)
    else:
        out = g.add("sample", "KSampler", model=model, positive=pos, negative=neg, latent_image=latent, seed=seed, steps=steps, cfg=cfg,
                    sampler_name=sampler, scheduler=scheduler, denoise=denoise)
    draft = bool(req.get("draft")) and _tiny_vae(fam, have)
    full_vae = vae
    if draft:  # a quick look: the tiny VAE decodes in a fraction of the time, nothing is saved
        vae = g.add("tiny-vae", "VAELoader", vae_name=draft)
    img = g.add("decode", "VAEDecode", samples=out, vae=vae)
    # -- detail passes: each face (hand, ...) found and redrawn at full size; not for drafts and Ideate ------
    if detailers and not draft and not req.get("quick"):
        if detail_cond is None:
            dpos = g.add("detail-pos", "CLIPTextEncode", text=prompt, clip=detail_clip)
            dneg = (g.add("detail-neg", "ConditioningZeroOut", conditioning=dpos) if fam["negative"] != "text"
                    else g.add("detail-neg", "CLIPTextEncode", text=negative, clip=detail_clip))
            detail_cond = (dpos, dneg)
        for i, d in enumerate(detailers, 1):
            det = g.add(f"detail{i}-detector", "UltralyticsDetectorProvider", model_name=d["detector"])
            dpos = detail_cond[0]
            if d["prompt"]:  # added to the prompt for this pass: "detailed eyes, smile"
                dpos = g.add(f"detail{i}-pos", "CLIPTextEncode", text=", ".join(t for t in (prompt.strip(), d["prompt"]) if t), clip=detail_clip)
            extra = {"segm_detector_opt": [f"detail{i}-detector", 1]} if d["detector"].startswith("segm/") else {}
            img = g.add(f"detail{i}", "FaceDetailer", image=img, model=detail_model, clip=detail_clip, vae=full_vae, positive=dpos,
                        negative=detail_cond[1], bbox_detector=det, seed=seed, steps=d["steps"] or steps, cfg=cfg, sampler_name=sampler,
                        scheduler=scheduler, denoise=d["denoise"], **DETAIL_SETTINGS, **extra)
    if pixel:
        img = _pixel_cleanup(g, src, img, w, h)
    if mask_out and src:  # everything outside the mask stays exactly as it was
        onto = src
        if count > 1:  # the node gives back as many pictures as it is given to paste onto: one for each of the batch
            onto = g.add("paste-onto", "RepeatImageBatch", image=src, amount=count)
        img = g.add("paste", "ImageCompositeMasked", destination=onto, source=img, mask=mask_out, x=0, y=0, resize_source=True)
    if draft:
        g.add("save", "PreviewImage", images=img)
    else:
        g.add("save", "SaveImage", images=img, filename_prefix=f"serene/{fid}{'-upscaled' if req.get('upscaled') else ''}")
    return g, {"family": fid, "seed": seed, "steps": steps, "cfg": cfg, "sampler": sampler, "scheduler": scheduler, "denoise": denoise,
               "width": w if isinstance(w, int) else None, "height": h if isinstance(h, int) else None, "draft": bool(draft),
               "count": count, "detailers": len(detailers) if not draft and not req.get("quick") else 0}


def check_nodes(graph, info):
    """Node classes this ComfyUI doesn't have (an old ComfyUI, or a tool whose node pack isn't installed)."""
    return sorted({n["class_type"] for n in graph.values() if n["class_type"] not in info}) if info else []


# ---- one press: how many jobs, and what makes each picture different (batch modifiers) ------------------
_CHOICE = re.compile(r"(?<!\\)\{([^{}]*\|[^{}]*)\}")
SWEEPS = ("cfg", "steps", "denoise", "shift", "detail")  # and "lora:<index>": that LoRA's strength


def vary(text, rng=random):
    """{a|b|c} -> one of them, picked anew for every picture (brackets with no | are left alone, \\{ too)."""
    return _CHOICE.sub(lambda m: rng.choice(m.group(1).split("|")).strip(), str(text or ""))


def _pools(mods):
    """Random-tag pools: [(tags, fewest, most)] to pick from for each picture; empty ones left out."""
    out = []
    for p in (mods.get("pools") or [])[:32]:
        if not isinstance(p, dict) or p.get("on") is False:
            continue
        tags = p.get("tags")
        if isinstance(tags, str):
            tags = re.split(r"[,\n]", tags)
        tags = list(dict.fromkeys(str(t).strip() for t in tags or [] if str(t).strip()))
        if not tags:
            continue
        lo = _num(p.get("pick"), 1, 0, len(tags), int)
        hi = max(lo, _num(p.get("pick_max"), lo, 0, len(tags), int))
        if hi:
            out.append((tags, lo, hi))
    return out


def _sweep(mods):
    s = mods.get("sweep") or {}
    param = str(s.get("param") or "").strip()
    if not param:
        return None
    if param not in SWEEPS and not re.fullmatch(r"lora:\d+", param):
        raise ValueError(f"Can't sweep {param}")
    try:
        return param, float(s.get("from")), float(s.get("to"))
    except (TypeError, ValueError):
        raise ValueError("A sweep needs a from and a to value") from None


def _shapes(mods):
    out = []
    for s in (mods.get("shapes") or [])[:16]:
        try:
            w, h = int(s[0]), int(s[1])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        out.append((max(256, min(4096, w)) // 16 * 16, max(256, min(4096, h)) // 16 * 16))
    return out


def _with_tags(prompt, tags):
    body = str(prompt or "").rstrip().rstrip(",").rstrip()
    return ", ".join([body, *tags]) if body else ", ".join(tags)


def _swept(r, param, v):
    """The request with `param` set to `v` (one picture of a sweep); returns the value as used."""
    if param == "steps":
        r["steps"] = v = max(1, round(v))
    elif param in ("cfg", "denoise", "shift"):
        r[param] = v = round(v, 3)
    elif param == "detail":
        r["detailers"] = [{**d, "denoise": round(v, 3)} if i == 0 else d for i, d in enumerate(r.get("detailers") or [])]
        v = round(v, 3)
    else:
        i = int(param.split(":")[1])
        loras = [dict(l) for l in r.get("loras") or []]
        if i >= len(loras):
            raise ValueError("The LoRA to sweep isn't in the list")
        loras[i]["strength"] = v = round(v, 3)
        r["loras"] = loras
    return v


def vary_one(base, rng, mods, index=0, total=1):
    """One picture's request from a press's: {a|b} picked, pool tags added, the sweep's value for picture
    `index` of `total`, a random shape. Returns (request, what changed). Turbo calls it once a job."""
    r, what = dict(base), {}
    prompt, negative = vary(r.get("prompt"), rng), vary(r.get("negative"), rng)
    if prompt != str(r.get("prompt") or "") or negative != str(r.get("negative") or ""):
        what["varied"] = True
    r["prompt"], r["negative"] = prompt, negative
    picks = []
    for tags, lo, hi in _pools(mods):
        picks += rng.sample(tags, rng.randint(lo, hi))
    if picks:
        r["prompt"] = _with_tags(r["prompt"], picks)
        what.update(tags=picks, varied=True)
    sweep = _sweep(mods)
    if sweep:
        param, a, b = sweep
        what[param.replace(":", "")] = _swept(r, param, a + (b - a) * index / (total - 1) if total > 1 else a)
    shapes = _shapes(mods)
    if shapes:
        r["width"], r["height"] = rng.choice(shapes)
        what["shape"] = f"{r['width']}×{r['height']}"
    return r, what


def plan(req):
    """The jobs one press makes: [(request, pictures, what changed)]. `count` pictures (times `runs`, Ideate's
    drafts, each its own job and seed). Pictures that are all alike go in batches of up to `batch` a job, the
    seed one higher each job. With batch modifiers or {a|b} choices each picture is its own job, made
    different as asked; the press's seed also seeds the random picks, so the same seed gives the same pictures."""
    count = _num(req.get("count"), 1, 1, MAX_COUNT, int)
    runs = _num(req.get("runs"), 1, 1, MAX_COUNT, int)
    total = min(MAX_COUNT, count * runs)
    batch = _num(req.get("batch"), BATCH, 1, MAX_BATCH, int)
    seed = _num(req.get("seed"), None, -1, 2 ** 63, int)
    if seed is None or seed < 0:
        seed = random.randint(0, SEED_RANGE)
    mods = req.get("modifiers") or {}
    base = {k: v for k, v in req.items() if k not in ("modifiers", "runs", "count", "batch", "replace", "seed")}
    jump = bool(mods.get("seed_jump"))
    choices = any(_CHOICE.search(str(req.get(k) or "")) for k in ("prompt", "negative"))
    if not (runs > 1 or jump or choices or _pools(mods) or _sweep(mods) or _shapes(mods)):
        return [({**base, "count": min(batch, total - i), "seed": seed + i // batch}, min(batch, total - i), {})
                for i in range(0, total, batch)]
    rng = random.Random(seed)
    jobs, s = [], seed
    for i in range(total):
        if i:
            s = (s + rng.randint(*JUMP)) % SEED_RANGE if jump else s + 1
        r, what = vary_one(base, rng, mods, i, total)
        jobs.append(({**r, "count": 1, "seed": s}, 1, what))
    return jobs


def stamp(r, used, what):
    """What goes into the picture (its "serene" text chunk): the request that made it, seed and all."""
    keep = {k: v for k, v in r.items() if k not in ("replace", "runs", "count", "batch", "modifiers", "quick") and v not in (None, "")}
    if what.get("varied"):
        keep.pop("source", None)  # the typed prompt no longer gives this picture's prompt
    numbers = {k: used[k] for k in ("steps", "cfg", "sampler", "scheduler", "denoise", "width", "height") if used.get(k) is not None}
    return {**keep, "seed": used["seed"], "family": used["family"], "used": numbers, "v": 1}


_last = []  # prompt ids of the recent Serene presses, so the next one can replace what is still waiting
INLINE = 50  # jobs queued before run() answers; a bigger press's others are fed to ComfyUI in the background
_feed = {"task": None, "ids": set()}  # the background feed: ids given out but not queued in ComfyUI yet


def feeding(ids):
    """Which of `ids` are still waiting to be fed to ComfyUI (they count as queued)."""
    return [i for i in ids if i in _feed["ids"]]


def unfeed(ids=None):
    """Drop jobs not fed to ComfyUI yet (Stop all, cancel, a press that replaces): all of them without `ids`."""
    gone = set(_feed["ids"]) if ids is None else _feed["ids"] & set(ids)
    _feed["ids"] -= gone
    return gone


async def _post(graph, r, used, what, pid=None):
    body = {"prompt": graph, "client_id": create.CLIENT_ID,
            "extra_data": {"preview_method": "auto", "extra_pnginfo": {"serene": stamp(r, used, what)}, "comfortable": {"workflow": "serene"}}}
    if pid:
        body["prompt_id"] = pid  # ComfyUI takes a job id given to it (a UUID)
    status, resp = await create.comfy("POST", "/prompt", json=body)
    if status != 200 or not (resp or {}).get("prompt_id"):
        raise ValueError(create._comfy_error(resp))
    create._jobs[resp["prompt_id"]] = {"workflow": "serene", "at": time.time()}
    return resp["prompt_id"]


async def _feed_rest(rest, have):
    """Queues a big press's later jobs in order, skipping any cancelled meanwhile; stops at the first refusal."""
    try:
        for pid, r, what in rest:
            if pid not in _feed["ids"]:
                continue
            try:
                graph, used = build(r, have)
                await _post(graph, r, used, what, pid)
            except Exception as exc:
                log.warning("serene: stopped feeding the press at %s: %s", pid, exc)
                unfeed([p for p, _, _ in rest])
                return
            finally:
                _feed["ids"].discard(pid)
    finally:
        unfeed([p for p, _, _ in rest])


def _entry(pid, r, n, what, used, built=True):
    """What the screen keeps of a job. `used` is the job's own build, or (built=False) the first job's."""
    request = {k: v for k, v in r.items() if k not in ("replace", "runs", "batch", "modifiers")}
    if what.get("varied"):
        request.pop("source", None)
    w, h = (used["width"], used["height"]) if built else _size(r, FAMILIES[used["family"]])
    return {"prompt_id": pid, "seed": r.get("seed", used["seed"]), "count": n, "width": w, "height": h, "prompt": r.get("prompt") or "",
            "vary": {k: v for k, v in what.items() if k != "varied"}, "request": request}


async def run(req):
    """Queue a press: every job plan() makes, each picture stamped with its request (Load settings). The first
    INLINE jobs are in ComfyUI's queue when this answers; the rest have their ids and follow in the background."""
    jobs = plan(req)
    have = _installed()
    first, used = build(jobs[0][0], have)  # a mistake is reported before anything is queued
    missing = check_nodes(first, await create.object_info())
    if missing:
        raise ValueError(f"This ComfyUI has no {', '.join(missing)} node: update ComfyUI or install the node pack (Fixer)")
    if req.get("replace"):
        unfeed()  # the last press's jobs not fed yet
        if _last:
            _, queue = await create.comfy("GET", "/queue")
            waiting = [q[1] for q in (queue or {}).get("queue_pending") or [] if q[1] in set(_last)]
            if waiting:
                await create.comfy("POST", "/queue", json={"delete": waiting})
    out = []
    for i, (r, n, what) in enumerate(jobs[:INLINE]):
        graph, u = (first, used) if i == 0 else build(r, have)
        try:
            pid = await _post(graph, r, u, what)
        except ValueError:
            if out:
                break  # some are queued: report those
            raise
        out.append(_entry(pid, r, n, what, u))
    rest = [(str(uuid.uuid4()), r, n, what) for r, n, what in jobs[INLINE:]] if len(out) == min(len(jobs), INLINE) else []
    if rest:
        _feed["ids"].update(pid for pid, _, _, _ in rest)
        out += [_entry(pid, r, n, what, used, built=False) for pid, r, n, what in rest]
        _feed["task"] = asyncio.create_task(_feed_rest([(pid, r, what) for pid, r, _, what in rest], have))
    ids = [j["prompt_id"] for j in out]
    _last[:] = (_last + ids)[-2 * MAX_COUNT:]
    log.info("serene: %d job(s), %d picture(s) (%s, %s steps)%s", len(ids), sum(j["count"] for j in out), used["family"], used["steps"],
             f"; {len(rest)} fed in the background" if rest else "")
    return {"prompt_ids": ids, "seeds": [j["seed"] for j in out], "jobs": out, **used}


async def reuse(view):
    """Copy a result (ComfyUI output or temp file) into ComfyUI's input folder, on the instance itself, so
    it can be the start picture, the picture to edit or upscale, or a reference without a round trip
    through the browser (a phone or a slow home upload would otherwise send it back up)."""
    view = {k: str((view or {}).get(k) or "") for k in ("filename", "subfolder", "type")}
    if view["type"] not in ("output", "temp"):
        raise ValueError("Only results can be reused this way")
    kind, data = await create.view(view)
    form = aiohttp.FormData()
    name = f"serene-{uuid.uuid4().hex[:8]}-{view['filename'][-60:]}"
    form.add_field("image", data, filename=name, content_type=kind.split(";")[0])
    form.add_field("type", "input")
    status, body = await create.comfy("POST", "/upload/image", data=form, timeout=300)
    if status != 200 or not isinstance(body, dict):
        raise ValueError(f"ComfyUI didn't take the picture ({status})")
    sub = body.get("subfolder") or ""
    return {"value": f"{sub}/{body['name']}" if sub else body["name"]}
