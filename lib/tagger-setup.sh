#!/bin/bash
# Installs the picture tagger's Python environment (ONNX Runtime on the CPU, NumPy, Pillow) on its own, so nothing
# ComfyUI depends on changes. Run by dashboard/comfortable/autotag.py before every tagging: the first time it takes
# about half a minute, later it only checks the stamp. The model itself is downloaded by lib/wd_tagger.py.
#   tagger-setup.sh <venv dir>
set -euo pipefail
VENV="${1:?venv dir}"
COMFY_PY="${COMFY_PY:-/venv/main/bin/python}"
[[ -x "$COMFY_PY" ]] || COMFY_PY="$(command -v python3)"
PACKAGES=("onnxruntime>=1.20,<2" "numpy" "pillow")
RECIPE=1  # bump when the environment below changes
STAMP="recipe=$RECIPE ${PACKAGES[*]}"

if [[ "$(cat "$VENV/.comfortable-version" 2>/dev/null || true)" != "$STAMP" || ! -x "$VENV/bin/python" ]]; then
  echo "[tagger] creating its Python environment (first time: about half a minute)"
  rm -rf "$VENV"
  uv venv "$VENV" --python "$COMFY_PY"
  uv pip install --python "$VENV/bin/python" "${PACKAGES[@]}"
  echo "$STAMP" > "$VENV/.comfortable-version"
fi
