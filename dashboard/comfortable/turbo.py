"""Turbo: Serene's nonstop mode. One Serene request is made again and again with new seeds until a time limit
(or a number of pictures), as many pictures an hour as the GPU gives at full quality, then the instance is
kept, stopped or destroyed once the pictures are safe on the user's PC.

Pictures an hour, without changing what a picture looks like:
  * the queue never runs dry: DEPTH jobs wait behind the running one, so the GPU never waits for the next;
  * the batch size is measured on this GPU: a warm-up job, then two jobs each of batches of 1, 2, 4 (and 8
    while it keeps getting faster and fits), timed from ComfyUI's own start and end of each job (the faster
    of the two: a new batch shape can be slow once); the fastest per picture wins;
  * models stay on the GPU (--highvram, speedup.py; ComfyUI restarts once if it was off);
  * no previews (preview_method none): no decode of the latent at every step;
  * the graph is Serene's, the same node ids every job, so ComfyUI reuses the loaded model and the encoded
    prompt; only the seed changes (and the prompt, where {a|b|c} picks one at random per job).

After the run, Stop and Destroy wait for the Comfortable hub on the PC (tools/comfortable_hub.py) to copy
every picture of the run (it calls in at /api/serene/turbo/hub and reports at /downloaded). Stop then stops
the instance with its own key; Destroy is done by the hub, which has the user's Vast key, after it has
everything. If the hub doesn't report within WAIT_DOWNLOAD, the instance is only stopped: its disk keeps
the pictures. A destroy never happens without the hub's word.
"""
import asyncio
import random
import re
import time

from . import autostop, config, create, serene, speedup, system
from .util import log

DEPTH = 2                 # jobs queued behind the running one
TUNE = (1, 2, 4, 8, 16, 32)  # batch sizes tried, smallest first, while bigger keeps paying
TUNE_VRAM = {8: 20, 16: 40, 32: 80}  # GB of GPU memory a batch this big needs before it's tried
WAIT_DOWNLOAD = 30 * 60   # a finished run waits this long for the hub, then only stops
WAIT_DESTROY = 10 * 60    # after the hub's word, how long it has to destroy before the instance stops itself
HUB_FRESH = 90            # a hub that called in this recently is watching
ACTIVE = ("starting", "tuning", "running", "draining", "waiting_download", "destroy_ready")
OOM = re.compile(r"out of memory|OutOfMemory|Allocation on device", re.I)

_state = {"phase": "idle"}
_hub = {"seen": 0.0, "dir": "", "copied": 0}
_task = None


def active():
    return _state.get("phase") in ACTIVE


def status():
    s = {k: v for k, v in _state.items() if k not in ("req", "inflight", "stop") and not k.startswith("_")}
    now = time.time()
    if s.get("started"):
        end = s.get("finished") or now
        s["elapsed"] = round(end - s["started"])
        s["remaining"] = max(0, round(s["ends_at"] - now)) if s["phase"] in ("tuning", "running") else 0
        hours = max((end - s["started"]) / 3600, 1e-6)
        s["per_hour"] = round(s.get("made", 0) / hours)
        if s.get("sec_per_picture"):
            s["steady_per_hour"] = round(3600 / s["sec_per_picture"])
    s["inflight"] = len(_state.get("inflight") or {})
    s["hub"] = {"watching": now - _hub["seen"] < HUB_FRESH, "seen": _hub["seen"] or None, "dir": _hub["dir"], "copied": _hub["copied"]}
    s["now"] = now  # the instance's clock, for Download now's "only the new ones" (files(since=...))
    return s


RUN_NAME = re.compile(r"^\d{8}-\d{6}$")


def files(run, since=0.0):
    """The pictures of turbo run `run` on disk, oldest first, as paths in ComfyUI's output folder; with `since`
    (the instance's time), only those written after it. Download now zips these."""
    if not RUN_NAME.match(str(run or "")):
        raise ValueError("Not a turbo run")
    root = config.OUTPUT_DIR / "turbo" / run
    if not root.is_dir():
        return []
    out = []
    for p in root.rglob("*"):
        try:
            st = p.stat()
        except OSError:
            continue
        if p.is_file() and not p.name.startswith(".") and st.st_mtime > float(since or 0):
            out.append((st.st_mtime, p.name, p.relative_to(config.OUTPUT_DIR).as_posix()))
    return [rel for _, _, rel in sorted(out)]


