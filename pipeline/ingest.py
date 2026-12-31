import json, re, os, urllib.request, datetime
from creds import cred
from location_guard import description_block_reason
from job_metadata import extract_job_metadata
from source_validation import validate_new_job_rows
DATA = os.environ.get('SH8LNA_DATA', '/tmp')

SK = cred('SUPABASE_SERVICE_KEY')
SB = os.environ.get('SUPABASE_URL','https://ulixfegclxrfyqznfxsg.supabase.co')

# Cairo Governorate's official portal lists Badr City among its new cities.
GOV = {
    'cairo': 'القاهرة', 'القاهرة': 'القاهرة', 'new cairo': 'القاهرة', 'nasr city': 'القاهرة', 'badr city': 'القاهرة', 'badr': 'القاهرة',
    'maadi': 'القاهرة', 'heliopolis': 'القاهرة', 'downtown': 'القاهرة', 'zamalek': 'القاهرة',
    'giza': 'الجيزة', 'الجيزة': 'الجيزة', '6th of october': 'الجيزة', 'sheikh zayed': 'الجيزة',
    'october': 'الجيزة', 'haram': 'الجيزة', 'dokki': 'الجيزة', 'mohandessin': 'الجيزة',
    'alexandria': 'الإسكندرية', 'الإسكندرية': 'الإسكندرية', 'اسكندرية': 'الإسكندرية',
    'qalyubia': 'القليوبية', 'banha': 'القليوبية', 'benha': 'القليوبية', 'shubra': 'القليوبية', 'qalyub': 'القليوبية',
    'sharqia': 'الشرقية', 'sharkia': 'الشرقية', 'zagazig': 'الشرقية', '10th of ramadan': 'الشرقية', 'tenth of ramadan': 'الشرقية', 'bilbeis': 'الشرقية',
    'dakahlia': 'الدقهلية', 'mansoura': 'الدقهلية', 'el mansoura': 'الدقهلية', 'mit ghamr': 'الدقهلية',
    'gharbia': 'الغربية', 'tanta': 'الغربية', 'mahalla': 'الغربية', 'el mahalla': 'الغربية',
    'monufia': 'المنوفية', 'menoufia': 'المنوفية', 'shebin': 'المنوفية', 'shibin': 'المنوفية',
    'beheira': 'البحيرة', 'behera': 'البحيرة', 'damanhour': 'البحيرة', 'kafr el dawwar': 'البحيرة',
    'kafr el sheikh': 'كفر الشيخ', 'kafr elsheikh': 'كفر الشيخ',
    'damietta': 'دمياط', 'dumyat': 'دمياط',
    'port said': 'بورسعيد', 'portsaid': 'بورسعيد',
    'ismailia': 'الإسماعيلية', 'ismailiya': 'الإسماعيلية',
    'suez': 'السويس', 'السويس': 'السويس',
    'north sinai': 'شمال سيناء', 'arish': 'شمال سيناء',
    'south sinai': 'جنوب سيناء', 'sharm el sheikh': 'جنوب سيناء', 'sharm': 'جنوب سيناء', 'dahab': 'جنوب سيناء', 'nuweiba': 'جنوب سيناء',
    'beni suef': 'بني سويف', 'benisuef': 'بني سويف',
    'fayoum': 'الفيوم', 'faiyum': 'الفيوم', 'fayyum': 'الفيوم',
    'minya': 'المنيا', 'el minya': 'المنيا', 'menia': 'المنيا',
    'asyut': 'أسيوط', 'assiut': 'أسيوط', 'assuit': 'أسيوط',
    'sohag': 'سوهاج', 'suhag': 'سوهاج',
    'qena': 'قنا', 'qina': 'قنا',
    'luxor': 'الأقصر', 'الأقصر': 'الأقصر',
    'aswan': 'أسوان', 'أسوان': 'أسوان',
    'red sea': 'البحر الأحمر', 'hurghada': 'البحر الأحمر', 'el gouna': 'البحر الأحمر', 'safaga': 'البحر الأحمر', 'marsa alam': 'البحر الأحمر',
    'new valley': 'الوادي الجديد', 'kharga': 'الوادي الجديد',
    'matrouh': 'مطروح', 'matruh': 'مطروح', 'marsa matruh': 'مطروح', 'marsa matrouh': 'مطروح', 'مطروح': 'مطروح', 'siwa': 'مطروح',
    'virtual location - egypt': None, 'egypt': None,
}

