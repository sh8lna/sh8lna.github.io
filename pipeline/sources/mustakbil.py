#!/usr/bin/env python3
"""Collect a bounded batch of Egypt-based Mustakbil JobPosting records.

Only structured fields needed by Shoghlna are emitted. The source description
is inspected transiently for salary/contact fields, then discarded.
"""
import json
import os
import re
import sys
import time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

DATA = os.environ.get('SH8LNA_DATA', '/tmp')
OUT = os.path.join(DATA, 'mustakbil_jobs.json')
LIST_URL = 'https://eg.mustakbil.com/jobs/egypt'
LIMIT = max(1, min(20, int(os.environ.get('MUSTAKBIL_MAX_JOBS', '10'))))
UA = 'Mozilla/5.0 (compatible; ShoghlnaJobCollector/1.0)'
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from job_metadata import extract_job_metadata, extract_salary_jsonld


class JsonLdParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.scripts = []
        self.capture = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == 'script' and dict(attrs).get('type', '').lower() == 'application/ld+json':
            self.capture = True
            self.parts = []

    def handle_data(self, data):
        if self.capture:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == 'script' and self.capture:
            self.scripts.append(''.join(self.parts))
            self.capture = False
            self.parts = []


def get_html(url):
    req = Request(url, headers={'User-Agent': UA, 'Accept': 'text/html,application/xhtml+xml'})
    with urlopen(req, timeout=30) as response:
        return response.geturl(), response.read().decode('utf-8', 'replace')


def decode_objects(html_text):
    parser = JsonLdParser()
    parser.feed(html_text)
    objects = []
    for script in parser.scripts:
        try:
            value = json.loads(script)
        except (TypeError, ValueError):
            continue
        values = value if isinstance(value, list) else [value]
        for item in values:
            if isinstance(item, dict):
                objects.append(item)
                graph = item.get('@graph')
                if isinstance(graph, list):
                    objects.extend(x for x in graph if isinstance(x, dict))
    return objects


def types_of(obj):
    value = obj.get('@type', [])
    return {value} if isinstance(value, str) else set(value or [])


def country_text(value):
    if isinstance(value, dict):
        return ' '.join(str(value.get(k, '')) for k in ('name', 'alternateName', 'identifier', '@id'))
    return str(value or '')


def is_egypt(value):
    text = country_text(value).strip().lower()
    return text in {'eg', 'egy', 'egypt'} or 'egypt' in text or 'مصر' in text


def write_rows(rows):
    os.makedirs(DATA, exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False)


def main():
    rows = []
    try:
        _, list_html = get_html(LIST_URL)
    except Exception as exc:
        write_rows(rows)
        print('Mustakbil list fetch failed:', type(exc).__name__)
        return

    listing_urls = []
    for obj in decode_objects(list_html):
        if 'ItemList' not in types_of(obj):
            continue
        for entry in obj.get('itemListElement', []) or []:
            if not isinstance(entry, dict):
                continue
            item = entry.get('item') if isinstance(entry.get('item'), dict) else entry
            candidate = item.get('url') or item.get('@id')
            if not candidate:
                continue
            candidate = urljoin(LIST_URL, str(candidate))
            parsed = urlparse(candidate)
            if parsed.hostname and parsed.hostname.lower().endswith('mustakbil.com') and '/jobs/job/' in parsed.path:
                if candidate not in listing_urls:
                    listing_urls.append(candidate)

    for index, page_url in enumerate(listing_urls[:LIMIT]):
        try:
            _, page_html = get_html(page_url)
        except Exception as exc:
            print('Mustakbil detail skipped:', type(exc).__name__)
            continue
        posting = next((obj for obj in decode_objects(page_html) if 'JobPosting' in types_of(obj)), None)
        if not posting:
            continue
        metadata = extract_job_metadata(posting.get('description'))
        structured_salary = extract_salary_jsonld(posting.get('baseSalary'))
        if structured_salary:
            metadata.update(structured_salary)
        # Drop the source description after extracting only explicit salary and
        # contact fields; the description is never written to the feed.
        posting.pop('description', None)

        job_locations = posting.get('jobLocation') or []
        if isinstance(job_locations, dict):
            job_locations = [job_locations]
        selected = None
        for item in job_locations:
            if not isinstance(item, dict):
                continue
            address = item.get('address') or {}
            if isinstance(address, list):
                address = address[0] if address else {}
            if not isinstance(address, dict) or not is_egypt(address.get('addressCountry')):
                continue
            city = address.get('addressLocality') or address.get('addressRegion')
            if isinstance(city, dict):
                city = city.get('name') or city.get('alternateName')
            if city and str(city).strip().lower() not in {'egypt', 'anywhere in egypt'}:
                selected = (str(city).strip(), address.get('addressCountry'))
                break
        if not selected:
            continue

        title = str(posting.get('title') or '').strip()
        company_obj = posting.get('hiringOrganization') or {}
        company = company_obj.get('name') if isinstance(company_obj, dict) else str(company_obj)
        canonical = posting.get('url') or page_url
        canonical = urljoin(page_url, str(canonical))
        if urlparse(canonical).hostname is None or not urlparse(canonical).hostname.lower().endswith('mustakbil.com'):
            canonical = page_url
        identifier = posting.get('identifier')
        if isinstance(identifier, dict):
            identifier = identifier.get('value') or identifier.get('name')
        if isinstance(identifier, dict):
            identifier = identifier.get('value')
        if not identifier:
            match = re.search(r'/jobs/job/(\d+)', page_url)
            identifier = match.group(1) if match else page_url.rsplit('/', 1)[-1]
        if not title or not company:
            continue

        rows.append({
            'external_id': 'mustakbil-' + re.sub(r'[^A-Za-z0-9_-]+', '-', str(identifier)).strip('-'),
            'title': title,
            'company': str(company).strip(),
            'city': selected[0],
            'country': 'EG',
            'employment_type': posting.get('employmentType'),
            'source': 'mustakbil.com',
            # Mustakbil marks these postings directApply=false. Its canonical
            # job detail page is the live application entry point.
            'url': canonical,
            'listing_url': page_url,
            'posted': posting.get('datePosted'),
            'expires': posting.get('validThrough'),
            'metadata': metadata,
        })
        if index + 1 < min(LIMIT, len(listing_urls)):
            time.sleep(0.25)

    write_rows(rows)
    print('Mustakbil Egypt JobPosting rows:', len(rows), '(limit', LIMIT, ')')


if __name__ == '__main__':
    main()
