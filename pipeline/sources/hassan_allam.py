import re,json,html,urllib.request
from creds import cred
DATA = os.environ.get('SH8LNA_DATA', '/tmp')
UA={'User-Agent':'Mozilla/5.0'}
req=urllib.request.Request('https://www.hassanallam.com/careers',headers=UA)
s=urllib.request.urlopen(req,timeout=40).read().decode('utf-8','ignore')
d=json.loads(re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>',s,re.S).group(1))
jl=d['props']['pageProps']['jobsList']
def strip(t):
    t=re.sub(r'<br\s*/?>','\n',t or '')
    t=re.sub(r'<[^>]+>',' ',t)
    t=html.unescape(t)
    return re.sub(r'[ \t]+',' ',t).strip()
out=[]
for j in jl:
    job=(j.get('acf') or {}).get('job') or {}
    loc=(job.get('code') or '').strip()
    if 'egypt' not in loc.lower():
        print('skip non-egypt:', job.get('title'), '|', loc); continue
    out.append({'external_id':'ha-%s'%j['id'],'title':(job.get('title') or j['title']['rendered']).strip(),
                'company':'Hassan Allam Holding','city':loc,'description':strip(job.get('description')),
                'url':'https://www.hassanallam.com/careers','posted':(j.get('date') or '')[:10]})
json.dump(out,open(os.path.join(DATA, 'ha_jobs.json'),'w'),ensure_ascii=False)
print('ha jobs egypt:',len(out), [o['title'] for o in out])
