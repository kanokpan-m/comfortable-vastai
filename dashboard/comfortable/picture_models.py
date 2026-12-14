"""Install missing: the files a loaded picture needs that this instance doesn't have (Serene's Load settings).

picture_settings.read says what is missing (`missing`, one entry per file, made with `entry` here) and this
finds a download for each, nearest source first: the user's library, the suggested catalog (every text
encoder, VAE and speed LoRA Serene's model families use is in it), the hash A1111 pictures carry, then the
fixer's search by file name (ComfyUI-Manager, Hugging Face, Civitai). The screen installs the ones found
with /api/fix/apply and reads the picture again when they are in.
"""
import re
import shutil
from concurrent.futures import ThreadPoolExecutor

from . import catalog, config, fixer, serene, sources
from .util import log

KINDS = {"model": "Model", "text_encoder": "Text encoder", "vae": "VAE", "lora": "LoRA", "controlnet": "ControlNet"}
MAX_ENTRIES = 80  # what a request may ask for: a model, its files and every LoRA one can have


def base_name(name):
    return str(name or "").replace("\\", "/").split("/")[-1]


def stem(name):
    return re.sub(r"\.(safetensors|ckpt|pt|pth|bin|gguf|sft)$", "", base_name(name), flags=re.I).lower()


def entry(kind, name, category="", note="", **more):
    """One missing file. `name` is what the picture calls it: a file, or (A1111) its name without an extension."""
    return {"kind": kind, "name": str(name).replace("\\", "/"), "category": category, "note": note, **{k: v for k, v in more.items() if v}}


def family_files(fid, have, fast=False, references=False):
    """Entries for what a model family needs beside the model itself and isn't installed: its text encoder
    and VAE, and the speed or reference LoRA when the settings use them."""
    fam = serene.FAMILIES.get(fid) or {}
    want = [("text_encoder", "text_encoders", (fam.get("clip") or [None])[0]), ("vae", "vae", fam.get("vae")),
            ("lora", "loras", fast and (fam.get("fast") or {}).get("lora")), ("lora", "loras", references and fam.get("reference_lora"))]
    return [entry(kind, name, cat, needed_by=fam["label"]) for kind, cat, name in want
            if name and not serene._find(have.get(cat, ()), name)]


def add_new(entries, more):
    """`entries` with those of `more` that aren't in it yet (by file name)."""
    seen = {(e["category"], stem(e["name"])) for e in entries}
    return entries + [e for e in more if (e["category"], stem(e["name"])) not in seen]


# ---- finding a download -----------------------------------------------------------------------------------
def _fits(entry_, category):
    """A checkpoint's and a diffusion model's folder are both a model's; anything else is what it says."""
    models = ("checkpoints", "diffusion_models")
    a, b = config.canonical_category(entry_["category"]), config.canonical_category(category)
    return not a or a == b or (entry_["kind"] == "model" and a in models and b in models)


def _in_library(e, library):
    want, hash_ = stem(e["name"]), str(e.get("hash") or "").lower()
    for item in library:
        if not str(item.get("url") or "").startswith(("http://", "https://")) or not _fits(e, item.get("category")):
            continue  # (a LoRA made on an instance has no address to download it from)
        names = [stem(item.get("filename")), str(item.get("name") or "").lower(), *(stem(a) for a in item.get("aliases") or [])]
        if want in names or (len(hash_) >= 8 and str(item.get("sha256") or "").lower().startswith(hash_)):
            return {**item, "library_id": item["id"]}
    return None


def _in_catalog(e, cat):
    want = stem(e["name"])
    for pack in cat.get("packs") or []:
        for f in pack.get("files") or []:
            if stem(f.get("filename")) == want and _fits(e, f.get("category")):
                return {**catalog.download_spec(f, pack), "base_model": pack.get("base_model") or ""}
    return None


def _by_hash(e, settings):
    if not re.fullmatch(r"[0-9a-f]{8,64}", str(e.get("hash") or "").lower()):
        return None
    try:
        return sources.civitai_by_hash(e["hash"].lower(), settings.get("civitai_token") or "", bool(settings.get("show_nsfw")))
    except Exception as exc:  # not on Civitai (404), or Civitai not answering: the name is tried next
        log.info("No Civitai model with hash %s: %s", e["hash"], exc)
        return None


