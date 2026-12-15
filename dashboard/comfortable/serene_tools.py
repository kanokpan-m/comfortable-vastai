"""Install here: what Serene's tools need, installed from the Serene screen itself (no trip to Suggested).

A tool is something Serene can switch on once its files are there: the face detailer, a ControlNet, the pose
reader, reference pictures, the speed LoRA, a model family's text encoder and VAE, an upscale model. Each has
one or more options, and an option is some files of the suggested catalog plus the node packs they need.

Only the option's own files are installed, never the packs its pack requires: a ControlNet's pack requires
its base model, and Serene offers the ControlNet for a model that is already picked.

Tool keys: "detail", "pose", "upscale", and per family "core:<family>", "fast:<family>",
"control:<family>", "reference:<family>".
"""
import os
import shutil

from . import catalog, config, manager, serene
from .downloads import ACTIVE

POSE_PACK = "sdpose"
IPADAPTER_PACK = "ipadapter-sdxl"
# Node classes a tool's node packs bring. Packs on disk with these missing from ComfyUI: it has to restart.
NODES = {"detail": serene.DETAIL_NODES, "reference": ("IPAdapterUnifiedLoader",)}
CONTROL_FOLDER = {"controlnet": "controlnet", "lllite": "model_patches", "patch": "model_patches"}


def _key(category, filename):
    """A file whatever sub-folder it sits in: Serene finds its files by name."""
    return config.canonical_category(category), str(filename or "").replace("\\", "/").split("/")[-1].lower()


def _pack(cat, pack_id):
    return next((p for p in cat.get("packs") or [] if p["id"] == pack_id), None)


def _pack_option(pack):
    files = [(f, pack) for f in pack.get("files") or [] if not f.get("optional")]
    return {"id": pack["id"], "title": pack["title"], "note": pack.get("summary") or "", "files": files,
            "nodes": list(pack.get("node_packs") or [])}


def _file_option(cat, option_id, title, note, wanted):
    """An option made of single catalog files: `wanted` is [(folder, file name)]. None when the catalog has none."""
    by_key = {}
    for pack in cat.get("packs") or []:
        for f in pack.get("files") or []:
            by_key.setdefault(_key(f.get("category"), f.get("filename")), (f, pack))
    files = [by_key[_key(c, n)] for c, n in wanted if n and _key(c, n) in by_key]
    return {"id": option_id, "title": title, "note": note, "files": files, "nodes": []} if files else None


def _controlnets(cat, fid, fam):
    """The catalog's ControlNets a family can use: made for it, and in the folder Serene reads for it."""
    folder = CONTROL_FOLDER.get(fam.get("control"))
    out = []
    for pack in sorted(cat.get("packs") or [], key=lambda p: (p.get("rank", 999), p["title"].lower())):
        files = [f for f in pack.get("files") or [] if not f.get("optional")]
        if pack.get("kind") != "controlnet" or "pose" not in (pack.get("categories") or []) or not files:
            continue
        if any(config.canonical_category(f.get("category")) != folder for f in files):
            continue
        if serene.family_of(files[0]["filename"], "", pack.get("base_model") or "") == fid:
            out.append(_pack_option(pack))
    return out


def specs(cat):
    """{tool key: [option]} for everything Serene can ask for, whatever is installed."""
    out = {}

    def put(key, *options):
        options = [o for o in options if o]
        if options:
            out[key] = options
    for key, pack_id in (("detail", serene.DETAIL_PACK), ("pose", POSE_PACK)):
        pack = _pack(cat, pack_id)
        put(key, pack and _pack_option(pack))
    put("upscale", *(_pack_option(p) for p in sorted(cat.get("packs") or [], key=lambda p: (p.get("rank", 999), p["title"].lower()))
                     if p.get("kind") == "upscaler" and p.get("files")
                     and all(config.canonical_category(f.get("category")) == "upscale_models" for f in p["files"])))
    for fid, fam in serene.FAMILIES.items():
        label = fam["label"]
        if fam.get("clip") or fam.get("vae"):
            put(f"core:{fid}", _file_option(cat, "core", f"Text encoder and VAE for {label}", "", [
                ("text_encoders", (fam.get("clip") or [None])[0]), ("vae", fam.get("vae"))]))
        fast = fam.get("fast")
        if fast:
            put(f"fast:{fid}", _file_option(cat, "fast", f"Speed LoRA for {label}",
                                            f"{fast['steps']} steps instead of {fam['steps']}.", [("loras", fast["lora"])]))
        if fam.get("control"):
            put(f"control:{fid}", *_controlnets(cat, fid, fam))
        if fam.get("reference") == "ipadapter":
            pack = _pack(cat, IPADAPTER_PACK)
            put(f"reference:{fid}", pack and _pack_option(pack))
        elif fam.get("reference_lora"):
            put(f"reference:{fid}", _file_option(cat, "reference", f"Reference LoRA for {label}", "", [("loras", fam["reference_lora"])]))
    return out


