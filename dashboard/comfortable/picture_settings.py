"""Load settings: the settings a picture was made with, as Serene's form.

Three kinds of picture carry them:
  * Serene's own (and turbo's): a "serene" text chunk with the request that made it (serene.stamp), exact.
  * any other ComfyUI picture: the "prompt" chunk, the graph it ran. The sampler is found and followed back:
    its model input through the LoRA loaders to the checkpoint or diffusion model, its positive and negative
    to the text (and the ControlNets applied on the way: `controls`), its latent to the size.
  * A1111, Forge, SD.Next and Civitai pictures: the "parameters" chunk (PNG) or EXIF UserComment (JPEG,
    WebP): the prompt with <lora:name:weight> tags, "Negative prompt:", then "Steps: 25, Sampler: ...".
The model and LoRAs are then matched to files on this instance (exact path, then file name, then the
library's names and hashes); what can't be matched is said in `notes`, and listed in `missing` for Serene's
Install missing button (picture_models.py).
"""
import io
import json
import re
from pathlib import Path

SAMPLERS = {  # A1111 / Forge sampler names -> ComfyUI's
    "euler a": "euler_ancestral", "euler": "euler", "lms": "lms", "heun": "heun", "dpm2": "dpm_2", "dpm2 a": "dpm_2_ancestral",
    "dpm++ 2s a": "dpmpp_2s_ancestral", "dpm++ 2m": "dpmpp_2m", "dpm++ sde": "dpmpp_sde", "dpm++ 2m sde": "dpmpp_2m_sde",
    "dpm++ 2m sde heun": "dpmpp_2m_sde", "dpm++ 3m sde": "dpmpp_3m_sde", "dpm fast": "dpm_fast", "dpm adaptive": "dpm_adaptive",
    "lcm": "lcm", "ddim": "ddim", "unipc": "uni_pc", "deis": "deis", "ipndm": "ipndm", "res multistep": "res_multistep",
    "euler cfg++": "euler_cfg_pp", "euler a cfg++": "euler_ancestral_cfg_pp", "dpm++ 2m cfg++": "dpmpp_2m_cfg_pp",
}
SCHEDULERS = {  # A1111 "Schedule type" (and old sampler-name suffixes) -> ComfyUI's
    "karras": "karras", "exponential": "exponential", "sgm uniform": "sgm_uniform", "simple": "simple", "normal": "normal",
    "beta": "beta", "ddim": "ddim_uniform", "kl optimal": "kl_optimal", "linear quadratic": "linear_quadratic",
}
SAMPLER_NODES = ("KSampler", "KSamplerAdvanced", "SamplerCustom", "SamplerCustomAdvanced")
MODEL_LOADERS = {"CheckpointLoaderSimple": "ckpt_name", "CheckpointLoader": "ckpt_name", "UNETLoader": "unet_name",
                 "UnetLoaderGGUF": "unet_name", "ImageOnlyCheckpointLoader": "ckpt_name"}
LORA_LOADERS = ("LoraLoader", "LoraLoaderModelOnly")
LATENTS = ("EmptyLatentImage", "EmptySD3LatentImage", "EmptyFlux2LatentImage", "EmptyHunyuanLatentVideo")
COND_INPUTS = ("positive", "conditioning", "conditioning_1", "conditioning_to")  # where a conditioning node's own comes in
_PARAM = re.compile(r'\s*([\w][\w \-/+]*?):\s*("(?:\\.|[^\\"])*"|[^,]*)(?:,|$)')
_LORA_TAG = re.compile(r"<(?:lora|lyco):([^:>]+)(?::([-\d.]+))?(?::[^>]*)?>", re.I)