vary = serene.vary  # {a|b|c} -> one of them, picked anew for every job


def _note(**kw):
    _state.update(kw)


async def start(req, minutes=60, max_pictures=0, after="keep", highvram=True):
    global _task
    if active():
        raise ValueError("Turbo is already running")
    if after not in ("keep", "stop", "destroy"):
        raise ValueError("After the run: keep, stop or destroy")
    if after != "keep" and not (config.VAST_CONTAINER_ID and config.VAST_API_KEY):
        raise ValueError("Stop and Destroy only work on a Vast instance")
    minutes = max(1, min(24 * 60, int(minutes or 60)))
    max_pictures = max(0, int(max_pictures or 0))
    req = {k: v for k, v in (req or {}).items() if k not in ("runs", "replace", "count", "seed", "source")}
    graph, used = serene.build({**req, "count": 1})
    missing = serene.check_nodes(graph, await create.object_info())
    if missing:
        raise ValueError(f"This ComfyUI has no {', '.join(missing)} node")
    run = time.strftime("%Y%m%d-%H%M%S")
    now = time.time()
    _state.clear()
    _state.update(phase="starting", run=run, prefix=f"turbo/{run}", req=req, family=used["family"], steps=used["steps"],
                  minutes=minutes, max_pictures=max_pictures, after=after, highvram=bool(highvram), started=now,
                  ends_at=now + minutes * 60, made=0, failed_jobs=0, batch=None, sec_per_picture=None, tune={},
                  recent=[], inflight={}, error="", note="", downloaded=False, stop=False)
    _task = asyncio.create_task(_main())
    log.info("turbo %s: %d min%s, then %s", run, minutes, f" or {max_pictures} pictures" if max_pictures else "", after)
    return status()


async def stop():
    """Stop now: nothing new is queued, what waits is dropped, the running job ends; Stop/Destroy are skipped."""
    if not active():
        return status()
    _state["stop"] = True
    waiting = list(_state.get("inflight") or {})
    if waiting:
        try:
            _, queue = await create.comfy("GET", "/queue")
            pending = {q[1] for q in (queue or {}).get("queue_pending") or []}
            drop = [p for p in waiting if p in pending]
            if drop:
                await create.comfy("POST", "/queue", json={"delete": drop})
                for p in drop:
                    _state["inflight"].pop(p, None)
        except Exception as exc:  # ComfyUI busy: the loop drains instead
            log.warning("turbo stop: %s", exc)
    return status()


def hub_ping(body):
    _hub.update(seen=time.time(), dir=str(body.get("dir") or "")[:300], copied=int(body.get("copied") or 0))
    return status()


def downloaded(body):
    """The hub has copied `count` pictures of run `run`."""
    if body.get("run") != _state.get("run"):
        raise ValueError("Not the current turbo run")
    count = int(body.get("count") or 0)
    _hub["copied"] = count
    if _state.get("phase") == "waiting_download" and count >= _state.get("made", 0):
        _state["downloaded"] = True
    return status()


# ---- the run ---------------------------------------------------------------------------------------------------
async def _submit(batch):
    st = _state
    # each job picks its own {a|b} choices, pool tags and shape (a batch shares them); a sweep has no end here
    mods = {k: v for k, v in (st["req"].get("modifiers") or {}).items() if k in ("pools", "shapes")}
    req, what = serene.vary_one(st["req"], random, mods)
    req = {**req, "count": batch, "seed": random.randint(0, 2 ** 50)}
    graph, used = serene.build(req)
    graph["save"]["inputs"]["filename_prefix"] = f"{st['prefix']}/img"
    code, body = await create.comfy("POST", "/prompt", json={
        "prompt": graph, "client_id": create.CLIENT_ID,
        "extra_data": {"preview_method": "none", "extra_pnginfo": {"serene": serene.stamp(req, used, what)},
                       "comfortable": {"workflow": "turbo", "run": st["run"]}}})
    if code != 200 or not (body or {}).get("prompt_id"):
        raise ValueError(create._comfy_error(body))
    st["inflight"][body["prompt_id"]] = {"batch": batch, "at": time.time()}
    return body["prompt_id"]


