import json,os,re,time,urllib.request,urllib.parse,datetime
from creds import cred
DATA = os.environ.get('SH8LNA_DATA', '/tmp')
SB=os.environ.get('SUPABASE_URL','https://ulixfegclxrfyqznfxsg.supabase.co')
SK=cred('SUPABASE_SERVICE_KEY')
BUDGET=int(os.environ.get('BUDGET','600'))
LIMIT=int(os.environ.get('LIMIT','400'))
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
TITLE_AR_OVERRIDES={
    'reservations agent':'موظف حجوزات',
    'officer loss prevention':'مسؤول الأمن والوقاية من الخسائر',
}
CATEGORY_OVERRIDES={'officer loss prevention':'أمن وحراسة'}
def title_key(value):
    return re.sub(r'[\s_-]+',' ',str(value or '').casefold()).strip()
def sb(path,q=''):
    u=SB+path+(('?'+q) if q else '')
    r=urllib.request.Request(u,headers={'apikey':SK,'Authorization':'Bearer '+SK,'Accept':'application/json'})
    return json.loads(urllib.request.urlopen(r,timeout=60).read().decode())
def tr(text):
    text=(text or '').strip()
    if not text: return ''
    u='https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=en&tl=ar&q='+urllib.parse.quote(text[:4800])
    for attempt in range(3):
        try:
            r=urllib.request.Request(u,headers={'User-Agent':UA})
            raw=urllib.request.urlopen(r,timeout=25).read().decode('utf-8','ignore')
            d=json.loads(raw)
            if isinstance(d,list):
                if d and isinstance(d[0],list): return ''.join(x[0] for x in d[0] if x and x[0])
                return ''.join(str(x) for x in d if isinstance(x,str))
            return str(d)
        except Exception as e:
            if '429' in str(e): time.sleep(8); continue
            time.sleep(3)
    return ''
def chunks(text,size=4000):
    text=text or ''
    parts=[];cur=''
    for para in re.split(r'(?<=[.!?])\s+|\n+',text):
        if len(cur)+len(para)>size and cur:
            parts.append(cur);cur=para
        else:
            cur=(cur+' '+para).strip()
    if cur: parts.append(cur)
    return parts[:4]
from concurrent.futures import ThreadPoolExecutor
start=time.time()
only_external_ids=os.environ.get('SH8LNA_TRANSLATE_EXTERNAL_IDS')
if only_external_ids is not None:
    new_ids=json.loads(only_external_ids)
    if new_ids:
        new_ids=[str(i) for i in new_ids if re.fullmatch(r'[A-Za-z0-9_-]+',str(i))]
        in_filter=urllib.parse.quote('('+','.join('"'+i+'"' for i in new_ids)+')',safe='')
        query='select=id,title,description&limit=%d&external_id=in.%s'%(min(1000,max(LIMIT,len(new_ids))),in_filter)
        rows=sb('/rest/v1/jobs',query)
    else:
        rows=[]
else:
    rows=sb('/rest/v1/jobs','select=id,title,description&title_ar=is.null&limit=%d'%LIMIT)
print('todo',len(rows),flush=True)
import threading
lock=threading.Lock();cnt={'done':0,'fails':0}
def work(j):
    if time.time()-start>BUDGET: return
    key=title_key(j['title'])
    t=TITLE_AR_OVERRIDES.get(key) or tr(j['title'])
    if not t:
        with lock: cnt['fails']+=1
        return
    d='\n\n'.join(x for x in [tr(p) for p in chunks(j.get('description') or '')] if x)
    body={'title_ar':t,'description_ar':d or None,'translated_at':datetime.datetime.utcnow().isoformat()+'Z'}
    if key in CATEGORY_OVERRIDES:
        body['category']=CATEGORY_OVERRIDES[key]
    try:
        r=urllib.request.Request(SB+'/rest/v1/jobs?id=eq.'+j['id'],data=json.dumps(body).encode(),
            headers={'apikey':SK,'Authorization':'Bearer '+SK,'Content-Type':'application/json','Prefer':'return=minimal'},method='PATCH')
        urllib.request.urlopen(r,timeout=30).read()
        with lock:
            cnt['done']+=1
            if cnt['done']%20==0: print('done',cnt['done'],'elapsed',int(time.time()-start),flush=True)
    except Exception as e:
        with lock: cnt['fails']+=1
    time.sleep(0.15)
with ThreadPoolExecutor(max_workers=5) as ex:
    list(ex.map(work,rows))
print('translated',cnt['done'],'fails',cnt['fails'],'elapsed',int(time.time()-start))