# ---- reading the picture ----------------------------------------------------------------------------------
def texts(data):
    """{chunk name: text} from a picture: PNG text chunks, and EXIF (UserComment; ComfyUI's "prompt:{...}" WebP strings)."""
    from PIL import Image
    out = {}
    with Image.open(io.BytesIO(data)) as im:
        out.update({str(k): v for k, v in (im.info or {}).items() if isinstance(v, str)})
        # Pillow's PNG getexif() loads all pixels to search for a trailing eXIf chunk.
        # Local imports already put every metadata chunk before IEND and omit IDAT.
        exif = im.getexif() if im.format != "PNG" or "exif" in im.info else None
        if exif:
            for v in exif.values():
                if isinstance(v, str) and ":" in v:
                    k, _, val = v.partition(":")
                    if k in ("prompt", "workflow", "serene"):
                        out.setdefault(k, val)
            try:
                comment = exif.get_ifd(0x8769).get(0x9286)
            except Exception:
                comment = None
            text = _user_comment(comment)
            if text:
                out.setdefault("parameters", text)
        out["_size"] = f"{im.width}x{im.height}"
    return out


def _user_comment(raw):
    if isinstance(raw, str):
        return raw.strip("\x00").strip() or None
    if not isinstance(raw, (bytes, bytearray)) or len(raw) < 8:
        return None
    head, body = bytes(raw[:8]), bytes(raw[8:])
    if head.startswith(b"UNICODE"):
        # A1111 writes big-endian (piexif), some tools little-endian: the right one reads as mostly plain
        # ASCII (prompts are), the wrong one as CJK-looking noise
        tries = [body.decode(enc, "replace") for enc in ("utf-16-be", "utf-16-le")]
        t = max(tries, key=lambda s: sum(c < "\x80" for c in s))
        return t.strip("\x00").strip() or None
    return bytes(body).decode("utf-8", "replace").strip("\x00").strip() or None


# ---- the three kinds -------------------------------------------------------------------------------------
def from_serene(text):
    d = json.loads(text)
    if not isinstance(d, dict):
        raise ValueError("Not Serene settings")
    keep = ("model", "folder", "family", "prompt", "negative", "width", "height", "loras", "vae", "steps", "cfg", "sampler", "scheduler",
            "seed", "fast", "edit", "image", "mask", "mask_grow", "denoise", "detailers", "source", "references", "reference_strength",
            "upscaler", "shift", "controls")
    settings = {k: d[k] for k in keep if k in d and d[k] is not None}
    # The request can omit defaults. Replay the values the graph actually used, even after a preset changes.
    used = d.get("used")
    if isinstance(used, dict):
        for k in ("steps", "cfg", "sampler", "scheduler", "denoise", "width", "height", "count"):
            if used.get(k) is not None:
                settings[k] = used[k]
    return settings


def _serene_batch(prompt):
    """Older Serene and Turbo stamps omitted the batch size. Their graph still has it."""
    try:
        graph = json.loads(prompt)
    except ValueError:
        return None
    if isinstance(graph, dict):
        for key, field in (("batch", "amount"), ("latent", "batch_size")):
            node = graph.get(key)
            if isinstance(node, dict) and isinstance(node.get("inputs"), dict):
                return node["inputs"].get(field)


def _link(v):
    return v if isinstance(v, list) and len(v) == 2 and isinstance(v[0], (str, int)) else None


def _text(graph, v, depth=0):
    """A text input's value: the string, or followed through the text nodes feeding it."""
    if isinstance(v, str):
        return v
    link = _link(v)
    if not link or depth > 8 or str(link[0]) not in graph:
        return None
    node = graph[str(link[0])]
    ins = node.get("inputs") or {}
    if node.get("class_type") == "StringConcatenate":
        parts = [_text(graph, ins.get(k), depth + 1) for k in ("string_a", "string_b")]
        return str(ins.get("delimiter", "")).join(p for p in parts if p)
    for k in ("text", "string", "value", "prompt", "text_g", "Text", "STRING", "positive", "wildcard_text"):
        t = _text(graph, ins.get(k), depth + 1)
        if t is not None:
            return t
    return None


