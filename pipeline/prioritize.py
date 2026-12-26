import json, os, re, subprocess
from creds import cred
DATA = os.environ.get('SH8LNA_DATA', '/tmp')

# order un-enriched items so the least-covered governorates come first
counts = {}
try:
    PAT = cred('SUPABASE_ACCESS_TOKEN','/tmp/pat.txt')
    import urllib.request
    q = "select governorate, count(*) as n from public.jobs where is_active group by 1"
    r = urllib.request.Request(
        'https://api.supabase.com/v1/projects/ulixfegclxrfyqznfxsg/database/query',
        data=json.dumps({'query': q}).encode(),
        headers={'Authorization': 'Bearer ' + PAT, 'Content-Type': 'application/json'})
    for row in json.loads(urllib.request.urlopen(r, timeout=30).read().decode()):
        counts[row['governorate']] = row['n']
except Exception as e:
    print('counts fail', e)

items = {}
for f in (os.path.join(DATA, 'li_items.json'), os.path.join(DATA, 'li_all.json')):
    try:
        for i in json.load(open(f)):
            items[i['url']] = i
    except Exception as e:
        print('load fail', f, e)
enr = json.load(open(os.path.join(DATA, 'enriched.json'))) if os.path.exists(os.path.join(DATA, 'enriched.json')) else {}

GOV_AR = {
    'cairo': 'القاهرة', 'giza': 'الجيزة', 'alexandria': 'الإسكندرية', 'qalyubia': 'القليوبية',
    'sharqia': 'الشرقية', 'dakahlia': 'الدقهلية', 'gharbia': 'الغربية', 'monufia': 'المنوفية',
    'beheira': 'البحيرة', 'port said': 'بورسعيد', 'ismailia': 'الإسماعيلية', 'suez': 'السويس',
    'asyut': 'أسيوط', 'luxor': 'الأقصر', 'aswan': 'أسوان', 'red sea': 'البحر الأحمر',
    'fayoum': 'الفيوم', 'minya': 'المنيا', 'sohag': 'سوهاج', 'damietta': 'دمياط',
    'kafr el sheikh': 'كفر الشيخ', 'beni suef': 'بني سويف', 'qena': 'قنا',
    'north sinai': 'شمال سيناء', 'south sinai': 'جنوب سيناء', 'new valley': 'الوادي الجديد', 'matrouh': 'مطروح',
}

def score(it):
    g = (it.get('query_gov') or '').lower()
    ar = GOV_AR.get(g, g)
    return counts.get(ar, 0)

todo = [(u, it) for u, it in items.items() if u not in enr]
todo.sort(key=lambda kv: (score(kv[1]), kv[0]))
print('todo', len(todo), 'counts', counts)
print('next targets:', [(t[1].get('query_gov'), t[1].get('title', '')[:30]) for t in todo[:5]])

# rewrite enrich2's todo ordering by writing a prioritized queue file
json.dump([u for u, it in todo], open(os.path.join(DATA, 'queue.json'), 'w'))
