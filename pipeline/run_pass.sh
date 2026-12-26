#!/usr/bin/env bash
# One full ingest pass for شغلنا (sh8lna). Run from anywhere: bash pipeline/run_pass.sh
set -uo pipefail
cd "$(dirname "$0")"
: "${SUPABASE_SERVICE_KEY:?set SUPABASE_SERVICE_KEY}"
echo "== 1/6 prioritize queue"; python3 prioritize.py || echo "prioritize failed (continuing)"
echo "== 2/6 LinkedIn details";  python3 enrich_linkedin.py || echo "linkedin pass failed (rate limited?)"
echo "== 3/6 Hassan Allam";      python3 sources/hassan_allam.py || echo "hassan allam fetch failed (continuing)"
echo "== 4/6 upsert + translate"; python3 ingest.py || { echo "ingest FAILED"; exit 1; }
echo "== 5/6 static build";      ( cd .. && python3 build_seo.py ) || { echo "build FAILED"; exit 1; }
echo "== 6/6 deploy";            bash deploy.sh
