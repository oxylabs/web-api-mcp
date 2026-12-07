#!/usr/bin/env bash
# Copy the skill to web-api-skills, which publishes it as a plugin for Claude Code, Cursor,
# Codex and Antigravity. The canonical copy lives here, next to the tools it describes.
#
#   ./scripts/sync-skill.sh [DEST]           copy the skill folder over DEST's copy
#   ./scripts/sync-skill.sh --check [DEST]   exit 1 if DEST's copy differs
#
# DEST is a web-api-skills checkout. Default: the one next to this repo.
# Edit the skill here, never in web-api-skills: the next sync overwrites that copy.
set -euo pipefail
check=0
[ "${1:-}" = "--check" ] && { check=1; shift; }
root="$(cd "$(dirname "$0")/.." && pwd)"
src="$root/src/oxylabs_web_api_mcp/skills/oxylabs-web-api/"
repo="${1:-$root/../web-api-skills}"
dst="$repo/skills/oxylabs-web-api/"
[ -d "$repo/skills" ] || { echo "no skills/ in $repo — pass a web-api-skills checkout"; exit 1; }

if [ "$check" = 1 ]; then
  if diff -ru --exclude=__pycache__ "$dst" "$src"; then
    echo "web-api-skills' copy matches"
  else
    echo "::error::web-api-skills' copy differs. Run scripts/sync-skill.sh, or let the Sync skill workflow do it"
    exit 1
  fi
else
  rsync -a --delete --exclude=__pycache__ "$src" "$dst"
  echo "skill copied to $dst"
fi