def _timing(hist):
    """Seconds ComfyUI spent on a job, from its own messages (milliseconds)."""
    t = {m[0]: (m[1] or {}).get("timestamp") for m in (hist.get("status") or {}).get("messages") or [] if m}
    start, end = t.get("execution_start"), t.get("execution_success") or t.get("execution_error")
    return (end - start) / 1000 if start is not None and end is not None else None


async def _collect():
    """Finished jobs since the last look: [(batch, pictures, seconds or None, error)]."""
    st = _state
    if not st["inflight"]:
        return []
    _, queue = await create.comfy("GET", "/queue")
    waiting = {q[1] for q in (queue or {}).get("queue_running") or []} | {q[1] for q in (queue or {}).get("queue_pending") or []}
    done = []
    for pid in [p for p in st["inflight"] if p not in waiting]:
        _, hist = await create.comfy("GET", f"/history/{pid}")
        h = (hist or {}).get(pid)
        if not h:
            if time.time() - st["inflight"][pid]["at"] > 120:  # gone (ComfyUI restarted)
                st["inflight"].pop(pid)
                done.append((0, 0, None, "lost"))
            continue
        job = st["inflight"].pop(pid)
        err = next((m[1] for m in (h.get("status") or {}).get("messages") or [] if m and m[0] == "execution_error"), None)
        files = [f for f in create._files(h.get("outputs")) if f["type"] == "output"]
        if files:
            st["recent"] = (files + st["recent"])[:12]
        st["made"] += len(files)
        msg = err and f"{err.get('node_type')}: {str(err.get('exception_message', '')).strip()[:300]}"
        if msg:
            st["failed_jobs"] += 1
            st["error"] = msg
        done.append((job["batch"], len(files), _timing(h), msg))
    return done


async def _until_done(pid, timeout=900):
    t0 = time.time()
    while pid in _state["inflight"] and time.time() - t0 < timeout and not _state["stop"]:
        for res in await _collect():
            _state.setdefault("_results", []).append(res)
        await asyncio.sleep(1)


async def _comfy_ready(timeout=240):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            create._cache.pop("object_info", None)
            await create.object_info()
            return True
        except Exception:
            await asyncio.sleep(3)
    return False


async def _highvram():
    s = await speedup.status()
    if s.get("highvram_running"):
        return
    _note(note="Keeping models on the GPU: restarting ComfyUI (about half a minute)")
    await speedup.apply(True)
    await system.restart_comfy()
    await asyncio.sleep(5)
    if not await _comfy_ready():
        raise RuntimeError("ComfyUI didn't come back after the restart")


