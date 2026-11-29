"""Comfortable inside ComfyUI.

Adds a "Comfortable" sidebar tab (the full Comfortable dashboard) and checks every
workflow you open for missing models, node packs and misplaced files.

The dashboard runs as its own service on 127.0.0.1:17890. This extension
serves it through ComfyUI's own server under /comfortable/, so it is on the same
address as ComfyUI (no second login) and the two can talk to each other.

For jobs the dashboard queues, a batch's preview shows every picture of it (batch_preview.py).
"""
import os

import aiohttp
from aiohttp import web
from server import PromptServer

from . import batch_preview

WEB_DIRECTORY = "./web"
batch_preview.install()
NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}

UPSTREAM = (os.environ.get("COMFORTABLE_DASHBOARD_URL") or "http://127.0.0.1:17890").rstrip("/")
HOP_HEADERS = {"connection", "keep-alive", "transfer-encoding", "content-length", "content-encoding", "host", "upgrade"}
_session = None


async def _client():
    global _session
    if _session is None or _session.closed:
        _session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, sock_connect=10), auto_decompress=False)
    return _session


@PromptServer.instance.routes.route("*", "/comfortable")
async def comfortable_root(request):
    raise web.HTTPFound("/comfortable/")


@PromptServer.instance.routes.route("*", "/comfortable/{tail:.*}")
async def comfortable_proxy(request):
    """Stream any request to the dashboard and its response back (works for Server-Sent Events)."""
    tail = request.match_info["tail"]
    url = f"{UPSTREAM}/{tail}"
    if request.query_string:
        url += f"?{request.query_string}"
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP_HEADERS}
    session = await _client()
    try:
        async with session.request(request.method, url, headers=headers, data=await request.read(), allow_redirects=False) as up:
            resp = web.StreamResponse(status=up.status, headers={k: v for k, v in up.headers.items() if k.lower() not in HOP_HEADERS})
            if up.headers.get("Content-Encoding"):
                resp.headers["Content-Encoding"] = up.headers["Content-Encoding"]
            await resp.prepare(request)
            async for chunk in up.content.iter_any():
                await resp.write(chunk)
            await resp.write_eof()
            return resp
    except aiohttp.ClientConnectorError:
        return web.Response(status=502, text="Comfortable dashboard is not running (supervisorctl status comfortable)")
    except (ConnectionResetError, aiohttp.ClientPayloadError):
        return web.Response(status=499)
