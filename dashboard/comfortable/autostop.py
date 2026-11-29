"""Stop the instance after it has been idle for a while (off unless set in Settings).

Idle means: ComfyUI not running anything, empty queue, no active downloads, no
backup or benchmark in progress, no training run (a paused one or one still installing
sd-scripts included), no upload coming in to the dashboard (a training bundle, pictures),
no file transfer over SSH (scp, sftp, rsync, rclone, wget, curl, aria2c, the Hugging Face
CLI), and GPU load under 10%. An upload or an SCP copy keeps the GPU idle, so before
these were counted an instance could stop halfway through receiving a training bundle
(2026-11-27, a 242 MB bundle over a slow line). Pictures going out count too: the hub on the
PC copies the gallery file by file over plain GETs, and a 3.5 GB turbo run took longer than the
idle limit, so the instance stopped halfway through the copy (2026-11-29). Five minutes before
stopping it warns everywhere (dashboard banner, ComfyUI toast via the extension,
Discord) and "Keep running" postpones it. If output backup is configured it
backs up first. Stopping uses Vast's API with the instance's own key, so the
disk (models, outputs) is kept and the instance can be started again later.
"""
import asyncio
import os
import time

import aiohttp
from aiohttp import web

from . import backup, bench, config, notify, system
from .events import bus
from .util import log

WARN_BEFORE = 5 * 60
_state = {"idle_since": time.time(), "warned": False, "stopping": False, "snoozed_until": 0.0, "busy": []}
_uploads = {"open": 0}
_sends = {"open": 0, "last": 0.0}
# The gallery's file and zip routes: the hub and the browser copy outputs through them. A FileResponse
# is still sending after the handler returns, and the hub asks for one file after another, so a send
# keeps the instance busy for SEND_GRACE seconds after its handler ends.
SENDS = ("/api/gallery/file", "/api/gallery/zip", "/api/serene/turbo/zip")
SEND_GRACE = 120
# Programs that move files in or out: while one runs, someone is filling or emptying the disk.
TRANSFERS = {"scp", "sftp-server", "rsync", "rclone", "wget", "curl", "aria2c", "hf", "huggingface-cli", "git-lfs"}
UPLOAD_METHODS = {"POST", "PUT", "PATCH"}


@web.middleware
async def track_uploads(request, handler):
    """Counts requests whose body is still arriving or being stored (a training bundle,
    pictures): from the moment the handler starts until it answers. Also notes gallery
    files going out (see SENDS)."""
    big = request.method in UPLOAD_METHODS and (request.content_length is None or request.content_length > 1 << 20)
    send = request.method in ("GET", "POST") and request.path in SENDS  # the gallery's zip is a form POST
    if big:
        _uploads["open"] += 1
    if send:
        _sends["open"] += 1
    try:
        return await handler(request)
    finally:
        if big:
            _uploads["open"] -= 1
        if send:
            _sends["open"] -= 1
            _sends["last"] = time.time()


def transfers(proc="/proc"):
    """Names of the file-transfer programs running now (an empty list off Linux)."""
    found = []
    try:
        pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return found
    for pid in pids:
        try:
            with open(os.path.join(proc, pid, "comm"), encoding="utf-8", errors="replace") as f:
                name = f.read().strip()
        except OSError:
            continue
        if name in TRANSFERS:
            found.append(name)
    return sorted(set(found))


def training():
    """True while a training run is queued or running (paused, installing or merging too)."""
    try:
        from . import trainer
        return any(r.get("state") in ("queued", "running") for r in trainer._load_runs())
    except Exception:
        return False


async def refresh_training():
    """Bring the training runs up to date (trainer.runs finishes ended runs and publishes their LoRAs).
    Without this a run's record says "running" until someone opens the Train screen, so a finished run would
    keep the instance busy for ever (2026-11-27: an hour of idle GPU after the Krixi run)."""
    try:
        from . import trainer
        await trainer.runs()
    except Exception:
        pass


def snooze(store, minutes=None):
    _state["idle_since"] = time.time()
    _state["warned"] = False
    if minutes:
        _state["snoozed_until"] = time.time() + minutes * 60
    bus.publish("autostop", status(store))


