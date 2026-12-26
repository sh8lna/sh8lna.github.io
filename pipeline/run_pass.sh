#!/usr/bin/env bash
# One full ingest pass for شغلنا (sh8lna). Run from anywhere: bash pipeline/run_pass.sh
set -uo pipefail
cd "$(dirname "$0")"
SECRETS_DIR="${SH8LNA_SECRETS_DIR:-}"
if [ -z "${SUPABASE_SERVICE_KEY:-}" ] && { [ -z "$SECRETS_DIR" ] || [ ! -r "$SECRETS_DIR/supabase_service_key.txt" ]; }; then
  echo "missing SUPABASE_SERVICE_KEY and SH8LNA_SECRETS_DIR/supabase_service_key.txt"; exit 1
fi
ROOT="$(cd .. && pwd)"
SNAPSHOT_BEFORE="$(mktemp)" || { echo "could not create active-job snapshot"; exit 1; }
SNAPSHOT_AFTER="$(mktemp)" || { rm -f "$SNAPSHOT_BEFORE"; echo "could not create active-job snapshot"; exit 1; }
trap 'rm -f "$SNAPSHOT_BEFORE" "$SNAPSHOT_AFTER"' EXIT
snapshot_active_jobs() {
  python3 "$ROOT/build_seo.py" --snapshot-only
}
echo "== snapshot active jobs before pass"
if ! snapshot_active_jobs > "$SNAPSHOT_BEFORE"; then
  echo "active-job baseline snapshot FAILED"; exit 1
fi
if [ "${SKIP_LINKEDIN_COLLECTION:-0}" = "1" ]; then
  echo "== 1/7 LinkedIn collection skipped after a 429; using already collected candidates"
else
  echo "== 1/7 collect public LinkedIn search pages"; python3 collect_linkedin.py || echo "LinkedIn collection failed; continuing with available sources"
fi
echo "== 2/7 prioritize queue"; python3 prioritize.py || echo "prioritize failed; continuing in the collected order"
echo "== 3/7 LinkedIn details"; python3 enrich_linkedin.py || echo "LinkedIn details failed (rate limited?)"
echo "== 4/7 Hassan Allam"; python3 sources/hassan_allam.py || echo "Hassan Allam fetch failed (continuing)"
echo "== 5/7 upsert + translate"; python3 ingest.py || { echo "ingest FAILED"; exit 1; }
echo "== compare active job snapshot"
if ! snapshot_active_jobs > "$SNAPSHOT_AFTER"; then
  echo "active-job post-ingest snapshot FAILED"; exit 1
fi
if cmp -s "$SNAPSHOT_BEFORE" "$SNAPSHOT_AFTER"; then
  echo "active jobs unchanged; skipping static build and deploy"
  exit 0
fi
echo "active job data changed; continuing with build and deploy"
echo "== 6/7 static build"; ( cd .. && python3 build_seo.py ) || { echo "build FAILED"; exit 1; }
if [ "${SKIP_DEPLOY:-0}" = "1" ]; then
  echo "== 7/7 deploy skipped by request; static output is ready for manual publish"
else
  echo "== 7/7 deploy"; bash deploy.sh
fi
