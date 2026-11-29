"""Routes of the Serene screen (serene.py) and the LoRA trainer (trainer.py, kohya.py, bundles.py). Uploads,
job states, cancel and file views are the Create screen's (/api/create/upload, /jobs, /cancel, /view)."""
import asyncio

from aiohttp import web

from . import bundles, create, gallery, picture_settings, prompt_tags, serene, speedup, system, trainer, turbo
from .api import _body, file_response, ok

routes = web.RouteTableDef()


async def _info():
    try:
        return await create.object_info()
    except Exception:
        return {}  # ComfyUI still starting: the screen draws, Generate says why it can't run yet


@routes.get("/api/serene")
async def serene_options(request):
    library = request.app["store"].all("library") if "store" in request.app else []
    return ok(serene.options(await _info(), library))


@routes.post("/api/serene/run")
async def serene_run(request):
    return ok(await serene.run(await _body(request)))


@routes.post("/api/serene/reuse")
async def serene_reuse(request):
    """A result back into ComfyUI's input folder (start picture, edit, upscale, reference): {view}."""
    return ok(await serene.reuse((await _body(request)).get("view")))


@routes.post("/api/serene/graph")
async def serene_graph(request):
    """The ComfyUI prompt a request would run, without running it (to open or debug in ComfyUI)."""
    graph, used = serene.build(await _body(request))
    return ok({"prompt": graph, **used})


@routes.get("/api/serene/preview")
async def serene_preview(request):
    """The sampler's latest preview: ?prompt_id= answers 404 unless it is of that job. Headers say whose it is
    (X-Preview-Prompt, X-Preview-Node) and, for a batch laid out as one grid, X-Preview-Grid: count,cols,rows."""
    p = system.preview
    want = request.query.get("prompt_id")
    if not p["data"] or (want and p["prompt_id"] != want):
        raise web.HTTPNotFound()
    headers = {"Cache-Control": "no-store", "X-Preview-Prompt": p["prompt_id"] or "", "X-Preview-Node": p["node"] or ""}
    if p["grid"]:
        headers["X-Preview-Grid"] = f"{p['grid']['count']},{p['grid']['cols']},{p['grid']['rows']}"
    return web.Response(body=p["data"], content_type=p["type"], headers=headers)


@routes.get("/api/serene/tags")
async def serene_tags(request):
    """The Danbooru tag list for the prompt box's autocomplete (CSV: tag, category, posts, aliases)."""
    path = await prompt_tags.danbooru_file()
    resp = web.Response(body=path.read_bytes(), content_type="text/csv", charset="utf-8",
                        headers={"Cache-Control": "max-age=86400"})
    resp.enable_compression()  # 3.5 MB of CSV is about 1.2 MB gzipped
    return resp


@routes.get("/api/serene/lora-tags")
async def serene_lora_tags(request):
    """The tags a LoRA was trained with, from its file: ?name=<file under models/loras>."""
    return ok(prompt_tags.lora_tags(request.query.get("name", "")))


@routes.get("/api/serene/turbo")
async def serene_turbo(request):
    return ok(turbo.status())


@routes.post("/api/serene/turbo/start")
async def serene_turbo_start(request):
    """{req: a Serene request, minutes, max_pictures (0: no limit), after: keep|stop|destroy, highvram}"""
    b = await _body(request)
    return ok(await turbo.start(b.get("req") or {}, b.get("minutes", 60), b.get("max_pictures", 0),
                                b.get("after", "keep"), b.get("highvram", True)))


@routes.post("/api/serene/turbo/stop")
async def serene_turbo_stop(request):
    return ok(await turbo.stop())


@routes.get("/api/serene/turbo/zip")
async def serene_turbo_zip(request):
    """Download now: every picture of turbo run ?run= made so far, as one zip streamed to the browser; with
    ?since=<the instance's time from the turbo status>, only those made after it."""
    q = request.query
    paths = await asyncio.to_thread(turbo.files, q.get("run", ""), float(q.get("since") or 0))
    if not paths:
        raise ValueError("No new pictures in this run yet" if q.get("since") else "No pictures in this run yet")
    name = f"turbo-{q['run']}{'-new' if q.get('since') else ''}.zip"
    return await gallery.zip_response(request, paths, name=name)