def _cond_text(graph, v, depth=0):
    """The prompt behind a conditioning input, through ControlNet, combine and zero-out nodes. "" for a zeroed one."""
    link = _link(v)
    if not link or depth > 12 or str(link[0]) not in graph:
        return None
    node = graph[str(link[0])]
    cls, ins = node.get("class_type") or "", node.get("inputs") or {}
    if cls == "ConditioningZeroOut":
        return ""
    if link[1] == 1 and "negative_prompt" in ins:  # an encoder with both prompts (Qwen-Image 2.1): output 1
        return _text(graph, ins["negative_prompt"])
    if "TextEncode" in cls or cls.startswith("CLIPTextEncode"):
        for k in ("text", "prompt", "text_g", "t5xxl", "clip_l"):
            t = _text(graph, ins.get(k))
            if t is not None:
                return t
    if cls == "CFGGuider" or cls.startswith("ControlNetApply") or "Conditioning" in cls or "ReferenceLatent" in cls:
        # a node that takes both (ControlNetApplyAdvanced, InpaintModelConditioning) gives positive on output 0
        # and negative on output 1: the link's output says which one this is
        keys = ("negative",) if link[1] == 1 and "negative" in ins else COND_INPUTS
        for k in keys:
            if k in ins:
                t = _cond_text(graph, ins[k], depth + 1)
                if t is not None:
                    return t
    return None


def _number(graph, v, default=None):
    v = _value(graph, v, ("value", "float", "number"))
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def _control_picture(graph, v):
    """The picture behind a ControlNet's image input, as Serene asks for one: (its file in ComfyUI's input
    folder, the preprocessor, that one's numbers). Resizing is passed through, and what Serene's own
    preprocessors add is read as them (serene._control_map); behind anything else the file isn't the control
    map, so no file is given."""
    pre, extra, inverted = "none", {}, False
    link, hops = _link(v), 0
    while link and hops < 8 and str(link[0]) in graph:
        hops += 1
        node = graph[str(link[0])]
        cls, ins = node.get("class_type") or "", node.get("inputs") or {}
        if cls == "LoadImage":
            if inverted and pre != "lineart" or not isinstance(ins.get("image"), str):
                break
            return ins["image"], pre, extra
        if cls == "Canny" and pre == "none":
            pre = "lineart" if inverted else "canny"
            extra = {k: _number(graph, ins.get(src)) for k, src in (("low", "low_threshold"), ("high", "high_threshold"))}
            extra = {k: x for k, x in extra.items() if x is not None}
        elif cls == "ImageInvert" and pre == "none" and not inverted:
            inverted = True
        elif cls == "SDPoseDrawKeypoints" and pre == "none" and not inverted:
            pre = "pose"
            link = _link(ins.get("keypoints"))
            continue
        elif not (cls == "SDPoseKeypointExtractor" and pre == "pose") and not cls.startswith(("ImageScale", "ImageResize")):
            break
        link = _link(ins.get("image"))
    return None, "none", {}


def _controls(graph, v):
    """The ControlNets applied to a conditioning input, first applied first, as Serene's `controls`:
    [{model, strength, start, end, preprocessor, image}]. `image` is the LoadImage's file in ComfyUI's input
    folder (what Serene's own `image` is) and is left out when the graph doesn't lead to one."""
    found, link, hops = [], _link(v), 0
    while link and hops < 32 and str(link[0]) in graph:
        hops += 1
        ins = graph[str(link[0])].get("inputs") or {}
        if _link(ins.get("control_net")):
            c, loader, n = {}, _link(ins["control_net"]), 0
            while loader and n < 4 and str(loader[0]) in graph:  # through a union type setter to the loader
                n += 1
                lins = graph[str(loader[0])].get("inputs") or {}
                if isinstance(lins.get("control_net_name"), str):
                    c["model"] = lins["control_net_name"]
                    break
                loader = _link(lins.get("control_net"))
            strength = _number(graph, ins.get("strength"))
            if strength is not None:
                c["strength"] = strength
            # the plain ControlNetApply has no range: it holds from start to end
            c["start"], c["end"] = _number(graph, ins.get("start_percent"), 0.0), _number(graph, ins.get("end_percent"), 1.0)
            image, c["preprocessor"], extra = _control_picture(graph, ins.get("image"))
            c.update(extra)
            if image:
                c["image"] = image
            found.append(c)
        link = next((l for l in (_link(ins.get(k)) for k in COND_INPUTS) if l), None)
    return found[::-1]


