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
SNAPSHOT_PUBLISHED="$(mktemp)" || { echo "could not create published-feed snapshot"; exit 1; }
SNAPSHOT_PUBLISHED_AFTER="$(mktemp)" || { rm -f "$SNAPSHOT_PUBLISHED"; echo "could not create published-feed verification snapshot"; exit 1; }
VERIFIED_IDS="$(mktemp)" || { rm -f "$SNAPSHOT_PUBLISHED" "$SNAPSHOT_PUBLISHED_AFTER"; echo "could not create verified-ID manifest"; exit 1; }
trap 'rm -f "$SNAPSHOT_PUBLISHED" "$SNAPSHOT_PUBLISHED_AFTER" "$VERIFIED_IDS"' EXIT
snapshot_published_jobs() {
  python3 "$ROOT/build_seo.py" --snapshot-published-only
}
echo "== snapshot published feed before pass"
if ! snapshot_published_jobs > "$SNAPSHOT_PUBLISHED"; then
  echo "published-feed baseline snapshot FAILED"; exit 1
fi
if [ "${SKIP_LINKEDIN_COLLECTION:-0}" = "1" ]; then
  echo "== 1/10 LinkedIn collection skipped by pass flag"
  export SKIP_LINKEDIN_COLLECTION=1
elif python3 linkedin_throttle.py eligible; then
  if python3 linkedin_throttle.py mark-attempt; then
    echo "== 1/10 collect public LinkedIn search pages"
    if python3 collect_linkedin.py; then
      :
    else
      linkedin_rc=$?
      if [ "$linkedin_rc" -eq 75 ]; then
        echo "LinkedIn search hit HTTP 429; stopping LinkedIn work for this pass"
        export SKIP_LINKEDIN_COLLECTION=1
      else
        echo "LinkedIn collection failed; continuing with available sources"
      fi
    fi
  else
    echo "LinkedIn throttle state could not record the attempt; skipping LinkedIn this pass"
    export SKIP_LINKEDIN_COLLECTION=1
  fi
else
  echo "LinkedIn skipped by the daily throttle, cooldown, or disabled state"
  export SKIP_LINKEDIN_COLLECTION=1
fi
echo "== 2/10 prioritize queue"; python3 prioritize.py || echo "prioritize failed; continuing in the collected order"
echo "== 3/10 LinkedIn details"
if [ "${SKIP_LINKEDIN_COLLECTION:-0}" = "1" ]; then
  echo "LinkedIn details skipped; no LinkedIn retry this pass"
else
  if python3 enrich_linkedin.py; then
    :
  else
    linkedin_rc=$?
    if [ "$linkedin_rc" -eq 75 ]; then
      echo "LinkedIn detail enrichment hit HTTP 429; stopping LinkedIn work for this pass"
    else
      echo "LinkedIn details failed (rate limited?)"
    fi
  fi
fi
echo "== 4/10 Hassan Allam"; python3 sources/hassan_allam.py || echo "Hassan Allam fetch failed (continuing)"
echo "== 5/10 Mustakbil Egypt jobs (up to 10)"; python3 sources/mustakbil.py || echo "Mustakbil fetch failed (continuing)"
echo "== 6/10 Marriott Cairo/Giza jobs (up to 10)"; python3 sources/marriott.py || echo "Marriott fetch failed (continuing)"
echo "== 7/10 upsert + source/application check + translate"; SH8LNA_VERIFIED_NEW_IDS_FILE="$VERIFIED_IDS" python3 ingest.py || { echo "ingest FAILED"; exit 1; }
verified_count=$(python3 - "$VERIFIED_IDS" <<'PY'
import json,sys
with open(sys.argv[1],encoding='utf-8') as f:
    print(len(json.load(f)))
PY
) || { echo "could not read verified source-ID manifest"; exit 1; }
if [ "$verified_count" -eq 0 ]; then
  echo "no new or pending unpublished candidates passed source/apply checks; skipping build and deploy"
  exit 0
fi
echo "verified new or pending unpublished candidates: $verified_count"
echo "== 9/10 add-only build"; ( cd .. && python3 build_seo.py --add-new-only --eligible-external-ids-file "$VERIFIED_IDS" ) || { echo "add-only build FAILED"; exit 1; }
if ! snapshot_published_jobs > "$SNAPSHOT_PUBLISHED_AFTER"; then
  echo "published-feed post-build snapshot FAILED"; exit 1
fi
published_new_count=$(python3 - "$SNAPSHOT_PUBLISHED" "$SNAPSHOT_PUBLISHED_AFTER" <<'PY'
import json,sys
before,after=(json.load(open(p,encoding='utf-8')) for p in sys.argv[1:])
before_ids={str(j.get('id')) for j in before['jobs'] if j.get('id')}
after_ids={str(j.get('id')) for j in after['jobs'] if j.get('id')}
print(len(after_ids-before_ids))
PY
) || { echo "could not verify published job IDs"; exit 1; }
if [ "$published_new_count" -eq 0 ]; then
  echo "no source-verified new jobs were published; skipping deploy"
  exit 0
fi
echo "source-verified new jobs published: $published_new_count"
if [ "${SKIP_DEPLOY:-0}" = "1" ]; then
  echo "== 10/10 deploy skipped by request; static output is ready for manual publish"
else
  echo "== 10/10 deploy"; SH8LNA_ADD_ONLY_DEPLOY=1 bash deploy.sh
fi