@routes.post("/api/serene/settings")
async def serene_settings(request):
    """Settings a picture was made with, as Serene's form: a multipart field 'file' (a picture from this device)
    or JSON {"path": a gallery path} / {"view": a result}. Reads Serene's own stamp, ComfyUI's graph or
    A1111/Forge/Civitai parameters and matches the model and LoRAs to what is installed."""
    library = request.app["store"].all("library") if "store" in request.app else []
    if request.content_type.startswith("multipart/"):
        reader = await request.multipart()
        field = await reader.next()
        while field is not None and field.name != "file":
            field = await reader.next()
        if field is None:
            raise ValueError("Send the picture as a multipart field named 'file'")
        data, name = bytes(await field.read()), field.filename or ""
        if len(data) > 64 << 20:
            raise ValueError("That file is too big to be a picture")
    else:
        b = await _body(request)
        if b.get("view"):
            _, data = await create.view(b["view"])
            name = str(b["view"].get("filename") or "")
        else:
            path = gallery.file_path(str(b.get("path") or ""))
            data, name = await asyncio.to_thread(path.read_bytes), path.name
    return ok(await asyncio.to_thread(picture_settings.read, data, name, serene._installed(), library))


@routes.post("/api/serene/turbo/hub")
async def serene_turbo_hub(request):
    """The hub on the PC calling in: {dir, copied}. Answers with the run's state."""
    return ok(turbo.hub_ping(await _body(request)))


@routes.post("/api/serene/turbo/downloaded")
async def serene_turbo_downloaded(request):
    """The hub has every picture of run `run`: {run, count}."""
    return ok(turbo.downloaded(await _body(request)))


@routes.get("/api/serene/speed")
async def serene_speed(request):
    return ok(await speedup.status())


@routes.post("/api/serene/speed")
async def serene_speed_apply(request):
    """Writes the setting; ComfyUI picks it up at its next start (POST /api/comfy/restart)."""
    return ok(await speedup.apply(bool((await _body(request)).get("highvram"))))


# ---- LoRA trainer ----------------------------------------------------------------------------------------
@routes.get("/api/train")
async def train_home(request):
    return ok({"datasets": trainer.datasets(), "bundles": trainer.bundle_list(), "runs": await trainer.runs(),
               "defaults": trainer.defaults()})


async def _receive(request, dest, limit):
    """The request's archive streamed to `dest`, never held in memory: the raw body, or a multipart field 'file'."""
    if request.content_type.startswith("multipart/"):
        reader = await request.multipart()
        field = await reader.next()
        while field is not None and field.name != "file":
            field = await reader.next()
        if field is None:
            raise ValueError("Send the archive as a multipart field named 'file' (or as the raw body)")
        read = field.read_chunk
    else:
        read = request.content.read
    size = 0
    with open(dest, "wb") as f:
        while chunk := await read(1 << 20):
            size += len(chunk)
            if size > limit:
                raise ValueError(f"The archive is larger than {limit // 1024 ** 3} GB")
            f.write(chunk)
    if not size:
        raise ValueError("The upload was empty")


@routes.get("/api/train/bundles")
async def train_bundles(request):
    return ok(trainer.bundle_list())


@routes.post("/api/train/bundles/{name}")
async def train_bundle_upload(request):
    """A training bundle (bundles.py, docs/training.md): a zip or tar with bundle.json, as the raw body or a
    multipart field 'file'. Kept byte for byte; refused with every problem listed when sd-scripts would mishandle
    it. The same content again under the same name is a no-op ("unchanged": true); other content is a 409."""
    name = trainer.slug(request.match_info["name"])
    tmp = bundles.upload_path()
    try:
        await _receive(request, tmp, bundles.MAX_ARCHIVE)
        return ok(await asyncio.to_thread(bundles.install, name, tmp))
    finally:
        tmp.unlink(missing_ok=True)


