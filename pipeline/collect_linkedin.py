#!/usr/bin/env python3
"""Collect a small, rate-limited batch from LinkedIn's public Egypt job search."""
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from linkedin_throttle import mark_rate_limited

DATA = Path(os.environ.get('SH8LNA_DATA', '/tmp'))
ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = Path(__file__).with_name('linkedin_state.json')
SEARCH_HOST = 'https://eg.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search'
LOCATION = 'Egypt'
DELAY_SECONDS = 15
MAX_SEARCH_PAGES = 2
CORE_QUERY = 'surveyor'
SECONDARY_QUERIES = [
    'security guard', 'security officer', 'حارس أمن', 'فرد أمن',
    'sales', 'engineer', 'accountant', 'customer service', 'teacher',
    'driver', 'administrative assistant',
]
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
      'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36')


def clean(value):
    value = html.unescape(re.sub(r'<[^>]+>', ' ', value or ''))
    return re.sub(r'\s+', ' ', value).strip()


def class_text(block, wanted):
    for cls in wanted:
        pat = re.compile(
            r'<([a-z][a-z0-9]*)\b[^>]*class=["\'][^"\']*\b' + re.escape(cls) +
            r'\b[^"\']*["\'][^>]*>(.*?)</\1\s*>', re.I | re.S)
        match = pat.search(block)
        if match:
            return clean(match.group(2))
    return ''


def parse_cards(page):
    cards = []
    blocks = re.findall(r'<li\b[^>]*>.*?</li\s*>', page, re.I | re.S)
    for block in blocks:
        link = re.search(r'<a\b[^>]*href=["\']([^"\']*/jobs/view/[^"\']+)["\']', block, re.I)
        if not link:
            continue
        url = urllib.parse.urljoin('https://eg.linkedin.com', html.unescape(link.group(1)))
        if not re.search(r'https?://(?:[a-z0-9-]+\.)?linkedin\.com/jobs/view/', url, re.I):
            continue
        title = class_text(block, ('base-search-card__title', 'job-search-card__title'))
        company = class_text(block, ('base-search-card__subtitle', 'job-search-card__company-name'))
        location = class_text(block, ('job-search-card__location', 'base-search-card__location'))
        if not title:
            title = clean(link.group(1).split('/jobs/view/', 1)[-1].rsplit('-', 1)[0]).replace('-', ' ')
        if not title or not company:
            continue
        cards.append({
            'url': url,
            'title': title,
            'company': company,
            # This comes from the job result card itself, not the query parameter.
            'location': location or None,
            'query_gov': location or None,
        })
    unique = {}
    for card in cards:
        unique.setdefault(card['url'], card)
    return list(unique.values())


def existing_urls():
    path = ROOT / 'data' / 'jobs.json'
    try:
        jobs = json.loads(path.read_text(encoding='utf-8')).get('jobs', [])
    except Exception:
        return set()
    return {j.get('source_url') for j in jobs if j.get('source_url')}


def load_items():
    path = DATA / 'li_items.json'
    try:
        rows = json.loads(path.read_text(encoding='utf-8'))
        return {row['url']: row for row in rows if row.get('url')}
    except Exception:
        return {}


def load_state():
    try:
        state = json.loads(STATE_PATH.read_text(encoding='utf-8'))
        return {'secondary_index': int(state.get('secondary_index', 0)) % len(SECONDARY_QUERIES)}
    except Exception:
        return {'secondary_index': 0}


def save_items(items):
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / 'li_items.json').write_text(
        json.dumps(list(items.values()), ensure_ascii=False), encoding='utf-8')


def get_page(query):
    params = urllib.parse.urlencode({'keywords': query, 'location': LOCATION, 'start': '0'})
    url = SEARCH_HOST + '?' + params
    req = urllib.request.Request(url, headers={
        'User-Agent': UA,
        'Accept-Language': 'en-US,en;q=0.9,ar;q=0.8',
        'Accept': 'text/html,application/xhtml+xml',
    })
    with urllib.request.urlopen(req, timeout=25) as response:
        return response.status, response.read().decode('utf-8', 'ignore')


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    items = load_items()
    known = existing_urls()
    before = len(items)
    state = load_state()
    secondary = SECONDARY_QUERIES[state['secondary_index']]
    queries = [CORE_QUERY, secondary]
    page_count = 0
    all_ok = True
    parsed_any = False
    rate_limited = False

    for index, query in enumerate(queries):
        try:
            status, page = get_page(query)
            page_count += 1
            if status != 200:
                print('LinkedIn search returned HTTP', status, 'after', page_count, 'pages; stopping')
                all_ok = False
                break
            cards = parse_cards(page)
            if not cards:
                print('LinkedIn search returned no parseable job cards; cursor stays put')
                all_ok = False
                break
            parsed_any = True
            for card in cards:
                if card['url'] in known:
                    continue
                items.setdefault(card['url'], card)
            print('search', index + 1, 'of', MAX_SEARCH_PAGES, 'parsed', len(cards), 'cards')
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                print('LinkedIn HTTP 429 after', page_count, 'pages; stopping without retry')
                rate_limited = True
            else:
                print('LinkedIn search failed with HTTP', exc.code, '; cursor stays put')
            all_ok = False
            break
        except Exception as exc:
            print('LinkedIn search failed:', type(exc).__name__, '; cursor stays put')
            all_ok = False
            break
        if index + 1 < len(queries):
            time.sleep(DELAY_SECONDS)

    save_items(items)
    if rate_limited:
        try:
            mark_rate_limited()
        except Exception as exc:
            print('Could not persist LinkedIn rate-limit state:', type(exc).__name__)
        raise SystemExit(75)
    if all_ok and parsed_any:
        state['secondary_index'] = (state['secondary_index'] + 1) % len(SECONDARY_QUERIES)
        STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print('candidate URLs', len(items), 'new this pass', len(items) - before,
              'next secondary query', SECONDARY_QUERIES[state['secondary_index']])
    else:
        print('candidate URLs', len(items), 'new this pass', len(items) - before,
              'secondary query will resume:', secondary)


if __name__ == '__main__':
    main()