def status(store):
    minutes = int((store.setting("auto_stop_minutes") if store else 0) or 0)
    idle = time.time() - _state["idle_since"]
    return {"enabled": minutes > 0, "minutes": minutes, "idle_seconds": int(idle),
            "stops_in": int(minutes * 60 - idle) if minutes else None, "warned": _state["warned"],
            "stopping": _state["stopping"], "available": bool(config.VAST_CONTAINER_ID and config.VAST_API_KEY),
            "busy": list(_state["busy"])}


def busy_reasons(snap, downloads, proc="/proc"):
    """What keeps the instance working now; empty when it is idle."""
    comfy = snap.get("comfy") or {}
    gpu = (snap.get("gpus") or [{}])[0]
    why = []
    if comfy.get("running") or comfy.get("queue_remaining"):
        why.append("ComfyUI")
    if downloads.running or any(t["status"] in ("queued", "starting", "downloading", "verifying") for t in downloads.tasks.values()):
        why.append("downloads")
    if backup._state["running"]:
        why.append("backup")
    if bench._state["running"]:
        why.append("benchmark")
    if training():
        why.append("training")
    from . import turbo  # here: turbo stops the instance through this module
    if turbo.active():
        why.append("turbo")
    if _uploads["open"] > 0:
        why.append("upload")
    if _sends["open"] > 0 or time.time() - _sends["last"] < SEND_GRACE:
        why.append("copying outputs")
    moving = transfers(proc)
    if moving:
        why.append("transfer: " + ", ".join(moving))
    if (gpu.get("util") or 0) >= 10:
        why.append("GPU")
    return why


def _busy(snap, downloads):
    why = busy_reasons(snap, downloads)
    _state["busy"] = why
    return bool(why)


async def stop_instance():
    if not (config.VAST_CONTAINER_ID and config.VAST_API_KEY):
        raise RuntimeError("Not running on a Vast instance (no CONTAINER_ID / CONTAINER_API_KEY)")
    cid = config.VAST_CONTAINER_ID.removeprefix("C.")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as s:
        async with s.put(f"https://console.vast.ai/api/v0/instances/{cid}/", json={"state": "stopped"},
                         headers={"Authorization": f"Bearer {config.VAST_API_KEY}"}) as r:
            body = await r.text()
            if r.status >= 300:
                raise RuntimeError(f"Vast API refused to stop the instance ({r.status}): {body[:200]}")


async def loop(store, downloads, interval=20):
    while True:
        await asyncio.sleep(interval)
        try:
            minutes = int(store.setting("auto_stop_minutes") or 0)
            snap = await system.snapshot()
            await refresh_training()
            if not minutes or _busy(snap, downloads) or time.time() < _state["snoozed_until"]:
                if _state["warned"]:
                    bus.publish("autostop", status(store))
                _state.update(idle_since=time.time(), warned=False)
                continue
            idle = time.time() - _state["idle_since"]
            left = minutes * 60 - idle
            if left <= WARN_BEFORE and not _state["warned"]:
                _state["warned"] = True
                bus.publish("autostop", status(store))
                await notify.discord(store.setting("discord_webhook"), "⏸️ Instance idle",
                                     f"Stopping in about {max(1, int(left // 60))} min unless something runs. Open Comfortable and press \"Keep running\" to postpone.",
                                     color=0xFD9903)
            if left <= 0 and not _state["stopping"]:
                _state["stopping"] = True
                bus.publish("autostop", status(store))
                if store.setting("backup_repo") and store.setting("hf_token"):
                    try:
                        await asyncio.to_thread(backup.run, store, "auto-stop")
                    except Exception as exc:
                        log.warning("Backup before auto-stop failed: %s", exc)
                await notify.discord(store.setting("discord_webhook"), "⏹️ Instance stopped",
                                     f"Idle for {minutes} min. Models and outputs are kept on the disk; start it again from the Vast console.",
                                     color=0x8A8A8A)
                log.info("Auto-stop: idle for %d min, stopping instance", minutes)
                await stop_instance()
        except Exception as exc:
            _state["stopping"] = False
            log.warning("Auto-stop check failed: %s", exc)
