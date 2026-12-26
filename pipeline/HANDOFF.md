# شغلنا — ingest pipeline handoff

Everything needed to run one ingest pass for **https://sh8lna.github.io** and publish it.

## Run one pass (the one command)

```bash
SUPABASE_SERVICE_KEY=... GITHUB_TOKEN=... bash pipeline/run_pass.sh
```

Run it from a clone of `sh8lna/sh8lna.github.io` (the site source and the pipeline live in the same repo).
`run_pass.sh` does, in order: `prioritize.py` → `enrich_linkedin.py` → `sources/hassan_allam.py` → `ingest.py` → `build_seo.py` (repo root) → `deploy.sh` (commit + push to `main`).
A pass takes 3-6 minutes; most of it is LinkedIn fetches with deliberate 15s spacing.

## Credentials (names only — nothing secret is in this repo)

| Env var | What it is | Where it lives now |
| --- | --- | --- |
| `SUPABASE_SERVICE_KEY` | Supabase service-role key for project `ulixfegclxrfyqznfxsg` (write access to `jobs`) | Vault entry `Supabase — شغلنا` (service key); also `/tmp/sk.txt` on the machine that ran the last pass |
| `GITHUB_TOKEN` | GitHub token with push access to `sh8lna/sh8lna.github.io` | Vault entry `GitHub token — شغلنا`; also `/tmp/ghtok.txt` |
| `SUPABASE_ACCESS_TOKEN` | Supabase management PAT (only used by `prioritize.py` for raw SQL) | Vault entry `Supabase — شغلنا`; also `/tmp/pat.txt` |
| `SUPABASE_URL` | Optional. Defaults to `https://ulixfegclxrfyqznfxsg.supabase.co` | — |
| `SH8LNA_DATA` | Optional. Directory for state/data JSON. Defaults to `/tmp` | — |

`creds.py` reads the env var first and falls back to the local file path, so both work.

## Where the data lives

- **Source of truth: the Supabase `jobs` table** (project `ulixfegclxrfyqznfxsg`). Public read is RLS-limited to `is_active = true`; admin writes are RLS-scoped to the owner's Google account. Columns include `title`, `title_ar`, `description`, `description_ar`, `company`, `governorate`, `city`, `category`, `source`, `source_url`, `posted_at`, `is_active`, `check_status`, `last_checked_at`.
- The website reads `data/jobs.json` (rebuilt by `build_seo.py` from Supabase) and falls back to Supabase directly.
- **State files are ephemeral** (`$SH8LNA_DATA`, default `/tmp`): `li_items.json`, `li_all.json`, `enriched.json`, `amazon.json`, `ha_jobs.json`, `queue.json`. A fresh machine with empty state still works — the pass only *adds* rows, it never deletes, so the 521 rows already in the table stay untouched.
- Static output (`job/`, `jobs/`, `categories/`, `sitemap.xml`, `data/jobs.json`) is generated into the repo root and committed by `deploy.sh`.

## Stages

| File | Does |
| --- | --- |
| `prioritize.py` | Builds the fetch queue: which LinkedIn URLs are still missing details, weighted toward governorates with thin coverage and surveying roles. |
| `enrich_linkedin.py` | Fetches up to N LinkedIn job pages (15s apart) and stores `JobPosting` JSON-LD into `enriched.json`. |
| `sources/hassan_allam.py` | Reads Hassan Allam's careers page (`__NEXT_DATA__` → `jobsList`), keeps Egypt-only roles (location is in `acf.job.code`), writes `ha_jobs.json`. |
| `ingest.py` | Merges all sources, applies the Egypt-only guard, maps city → governorate and title → category, upserts to Supabase, then calls `translate.py` for any row with no Arabic yet. |
| `translate.py` | Machine-translates `title`/`description` to Arabic via the keyless `clients5.google.com/translate_a/t?client=dict-chrome-ex` endpoint. |
| `fix_titles.py` | Strips English posting noise ("is hiring", "vacancy", company suffixes) before translating, and retranslates awkward long Arabic titles. Run manually when titles look bad. |
| `check_links.py` | HEAD-checks `source_url` values and writes `check_status` / `last_checked_at`. |
| `deploy.sh` | `git add -A`, commit, push to `main`. GitHub Pages rebuilds in 40-90s. |

## Data-quality rules (do not break these)

1. **Egypt only.** `is_foreign()` in `ingest.py` rejects listings whose location or source names a foreign country. An explicit Egypt signal (the word "Egypt", "مصر", or an Egyptian governorate) always wins, because Egypt-based subsidiaries carry foreign names (e.g. "Abu Dhabi Islamic Bank - Egypt" is an Egyptian bank).
2. **Two titles, both visible.** Every listing needs `title` (original) and `title_ar` (Arabic). The card and the job page show Arabic first with English directly beneath; the original English text stays on the page under "النص الأصلي".
3. **Arabic titles must read like real job titles**, not literal machine output ("Head Teller" → «أمين صندوق رئيسي», not «رئيس الصراف»). Fix with `fix_titles.py` or a direct `title_ar` update.
4. **Never invent a listing, a company, or a governorate.** If a source gives no city, the row is skipped — no guessing.
5. **No empty pages.** A governorate or category page is only published when it has at least one live listing; categories come from the data, not a hardcoded list.

## Known limits (as of 2026-12-26)

- **LinkedIn**: HTTP 429 after roughly 4-8 page fetches per pass. `eg.linkedin.com` sometimes answers when `www` is throttled. ~100 surveying URLs are still queued.
- **Orascom Construction**: Oracle Recruiting REST works (`fa-esco-saasfaprod1.fa.ocs.oraclecloud.com`, `siteNumber=CX_1001`) but returns only 8 open Egypt reqs and all say just "Egypt" with no city, so they cannot be placed in a governorate. Nothing ingested.
- **Arab Contractors**: `arabcont.com/Hiring` currently renders zero openings (empty state). Nothing to ingest.
- **Blocked sources**: Wuzzuf, Bayon, Alion, NeoJeen, Workable return 403 or no JSON-LD.
- **Amazon.jobs**: `search.json` gives ~65 Egypt jobs; already ingested.
- **Supabase magic-link sign-in** for `/admin/` was never confirmed (the email did not arrive), so the admin write path is unverified end to end. RLS is in place regardless.

## Current state (2026-12-26)

521 live jobs, 27 governorates, 15 categories, 567 URLs in `sitemap.xml`. Surveying («مساحة») = 18.
Analytics: GA4 property `sh8lna.github.io`, measurement ID `G-1N76YVYY2V`, tag on every page except `/admin/`.
