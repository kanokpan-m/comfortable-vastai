#!/bin/bash
# Installs kohya's sd-scripts (the SDXL LoRA trainer the Train screen uses) into its own Python
# environment, so nothing ComfyUI depends on changes. Run by dashboard/comfortable/kohya.py before
# every SDXL-family training: the first time it takes about 5 minutes, later it only checks.
#   kohya-setup.sh <venv dir> <sd-scripts dir>
#
# sd-scripts is pinned to a release tag and checked against that tag's commit. Each folder gets a
# stamp file (.comfortable-version) saying what is in it; when the pin or this recipe changes, the
# checkout is cloned again and the environment is rebuilt from scratch. Releases move their pinned
# libraries by major versions (v0.11.0 -> v0.13.1: transformers 4.54 -> 5.17, diffusers 0.32 -> 0.40,
# accelerate 1.6 -> 1.15, huggingface-hub 0.34 -> 1.32), so an old environment is never upgraded in
# place. Instances set up before the pin have the frozen `sd3` branch (v0.11.0) and no stamp: the next
# training replaces both.
set -euo pipefail
VENV="${1:?venv dir}"
SCRIPTS="${2:?sd-scripts dir}"
COMFY_PY="${COMFY_PY:-/venv/main/bin/python}"
PIN_REF=v0.13.1                                     # keep in step with SD_SCRIPTS in kohya.py
PIN_COMMIT=88ff6b5391e89822d0463df8769591273d0d28b1  # what the tag pointed to on 2026-11-26
REF="${KOHYA_REF:-$PIN_REF}"
if [[ "$REF" == "$PIN_REF" ]]; then COMMIT="${KOHYA_COMMIT:-$PIN_COMMIT}"; else COMMIT="${KOHYA_COMMIT:-}"; fi
LYCORIS="${KOHYA_LYCORIS-lycoris-lora==4.1.3}"  # LyCORIS networks (the LoKr arm); KOHYA_LYCORIS= skips it
RECIPE=2                                          # bump when the environment below changes
CODE_STAMP="$REF ${COMMIT:-unpinned}"
ENV_STAMP="$CODE_STAMP recipe=$RECIPE lycoris=${LYCORIS:-none}"

stamp() { cat "$1/.comfortable-version" 2>/dev/null || true; }

if [[ "$(stamp "$SCRIPTS")" != "$CODE_STAMP" || ! -f "$SCRIPTS/sdxl_train_network.py" ]]; then
  echo "[kohya] downloading sd-scripts $REF"
  rm -rf "$SCRIPTS"
  git -c advice.detachedHead=false clone --depth 1 -b "$REF" https://github.com/kohya-ss/sd-scripts "$SCRIPTS"
  head="$(git -C "$SCRIPTS" rev-parse HEAD)"
  if [[ -n "$COMMIT" && "$head" != "$COMMIT" ]]; then
    echo "[kohya] sd-scripts $REF is now commit $head, not the pinned $COMMIT: not training with it" >&2
    rm -rf "$SCRIPTS"
    exit 1
  fi
  echo "$CODE_STAMP" > "$SCRIPTS/.comfortable-version"
fi

if [[ "$(stamp "$VENV")" != "$ENV_STAMP" || ! -x "$VENV/bin/accelerate" ]]; then
  echo "[kohya] creating its Python environment for sd-scripts $REF (first time: about 5 minutes)"
  rm -rf "$VENV"
  # The PyTorch build ComfyUI runs, which is known to work on this GPU; sd-scripts v0.13 needs 2.6 or later.
  torch_spec="$("$COMFY_PY" -c 'import torch
v = torch.__version__
base, cuda = v.split("+")[0], (v.split("+")[1] if "+" in v else "cu128")
major, minor = (int(x) for x in base.split(".")[:2])
print("torch==" + base if (major, minor) >= (2, 6) else "torch>=2.6", cuda)')"
  read -r torch_req torch_cuda <<< "$torch_spec"
  uv venv "$VENV" --python "$COMFY_PY" --seed
  uv pip install --python "$VENV/bin/python" "$torch_req" torchvision --index-url "https://download.pytorch.org/whl/$torch_cuda"
  grep -v '^-e' "$SCRIPTS/requirements.txt" > "$VENV/requirements.txt"
  uv pip install --python "$VENV/bin/python" -r "$VENV/requirements.txt"
  uv pip install --python "$VENV/bin/python" -e "$SCRIPTS" --no-deps
  if [[ -n "$LYCORIS" ]]; then
    uv pip install --python "$VENV/bin/python" "$LYCORIS" || echo "[kohya] $LYCORIS did not install: LyCORIS networks are not available"
  fi
  echo "$ENV_STAMP" > "$VENV/.comfortable-version"
fi
"$VENV/bin/python" -c 'import torch, diffusers, transformers, library
assert torch.cuda.is_available(), "PyTorch sees no GPU"
assert tuple(int(x) for x in torch.__version__.split("+")[0].split(".")[:2]) >= (2, 6), "sd-scripts needs PyTorch 2.6 or later"
print("[kohya] ready: torch", torch.__version__, "transformers", transformers.__version__, "diffusers", diffusers.__version__)'