CATS = [
    ('مساحة', r'survey|مساح|\bgis\b|setting out|geodes|topograph'),
    ('تقنية معلومات وهندسة برمجيات', r'engineer|developer|software|data|devops|cloud|it |information technology|cyber|network security|information security|application security|programmer|qa |tester|sysadmin|network|architect|machine learning|ai '),
    ('أمن وحراسة', r'أمناء أمن|أمن وحراسة|فرد أمن|حارس أمن|مشرف أمن|أمن|امن|حراسة|loss prevention|\bsecurity\b|\bguard\b|safety\s*(?:&|and)\s*security'),
    ('مبيعات', r'sales|account manager|business development|business developer|key account|telesales|retail'),
    ('تسويق وتصميم', r'marketing|brand|social media|seo|content|designer|graphic|media buyer|communications'),
    ('مالية ومحاسبة', r'account|financ|audit|tax|treasur|payroll|bookkeep|controller|credit'),
    ('موارد بشرية وتوظيف', r'human resources|hr |recruit|talent|people|personnel'),
    ('ضيافة وسياحة', r'\bguest\s+experience\b|\bguest\s+relations?\b|\bfront\s*desk\b|\bhousekeep(?:ing)?\b|\bfood\s*(?:&|and)\s*beverage\b|\bf\s*&\s*b\b|\bconcierge\b|\bbell(?:man|boy|hop)?\b|\bbanquet\b|\bkitchens?\b|\bchefs?\b|\bstewards?\b|\bspa\b|\breservations?\b|\blaundry\b|تجربة الضيوف|علاقات الضيوف|علاقات النزلاء|استقبال فندقي|موظف استقبال فندقي|مكتب استقبال فندقي|مكتب الاستقبال الفندقي|تدبير فندقي|تدبير الغرف|خدمة الغرف|الأغذية والمشروبات|الاغذية والمشروبات|الأطعمة والمشروبات|الاطعمة والمشروبات|كونسيرج|بيل بوي|حامل حقائب|ولائم|مأدبة|مآدب|مطبخ|مطابخ|شيف|طاهي|طباخ|ستيوارد|غسيل الأطباق|غسيل الملابس|مغسلة فندقية|سبا|منتجع صحي|حجوزات فندقية|حجوزات'),
    ('خدمة عملاء ودعم', r'customer|support|call center|service associate|care associate|helpdesk|reception'),
    ('هندسة وصناعة', r'mechanical|electrical|civil|site engineer|production|maintenance|quality|manufactur|industrial|chemist|hse|safety'),
    ('صحة', r'nurse|doctor|pharmac|medical|clinic|health|dental|physiotherap'),
    ('تعليم وتدريب', r'teacher|tutor|instructor|education|trainer|academic'),
    ('لوجستيات ومخازن', r'logistic|warehouse|supply chain|procurement|purchas|driver|shipping|operations'),
    ('ضيافة وسياحة', r'hotel|restaurant|chef|barista|waiter|housekeep|tourism|travel|front office'),
    ('إدارة ومكتبية', r'admin|secretary|office|coordinator|assistant|manager|director|supervisor|specialist'),
    ('قانونية', r'legal|lawyer|counsel|compliance'),
]

NON_EG=('lebanon','beirut','saudi','riyadh','jeddah','uae','dubai','abu dhabi','qatar','doha','kuwait','jordan','amman','oman','muscat','bahrain','manama')
def is_foreign(country=None, *location_values):
    # Country and location only. Company names and source domains must never
    # override the job's actual location.
    if isinstance(country, dict):
        country = country.get('name') or country.get('alternateName') or country.get('@id')
    c = str(country or '').strip().lower()
    if c:
        return not ('egypt' in c or 'مصر' in c or c in ('eg', 'egy'))
    s = ' '.join(str(v or '').lower() for v in location_values)
    if 'egypt' in s or 'مصر' in s:
        return False
    return any(k in s for k in NON_EG)

