import json,os,time,urllib.request,urllib.error,datetime
from concurrent.futures import ThreadPoolExecutor
from creds import cred
DATA = os.environ.get('SH8LNA_DATA', '/tmp')
SB=os.environ.get('SUPABASE_URL','https://ulixfegclxrfyqznfxsg.supabase.co')
SK=cred('SUPABASE_SERVICE_KEY','/tmp/sk.txt')
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
LIMIT=int(os.environ.get('LIMIT','60'))
BUDGET=int(os.environ.get('BUDGET','90'))
def sb(path):
    r=urllib.request.Request(SB+path,headers={'apikey':SK,'Authorization':'Bearer '+SK})
    return json.loads(urllib.request.urlopen(r,timeout=40).read().decode())
rows=sb('/rest/v1/jobs?select=id,source_url,expires_at&is_active=eq.true&order=last_checked_at.asc.nullsfirst&limit=%d'%LIMIT)
print('to check',len(rows),flush=True)
start=time.time();res={'ok':0,'dead':0,'blocked':0}
def check(j):
    if time.time()-start>BUDGET: return
    st=None
    try:
        req=urllib.request.Request(j['source_url'],method='GET',headers={'User-Agent':UA})
        with urllib.request.urlopen(req,timeout=15) as f:
            st='ok' if f.status<400 else 'dead'
    except urllib.error.HTTPError as e:
        st='dead' if e.code in (404,410) else 'blocked'
    except Exception:
        st='blocked'
    res[st]=res.get(st,0)+1
    body={'last_checked_at':datetime.datetime.utcnow().isoformat()+'Z','check_status':st}
    try:
        r=urllib.request.Request(SB+'/rest/v1/jobs?id=eq.'+j['id'],data=json.dumps(body).encode(),
          headers={'apikey':SK,'Authorization':'Bearer '+SK,'Content-Type':'application/json','Prefer':'return=minimal'},method='PATCH')
        urllib.request.urlopen(r,timeout=20).read()
    except Exception: pass
with ThreadPoolExecutor(max_workers=6) as ex:
    list(ex.map(check,rows))
print(res,'elapsed',int(time.time()-start))