async def _tune():
    """Warm up, then time batch sizes; returns the fastest per picture."""
    st = _state
    _note(phase="tuning", note="Loading the model")
    pid = await _submit(1)
    await _until_done(pid)  # the first job loads the model: not timed
    gpu = (await system.gpus() or [{}])[0]
    vram_gb = (gpu.get("mem_total") or 0) / 2 ** 30
    pixels = int(st["req"].get("width") or 1024) * int(st["req"].get("height") or 1024)
    best = None
    for b in TUNE:
        if st["stop"] or time.time() > st["ends_at"]:
            break
        # 8 at up to 1.3 megapixels on 20 GB; past 8, as much more memory as the batch is bigger (an
        # out-of-memory job also ends the timing: the GPU's limit found)
        if b in TUNE_VRAM and (vram_gb < TUNE_VRAM[b] or pixels > 1.3e6 * 8 / b * (vram_gb / TUNE_VRAM[b] if b > 8 else 1)):
            break
        if st["max_pictures"] and st["made"] + 2 * b > st["max_pictures"]:
            break  # the timing batches would go past the picture limit
        _note(note=f"Timing batches of {b}")
        # Twice: the first job of a new batch size can be slow for reasons that don't last (ComfyUI's
        # --fast autotune tunes its kernels for each new shape); the faster of the two counts.
        st["_results"] = []
        pids = [await _submit(b), await _submit(b)]
        for pid in pids:
            await _until_done(pid)
        results = [r for r in st.get("_results") or [] if r[0] == b]
        bad = next((r for r in results if r[3]), None)
        if len(results) < 2 or bad:
            if bad and OOM.search(bad[3]):
                st["error"] = ""  # expected: the GPU's limit found
                st["failed_jobs"] = max(0, st["failed_jobs"] - sum(1 for r in results if r[3]))
            break
        timed = [r[2] / max(r[1], 1) for r in results if r[2] and r[1]]
        if timed:
            per = min(timed)
            st["tune"][str(b)] = round(per, 3)
            if best is None or per < best[1] * 0.97:
                best = (b, per)
            elif per > best[1] * 1.03:
                break  # bigger batches stopped paying
    b, per = best or (1, None)
    _note(batch=b, sec_per_picture=per and round(per, 3), note="")
    return b


async def _main():
    st = _state
    try:
        if st["highvram"]:
            await _highvram()
        batch = await _tune()
        _note(phase="running")
        fails = 0
        while not st["stop"]:
            for b, n, secs, err in await _collect():
                if secs and n and b == batch:  # keep the estimate current
                    per = secs / n
                    st["sec_per_picture"] = round(0.8 * (st["sec_per_picture"] or per) + 0.2 * per, 3)
                fails = fails + 1 if err else 0
            if fails >= 5:
                raise RuntimeError(f"Five jobs in a row failed: {st['error']}")
            now = time.time()
            per = st["sec_per_picture"] or 10
            queued = sum(j["batch"] for j in st["inflight"].values())
            while len(st["inflight"]) <= DEPTH:
                if st["max_pictures"] and st["made"] + queued >= st["max_pictures"]:
                    break
                if now + (queued + batch) * per > st["ends_at"] + per * batch / 2:
                    break  # would end past the time limit
                b = batch if not st["max_pictures"] else max(1, min(batch, st["max_pictures"] - st["made"] - queued))
                await _submit(b)
                queued += b
            if not st["inflight"]:
                break
            if now > st["ends_at"] or (st["max_pictures"] and st["made"] + queued >= st["max_pictures"]):
                _note(phase="draining", note="Finishing the last jobs")
            await asyncio.sleep(1)
        _note(finished=time.time(), note="")
        if st["stop"]:
            _note(phase="stopped", note="Stopped by you")
            return
        await _after()
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        log.warning("turbo %s failed: %s", st.get("run"), exc)
        _note(phase="failed", error=str(exc)[:400], finished=st.get("finished") or time.time())


async def _after():
    st = _state
    if st["after"] == "keep":
        _note(phase="done")
        return
    _note(phase="waiting_download", note="Waiting for the hub on your PC to copy every picture")
    deadline = time.time() + WAIT_DOWNLOAD
    while not st["downloaded"] and time.time() < deadline and not st["stop"]:
        await asyncio.sleep(5)
    if st["stop"]:
        _note(phase="stopped", note="Stopped by you")
        return
    if not st["downloaded"]:
        _note(note="The hub didn't report: stopping only (the pictures stay on the instance's disk)")
        await _stop_instance()
        return
    if st["after"] == "stop":
        await _stop_instance()
        return
    _note(phase="destroy_ready", note="Every picture is on your PC: the hub destroys the instance")
    deadline = time.time() + WAIT_DESTROY
    while time.time() < deadline:
        await asyncio.sleep(10)
    await _stop_instance()  # still here: the hub didn't destroy it; stop instead


async def _stop_instance():
    _note(phase="stopping_instance")
    try:
        await autostop.stop_instance()
        _note(phase="done", note="Instance stopped")
    except Exception as exc:
        _note(phase="failed", error=f"Couldn't stop the instance: {exc}"[:400])
