"""Instance settings that make image generation fast (measured in the cosketch project, 2026-11):

  * CPU threads capped at the container's quota. PyTorch starts a thread per host core (255 on some
    hosts) inside a container allowed 6-18 CPUs; the kernel then throttles ComfyUI and a 1 s picture
    takes 6 s. lib/boost.sh sets this at boot; this module can set it on a running instance.
  * --highvram: ComfyUI keeps the models on the GPU with their LoRAs merged instead of staging them
    again for every job (about 0.3-0.6 s a picture with a speed LoRA). Opt-in: models larger than the
    GPU's memory (the big video ones) need it off.

Both live in /workspace/.env, which ComfyUI's launcher reads when it starts: the lines written here end
in "# comfortable-simple" and come after the boot tuner's, so they win. The choice is also kept as a
marker file so lib/boost.sh applies it again when the instance boots.
"""
import os
import shlex

from . import config, create

DOTENV = config.WORKSPACE / ".env"
MARKER = config.DATA_DIR / "highvram"
TAG = "# comfortable-simple"
VRAM_FLAGS = {"--highvram", "--gpu-only", "--normalvram", "--lowvram", "--novram"}


def cpu_quota():
    """CPUs the container may use (None: no limit below the host's cores)."""
    try:
        quota, period = open("/sys/fs/cgroup/cpu.max").read().split()[:2]
        cpus = None if quota == "max" else int(quota) / int(period)
    except (OSError, ValueError):
        try:
            quota = int(open("/sys/fs/cgroup/cpu/cpu.cfs_quota_us").read())
            cpus = quota / int(open("/sys/fs/cgroup/cpu/cpu.cfs_period_us").read()) if quota > 0 else None
        except (OSError, ValueError):
            cpus = None
    return cpus if cpus and cpus < (os.cpu_count() or 1) else None


def _lines():
    try:
        return DOTENV.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []


def _value(lines, name):
    """The last assignment of `name` in the .env (the one that counts when it is sourced)."""
    found = None
    for line in lines:
        try:
            words = shlex.split(line, comments=True)
        except ValueError:
            continue
        for w in words:
            if w.startswith(f"{name}="):
                found = w[len(name) + 1:]
    return found


async def _running_args():
    try:
        _, stats = await create.comfy("GET", "/system_stats", timeout=5)
        argv = ((stats or {}).get("system") or {}).get("argv") or []
        return [a for a in argv[1:]]
    except Exception:
        return None


async def status():
    lines = _lines()
    args = _value(lines, "COMFYUI_ARGS")
    running = await _running_args()
    quota = cpu_quota()
    return {"highvram": "--highvram" in shlex.split(args or ""), "highvram_running": bool(running and "--highvram" in running),
            "threads": _value(lines, "OMP_NUM_THREADS"), "cpu_quota": quota and round(quota, 1), "host_cores": os.cpu_count(),
            "throttled": bool(quota) and not _value(lines, "OMP_NUM_THREADS"), "args": args, "comfy": running is not None}


def rewrite(lines, base_args, highvram, quota):
    """The .env's lines with ours replaced: ComfyUI's arguments with or without --highvram, and the thread cap."""
    out = [l for l in lines if not l.rstrip().endswith(TAG)]
    if highvram:
        args = [a for a in shlex.split(base_args or "") if a not in VRAM_FLAGS] + ["--highvram"]
        out.append(f"COMFYUI_ARGS={shlex.quote(' '.join(args))} {TAG}")  # quoted: a bare space would end the assignment
    if quota:
        n = max(1, int(quota))
        out += [f"OMP_NUM_THREADS={n} {TAG}", f"MKL_NUM_THREADS={n} {TAG}"]
    return out


async def apply(highvram):
    lines = _lines()
    kept = [l for l in lines if not l.rstrip().endswith(TAG)]
    base = _value(kept, "COMFYUI_ARGS")
    if base is None and highvram:
        running = await _running_args()
        if not running:
            raise ValueError("ComfyUI isn't answering, so its start-up arguments can't be read: try again in a moment")
        base = " ".join(shlex.quote(a) for a in running)
    DOTENV.parent.mkdir(parents=True, exist_ok=True)
    DOTENV.write_text("\n".join(rewrite(lines, base, highvram, cpu_quota())) + "\n", encoding="utf-8")
    if highvram:
        MARKER.parent.mkdir(parents=True, exist_ok=True)
        MARKER.write_text("1", encoding="utf-8")
    else:
        MARKER.unlink(missing_ok=True)
    return await status()
