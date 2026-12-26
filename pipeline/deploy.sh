#!/usr/bin/env bash
# Commit the rebuilt site and push to GitHub Pages (canonical host).
set -euo pipefail
cd "$(dirname "$0")/.."
TOK="${GITHUB_TOKEN:-}"
SECRETS_DIR="${SH8LNA_SECRETS_DIR:-}"
if [ -z "$TOK" ] && [ -n "$SECRETS_DIR" ] && [ -r "$SECRETS_DIR/github_token.txt" ]; then TOK="$(cat "$SECRETS_DIR/github_token.txt")"; fi
[ -n "$TOK" ] || { echo "no GITHUB_TOKEN"; exit 1; }
git add -A
git -c user.email=sh8lna@users.noreply.github.com -c user.name=sh8lna \
    commit -q -m "data: ingest pass $(date -u +%Y-%m-%dT%H:%MZ)" || echo "nothing to commit"
ASKPASS="$(mktemp)"
trap 'unset TOK GITHUB_TOKEN; rm -f "$ASKPASS"' EXIT
cat > "$ASKPASS" <<'EOF'
#!/bin/sh
case "$1" in
  *Username*) printf '%s\n' 'x-access-token' ;;
  *) printf '%s\n' "$GITHUB_TOKEN" ;;
esac
EOF
chmod 700 "$ASKPASS"
export GITHUB_TOKEN="$TOK" GIT_ASKPASS="$ASKPASS" GIT_TERMINAL_PROMPT=0
git push -q https://github.com/sh8lna/sh8lna.github.io.git HEAD:main
echo "pushed; GitHub Pages rebuilds in 40-90s"
