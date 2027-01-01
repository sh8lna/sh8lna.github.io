#!/usr/bin/env python3
import re, json, urllib.request, urllib.error, time, os, html
from creds import cred
from linkedin_throttle import mark_rate_limited
DATA = os.environ.get('SH8LNA_DATA', '/tmp')

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
items = {}
for f in (os.path.join(DATA, 'li_items.json'), os.path.join(DATA, 'li_all.json')):
    if not os.path.exists(f):
        continue
    try:
        for i in json.load(open(f)):
            items[i['url']] = i
    except Exception as e:
        print('could not load LinkedIn candidate file', os.path.basename(f), type(e).__name__)
enr_path = os.path.join(DATA, 'enriched.json')
enr = json.load(open(enr_path)) if os.path.exists(enr_path) else {}
order = sorted(items.items(), key=lambda kv: 0 if (kv[1].get('query_gov') or '').lower() not in ('cairo', '') else 1)
try:
    qorder = json.load(open(os.path.join(DATA, 'queue.json')))
    idx = {u: i for i, u in enumerate(qorder)}
    order = sorted(order, key=lambda kv: idx.get(kv[0], 10**9))
except Exception:
    pass
MAX_DETAILS = min(3, max(0, int(os.environ.get('LINKEDIN_DETAIL_LIMIT', '3'))))
todo = [(u, it) for u, it in order if u not in enr][:MAX_DETAILS]
print('items', len(items), 'done', len(enr), 'todo', len(todo), flush=True)

start = time.time()
BUDGET = 150
DELAY_SECONDS = 15


def fetch(pair):
    url, it = pair
    if time.time() - start > BUDGET:
        return None
    try:
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en-US,en;q=0.9'})
        with urllib.request.urlopen(req, timeout=20) as response:
            page = response.read().decode('utf-8', 'ignore')
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            return 'RATE_LIMITED'
        print('LinkedIn detail HTTP', exc.code, 'for one result')
        return None
    except Exception as exc:
        print('LinkedIn detail request failed:', type(exc).__name__)
        return None

    posting = None
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        try:
            value = json.loads(block)
        except Exception:
            continue
        if isinstance(value, dict) and value.get('@type') == 'JobPosting':
            posting = value
            break
    if not posting:
        return None

    address = ((posting.get('jobLocation') or {}).get('address') or {})
    country = address.get('addressCountry')
    if isinstance(country, dict):
        country = country.get('name') or country.get('alternateName') or country.get('@id')
    desc = html.unescape(html.unescape(posting.get('description') or ''))
    desc = re.sub(r'<br\s*/?>', '\n', desc)
    desc = re.sub(r'</(p|li|ul|ol|h\d)>', '\n', desc)
    desc = re.sub(r'<[^>]+>', '', desc)
    desc = re.sub(r'\n{3,}', '\n\n', html.unescape(desc)).strip()
    ident = posting.get('identifier')
    return url, {
        'url': url,
        'title': posting.get('title') or it.get('title'),
        'company': (posting.get('hiringOrganization') or {}).get('name') or it.get('company'),
        'locality': address.get('addressLocality'),
        'region': address.get('addressRegion'),
        'country': country,
        'datePosted': (posting.get('datePosted') or '')[:10] or None,
        'validThrough': (posting.get('validThrough') or '')[:10] or None,
        'employmentType': posting.get('employmentType') or None,
        'description': desc[:6000],
        'identifier': ident.get('value') if isinstance(ident, dict) else None,
        'industry': posting.get('industry'),
        'query_gov': it.get('query_gov'),
        # This location is copied from the job card, never from the query parameter.
        'search_location': it.get('location'),
    }


got = 0
rate_limited = False
for index, pair in enumerate(todo):
    result = fetch(pair)
    if result == 'RATE_LIMITED':
        print('LinkedIn HTTP 429; stopping details for this pass and preserving the remaining queue')
        rate_limited = True
        break
    if result:
        enr[result[0]] = result[1]
        got += 1
        if len(enr) % 25 == 0:
            json.dump(enr, open(enr_path, 'w'), ensure_ascii=False)
    if time.time() - start > BUDGET:
        print('LinkedIn detail time budget reached; remaining results stay queued')
        break
    if index + 1 < len(todo):
        time.sleep(DELAY_SECONDS)

json.dump(enr, open(enr_path, 'w'), ensure_ascii=False)
print('enriched total', len(enr), 'added', got)
if rate_limited:
    try:
        mark_rate_limited()
    except Exception as exc:
        print('Could not persist LinkedIn rate-limit state:', type(exc).__name__)
    raise SystemExit(75)
