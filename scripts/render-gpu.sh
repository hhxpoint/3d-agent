#!/usr/bin/env bash
# GPU final-render channel: render a 3d-agent `.glb` with Blender Cycles on the GPU
# (OptiX/CUDA, e.g. RTX 4060). 3d-agent's built-in PNG preview stays CPU-only (fast, tiny);
# use this for final-quality path-traced images.
#
# Usage:
#   scripts/render-gpu.sh --input out/scene.glb --output out/scene_gpu.png \
#       [--device OPTIX|CUDA|CPU] [--samples 96] [--width 1280] [--height 720] \
#       [--azimuth 35] [--elevation 26] [--lens 50] [--no-ground] [--transparent]
#
# Blender lookup: $BLENDER_BIN -> `blender` on PATH -> ../.tools/blender-*/blender[.exe]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BLENDER="${BLENDER_BIN:-}"
if [[ -z "$BLENDER" ]] && command -v blender >/dev/null 2>&1; then
  BLENDER="$(command -v blender)"
fi
if [[ -z "$BLENDER" ]]; then
  for c in \
    "$ROOT"/../.tools/blender-*/blender.exe \
    "$ROOT"/../.tools/blender-*/blender \
    "$ROOT"/.tools/blender-*/blender.exe \
    "$ROOT"/.tools/blender-*/blender; do
    if [[ -x "$c" ]]; then BLENDER="$c"; break; fi
  done
fi
if [[ -z "$BLENDER" ]]; then
  echo "render-gpu: Blender not found. Set BLENDER_BIN=/path/to/blender, add it to PATH, or extract a portable Blender zip into ../.tools/blender-*/." >&2
  exit 127
fi

exec "$BLENDER" --background --python "$ROOT/scripts/render_gpu_blender.py" -- "$@"
