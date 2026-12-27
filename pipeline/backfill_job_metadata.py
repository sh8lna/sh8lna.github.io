"""Backfill explicitly stated salary and ad-provided contact routes.

Reads only the current public jobs table and a set of source pages already
re-read from exact source_url values. It never writes or changes descriptions.
"""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from creds import cred
from job_metadata import extract_job_metadata

SB = os.environ.get("SUPABASE_URL", "https://ulixfegclxrfyqznfxsg.supabase.co")
KEY = cred("SUPABASE_SERVICE_KEY")
PAGES_PATH = Path(os.environ["SH8LNA_REREAD_PAGES"]) if os.environ.get("SH8LNA_REREAD_PAGES") else None
FIELDS = ("salary_min", "salary_max", "salary_currency", "salary_period", "salary_text", "salary_stated", "application_contacts")


def api(path, method="GET", payload=None, headers=None):
    hs = {"apikey": KEY, "Authorization": "Bearer " + KEY}
    hs.update(headers or {})
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if body is not None:
        hs["Content-Type"] = "application/json"
    req = Request(SB + path, data=body, headers=hs, method=method)
    with urlopen(req, timeout=60) as response:
        raw = response.read()
        return json.loads(raw.decode("utf-8")) if raw else None


def rows_live():
    out = []
    start = 0
    while True:
        batch = api("/rest/v1/jobs?select=id,external_id,title,source_url,description,is_active,salary_min,salary_max,salary_currency,salary_period,salary_text,salary_stated,application_contacts&is_active=eq.true&order=id.asc&limit=1000&offset=" + str(start))
        out.extend(batch)
        if len(batch) < 1000:
            return out
        start += 1000


def token_set(value):
    return set(re.findall(r"[a-z0-9]{3,}", str(value or "").lower()))


def title_matches(job_title, page_title):
    a, b = token_set(job_title), token_set(page_title)
    return bool(a and len(a & b) / max(1, len(a)) >= 0.45)


def main():
    current = rows_live()
    page_by_url = {}
    if PAGES_PATH and PAGES_PATH.exists():
        for page in json.load(PAGES_PATH.open(encoding="utf-8")):
            if page.get("url") and not page.get("error") and page.get("text"):
                page_by_url[page["url"]] = page

    patches = []
    source_rows = 0
    reread_rows = 0
    skipped_unreadable = 0
    for row in current:
        if row.get("description"):
            text = row["description"]
            source_rows += 1
        else:
            page = page_by_url.get(row.get("source_url"))
            if not page or not title_matches(row.get("title"), page.get("title")):
                skipped_unreadable += 1
                continue
            text = page.get("text") or ""
            reread_rows += 1
        metadata = extract_job_metadata(text)
        # Keep the column available but never persist a raw source line. The UI
        # renders only the parsed amount, currency and period.
        metadata["salary_text"] = None
        if any(row.get(field) != metadata.get(field) for field in FIELDS):
            patches.append({"external_id": row["external_id"], "metadata": metadata})

    changed = 0
    for item in patches:
        path = "/rest/v1/jobs?external_id=eq." + quote(str(item["external_id"]), safe="")
        api(path, method="PATCH", payload=item["metadata"], headers={"Prefer": "return=minimal"})
        changed += 1

    verified = rows_live()
    stated = [r for r in verified if r.get("salary_stated") and r.get("salary_min") is not None]
    with_contacts = [r for r in verified if r.get("application_contacts")]
    contact_types = {}
    for row in with_contacts:
        for contact in row["application_contacts"]:
            kind = contact.get("type")
            if kind:
                contact_types[kind] = contact_types.get(kind, 0) + 1
    print(json.dumps({
        "active_jobs_checked": len(current),
        "description_source_rows": source_rows,
        "source_pages_reread_and_title_matched": reread_rows,
        "missing_source_pages_skipped": skipped_unreadable,
        "rows_updated": changed,
        "active_jobs_with_stated_numeric_salary": len(stated),
        "active_jobs_with_in_site_contact": len(with_contacts),
        "contact_method_occurrences": contact_types,
        "salary_units": {str((r.get("salary_currency"), r.get("salary_period"))): sum(1 for x in stated if x.get("salary_currency") == r.get("salary_currency") and x.get("salary_period") == r.get("salary_period")) for r in stated},
    }, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
