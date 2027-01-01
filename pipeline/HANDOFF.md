# شغلنا — ingest pipeline handoff

Everything needed to run one ingest pass for **https://sh8lna.github.io** and publish it.

## Run one pass (the one command)

```bash
bash pipeline/run_pass.sh
```

The script reads `SUPABASE_SERVICE_KEY`, `GITHUB_TOKEN`, and optional `SUPABASE_ACCESS_TOKEN` from environment variables or matching files in the private directory named by `SH8LNA_SECRETS_DIR`. Never put credential values or a private directory path in this repo. The optional Supabase PAT only improves governorate-count ordering; without it, the pass continues with surveying first.

Run it from a clone of `sh8lna/sh8lna.github.io` (the site source and the pipeline live in the same repo). The script reads `SUPABASE_SERVICE_KEY`, `GITHUB_TOKEN`, and optional `SUPABASE_ACCESS_TOKEN` from environment variables or matching files in the private directory named by `SH8LNA_SECRETS_DIR`. Never put credential values or a private directory path in this repo. The optional Supabase PAT only improves governorate-count ordering; without it, the pass continues with surveying first.

Run `bash pipeline/run_pass.sh` once per four-hour pass. Direct sources run every pass. LinkedIn runs at most once per 24 hours, only in the 16:00 Africa/Cairo pass, and only after its persistent pause has expired. Its throttle state is kept outside the repo at `/workspace/sh8lna-linkedin-throttle.json` so a no-change pass does not need a public-site commit to remember it. A LinkedIn HTTP 429 immediately stops LinkedIn for that pass and records the attempt. A 429 after the current pause has expired disables LinkedIn for future passes; the direct sources continue. The current pause is through Jan 3, 2027, 12:53 PM EET. Keep `LINKEDIN_DETAIL_LIMIT` at or below 3.

The script records the full active, unexpired database snapshot before collection and the published-feed snapshot (including the Cairo build date), then runs the eligible LinkedIn steps → `prioritize.py` → `enrich_linkedin.py` → `sources/hassan_allam.py` → `sources/mustakbil.py` → `sources/marriott.py` → `ingest.py` (including translation). The two new collectors each validate up to 10 postings per pass and emit no description fields. After ingestion, it compares the full database snapshot with its pre-ingest version to catch changes such as descriptions, then compares the public feed fields and Cairo date with the published baseline. If all match, it skips the build; a changed job, missing/new public job or Cairo date roll triggers a build and deploy so expired listings disappear on schedule. For a one-off expiry refresh that must retain current public membership, `python3 build_seo.py --expire-published-only` rebuilds only already-published rows that remain unexpired. LinkedIn search is limited to two query pages and detail enrichment to at most three pages per eligible daily pass, with 15 seconds between requests. On a 429 it does not retry LinkedIn in that pass.

## Credentials (names only — nothing secret is in this repo)

| Env var | What it is | Where it lives now |
| --- | --- | --- |
| `SUPABASE_SERVICE_KEY` | Supabase service-role key for project `ulixfegclxrfyqznfxsg` (write access to `jobs`) | `$SH8LNA_SECRETS_DIR/supabase_service_key.txt` or environment variable; never commit it |
| `GITHUB_TOKEN` | GitHub token for `sh8lna/sh8lna.github.io` | `$SH8LNA_SECRETS_DIR/github_token.txt` or environment variable; never commit it |
| `SUPABASE_ACCESS_TOKEN` | Optional Supabase management PAT used only for raw governorate counts in `prioritize.py` | `$SH8LNA_SECRETS_DIR/supabase_access_token.txt` or environment variable; if missing/invalid, priority ordering still puts surveying first |
| `SUPABASE_URL` | Optional. Defaults to `https://ulixfegclxrfyqznfxsg.supabase.co` | — |
| `SH8LNA_DATA` | Optional. Directory for transient candidate/state JSON. Defaults to `/tmp`; `collect_linkedin.py` writes the candidate file each run, so no previous `/tmp` data is required | — |

`creds.py` reads the env var first, then the matching file under `SH8LNA_SECRETS_DIR`.

