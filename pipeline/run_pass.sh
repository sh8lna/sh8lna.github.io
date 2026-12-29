#!/usr/bin/env bash
# One full ingest pass for شغلنا (sh8lna). Run from anywhere: bash pipeline/run_pass.sh
set -uo pipefail
cd "$(dirname "$0")"
SECRETS_DIR="${SH8LNA_SECRETS_DIR:-}"
if [ -z "${SUPABASE_SERVICE_KEY:-}" ] && { [ -z "$SECRETS_DIR" ] || [ ! -r "$SECRETS_DIR/supabase_service_key.txt" ]; }; then
  echo "missing SUPABASE_SERVICE_KEY and SH8LNA_SECRETS_DIR/supabase_service_key.txt"; exit 1
fi
# Scheduled publishing is add-only under the user's current approval.
export SH8LNA_ONLY_NEW_JOBS="${SH8LNA_ONLY_NEW_JOBS:-1}"
ROOT="$(cd .. && pwd)"
SNAPSHOT_BEFORE="$(mktemp)" || { echo "could not create active-job snapshot"; exit 1; }
SNAPSHOT_PUBLISHED="$(mktemp)" || { rm -f "$SNAPSHOT_BEFORE"; echo "could not create published-feed snapshot"; exit 1; }
SNAPSHOT_AFTER="$(mktemp)" || { rm -f "$SNAPSHOT_BEFORE" "$SNAPSHOT_PUBLISHED"; echo "could not create active-job snapshot"; exit 1; }
trap 'rm -f "$SNAPSHOT_BEFORE" "$SNAPSHOT_PUBLISHED" "$SNAPSHOT_AFTER"' EXIT
snapshot_active_jobs() {
  python3 "$ROOT/build_seo.py" --snapshot-only
}
snapshot_published_jobs() {
  python3 "$ROOT/build_seo.py" --snapshot-published-only
}
echo "== snapshot active jobs before pass"
if ! snapshot_active_jobs > "$SNAPSHOT_BEFORE"; then
  echo "active-job baseline snapshot FAILED"; exit 1
fi
echo "== snapshot published feed before pass"
if ! snapshot_published_jobs > "$SNAPSHOT_PUBLISHED"; then
  echo "published-feed baseline snapshot FAILED"; exit 1
fi
if [ "${SKIP_LINKEDIN_COLLECTION:-0}" = "1" ]; then
  echo "== 1/10 LinkedIn collection skipped after a 429; using already collected candidates"
else
  echo "== 1/10 collect public LinkedIn search pages"; python3 collect_linkedin.py || echo "LinkedIn collection failed; continuing with available sources"
fi
echo "== 2/10 prioritize queue"; python3 prioritize.py || echo "prioritize failed; continuing in the collected order"
echo "== 3/10 LinkedIn details"; python3 enrich_linkedin.py || echo "LinkedIn details failed (rate limited?)"
echo "== 4/10 Hassan Allam"; python3 sources/hassan_allam.py || echo "Hassan Allam fetch failed (continuing)"
echo "== 5/10 Mustakbil Egypt jobs (up to 10)"; python3 sources/mustakbil.py || echo "Mustakbil fetch failed (continuing)"
echo "== 6/10 Marriott Cairo/Giza jobs (up to 10)"; python3 sources/marriott.py || echo "Marriott fetch failed (continuing)"
echo "== 7/10 upsert + translate"; python3 ingest.py || { echo "ingest FAILED"; exit 1; }
echo "== 8/10 compare database and published-feed snapshots"
if ! snapshot_active_jobs > "$SNAPSHOT_AFTER"; then
  echo "active-job post-ingest snapshot FAILED"; exit 1
fi
if python3 - "$SNAPSHOT_BEFORE" "$SNAPSHOT_PUBLISHED" "$SNAPSHOT_AFTER" <<'PY'
import json,sys
before,published,after=(json.load(open(p,encoding='utf-8')) for p in sys.argv[1:])
if before['jobs'] != after['jobs']:
    print('active-job data changed during ingest')
    sys.exit(1)
if after['cairo_date'] != published['cairo_date'] or after['public_jobs'] != published['jobs']:
    print('published feed differs from current unexpired jobs or Cairo date')
    sys.exit(1)
print('published public jobs unchanged for this Cairo date')
PY
then
  echo "public jobs unchanged; skipping static build and deploy"
  exit 0
fi
echo "public job data or Cairo date changed; continuing with build and deploy"
echo "== 9/10 static build"; ( cd .. && python3 build_seo.py ) || { echo "build FAILED"; exit 1; }
if [ "${SKIP_DEPLOY:-0}" = "1" ]; then
  echo "== 10/10 deploy skipped by request; static output is ready for manual publish"
else
  echo "== 10/10 deploy"; bash deploy.sh
fi