def _state(key, option, on_disk, running, info, kind):
    files = [{"name": f.get("name") or os.path.basename(f["filename"]), "category": config.canonical_category(f["category"]),
              "filename": f["filename"], "size": int(f.get("size") or 0), "installed": _key(f["category"], f["filename"]) in on_disk,
              "downloading": _key(f["category"], f["filename"]) in running} for f, _ in option["files"]]
    nodes = [{"id": n["id"], "title": n.get("title") or n["id"],
              "installed": manager.is_installed(n["id"], n.get("repository", "")) if kind else None} for n in option["nodes"]]
    missing = [f for f in files if not f["installed"]]
    classes = NODES.get(key.split(":")[0], ())
    return {"id": option["id"], "title": option["title"], "note": option["note"], "files": files, "nodes": nodes,
            "bytes": sum(f["size"] for f in missing), "downloading": any(f["downloading"] for f in missing),
            "installed": not missing and all(n["installed"] for n in nodes),
            # its node packs are on disk, and ComfyUI (answering) doesn't know their nodes yet
            "restart": bool(nodes) and all(n["installed"] for n in nodes) and bool(info) and any(c not in info for c in classes)}


def overview(store, downloads, info=None):
    """Every tool with the state of its options: what is on disk, downloading, and waiting for a restart."""
    cat = catalog.current(store)
    on_disk = {_key(c, n) for c, n in catalog.disk_index()}
    running = {_key(t["category"], t["filename"]) for t in downloads.snapshot() if t["status"] in ACTIVE}
    kind = manager.flavor() if info else None  # (no node list: ComfyUI is starting, and so is its Manager)
    status = manager.queue_status() if kind else None
    # (a queue nobody started is not at work: Install is offered, and starts it)
    busy = bool(kind) and catalog.manager_busy(status) and not manager.queue_stalled(status)
    if kind:
        manager.forget_installed()  # asked while something installs: the list of packs on disk is read anew
    tools = {key: {"options": [_state(key, o, on_disk, running, info or {}, kind) for o in options]}
             for key, options in specs(cat).items()}
    where = config.MODELS_DIR if config.MODELS_DIR.exists() else config.WORKSPACE
    return {"tools": tools, "nodes_busy": busy, "manager": bool(kind),
            "disk_free": shutil.disk_usage(where).free if where.exists() else None}


def install(store, downloads, key, option_id):
    """Queue an option's files that aren't on disk and install its node packs."""
    cat = catalog.current(store)
    option = next((o for o in specs(cat).get(str(key), []) if o["id"] == option_id), None)
    if not option:
        raise FileNotFoundError(f"Nothing to install for {key}: {option_id}")
    on_disk = {_key(c, n) for c, n in catalog.disk_index()}
    tasks, errors = [], []
    for f, pack in option["files"]:
        if _key(f["category"], f["filename"]) in on_disk:
            continue
        try:
            tasks.append(downloads.add(catalog.download_spec(f, pack)))
        except Exception as exc:
            errors.append({"filename": f.get("filename"), "error": str(exc)})
    ids = [n["id"] for n in option["nodes"]]
    results = catalog.install_nodes(cat, ids) if ids else {}
    if ids and not any(v == "queued" for v in results.values()) and manager.queue_stalled(manager.queue_status()):
        problem = manager.start_queue()  # queued before and never started: nothing new to queue, only to start
        if problem:
            errors.append({"filename": "node packs", "error": problem})
    errors += [{"filename": pid, "error": v} for pid, v in results.items() if v not in ("queued", "installed", "already installed")]
    return {"tasks": tasks, "errors": errors, "node_packs": results,
            "restart_needed": any(v in ("queued", "installed") for v in results.values())}
