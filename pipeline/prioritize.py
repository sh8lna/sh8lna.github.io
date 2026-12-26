import json, os, re, subprocess
from creds import cred
DATA = os.environ.get('SH8LNA_DATA', '/tmp')

# Surveying is always first. Among other items, prioritize the least-covered governorates.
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
except (Exception, SystemExit) as e:
    print('priority counts unavailable; using survey-first collected order:', type(e).__name__)

items = {}
for f in (os.path.join(DATA, 'li_items.json'), os.path.join(DATA, 'li_all.json')):
    if not os.path.exists(f):
        continue
    try:
        for i in json.load(open(f)):
            items[i['url']] = i
    except Exception as e:
        print('could not load LinkedIn candidate file', os.path.basename(f), type(e).__name__)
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

def is_surveying(it):
    title = (it.get('title') or '').lower()
    return bool(re.search(r'survey|مساح|مساحة|\bgis\b|topograph|geodes', title))

def score(it):
    g = (it.get('query_gov') or '').lower()
    ar = GOV_AR.get(g, g)
    return counts.get(ar, 0)

todo = [(u, it) for u, it in items.items() if u not in enr]
todo.sort(key=lambda kv: (0 if is_surveying(kv[1]) else 1, score(kv[1]), kv[0]))
print('todo', len(todo), 'counts', counts)
print('priority order: surveying first, then least-covered governorates')

# rewrite enrich2's todo ordering by writing a prioritized queue file
json.dump([u for u, it in todo], open(os.path.join(DATA, 'queue.json'), 'w'))
