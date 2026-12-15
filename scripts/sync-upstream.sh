#!/usr/bin/env bash
# Sync this downstream fork (hhxpoint/3d-agent) with upstream Sculta.
#
# Usage:
#   scripts/sync-upstream.sh [--check | --merge | --rebase] [--push]
#
#   --check    Fetch upstream, report new commits, exit 1 if behind (no local changes).
#   --merge    Merge upstream/main into the current branch, then update
#              .github/upstream-state.json and commit it. (default)
#   --rebase   Rebase the current branch onto upstream/main instead of merging.
#   --push     After a successful sync, push main and tags to origin.
#
# Network: set GIT_PROXY=http://127.0.0.1:7897 when GitHub is not directly reachable.
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

MODE="merge"
PUSH=0
for arg in "$@"; do
  case "$arg" in
    --check) MODE="check" ;;
    --merge) MODE="merge" ;;
    --rebase) MODE="rebase" ;;
    --push) PUSH=1 ;;
    -h|--help)
      awk 'NR==1{next} /^#/{sub(/^# ?/,""); print; next} {exit}' "$0"
      exit 0
      ;;
    *)
      echo "unknown option: $arg (try --help)" >&2
      exit 2
      ;;
  esac
done

if ! git remote get-url upstream >/dev/null 2>&1; then
  echo "error: missing 'upstream' remote." >&2
  echo "  git remote add upstream https://github.com/wrong-nebula/sculta.git" >&2
  exit 1
fi

# git does not consistently honour HTTPS_PROXY on Windows; pass it explicitly.
GIT=(git)
if [[ -n "${GIT_PROXY:-}" ]]; then
  GIT=(git -c "http.proxy=${GIT_PROXY}" -c "https.proxy=${GIT_PROXY}")
fi

STATE_FILE=".github/upstream-state.json"
if [[ ! -f "$STATE_FILE" ]]; then
  echo "error: $STATE_FILE not found" >&2
  exit 1
fi
LAST_SHA="$(node -e 'const fs=require("fs");process.stdout.write(String(JSON.parse(fs.readFileSync(process.argv[1],"utf8")).last_synced_sha||""))' "$STATE_FILE")"
if [[ -z "$LAST_SHA" ]]; then
  echo "error: last_synced_sha missing in $STATE_FILE" >&2
  exit 1
fi

echo "==> fetching upstream"
"${GIT[@]}" fetch upstream --tags --prune

UPSTREAM_SHA="$(git rev-parse upstream/main)"
if [[ "$UPSTREAM_SHA" == "$LAST_SHA" ]]; then
  echo "up to date: upstream/main is $UPSTREAM_SHA"
  exit 0
fi

echo "upstream advanced: ${LAST_SHA:0:7} -> ${UPSTREAM_SHA:0:7}"
echo "--- new upstream commits ---"
"${GIT[@]}" --no-pager log --oneline --no-decorate "${LAST_SHA}..upstream/main" | head -40 || true
echo "---------------------------"

if [[ "$MODE" == "check" ]]; then
  echo "BEHIND: run 'scripts/sync-upstream.sh --merge' (or --rebase) to update."
  exit 1
fi

if [[ -n "$(git status --porcelain)" ]]; then
  echo "error: working tree is not clean; commit or stash first." >&2
  exit 1
fi

if [[ "$MODE" == "merge" ]]; then
  echo "==> merging upstream/main"
  "${GIT[@]}" merge --no-edit upstream/main
else
  echo "==> rebasing onto upstream/main"
  "${GIT[@]}" rebase upstream/main
fi

# Re-check the upstream sha after merge/rebase (branch may now include it).
UPSTREAM_SHA="$(git rev-parse upstream/main)"
TAG="$(git describe --tags --abbrev=0 upstream/main 2>/dev/null || true)"
TODAY="$(date -u +%Y-%m-%d)"

node -e '
const fs = require("fs");
const [file, sha, tag, today] = process.argv.slice(1);
const state = JSON.parse(fs.readFileSync(file, "utf8"));
state.last_synced_sha = sha;
state.last_synced_at = today;
if (tag) state.last_synced_tag = tag;
fs.writeFileSync(file, JSON.stringify(state, null, 2) + "\n");
' "$STATE_FILE" "$UPSTREAM_SHA" "$TAG" "$TODAY"

git add "$STATE_FILE"
if ! git diff --cached --quiet; then
  git commit -m "chore(upstream): sync with Sculta upstream ${UPSTREAM_SHA:0:7}"
fi

if [[ "$PUSH" == "1" ]]; then
  echo "==> pushing main and tags to origin"
  "${GIT[@]}" push origin main --tags
fi

echo "done: now at upstream ${UPSTREAM_SHA:0:7}${TAG:+ (tag $TAG)}"
echo "next: run clippy + tests (see UPSTREAM.md), then update docs/FORK_CHANGES.md if needed."