## Credential expiry

The fine-grained GitHub PAT `Shoghlna site deploy Dec 2026` was issued on December 26, 2026, and expires March 26, 2027. It is scoped to the single repository `sh8lna/sh8lna.github.io`, with Contents read/write and GitHub-required Metadata read-only; no account permissions are granted. The token value is stored only outside the repository.

## Where the data lives

- **Source of truth: the Supabase `jobs` table** (project `ulixfegclxrfyqznfxsg`). Public read is RLS-limited to `is_active = true`; admin writes are RLS-scoped to the owner's Google account. Columns include `title`, `title_ar`, `description`, `description_ar`, `company`, `governorate`, `city`, `category`, `source`, `source_url`, `posted_at`, `is_active`, `check_status`, `last_checked_at`.
- The website reads `data/jobs.json` (rebuilt by `build_seo.py` from Supabase) and falls back to Supabase directly.
- **State files are transient** (`$SH8LNA_DATA`, default `/tmp`): `li_items.json`, `li_all.json`, `enriched.json`, `amazon.json`, `ha_jobs.json`, `mustakbil_jobs.json`, `marriott_jobs.json`, `queue.json`. `collect_linkedin.py` creates `li_items.json` from public Egypt search pages each run, so no pre-existing `/tmp` file is required. The search rotation cursor is `pipeline/linkedin_state.json`; a successful search advances it locally, and a later data-change publish includes it. A fresh run only adds or updates rows; it never deletes existing jobs.
- Static output (`job/`, `jobs/`, `categories/`, `sitemap.xml`, `data/jobs.json`) is rebuilt when the full active, unexpired DB snapshot changed during the pass, the published public feed differs from current unexpired public fields, or the Cairo date changed; then it is committed by `deploy.sh`.

## Stages

| File | Does |
| --- | --- |
| `collect_linkedin.py` | Searches two public LinkedIn Egypt job result pages only in the daily 16:00 Cairo pass, after the persistent throttle allows it. Writes candidate URLs from the result cards; HTTP 429 records the failure and makes the current wrapper skip detail enrichment. The cursor does not advance on a 429. |
| `prioritize.py` | Surveying titles are always first; when the optional PAT works, least-covered governorates break ties. |
| `enrich_linkedin.py` | Fetches up to three LinkedIn detail pages by default (configurable down to zero, capped at three), sequentially and 15 seconds apart, only when the daily policy permits. On HTTP 429 it stops, records the failure, and does not retry LinkedIn for that pass. |
| `sources/hassan_allam.py` | Reads Hassan Allam's careers page (`__NEXT_DATA__` → `jobsList`), keeps Egypt-only roles (location is in `acf.job.code`), writes `ha_jobs.json`. |
| `sources/mustakbil.py` | Reads Mustakbil's Egypt `ItemList`, fetches up to 10 job details, and keeps only detail-page `JobPosting` JSON-LD whose `jobLocation.addressCountry` is Egypt. Keeps Mustakbil's job page as the apply entry point; emits no description. |
| `sources/marriott.py` | Reads Marriott's Cairo-radius careers results, fetches up to 10 detail pages, requires the listing's map location to include Egypt and the original Apply link to use Oracle Recruiting, then writes title/company/city/apply URL only. |
| `ingest.py` | Merges all sources, applies the Egypt-only guard, maps city → governorate and title → category, upserts to Supabase, then calls `translate.py` for any row with no Arabic yet. |
| `translate.py` | Machine-translates `title`/`description` to Arabic via the keyless `clients5.google.com/translate_a/t?client=dict-chrome-ex` endpoint. |
| `fix_titles.py` | Strips English posting noise ("is hiring", "vacancy", company suffixes) before translating, and retranslates awkward long Arabic titles. Run manually when titles look bad. |
| `check_links.py` | HEAD-checks `source_url` values and writes `check_status` / `last_checked_at`. |
| `build_seo.py` | Builds the static site and removes generated job-detail directories not represented by unexpired active jobs. `--snapshot-only` returns the full unexpired active-job snapshot plus its public-feed projection; `--snapshot-published-only` reads the public fields from the current static feed. Both include the Cairo date for daily expiry refreshes. `--expire-published-only` rebuilds just the currently published membership, dropping any expired rows without adding new active jobs. |
| `deploy.sh` | `git add -A`, commit, push to `main`. Used only after the published feed differs from current active, unexpired jobs or the Cairo date changed; GitHub Pages rebuilds in 40-90s. |

