"""Serene's batch previews: every picture of a batch while it is made, not only the first.

ComfyUI previews a batch by its first picture (latent_preview decodes x0[:1]), so the Serene screen could
show one live picture and grey tiles for the rest. For jobs the Comfortable dashboard queued (client id
"comfortable-monitor"), this decodes every picture of the batch with the same previewer and sends them as one
grid, to the dashboard only, as a preview with metadata (binary event 4) that gives the layout:
{"comfortable_grid": {"count", "cols", "rows"}}, pictures left to right, then top to bottom. The dashboard
(system.py) keeps it and the Serene screen shows each tile its own part.

Jobs from ComfyUI's own tab are left alone, and if anything here fails, ComfyUI's own preview is used.
"""
import logging
import math
import time

DASHBOARD_CLIENT = "comfortable-monitor"  # dashboard/comfortable/create.py CLIENT_ID
GRID_SIDE = 1024      # a tile is at most this many pixels a side divided by the grid's columns or rows
MIN_INTERVAL = 0.25   # seconds between two grids of one node: the dashboard relays about three a second
_last = {"key": None, "at": 0.0}
_warned = []


def layout(count):
    """(columns, rows) of the grid for `count` pictures: as square as it gets."""
    cols = max(1, math.ceil(math.sqrt(count)))
    return cols, max(1, math.ceil(count / cols))


def _context(server):
    try:
        from comfy_execution.utils import get_executing_context
        ctx = get_executing_context()
        if ctx is not None:
            return ctx.prompt_id, ctx.node_id
    except Exception:
        pass
    return getattr(server, "last_prompt_id", None), getattr(server, "last_node_id", None)


def _grid_image(previewer, x0, side):
    from PIL import Image
    count = int(x0.shape[0])
    cols, rows = layout(count)
    tiles = [previewer.decode_latent_to_preview(x0[i:i + 1]) for i in range(count)]
    if not tiles or any(t is None for t in tiles):
        return None, cols, rows
    w, h = tiles[0].size
    scale = min(1.0, side / max(w, h))
    tw, th = max(1, round(w * scale)), max(1, round(h * scale))
    grid = Image.new("RGB", (cols * tw, rows * th))
    for i, tile in enumerate(tiles):
        if tile.size != (tw, th):
            tile = tile.resize((tw, th), Image.BILINEAR)
        grid.paste(tile.convert("RGB"), ((i % cols) * tw, (i // cols) * th))
    return grid, cols, rows


def _handle(previewer, x0, latent_preview):
    """True when this step's preview is taken care of (sent as a grid, or skipped to keep the pace)."""
    from server import PromptServer
    server = PromptServer.instance
    if getattr(server, "client_id", None) != DASHBOARD_CLIENT or getattr(x0, "ndim", 0) != 4 or x0.shape[0] < 2:
        return False
    if not hasattr(server, "send_image_with_metadata"):
        return False  # a ComfyUI from before previews with metadata
    prompt_id, node_id = _context(server)
    now = time.monotonic()
    if _last["key"] == (prompt_id, node_id) and now - _last["at"] < MIN_INTERVAL:
        return True
    cols, rows = layout(int(x0.shape[0]))
    side = max(64, min(int(getattr(latent_preview, "MAX_PREVIEW_RESOLUTION", 512) or 512), GRID_SIDE // max(cols, rows)))
    grid, cols, rows = _grid_image(previewer, x0, side)
    if grid is None:
        return False
    meta = {"prompt_id": prompt_id, "node_id": node_id, "display_node_id": node_id,
            "comfortable_grid": {"count": int(x0.shape[0]), "cols": cols, "rows": rows}}
    try:
        from protocol import BinaryEventTypes
        event = BinaryEventTypes.PREVIEW_IMAGE_WITH_METADATA
    except Exception:
        event = 4
    server.send_sync(event, (("JPEG", grid, None), meta), DASHBOARD_CLIENT)
    _last.update(key=(prompt_id, node_id), at=now)
    return True


def install():
    """Wraps ComfyUI's previewer once; returns whether batch previews are on."""
    try:
        import latent_preview
    except Exception as exc:  # not inside ComfyUI
        logging.info("[Comfortable] batch previews off: %s", exc)
        return False
    base = latent_preview.LatentPreviewer
    if getattr(base.decode_latent_to_preview_image, "_comfortable", False):
        return True
    original = base.decode_latent_to_preview_image

    def decode_latent_to_preview_image(self, preview_format, x0):
        try:
            if _handle(self, x0, latent_preview):
                return None  # sent (or skipped): ComfyUI sends nothing more for this step
        except Exception as exc:
            if not _warned:
                _warned.append(1)
                logging.warning("[Comfortable] batch preview failed, ComfyUI's own is used: %s", exc)
        return original(self, preview_format, x0)

    decode_latent_to_preview_image._comfortable = True
    base.decode_latent_to_preview_image = decode_latent_to_preview_image
    return True