def src_of(url):
    u=(url or '').lower()
    for k,v in (('linkedin.com','linkedin.com'),('amazon.jobs','amazon.jobs'),('jll.','jll.com'),('myworkdayjobs','workday'),
                ('fugro','fugro.com'),('atkinsrealis','atkinsrealis.com'),('drjobpro','drjobpro.com'),('seras.app','seras.app'),
                ('workable','workable.com'),('ecgsa.com','ecgsa.com'),('jobiglo','jobiglo.com'),
                ('sse.com.eg','sse.com.eg'),('masar.eg','masar.eg'),('naqrajobs','naqrajobs.com'),('wuzzuf','wuzzuf.net')):
        if k in u: return v
    return (url or '').split('/')[2] if url and '//' in url else 'public-source'

def classify(title):
    t = (title or '').lower()
    for name, pat in CATS:
        if re.search(pat, t):
            return name
    return 'وظائف أخرى'

def gov_of(*vals):
    for v in vals:
        if not v:
            continue
        s = str(v).lower()
        for k, g in GOV.items():
            if k in s:
                return g
    return None

def emp_type(v):
    if not v:
        return None
    v = v if isinstance(v, str) else ','.join(v)
    m = {'FULL_TIME': 'دوام كامل', 'PART_TIME': 'دوام جزئي', 'CONTRACTOR': 'تعاقد', 'TEMPORARY': 'مؤقت', 'INTERN': 'تدريب', 'full-time': 'دوام كامل', 'part-time': 'دوام جزئي', 'contract': 'تعاقد', 'internship': 'تدريب'}
    return m.get(v, v)

import html as _html
def dec(v):
    return _html.unescape(_html.unescape(v)) if isinstance(v, str) else v

rows = []
seen = set()

_amz_path = os.path.join(DATA, 'amazon.json')
for j in (json.load(open(_amz_path)) if os.path.exists(_amz_path) else []):
    g = gov_of(j.get('city'), j.get('locality'))
    if not g:
        continue
    posted = None
    try:
        posted = datetime.datetime.strptime(j['posted'], '%B %d, %Y').date().isoformat()
    except Exception:
        pass
    eid = j['external_id']
    if eid in seen:
        continue
    seen.add(eid)
    rows.append({
        'external_id': eid, 'title': j['title'], 'company': j.get('company'),
        'governorate': g, 'city': j.get('city'), 'category': classify(j['title']),
        'employment_type': emp_type(j.get('employment_type')), 'description': j.get('description'),
        'source': 'amazon.jobs', 'source_url': j['url'], 'source_listing_url': j.get('listing_url') or j['url'], 'posted_at': posted,
    })

import os as _os
if _os.path.exists(os.path.join(DATA, 'ha_jobs.json')):
    for j in json.load(open(os.path.join(DATA, 'ha_jobs.json'))):
        eid = j['external_id']
        if eid in seen: continue
        g = gov_of(j.get('city'))
        if not g:
            print('skip no-gov:', (j.get('title') or '')[:40]); continue
        seen.add(eid)
        rows.append({
            'external_id': eid, 'title': j['title'], 'company': j.get('company'),
            'governorate': g, 'city': j.get('city'), 'category': classify(j['title']),
            'employment_type': None, 'description': j.get('description'),
            'source': 'hassanallam.com', 'source_url': j['url'], 'source_listing_url': j.get('listing_url') or j['url'], 'posted_at': j.get('posted'),
        })

_new_source_feeds = (
    ('mustakbil_jobs.json', 'mustakbil.com'),
    ('marriott_jobs.json', 'marriott.com'),
)
for _filename, _default_source in _new_source_feeds:
    _feed_path = os.path.join(DATA, _filename)
    if not os.path.exists(_feed_path):
        continue
    for j in json.load(open(_feed_path, encoding='utf-8')):
        eid = j.get('external_id')
        if not eid or eid in seen:
            continue
        city = j.get('city')
        g = gov_of(city)
        if not g:
            print('skip new source without mapped Egypt governorate:', _default_source, (j.get('title') or '')[:40], '|', city)
            continue
        if is_foreign(j.get('country'), city):
            print('skip non-Egypt new source row:', _default_source, (j.get('title') or '')[:40])
            continue
        seen.add(eid)
        rows.append({
            'external_id': eid, 'title': j['title'], 'company': j.get('company'),
            'governorate': g, 'city': city, 'category': classify(j['title']),
            'employment_type': emp_type(j.get('employment_type')), 'description': None,
            'source': j.get('source') or _default_source, 'source_url': j['url'],
            'source_listing_url': j.get('listing_url') or j.get('source_listing_url') or j['url'],
            'posted_at': j.get('posted'), 'expires_at': j.get('expires'),
            'metadata': j.get('metadata'),
        })

