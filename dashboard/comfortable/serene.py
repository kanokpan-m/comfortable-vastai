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
  * several pictures are one batch in one job, not one job each.
  * "fast" uses the family's distilled model or speed LoRA when it is installed (4-8 steps, CFG 1).
  * "draft" decodes with the family's tiny VAE and shows the picture without saving it.
  * a new Generate can drop the jobs still waiting from the last one (replace).
The instance-side half (models kept on the GPU, CPU threads capped at the container's quota) is speedup.py.
"""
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
            found.append({"name": name, "folder": folder, "family": family_of(name, folder, base.get(name.split("/")[-1].lower(), ""))})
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

    def combo(spec):  # ["a", "b"] in old ComfyUI, ["COMBO", {"options": [...]}] in new
        if not spec:
            return []
        return spec[0] if isinstance(spec[0], list) else ((spec[1] if len(spec) > 1 else {}).get("options") or [])
    return {
        "families": fams, "models": found,
        "vaes": sorted(have.get("vae", ()), key=str.lower), "loras": sorted(have.get("loras", ()), key=str.lower),
        "controlnets": sorted(have.get("controlnet", ()), key=str.lower), "patches": sorted(have.get("model_patches", ()), key=str.lower),
        "upscalers": sorted(have.get("upscale_models", ()), key=str.lower),
        "samplers": combo(sampler.get("sampler_name")), "schedulers": combo(sampler.get("scheduler")),
        "preprocessors": [p for p in PREPROCESSORS if p != "pose" or _find(have.get("checkpoints", ()), POSE_MODEL)],
        "edit_model": next((m for fid in EDIT_ORDER for m in found if m["family"] == fid), None),
        "comfy": bool(info),
    }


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


def _picture(g, nid, name, w, h, upscaler=None):
    """An uploaded picture, cut and scaled to the size being generated. With `upscaler` (a file in
    models/upscale_models) it is enlarged by that model first, which keeps edges and texture that a plain
    resize would blur: the upscale-and-redraw pass (Upscale on a result) starts from it."""
    img = g.add(f"{nid}-file", "LoadImage", image=name)
    if upscaler:
        g.add(f"{nid}-upscaler", "UpscaleModelLoader", model_name=upscaler)
        img = g.add(f"{nid}-upscaled", "ImageUpscaleWithModel", upscale_model=[f"{nid}-upscaler", 0], image=img)
    return g.add(nid, "ImageScale", image=img, upscale_method="lanczos", width=w, height=h, crop="center")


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
    count = _num(req.get("count"), 1, 1, 8, int)
    prompt = str(req.get("prompt") or "")
    negative = str(req.get("negative") or "")
    image, mask = req.get("image") or None, req.get("mask") or None
    refs = [str(r) for r in req.get("references") or [] if r]
    controls = [c for c in req.get("controls") or [] if c and c.get("image")]
    loras = [l for l in req.get("loras") or [] if l and str(l.get("name") or "").strip()]
    edit = bool(req.get("edit"))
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

    # -- pictures brought in ------------------------------------------------------------------------------
    upscaler = str(req.get("upscaler") or "").strip() or None
    if upscaler and not _find(have.get("upscale_models", ()), upscaler):
        raise ValueError(f"The upscale model {upscaler} isn't installed")
    src = _picture(g, "image", str(image), w, h, upscaler and _find(have.get("upscale_models", ()), upscaler)) if image else None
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
    if ref_kind == "krea2":
        model = g.add("flux-shift", "ModelSamplingFlux", model=model, max_shift=1.15, base_shift=0.5, width=w, height=h)
    if ref_kind == "ipadapter":
        preset = str(req.get("reference_preset") or IPADAPTER_PRESETS[0])
        g.add("ipadapter", "IPAdapterUnifiedLoader", model=model, preset=preset)
        for i, img in enumerate(ref_imgs, 1):
            model = g.add(f"ipadapter{i}", "IPAdapter", model=model if i > 1 else ["ipadapter", 0], ipadapter=["ipadapter", 1], image=img,
                          weight=_num(req.get("reference_strength"), 0.8, 0.0, 3.0), start_at=0.0, end_at=1.0,
                          weight_type=str(req.get("reference_type") or "standard"))
    inpaint_patch = mask_out and fam.get("inpaint_patch") and _find(have.get("model_patches", ()), fam["inpaint_patch"])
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
    latent = None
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
    for i, cmap, cname, strength, start, end in maps:
        g.add(f"control{i}-model", "ControlNetLoader", control_net_name=cname)
        g.add(f"control{i}", "ControlNetApplyAdvanced", positive=pos, negative=neg, control_net=[f"control{i}-model", 0], image=cmap, vae=vae,
              strength=strength, start_percent=start, end_percent=end)
        pos, neg = [f"control{i}", 0], [f"control{i}", 1]

    # -- the latent: empty, or the start picture (with the mask) -------------------------------------------
    denoise = 1.0
    if latent is None and src and not edit and not inpaint_patch:
        latent = g.add("encode", "VAEEncode", pixels=src, vae=vae)
        denoise = _num(req.get("denoise"), 0.85 if mask_out else 0.6, 0.01, 1.0)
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
    if draft:  # a quick look: the tiny VAE decodes in a fraction of the time, nothing is saved
        vae = g.add("tiny-vae", "VAELoader", vae_name=draft)
    img = g.add("decode", "VAEDecode", samples=out, vae=vae)
    if mask_out and src:  # everything outside the mask stays exactly as it was
        img = g.add("paste", "ImageCompositeMasked", destination=src, source=img, mask=mask_out, x=0, y=0, resize_source=True)
    if draft:
        g.add("save", "PreviewImage", images=img)
    else:
        g.add("save", "SaveImage", images=img, filename_prefix=f"serene/{fid}{'-upscaled' if req.get('upscaled') else ''}")
    return g, {"family": fid, "seed": seed, "steps": steps, "cfg": cfg, "sampler": sampler, "scheduler": scheduler, "denoise": denoise,
               "width": w if isinstance(w, int) else None, "height": h if isinstance(h, int) else None, "draft": bool(draft)}


def check_nodes(graph, info):
    """Node classes this ComfyUI doesn't have (an old ComfyUI, or a tool whose node pack isn't installed)."""
    return sorted({n["class_type"] for n in graph.values() if n["class_type"] not in info}) if info else []


_last = []  # prompt ids of the last Serene run, so the next one can replace what is still waiting


async def run(req):
    """Queue a request. `runs` > 1 queues that many jobs with consecutive seeds (Ideate): each picture is
    then its own job with its own seed, so any one of them can be made again exactly (Keep, Upscale)."""
    graph, used = build(req)
    missing = check_nodes(graph, await create.object_info())
    if missing:
        raise ValueError(f"This ComfyUI has no {', '.join(missing)} node: update ComfyUI or install the node pack (Fixer)")
    if req.get("replace") and _last:
        _, queue = await create.comfy("GET", "/queue")
        waiting = [q[1] for q in (queue or {}).get("queue_pending") or [] if q[1] in _last]
        if waiting:
            await create.comfy("POST", "/queue", json={"delete": waiting})
    runs = _num(req.get("runs"), 1, 1, 16, int)
    ids, seeds = [], []
    for i in range(runs):
        if i:
            graph, _ = build({**req, "seed": used["seed"] + i})
        status, body = await create.comfy("POST", "/prompt", json={
            "prompt": graph, "client_id": create.CLIENT_ID,
            "extra_data": {"preview_method": "auto", "comfortable": {"workflow": "serene", "request": {k: v for k, v in req.items() if k != "replace"}}}})
        if status != 200 or not (body or {}).get("prompt_id"):
            if ids:
                break  # some are queued: report those
            raise ValueError(create._comfy_error(body))
        pid = body["prompt_id"]
        create._jobs[pid] = {"workflow": "serene", "at": time.time()}
        ids.append(pid)
        seeds.append(used["seed"] + i)
    _last[:] = (_last + ids)[-40:]
    log.info("serene: queued %d job(s) (%s, %s steps)", len(ids), used["family"], used["steps"])
    return {"prompt_ids": ids, "seeds": seeds, **used}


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