def _file_name(e, cand, origin):
    """What to save it as. The picture's own name, sub-folder included, so reading the picture again finds it; a
    picture that gives no file extension gets the download's. The library's own entry keeps the name it has there."""
    if sources.is_model_file(e["name"]):
        return e["name"]
    own = str(cand.get("filename") or "")
    if origin == "library" and own:
        return own
    ext = re.search(r"\.[A-Za-z0-9]+$", base_name(own))
    return base_name(e["name"]) + (ext.group(0) if ext else ".safetensors")


def find_one(e, library, cat, settings):
    """`e` with where to get it: status "found" (installed with one press), "check" (likely it, or behind a
    licence: the user says) or "unknown", and for the first two `fix` as /api/fix/apply takes it."""
    out = {**e, "label": KINDS.get(e["kind"], e["kind"]), "status": "unknown", "origin": "", "title": "", "size": 0, "page_url": ""}
    cand, origin, sure, note = _in_library(e, library), "library", True, ""
    if not cand:
        cand, origin = _in_catalog(e, cat), "catalog"
    if not cand:
        cand, origin = _by_hash(e, settings), "civitai"
    if not cand:
        name = base_name(e["name"])
        category = e["category"] or ("checkpoints" if e["kind"] == "model" else "")
        try:
            hit = fixer.find_model(name if sources.is_model_file(name) else f"{name}.safetensors", category, settings, [])
        except Exception as exc:
            log.warning("Looking for %s failed: %s", name, exc)
            hit, note = None, "The search didn't work this time."
        if hit:
            cand, origin = hit.get("candidate"), hit.get("origin") or ""
            sure = hit.get("confidence") == "exact"
            note = hit.get("note") or ""
            if not cand and hit.get("possible"):
                note = note or "Only models with a similar name were found."
    out["search_note"] = note
    if not cand or not cand.get("url"):
        return out
    category = config.normalize_category(cand.get("category") if e["kind"] == "model" else e["category"], default="") \
        or config.normalize_category(cand.get("category"), default="") or e["category"]
    cand = {k: v for k, v in cand.items() if k != "versions"}
    cand.update(filename=_file_name(e, cand, origin), category=category)
    out.update(status="found" if sure and not cand.get("gated") else "check", origin=origin, title=cand.get("name") or "",
               category=category, size=int(cand.get("size") or 0), page_url=cand.get("page_url") or "",
               fix={"kind": "download", "candidate": cand})
    return out


def find(entries, library, cat, settings, have, fast=False, references=False):
    """Every missing file with its download. A model whose family the picture didn't say (A1111) is placed by what
    was found, and the files that family needs are added."""
    entries = [entry(str(e.get("kind") or ""), e.get("name") or "", str(e.get("category") or ""), hash=e.get("hash"), family=e.get("family"),
                     needed_by=e.get("needed_by"))
               for e in entries[:MAX_ENTRIES] if isinstance(e, dict) and e.get("name") and e.get("kind") in KINDS]
    if not entries:
        return {"files": [], "disk_free": _free()}

    def look(some):
        with ThreadPoolExecutor(6) as pool:
            return list(pool.map(lambda e: find_one(e, library, cat, settings), some))
    files = look(entries)
    model = next((x for x in files if x["kind"] == "model"), None)
    if model and not model.get("family") and model.get("fix"):
        cand = model["fix"]["candidate"]
        fid = serene.family_of(cand["filename"], model["category"], cand.get("base_model") or "")
        if fid:
            model["family"] = fid  # the screen goes by it: the file's name alone may not say
        more = add_new(entries, family_files(fid, have, fast, references))[len(entries):]
        files += look(more) if more else []
    return {"files": files, "disk_free": _free(), "still_indexing": not fixer.hf_index_ready()}


def _free():
    return shutil.disk_usage(config.WORKSPACE).free if config.WORKSPACE.exists() else None