_enr_path = os.path.join(DATA, 'enriched.json')
_enr = json.load(open(_enr_path)) if os.path.exists(_enr_path) else {}
for url, j in _enr.items():
    m = re.search(r'-(\d{6,})$', url) or re.search(r'(\d{6,})', url)
    eid = 'li-' + (m.group(1) if m else re.sub(r'\W+', '', url)[-16:])
    if eid in seen:
        continue
    g = gov_of(j.get('locality'), j.get('search_location'), j.get('query_gov'))
    if not g:
        continue
    if is_foreign(j.get('country'), j.get('locality'), j.get('region'), j.get('search_location')):
        print('skip non-egypt:', (j.get('title') or '')[:40]); continue
    seen.add(eid)
    rows.append({
        'external_id': eid, 'title': j['title'], 'company': j.get('company'),
        'governorate': g, 'city': j.get('locality') or j.get('search_location'), 'category': classify(j['title']),
        'employment_type': emp_type(j.get('employmentType')), 'description': j.get('description'),
        'source': src_of(url), 'source_url': url, 'source_listing_url': url, 'posted_at': j.get('datePosted'),
        'expires_at': j.get('validThrough'),
    })

# Description-level location guard: search-card location labels cannot override
# an explicit foreign country or relocation requirement in the fetched listing.
kept = []
blocked_by_description = 0
for r in rows:
    if description_block_reason(r.get('description')):
        blocked_by_description += 1
    else:
        kept.append(r)
rows = kept
if blocked_by_description:
    print('skip description-level foreign-location rows:', blocked_by_description)

# drop obviously non-jobs / duplicates by (title, company)
ded = {}
for r in rows:
    k = ((r['title'] or '').strip().lower(), (r['company'] or '').strip().lower())
    if k not in ded:
        ded[k] = r
rows = list(ded.values())
new_only = os.environ.get('SH8LNA_ONLY_NEW_JOBS') == '1'
verified_external_ids = []
new_external_ids = []
if new_only:
    # New-only passes may stage genuinely new IDs and retry DB rows whose
    # source was validated previously but whose static build did not finish.
    existing_by_external_id = {}
    offset = 0
    while True:
        req = urllib.request.Request(
            SB + '/rest/v1/jobs?select=id,external_id&limit=1000&offset=' + str(offset),
            headers={'apikey': SK, 'Authorization': 'Bearer ' + SK})
        with urllib.request.urlopen(req, timeout=60) as f:
            page = json.loads(f.read().decode('utf-8'))
        existing_by_external_id.update({r['external_id']: str(r['id']) for r in page if r.get('external_id') and r.get('id')})
        if len(page) < 1000:
            break
        offset += 1000

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, 'data', 'jobs.json'), encoding='utf-8') as f:
        published = json.load(f)
    published_ids = {str(r.get('id')) for r in (published.get('jobs') or []) if r.get('id')}
    source_count = len(rows)
    candidates = []
    pending_count = 0
    already_published_count = 0
    for row in rows:
        eid = row.get('external_id')
        existing_id = existing_by_external_id.get(eid)
        if existing_id and existing_id in published_ids:
            already_published_count += 1
            continue
        if existing_id:
            pending_count += 1
        candidates.append(row)
    print('new-only mode: skipped already published source rows', already_published_count,
          '| fresh rows', len(candidates) - pending_count, '| pending unpublished retries', pending_count)

    checked_rows, rejected = validate_new_job_rows(candidates)
    for row, reasons in rejected:
        print('skip source row because listing/apply route did not validate:',
              row.get('external_id'), '|', '; '.join(reasons))
    if rejected:
        print('unverified source rows skipped:', len(rejected))
    verified_external_ids = [r['external_id'] for r in checked_rows if r.get('external_id')]
    new_external_ids = list(verified_external_ids)
    rows = [r for r in checked_rows if r.get('external_id') not in existing_by_external_id]
    manifest_path = os.environ.get('SH8LNA_VERIFIED_NEW_IDS_FILE')
    if manifest_path:
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(verified_external_ids, f, ensure_ascii=False)
else:
    new_external_ids = [r['external_id'] for r in rows if r.get('external_id')]
