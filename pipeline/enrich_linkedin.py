import re, json, urllib.request, time, os, html
from concurrent.futures import ThreadPoolExecutor
from creds import cred
DATA = os.environ.get('SH8LNA_DATA', '/tmp')

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
items = {}
for f in (os.path.join(DATA, 'li_items.json'), os.path.join(DATA, 'li_all.json')):
    try:
        for i in json.load(open(f)):
            items[i['url']] = i
    except Exception as e:
        print('load fail', f, e)
enr = json.load(open(os.path.join(DATA, 'enriched.json'))) if os.path.exists(os.path.join(DATA, 'enriched.json')) else {}
order = sorted(items.items(), key=lambda kv: 0 if (kv[1].get('query_gov') or '').lower() not in ('cairo', '') else 1)
try:
    qorder = json.load(open(os.path.join(DATA, 'queue.json')))
    idx = {u: i for i, u in enumerate(qorder)}
    order = sorted(order, key=lambda kv: idx.get(kv[0], 10**9))
except Exception:
    pass
todo = [(u, it) for u, it in order if u not in enr][:10]
print('items', len(items), 'done', len(enr), 'todo', len(todo), flush=True)

start = time.time()
BUDGET = 100
lock = []

def fetch(pair):
    url, it = pair
    if time.time() - start > BUDGET:
        return None
    try:
        r = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en-US,en;q=0.9'})
        h = urllib.request.urlopen(r, timeout=20).read().decode('utf-8', 'ignore')
        d = None
        for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
            try:
                x = json.loads(b)
            except Exception:
                continue
            if x.get('@type') == 'JobPosting':
                d = x
                break
        if not d:
            return None
        loc = ((d.get('jobLocation') or {}).get('address') or {})
        desc = html.unescape(html.unescape(d.get('description') or ''))
        desc = re.sub(r'<br\s*/?>', '\n', desc)
        desc = re.sub(r'</(p|li|ul|ol|h\d)>', '\n', desc)
        desc = re.sub(r'<[^>]+>', '', desc)
        desc = re.sub(r'\n{3,}', '\n\n', html.unescape(desc)).strip()
        ident = d.get('identifier')
        return url, {
            'url': url,
            'title': d.get('title') or it['title'],
            'company': (d.get('hiringOrganization') or {}).get('name') or it.get('company'),
            'locality': loc.get('addressLocality'),
            'region': loc.get('addressRegion'),
            'datePosted': (d.get('datePosted') or '')[:10] or None,
            'validThrough': (d.get('validThrough') or '')[:10] or None,
            'employmentType': d.get('employmentType') or None,
            'description': desc[:6000],
            'identifier': ident.get('value') if isinstance(ident, dict) else None,
            'industry': d.get('industry'),
            'query_gov': it.get('query_gov'),
            'search_location': it.get('location'),
        }
    except Exception:
        return None

got = 0
with ThreadPoolExecutor(max_workers=1) as ex:
    for res in ex.map(fetch, todo):
        if res:
            enr[res[0]] = res[1]
            got += 1
            if len(enr) % 25 == 0:
                json.dump(enr, open(os.path.join(DATA, 'enriched.json'), 'w'), ensure_ascii=False)
        if time.time() - start > BUDGET:
            break
        time.sleep(15)

json.dump(enr, open(os.path.join(DATA, 'enriched.json'), 'w'), ensure_ascii=False)
print('enriched total', len(enr), 'added', got)