def _value(graph, v, keys=("seed", "noise_seed", "value", "int", "number")):
    if not _link(v):
        return v
    node = graph.get(str(v[0])) or {}
    for k in keys:
        x = (node.get("inputs") or {}).get(k)
        if x is not None and not _link(x):
            return x
    return None


def from_graph(graph):
    """Settings from a ComfyUI API graph (the "prompt" chunk)."""
    if not isinstance(graph, dict):
        raise ValueError("Not a ComfyUI graph")
    graph = {str(k): v for k, v in graph.items() if isinstance(v, dict)}
    samplers = [(nid, n) for nid, n in graph.items() if n.get("class_type") in SAMPLER_NODES]
    if not samplers:
        raise ValueError("No sampler in this picture's graph")

    def first_pass(item):  # the sampler that starts from an empty latent: the picture's own size and seed
        ins = item[1].get("inputs") or {}
        lat = _link(ins.get("latent_image"))
        return 0 if lat and (graph.get(str(lat[0])) or {}).get("class_type") in LATENTS else 1
    nid, node = sorted(samplers, key=first_pass)[0]
    ins = node.get("inputs") or {}
    out = {}
    if node["class_type"] in ("KSampler", "KSamplerAdvanced"):
        for k, key in (("steps", "steps"), ("cfg", "cfg"), ("sampler_name", "sampler"), ("scheduler", "scheduler"), ("denoise", "denoise")):
            v = _value(graph, ins.get(k), (k, "value"))
            if v is not None:
                out[key] = v
        seed = _value(graph, ins.get("seed", ins.get("noise_seed")))
        if seed is not None:
            out["seed"] = seed
        pos, neg, model = ins.get("positive"), ins.get("negative"), ins.get("model")
    else:  # SamplerCustomAdvanced: noise, guider, sampler, sigmas
        noise = graph.get(str((_link(ins.get("noise")) or [""])[0])) or {}
        seed = _value(graph, (noise.get("inputs") or {}).get("noise_seed"))
        if seed is not None:
            out["seed"] = seed
        guider = graph.get(str((_link(ins.get("guider")) or [""])[0])) or {}
        gin = guider.get("inputs") or {}
        if gin.get("cfg") is not None:
            out["cfg"] = gin["cfg"]
        pos, neg, model = gin.get("positive") or gin.get("conditioning"), gin.get("negative"), gin.get("model")
        samp = graph.get(str((_link(ins.get("sampler")) or [""])[0])) or {}
        if (samp.get("inputs") or {}).get("sampler_name"):
            out["sampler"] = samp["inputs"]["sampler_name"]
    p, n = _cond_text(graph, pos), _cond_text(graph, neg)
    if p is not None:
        out["prompt"] = p
    if n is not None:
        out["negative"] = n
    controls = _controls(graph, pos)
    if controls:
        out["controls"] = controls
    # the model, back through LoRA loaders and patches
    loras, link, hops = [], _link(model), 0
    while link and hops < 64 and str(link[0]) in graph:
        hops += 1
        mnode = graph[str(link[0])]
        cls, mins = mnode.get("class_type") or "", mnode.get("inputs") or {}
        if cls in MODEL_LOADERS:
            out["model"] = mins.get(MODEL_LOADERS[cls])
            out["folder"] = "checkpoints" if "ckpt" in MODEL_LOADERS[cls] else "diffusion_models"
            break
        if cls in LORA_LOADERS and isinstance(mins.get("lora_name"), str):
            sm = mins.get("strength_model", 1.0)
            sc = mins.get("strength_clip", 0 if cls == "LoraLoaderModelOnly" else sm)
            lora = {"name": mins["lora_name"], "strength": sm if isinstance(sm, (int, float)) else 1.0}
            if isinstance(sc, (int, float)) and sc != sm:
                lora["strength_clip"] = sc
            loras.append(lora)
        link = _link(mins.get("model"))
    if loras:
        out["loras"] = list(reversed(loras))
    # the size, from the empty latent
    lat, hops = _link(ins.get("latent_image")), 0
    while lat and hops < 8 and str(lat[0]) in graph:
        hops += 1
        lnode = graph[str(lat[0])]
        lins = lnode.get("inputs") or {}
        if lnode.get("class_type") in (*LATENTS, "RepeatLatentBatch"):
            count = _value(graph, lins.get("batch_size", lins.get("amount")))
            if type(count) is int and count > 1:
                out.setdefault("count", count)
        if lnode.get("class_type") in LATENTS:
            for k in ("width", "height"):
                v = _value(graph, lins.get(k), (k, "value", "int"))
                if isinstance(v, (int, float)):
                    out[k] = int(v)
            break
        if lnode.get("class_type") == "VAEEncode":
            out["from_picture"] = True
            break
        lat = _link(lins.get("samples") or lins.get("latent") or lins.get("latent_image"))
    detailers = []
    for dnode in graph.values():  # Impact's FaceDetailer passes: which detector, how strong
        if dnode.get("class_type") != "FaceDetailer":
            continue
        dins = dnode.get("inputs") or {}
        det = graph.get(str((_link(dins.get("bbox_detector")) or [""])[0])) or {}
        name = (det.get("inputs") or {}).get("model_name")
        if isinstance(name, str):
            detailers.append({"detector": name, "denoise": dins.get("denoise", 0.4) if isinstance(dins.get("denoise"), (int, float)) else 0.4})
    if detailers:
        out["detailers"] = detailers
    for vnode in graph.values():  # a VAE loaded on its own (not the checkpoint's)
        if vnode.get("class_type") == "VAELoader" and isinstance((vnode.get("inputs") or {}).get("vae_name"), str):
            name = vnode["inputs"]["vae_name"]
            if not re.match(r"taesd|taef", name):
                out.setdefault("vae", name)
    return out