print('rows to upsert', len(rows))

def upsert(batch):
    req = urllib.request.Request(
        SB + '/rest/v1/jobs?on_conflict=external_id',
        data=json.dumps(batch).encode(),
        headers={'apikey': SK, 'Authorization': 'Bearer ' + SK, 'Content-Type': 'application/json',
                 'Prefer': 'resolution=merge-duplicates,return=minimal'},
        method='POST')
    with urllib.request.urlopen(req, timeout=60) as f:
        return f.status


def sync_job_metadata(metadata_by_id):
    """Keep extracted fields current without changing stored descriptions."""
    if not metadata_by_id:
        return 0
    req = urllib.request.Request(
        SB + '/rest/v1/jobs?select=external_id,salary_min,salary_max,salary_currency,salary_period,salary_text,salary_stated,application_contacts&limit=1000',
        headers={'apikey': SK, 'Authorization': 'Bearer ' + SK})
    with urllib.request.urlopen(req, timeout=60) as f:
        existing = {r['external_id']: r for r in json.loads(f.read().decode('utf-8'))}
    changed = 0
    fields = ('salary_min', 'salary_max', 'salary_currency', 'salary_period', 'salary_text', 'salary_stated', 'application_contacts')
    from urllib.parse import quote
    for eid, metadata in metadata_by_id.items():
        if not eid or eid not in existing:
            continue
        metadata = {k: metadata.get(k) for k in fields}
        current = existing[eid]
        if all(current.get(k) == metadata.get(k) for k in fields):
            continue
        patch = urllib.request.Request(
            SB + '/rest/v1/jobs?external_id=eq.' + quote(str(eid), safe=''),
            data=json.dumps(metadata, ensure_ascii=False).encode('utf-8'),
            headers={'apikey': SK, 'Authorization': 'Bearer ' + SK, 'Content-Type': 'application/json',
                     'Prefer': 'return=minimal'},
            method='PATCH')
        with urllib.request.urlopen(patch, timeout=30) as f:
            if f.status not in (200, 204):
                raise RuntimeError('metadata patch returned HTTP ' + str(f.status))
        changed += 1
    return changed

metadata_by_id = {}
for row in rows:
    eid = row.get('external_id')
    if not eid:
        continue
    if row.get('description'):
        metadata_by_id[eid] = extract_job_metadata(row.get('description'))
    elif isinstance(row.get('metadata'), dict):
        metadata_by_id[eid] = row['metadata']
rows=[{k: dec(v) for k, v in r.items()} for r in rows]
KEYS=['external_id','title','company','governorate','city','category','employment_type','description','source','source_url','posted_at','expires_at']
rows=[{k: r.get(k) for k in KEYS} for r in rows]
for i in range(0, len(rows), 50):
    b = rows[i:i + 50]
    try:
        st = upsert(b)
        print('batch', i, 'status', st)
    except Exception as e:
        print('batch', i, 'ERR', e, getattr(e, 'read', lambda: b'')()[:300])
try:
    changed_metadata = sync_job_metadata(metadata_by_id)
    print('salary/contact metadata rows updated', changed_metadata)
except Exception as e:
    print('salary/contact metadata sync skipped:', str(e)[:200])

import collections
print(collections.Counter(r['governorate'] for r in rows).most_common())
# translate any new rows to Arabic (keeps originals; see /tmp/translate_jobs.py)
try:
    import subprocess, os
    env=dict(os.environ, BUDGET='150', LIMIT='200')
    if new_only:
        env['SH8LNA_TRANSLATE_EXTERNAL_IDS'] = json.dumps(new_external_ids, separators=(',', ':'))
        if not new_external_ids:
            print('translation skipped: no new job rows')
    if not new_only or new_external_ids:
        subprocess.run(['python3',os.path.join(os.path.dirname(os.path.abspath(__file__)),'translate.py')], env=env, timeout=300)
except Exception as e:
    print('translate step skipped:', str(e)[:80])
print(collections.Counter(r['source'] for r in rows))
