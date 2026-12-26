#!/usr/bin/env bash
# Commit the rebuilt site and push to GitHub Pages (canonical host).
set -euo pipefail
cd "$(dirname "$0")/.."
git add -A
git -c user.email=sh8lna@users.noreply.github.com -c user.name=sh8lna \
    commit -q -m "data: ingest pass $(date -u +%Y-%m-%dT%H:%MZ)" || echo "nothing to commit"
TOK="${GITHUB_TOKEN:-$(cat /tmp/ghtok.txt 2>/dev/null || true)}"
[ -n "$TOK" ] || { echo "no GITHUB_TOKEN"; exit 1; }
git push -q "https://x-access-token:${TOK}@github.com/sh8lna/sh8lna.github.io.git" HEAD:main
echo "pushed; GitHub Pages rebuilds in 40-90s"