def from_a1111(text):
    """Settings from A1111-style parameters text."""
    text = str(text).strip()
    lines = text.split("\n")
    params = {}
    if lines and len(_PARAM.findall(lines[-1])) >= 3:  # the last line holds Steps:, Sampler:, ...
        params = {k.strip(): v.strip().strip('"') for k, v in _PARAM.findall(lines.pop())}
    body = "\n".join(lines)
    prompt, _, negative = body.partition("\nNegative prompt:")
    if body.startswith("Negative prompt:"):
        prompt, negative = "", body[len("Negative prompt:"):]
    out = {}
    loras = []

    def take(m):
        try:
            w = float(m.group(2)) if m.group(2) else 1.0
        except ValueError:
            w = 1.0
        loras.append({"name": m.group(1).strip(), "strength": w})
        return ""
    prompt = _LORA_TAG.sub(take, prompt)
    out["prompt"] = re.sub(r"\s*,\s*,+", ",", re.sub(r"[ \t]+", " ", prompt)).strip().strip(",").strip()
    out["negative"] = negative.strip()
    if loras:
        out["loras"] = loras
    # ("Denoising strength" is left: in a text-to-image picture it is the hires pass's, not a start picture's)
    for key, src, kind in (("steps", "Steps", int), ("cfg", "CFG scale", float), ("seed", "Seed", int)):
        try:
            if params.get(src):
                out[key] = kind(float(params[src]))
        except ValueError:
            pass
    size = re.match(r"(\d+)\s*x\s*(\d+)", params.get("Size", ""))
    if size:
        out["width"], out["height"] = int(size.group(1)), int(size.group(2))
    sampler = params.get("Sampler", "").strip()
    sched = params.get("Schedule type", "").strip().lower()
    low = sampler.lower()
    for suffix, sch in (("karras", "karras"), ("exponential", "exponential"), ("sgm uniform", "sgm_uniform")):
        if low.endswith(" " + suffix):  # old A1111: "DPM++ 2M Karras"
            low, sched = low[: -len(suffix) - 1], sched or suffix
    if low in SAMPLERS:
        out["sampler"] = SAMPLERS[low]
    if sched in SCHEDULERS:
        out["scheduler"] = SCHEDULERS[sched]
    if params.get("Model"):
        out["model_hint"] = params["Model"]
    if params.get("Model hash"):
        out["model_hash"] = params["Model hash"].lower()
    if params.get("Lora hashes"):
        out["lora_hashes"] = {k.strip().lower(): v.strip().lower() for k, _, v in
                              (p.partition(":") for p in params["Lora hashes"].split(",")) if v.strip()}
    return out


