#!/usr/bin/env bash
# Convenience wrapper: run the built Sculta CLI in this repository as `3d-agent`.
# The internal binary name stays `sculta` so upstream merges stay clean.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ -n "${SCULTA_BIN:-}" ]]; then
  exec "$SCULTA_BIN" "$@"
fi
for candidate in "$ROOT/target/release/sculta" "$ROOT/target/debug/sculta"; do
  if [[ -x "$candidate" ]]; then
    exec "$candidate" "$@"
  fi
done
if command -v sculta >/dev/null 2>&1; then
  exec sculta "$@"
fi

echo "3d-agent: sculta binary not found. Build it with: cargo build --release" >&2
exit 127
