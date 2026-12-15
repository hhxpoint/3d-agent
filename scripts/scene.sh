#!/usr/bin/env bash
# 3d-agent one-command scene pipeline:
#   eval (strict + critique, CPU) -> CPU preview/blueprint/model -> optional Blender GPU final -> manifest
#
# Examples:
#   scripts/scene.sh scenes/my_scene/scene.sculta
#   scripts/scene.sh scenes/my_scene/scene.sculta --gpu off          # fast CPU iteration
#   scripts/scene.sh scenes/my_scene/scene.sculta --gpu auto --samples 128 --width 1920 --height 1080
#   scripts/scene.sh scenes/my_scene/scene.sculta --gpu optix --strict-lint
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if command -v python >/dev/null 2>&1; then
  PY=python
elif command -v python3 >/dev/null 2>&1; then
  PY=python3
else
  echo "scene.sh: python not found" >&2
  exit 127
fi
exec "$PY" "$ROOT/scripts/scene_pipeline.py" "$@"