# ---- matching to this instance --------------------------------------------------------------------------
def _stem(name):
    return re.sub(r"\.(safetensors|ckpt|pt|pth|bin|gguf|sft)$", "", str(name or "").replace("\\", "/").split("/")[-1], flags=re.I).lower()


def _match(name, names, library=(), hash_=None, hint=None):
    """The installed file `name` means: the same path, the same file name, the same name without its
    extension, a library entry with that name or hash, or (A1111) the model name it was saved under."""
    names = sorted(names, key=str.lower)
    if name in names:
        return name
    want = [x for x in (_stem(name) if name else "", _stem(hint) if hint else "") if x]
    for w in want:
        hit = next((n for n in names if _stem(n) == w), None)
        if hit:
            return hit
    by_file = {str(i.get("filename") or "").replace("\\", "/").split("/")[-1].lower(): i for i in library}
    for n in names:
        item = by_file.get(n.split("/")[-1].lower())
        if not item:
            continue
        if hash_ and str(item.get("sha256") or "").lower().startswith(hash_):
            return n
        if any(w and w in (str(item.get("name") or "").lower(), _stem(item.get("filename"))) for w in want):
            return n
    for w in want:  # "waiNSFWIllustrious_v140" saved as "WAI-NSFW-illustrious-SDXL_v14.safetensors": loosely
        key = re.sub(r"[^a-z0-9]", "", w)
        hit = next((n for n in names if key and len(key) >= 6 and key in re.sub(r"[^a-z0-9]", "", _stem(n))), None)
        if hit:
            return hit
    return None


def _input_file(folder, name):
    """Whether `name`, as a LoadImage names it, is a file in ComfyUI's input folder `folder`. A picture it
    takes from its output or temp folder ("x.png [output]") isn't looked for."""
    if re.search(r"\[(output|temp)\]$", name):
        return True
    try:
        folder = Path(folder).resolve()
        p = (folder / re.sub(r"\s*\[input\]$", "", name)).resolve()
        return p.is_file() and folder in p.parents
    except (OSError, ValueError):
        return False