@routes.get("/api/train/bundles/{name}")
async def train_bundle(request):
    return ok(trainer.bundle_info(request.match_info["name"]))


@routes.delete("/api/train/bundles/{name}")
async def train_bundle_delete(request):
    return ok(await trainer.bundle_delete(request.match_info["name"]))


@routes.post("/api/train/datasets")
async def train_dataset_create(request):
    return ok(trainer.create_dataset((await _body(request)).get("name")))


@routes.get("/api/train/datasets/{name}")
async def train_dataset(request):
    return ok(trainer.dataset(request.match_info["name"]))


@routes.delete("/api/train/datasets/{name}")
async def train_dataset_delete(request):
    return ok(trainer.delete_dataset(request.match_info["name"]))


@routes.post("/api/train/datasets/{name}/pictures")
async def train_pictures_add(request):
    """Multipart: any number of 'file' fields, optional 'resolution' and 'caption' fields before them."""
    reader = await request.multipart()
    files, resolution, caption = [], 1024, ""
    while (field := await reader.next()) is not None:
        if field.name == "file":
            files.append((field.filename or "picture", bytes(await field.read())))
        elif field.name == "resolution":
            resolution = int((await field.text()) or 1024)
        elif field.name == "caption":
            caption = await field.text()
    if not files:
        raise ValueError("Send the pictures as multipart fields named 'file'")
    return ok(await trainer.add_pictures(request.match_info["name"], files, resolution, caption))


@routes.put("/api/train/datasets/{name}/caption")
async def train_caption(request):
    b = await _body(request)
    if b.get("all"):
        return ok(trainer.caption_all(request.match_info["name"], b.get("caption"), b.get("mode") or "prefix"))
    return ok(trainer.set_caption(request.match_info["name"], b.get("file"), b.get("caption")))


@routes.post("/api/train/datasets/{name}/delete")
async def train_picture_delete(request):
    return ok(trainer.delete_picture(request.match_info["name"], (await _body(request)).get("file")))


@routes.post("/api/train/run")
async def train_run(request):
    return ok(await trainer.start(await _body(request)))


@routes.post("/api/train/graph")
async def train_graph(request):
    graph, used = trainer.build(await _body(request), await _info())
    return ok({"prompt": graph, **used})


@routes.post("/api/train/runs/{id}/cancel")
async def train_cancel(request):
    """Kill the run now, saving nothing (an sd-scripts run saves its current weights with the stop command)."""
    return ok(await trainer.cancel(request.match_info["id"]))


@routes.post("/api/train/runs/{id}/forget")
async def train_forget(request):
    """Off the list; {"delete_files": true} also deletes the run's folder (checkpoints, samples) and log."""
    body = await _body(request) if request.can_read_body else {}
    return ok(await trainer.forget(request.match_info["id"], bool((body or {}).get("delete_files"))))


@routes.get("/api/train/runs/{id}")
async def train_run_details(request):
    """The run with sd-scripts' live status.json, its last events, command results, files and log tail."""
    await trainer.runs()  # a run that has ended is finished here too, not only on the Train screen
    return ok(await asyncio.to_thread(trainer.run_details, request.match_info["id"]))


@routes.post("/api/train/runs/{id}/command")
async def train_run_command(request):
    """Run control: {"command": "sample" | "save" | "stop" | "pause" | "resume", ...}, done after the next step."""
    return ok(trainer.run_command(request.match_info["id"], await _body(request)))


@routes.get("/api/train/runs/{id}/files/{path:.+}")
async def train_run_file(request):
    """A file of the run's folder: <name>-step00000250.safetensors, sample/<...>.png, <name>_run/loss.jsonl ..."""
    return file_response(trainer.run_file(request.match_info["id"], request.match_info["path"]))