## Data-quality rules (do not break these)

1. **Egypt only.** `is_foreign()` checks job country/location fields, never company names or source domains. `description_block_reason()` also rejects fetched descriptions that name a non-Egypt country or location, state a relocation requirement, or require work authorization outside Egypt; the description wins over a conflicting search-page location label. If a source gives no Egyptian city/governorate, the row is skipped rather than guessed.
2. **Two titles, both visible.** Every listing needs `title` (original) and `title_ar` (Arabic). The card and the job page show Arabic first with English directly beneath; the original English text stays on the page under "النص الأصلي".
3. **Arabic titles must read like real job titles**, not literal machine output ("Head Teller" → «أمين صندوق رئيسي», not «رئيس الصراف»). Fix with `fix_titles.py` or a direct `title_ar` update.
4. **Never invent a listing, a company, or a governorate.** If a source gives no city, the row is skipped — no guessing.
5. **No empty pages.** A governorate or category page is only published when it has at least one live listing; categories come from the data, not a hardcoded list.

## Known limits (as of 2026-12-27)

- **LinkedIn**: HTTP 429 has occurred repeatedly. Current policy: one attempt in the daily 16:00 EET pass, with a persistent 24-hour guard and a pause through Jan 3, 2027, 12:53 PM EET. Any 429 stops LinkedIn for that pass with no retry. If LinkedIn returns 429 after resuming at daily frequency, it is disabled permanently; direct sources continue every four hours. Detail enrichment is capped at three pages; do not increase LinkedIn volume.
- **Orascom Construction**: Oracle Recruiting REST works (`fa-esco-saasfaprod1.fa.ocs.oraclecloud.com`, `siteNumber=CX_1001`) but returns only 8 open Egypt reqs and all say just "Egypt" with no city, so they cannot be placed in a governorate. Nothing ingested.
- **Arab Contractors**: `arabcont.com/Hiring` currently renders zero openings (empty state). Nothing to ingest.
- **Blocked sources**: Wuzzuf, Bayon, Alion, NeoJeen, Workable return 403 or no JSON-LD. Wazfna and IHG were browser-readable on 2026-12-27 but returned HTTP 403 to unauthenticated source fetches, so they were not added.
- **Mustakbil**: the Egypt page returned 82 open jobs and a 20-entry `ItemList`; the collector validates at most ten detail pages per pass and keeps only Egypt `JobPosting` JSON-LD. It stores no description.
- **Marriott Careers**: the public Cairo-radius page returned ten current cards; all ten detail pages had an Egypt map location and an Oracle Apply URL. The collector validates at most ten per pass and stores no description. Its current query is Cairo/Giza coverage, not an Egypt-wide search.
- **Badr mapping**: Badr maps to Cairo Governorate, as Cairo Governorate's official portal lists Badr among the governorate's three new cities: https://www.cairo.gov.eg/en/about-governorate/cairo-in-lines.
- **Amazon.jobs**: `search.json` gives ~65 Egypt jobs; already ingested.
- **Supabase magic-link sign-in** for `/admin/` was never confirmed (the email did not arrive), so the admin write path is unverified end to end. RLS is in place regardless.

## Current state (2026-12-26)

521 live jobs, 27 governorates, 16 categories, 568 URLs in `sitemap.xml`. Surveying («مساحة») = 20; Security & Guarding («أمن وحراسة») = 1. The Fair Lawn, New Jersey crossing-guard row and the UAE-based Zutari surveyor row are inactive and retained in Supabase; both audit notes are in `pipeline/exclusion_log.jsonl`.
Analytics: GA4 property `sh8lna.github.io`, measurement ID `G-1N76YVYY2V`, tag on every page except `/admin/`.