def resolve(s, have, library=(), inputs=None, missing=None):
    """Matches the settings' model, LoRAs, ControlNets and VAE to this instance's files; returns (settings, notes).
    `inputs` is ComfyUI's input folder: a control picture that isn't in it is left out and said.
    `missing`, a list, gets an entry for every file that could be downloaded (picture_models.entry)."""
    from . import picture_models
    notes, fid = [], _family(s, library)

    def gone(note, kind, name, category, **more):
        notes.append(note)
        if missing is not None and name:
            missing.append(picture_models.entry(kind, name, category, note, **more))
    models = set(have.get("checkpoints", ())) | set(have.get("diffusion_models", ()))
    want, hint = s.get("model"), s.pop("model_hint", None)
    model_hash = s.pop("model_hash", None)
    hit = _match(want, models, library, model_hash, hint)
    if hit:
        s["model"] = hit
        s["folder"] = "checkpoints" if hit in have.get("checkpoints", ()) else "diffusion_models"
    else:
        if want or hint:
            gone(f"The model {_stem(want) or hint} isn't on this instance: the one picked now is kept.", "model", want or hint,
                 str(s.get("folder") or ""), hash=model_hash, family=fid)
        s.pop("model", None)
        s.pop("folder", None)
        s.pop("family", None)
    hashes = s.pop("lora_hashes", {}) or {}
    loras = []
    for l in s.get("loras") or []:
        name = str(l.get("name") or "")
        lora_hash = hashes.get(_stem(name)) or hashes.get(name.lower())
        found = _match(name, have.get("loras", ()), library, lora_hash)
        if found:
            loras.append({**l, "name": found})
        else:
            gone(f"LoRA {_stem(name)} isn't on this instance: left out.", "lora", name, "loras", hash=lora_hash)
    if "loras" in s:
        s["loras"] = loras
    control_models = set(have.get("controlnet", ())) | set(have.get("model_patches", ()))
    controls = [dict(c) for c in s.get("controls") or [] if isinstance(c, dict)]
    for c in controls:  # kept with its numbers either way: another ControlNet or its picture can be given again
        name = str(c.get("model") or "")
        found = _match(name, control_models, library) if name else None
        if found:
            c["model"] = found
        elif name:
            patch = fid in ("zimage", "anima")  # their control files are model patches
            gone(f"The ControlNet {_stem(name)} isn't on this instance: pick another for its control picture.", "controlnet", name,
                 "model_patches" if patch else "controlnet")
            c.pop("model")
        image = str(c.get("image") or "")
        if not image:
            c.pop("image", None)
            notes.append("A ControlNet's picture isn't named in this picture's settings: add it again.")
        elif inputs is not None and not _input_file(inputs, image):
            notes.append(f"The control picture {image.replace(chr(92), '/').split('/')[-1]} isn't on this instance: add it again.")
            c.pop("image")
    if "controls" in s:
        s["controls"] = controls
    if s.get("vae"):
        v = _match(s["vae"], have.get("vae", ()))
        if v:
            s["vae"] = v
        else:
            gone(f"The VAE {_stem(s['vae'])} isn't here: the usual one is used.", "vae", s["vae"], "vae")
            s.pop("vae")
    return s, notes


def _own_files(s):
    """A graph's LoRA chain and VAE include what the model family adds by itself (Serene's speed and reference
    LoRAs, the family's VAE): those become Fast and the usual VAE again, not LoRAs to add."""
    from . import serene
    fid = s.get("family") or (serene.family_of(str(s.get("model") or ""), str(s.get("folder") or "")) if s.get("model") else None)
    fam = serene.FAMILIES.get(fid) or {}
    fast = _stem((fam.get("fast") or {}).get("lora"))
    ref = _stem(fam.get("reference_lora"))
    loras = []
    for l in s.get("loras") or []:
        st = _stem(l.get("name"))
        if fast and st == fast:
            s["fast"] = True
        elif not (ref and st == ref):
            loras.append(l)
    if "loras" in s:
        s["loras"] = loras
    if s.get("vae") and fam.get("vae") and _stem(s["vae"]) == _stem(fam["vae"]):
        s.pop("vae")


def _family(s, library=()):
    """The model family the settings are for, when they say the model's file (A1111's give only a name)."""
    from . import serene
    if s.get("family"):
        return s["family"]
    if not s.get("model"):
        return None
    file = str(s["model"]).replace("\\", "/").split("/")[-1].lower()
    item = next((i for i in library if str(i.get("filename") or "").replace("\\", "/").split("/")[-1].lower() == file), {})
    return serene.family_of(s["model"], str(s.get("folder") or ""), item.get("base_model") or "")


