# Speed boost: installs SageAttention if asked, then benchmarks every attention
# backend on this GPU (lib/tune.py) and writes the fastest working ComfyUI flags
# to ${WORKSPACE}/.env, which the image's ComfyUI launcher sources after
# /etc/environment. A backend is only chosen after it runs and matches PyTorch's
# output on this GPU, so a broken install never stops ComfyUI from starting.
# Sourced by lib/main.sh.
#
# Template env:
#   SAGE_ATTENTION=0|1|2  2: SageAttention 2 (prebuilt wheel from this repo's
#                         releases, else ~3-5 min source build); 1: SageAttention 1
#   COMFORTABLE_TUNE=1|0         0: leave COMFYUI_ARGS exactly as the template sets it
#   COMFORTABLE_ATTENTION=auto   or sage | ck | xformers | pytorch to force a backend
#   COMFY_FAST=0|1|all    1: the --fast features this GPU supports; all: every one
#   COMFORTABLE_HIGHVRAM=1       keep models on the GPU between jobs (faster pictures; not for models
#                         bigger than the GPU's memory). Also switched on from the Serene screen.

COMFY_DOTENV="${WORKSPACE:-/workspace}/.env"
BOOST_SUMMARY="off"
. "$COMFORTABLE_DIR/lib/sage.sh"

if [[ ! -x "$COMFY_PY" ]]; then
  log "WARN: $COMFY_PY is missing; skipping speed boost"
  return 0
fi

if [[ "${SAGE_ATTENTION:-0}" =~ ^[12]$ ]] && ! install_sage "$SAGE_ATTENTION"; then
  log "WARN: SageAttention failed to install or failed its GPU test"
  send_discord "⚠️ SageAttention Skipped" "SageAttention failed to install or failed its GPU test. The auto-tuner will pick another backend." 15105570
fi

sed -i -e '/# comfortable-boost$/d' -e '/# comfortable-simple$/d' "$COMFY_DOTENV" 2>/dev/null || true

# PyTorch starts one CPU thread per host core; a container allowed fewer CPUs than that gets
# throttled by the kernel and every job slows down several times over (measured: 6.2 s -> 1.5 s a
# picture on a 255-core host with a 17.5-CPU quota). Cap the threads at the quota.
cpu_quota=""
if read -r q p _ < /sys/fs/cgroup/cpu.max 2>/dev/null && [[ "$q" =~ ^[0-9]+$ && "$p" =~ ^[0-9]+$ ]]; then
  cpu_quota=$(( q / p ))
elif q="$(cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us 2>/dev/null)" && p="$(cat /sys/fs/cgroup/cpu/cpu.cfs_period_us 2>/dev/null)" \
     && [[ "$q" =~ ^[0-9]+$ && "$p" =~ ^[0-9]+$ ]]; then
  cpu_quota=$(( q / p ))
fi
if [[ -n "$cpu_quota" && "$cpu_quota" -ge 1 && "$cpu_quota" -lt "$(nproc --all 2>/dev/null || echo 0)" ]]; then
  touch "$COMFY_DOTENV"
  printf 'OMP_NUM_THREADS=%s # comfortable-boost\nMKL_NUM_THREADS=%s # comfortable-boost\n' "$cpu_quota" "$cpu_quota" >> "$COMFY_DOTENV"
  log "CPU threads capped at the container's quota: $cpu_quota"
fi
if [[ "${COMFORTABLE_TUNE:-1}" == 0 ]]; then
  log "COMFORTABLE_TUNE=0: leaving COMFYUI_ARGS as set by the template"
  return 0
fi

base_args="${COMFYUI_ARGS:---disable-auto-launch --port 18188 --enable-cors-header}"
if tune_json="$(timeout 600 "$COMFY_PY" "$COMFORTABLE_DIR/lib/tune.py" --base-args "$base_args" \
      --attention "${COMFORTABLE_ATTENTION:-auto}" --fast "${COMFY_FAST:-0}" | tail -1)" \
   && comfy_args="$("$COMFY_PY" -c 'import json, sys; print(json.loads(sys.argv[1])["args"])' "$tune_json")"; then
  BOOST_SUMMARY="$("$COMFY_PY" -c 'import json, sys; print(json.loads(sys.argv[1])["summary"])' "$tune_json")"
  # Serene's "keep models on the GPU" (dashboard/comfortable/speedup.py), chosen on an earlier boot or by the template.
  if [[ "${COMFORTABLE_HIGHVRAM:-0}" == 1 || -f "${WORKSPACE:-/workspace}/.comfortable/highvram" ]] && [[ " $comfy_args " != *" --highvram "* ]]; then
    comfy_args="$comfy_args --highvram"
    BOOST_SUMMARY="$BOOST_SUMMARY, models kept on the GPU"
  fi
  touch "$COMFY_DOTENV"
  printf 'COMFYUI_ARGS=%q # comfortable-boost\n' "$comfy_args" >> "$COMFY_DOTENV"
  log "Speed boost: $BOOST_SUMMARY"
  log "COMFYUI_ARGS=$comfy_args"
else
  log "WARN: auto-tune failed; ComfyUI keeps the template's COMFYUI_ARGS"
  BOOST_SUMMARY="auto-tune failed"
fi

# The ComfyUI launcher reads COMFYUI_ARGS when it starts, and on first boot it
# has already started (and is waiting for /.provisioning to go away) before we
# get here. Restart it so it re-reads the env; if provisioning is still running
# it simply goes back to waiting.
if command -v supervisorctl >/dev/null 2>&1; then
  supervisorctl restart comfyui >/dev/null 2>&1 || true
fi
