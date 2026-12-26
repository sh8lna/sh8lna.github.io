import json,os,re,time,urllib.request,urllib.parse,datetime
from concurrent.futures import ThreadPoolExecutor
from creds import cred
DATA = os.environ.get('SH8LNA_DATA', '/tmp')
SB=os.environ.get('SUPABASE_URL','https://ulixfegclxrfyqznfxsg.supabase.co')
SK=cred('SUPABASE_SERVICE_KEY','/tmp/sk.txt')
UA='Mozilla/5.0'
NOISE=[r'\bis hiring\b.*$',r'\bhiring\b\s*[:\-–]?\s*',r'\bwe are hiring\b',r'\bvacancy\b',r'\bjob opportunity\b',
       r'\bwanted\b',r'\burgent(ly)?\b',r'\bneeded\b',r'\brequired\b',r'^\s*(new|urgent)\s+',r'\bm/f/d\b',r'\bH/\s*F\b',
       r'\bat\s+[A-Z][\w&.\- ]{2,40}$',r'\s*\|\s*.*$',r'\s*[-–]\s*[A-Z][\w&.\- ]{2,40}$']
BAD_AR=('يقوم','بتعيين','تعلن','تبحث عن','مطلوب لدى','وظيفة شاغرة','تويظف','توظّف','تعيين','لدى شركة')
def clean(t):
    s=re.sub(r'\s+',' ',t or '').strip()
    for p in NOISE:
        s2=re.sub(p,'',s,flags=re.I).strip(' -–|:,')
        if s2 and len(s2)>=3: s=s2
    return s.strip()
def tr(text):
    u='https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=en&tl=ar&q='+urllib.parse.quote(text[:600])
    for _ in range(3):
        try:
            r=urllib.request.Request(u,headers={'User-Agent':UA})
            d=json.loads(urllib.request.urlopen(r,timeout=20).read().decode('utf-8','ignore'))
            if isinstance(d,list):
                if d and isinstance(d[0],list): return ''.join(x[0] for x in d[0] if x and x[0])
                return ''.join(str(x) for x in d if isinstance(x,str))
            return str(d)
        except Exception as e:
            if '429' in str(e): time.sleep(6); continue
            time.sleep(2)
    return ''
def sb(path):
    r=urllib.request.Request(SB+path,headers={'apikey':SK,'Authorization':'Bearer '+SK})
    return json.loads(urllib.request.urlopen(r,timeout=40).read().decode())
rows=sb('/rest/v1/jobs?select=id,title,title_ar&is_active=eq.true&limit=1000')
print('rows',len(rows),flush=True)
start=time.time();ch={'n':0}
def work(j):
    en=j['title'] or ''; ar=j['title_ar'] or ''
    cl=clean(en)
    need = (cl and cl.lower()!=en.lower()) or (len(ar)>55) or any(b in ar for b in BAD_AR)
    if not need: return
    new=tr(cl or en)
    if not new or new.strip()==ar.strip(): return
    try:
        r=urllib.request.Request(SB+'/rest/v1/jobs?id=eq.'+j['id'],data=json.dumps({'title_ar':new}).encode(),
          headers={'apikey':SK,'Authorization':'Bearer '+SK,'Content-Type':'application/json','Prefer':'return=minimal'},method='PATCH')
        urllib.request.urlopen(r,timeout=20).read()
        ch['n']+=1
        if ch['n']%40==0: print('fixed',ch['n'],flush=True)
    except Exception: pass
    time.sleep(0.1)
with ThreadPoolExecutor(max_workers=5) as ex:
    list(ex.map(work,rows))
print('titles improved',ch['n'],'elapsed',int(time.time()-start))