def read(data, filename="", have=None, library=(), inputs=None):
    """Everything Load settings needs: {"source", "settings", "notes", "size", "missing"} for one picture's bytes.
    `inputs` is the folder control pictures are looked for in: ComfyUI's input folder unless given."""
    try:
        t = texts(data)
    except Exception:
        raise ValueError(f"{filename or 'This file'} isn't a picture this can read") from None
    size = t.pop("_size", "")
    settings, source = None, None
    if t.get("serene"):
        try:
            settings, source = from_serene(t["serene"]), "serene"
        except ValueError:
            settings = None
    if settings is None and t.get("prompt"):
        try:
            settings, source = from_graph(json.loads(t["prompt"])), "comfyui"
        except ValueError:
            settings = None
    if settings is None and t.get("parameters"):
        settings, source = from_a1111(t["parameters"]), "a1111"
    if settings is None:
        raise ValueError(f"{filename or 'This picture'} carries no settings (none saved in it, or a site removed them)")
    notes, missing = [], []
    if source in ("serene", "comfyui"):
        from . import serene
        if settings.get("mask"):
            settings.setdefault("mask_grow", 8)  # before Mask Studio, the graph grew masks by 8 pixels
        count = settings.pop("count", None)
        if source == "serene" and count is None and t.get("prompt"):
            count = _serene_batch(t["prompt"])
        if type(count) is int and 1 < count <= serene.MAX_BATCH:
            settings["count"] = count
            notes.append(f"This picture shares a seed with a batch of {count}. Generate will replay all {count} pictures.")
        elif count is not None and count != 1:
            notes.append("The saved batch size is unsupported. Generating one picture may give a different result.")
    if settings.pop("from_picture", False):
        notes.append("It was made from a start picture: that picture isn't in the file, so this starts from an empty one.")
    if source != "serene":
        _own_files(settings)
    if have is not None:
        if inputs is None:
            from . import config
            inputs = config.COMFY_DIR / "input"
        for key, label in (("image", "start picture"), ("mask", "mask")):
            name = settings.get(key)
            if name and (not isinstance(name, str) or not _input_file(inputs, name)):
                settings.pop(key)
                notes.append(f"The original {label} is missing. Add it again to reproduce this picture.")
        if not settings.get("image"):
            settings.pop("mask", None)
        if settings.get("upscaler") and not _match(settings["upscaler"], have.get("upscale_models", ())):
            notes.append("The original upscale model is missing. Install it to reproduce this picture.")
            settings.pop("upscaler")
        if settings.get("references"):
            refs = settings["references"]
            settings["references"] = [r for r in refs if isinstance(r, str) and _input_file(inputs, r)]
            if len(settings["references"]) != len(refs):
                notes.append("Some reference pictures are missing. Add them again to reproduce this picture.")
        fid = _family(settings, library)
        settings, more = resolve(settings, have, library, inputs if Path(inputs).is_dir() else None, missing)
        notes += more
        if fid:
            from . import picture_models
            missing = picture_models.add_new(missing, picture_models.family_files(fid, have, settings.get("fast"), settings.get("references")))
    for k in ("steps", "seed", "width", "height"):
        if k in settings:
            try:
                settings[k] = int(settings[k])
            except (TypeError, ValueError, OverflowError):
                settings.pop(k)
    if not 0 <= settings.get("seed", -1) < 2 ** 64:
        settings.pop("seed", None)
        notes.append("No usable seed was saved. A new seed will give a different picture.")
    elif settings["seed"] >= 2 ** 53:
        settings["seed"] = str(settings["seed"])  # JSON numbers lose precision in a browser
    return {"source": source, "settings": settings, "notes": notes, "size": size, "missing": missing}
