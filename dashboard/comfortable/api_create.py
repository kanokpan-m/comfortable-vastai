"""Routes of the Create screen (create.py): starter forms, runs, uploads from the phone, job results."""
from aiohttp import web

from . import create, serene
from .api import _body, ok

routes = web.RouteTableDef()


@routes.get("/api/create")
async def create_list(request):
    return ok({"workflows": create.available()})


@routes.post("/api/create/upload")
async def create_upload(request):
    reader = await request.multipart()
    field = await reader.next()
    while field is not None and field.name != "file":
        field = await reader.next()
    if field is None:
        raise ValueError("Send the file as multipart field 'file'")
    return ok(await create.upload(field))


@routes.get("/api/create/jobs")
async def create_jobs(request):
    ids = [i for i in (request.query.get("ids") or "").split(",") if i][:50]
    fed = set(serene.feeding(ids))  # a big Serene press's jobs still being fed to ComfyUI: queued, as far as anyone waits
    asked = await create.jobs([i for i in ids if i not in fed]) if len(fed) < len(ids) else []
    return ok({"jobs": asked + [{"id": i, "state": "queued"} for i in ids if i in fed]})


@routes.get("/api/create/view")
async def create_view(request):
    kind, body = await create.view(dict(request.query))
    return web.Response(body=body, content_type=kind.split(";")[0], headers={"Cache-Control": "private, max-age=3600"})


@routes.post("/api/create/cancel")
async def create_cancel(request):
    """{"prompt_id": id} or {"prompt_ids": [ids]} (Serene's Stop all: one look at the queue for every job)."""
    b = await _body(request)
    ids = [str(p) for p in b["prompt_ids"] if p][:20000] if isinstance(b.get("prompt_ids"), list) else [str(b.get("prompt_id") or "")]
    gone = serene.unfeed(ids)  # not in ComfyUI yet: just never fed to it
    left = [i for i in ids if i and i not in gone]
    if left:
        await create.cancel(left if isinstance(b.get("prompt_ids"), list) else left[0])
    return ok({"cancelled": b.get("prompt_ids") if isinstance(b.get("prompt_ids"), list) else b.get("prompt_id")})


@routes.get("/api/create/{id}")
async def create_form(request):
    return ok(create.form(request.match_info["id"], await create.object_info()))


@routes.post("/api/create/{id}/run")
async def create_run(request):
    b = await _body(request)
    return ok(await create.run(request.match_info["id"], b.get("values") or {}, b.get("loras") or [],
                               b.get("count") or 1, bool(b.get("fixed_seed"))))
