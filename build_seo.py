import json, os, re, urllib.request, html, datetime, unicodedata, sys, urllib.parse, zoneinfo

SB='https://ulixfegclxrfyqznfxsg.supabase.co'
KEY='sb_publishable_zo1RzDcldgsBGg8PeJc4hA_rUCBhFJt'
ROOT=os.path.dirname(os.path.abspath(__file__))
from pipeline.source_validation import validate_apply_links
BASE='https://sh8lna.github.io'
CONTACT_EMAIL='zayed9540@gmail.com'

GOV_SLUG={'القاهرة':'cairo','الجيزة':'giza','الإسكندرية':'alexandria','القليوبية':'qalyubia','الشرقية':'sharqia','الدقهلية':'dakahlia','الغربية':'gharbia','المنوفية':'monufia','البحيرة':'beheira','كفر الشيخ':'kafr-elsheikh','دمياط':'damietta','بورسعيد':'portsaid','الإسماعيلية':'ismailia','السويس':'suez','شمال سيناء':'north-sinai','جنوب سيناء':'south-sinai','بني سويف':'beni-suef','الفيوم':'fayoum','المنيا':'minya','أسيوط':'asyut','سوهاج':'sohag','قنا':'qena','الأقصر':'luxor','أسوان':'aswan','البحر الأحمر':'red-sea','الوادي الجديد':'new-valley','مطروح':'matrouh'}
CAT_SLUG={'مساحة':('surveying','وظائف مساحة'),'أمن وحراسة':('security','وظائف أمن وحراسة'),'تقنية معلومات وهندسة برمجيات':('it','وظائف تقنية المعلومات والبرمجة'),'إدارة ومكتبية':('admin','وظائف إدارية ومكتبية'),'وظائف أخرى':('other','وظائف متنوعة'),'مبيعات':('sales','وظائف مبيعات'),'هندسة وصناعة':('engineering','وظائف هندسية وصناعية'),'لوجستيات ومخازن':('logistics','وظائف لوجستيات ومخازن'),'مالية ومحاسبة':('accounting','وظائف محاسبة ومالية'),'موارد بشرية وتوظيف':('hr','وظائف موارد بشرية'),'خدمة عملاء ودعم':('customer-service','وظائف خدمة عملاء ودعم'),'تعليم وتدريب':('education','وظائف تعليم وتدريب'),'تسويق وتصميم':('marketing','وظائف تسويق وتصميم'),'صحة':('healthcare','وظائف صحية وطبية'),'ضيافة وسياحة':('hospitality','وظائف ضيافة وسياحة'),'قانونية':('legal','وظائف قانونية')}

def esc(s): return html.escape(str(s or ''),quote=True)

def ldjson(d):
    # JSON for a <script> block: escape <, > and & so a scraped value cannot close the tag
    return json.dumps(d,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')

def safe_url(u):
    u=str(u or '').strip()
    return u if re.match(r'^https?://',u,re.I) else '#'

def t_ar(j):
    return dec(j.get('title_ar') or j.get('title') or '')

def d_ar(j):
    return j.get('description_ar') or j.get('description') or ''
def dec(s):
    v=str(s or '')
    for _ in range(3):
        n=html.unescape(v)
        if n==v: break
        v=n
    return v

def fetch_jobs():
    url=SB+'/rest/v1/jobs?select=id,external_id,title,title_ar,company,governorate,city,category,employment_type,posted_at,expires_at,source,source_url,description,description_ar,created_at,salary_min,salary_max,salary_currency,salary_period,salary_stated,application_contacts&is_active=eq.true&order=posted_at.desc.nullslast&limit=1000'
    r=urllib.request.Request(url,headers={'apikey':KEY,'Authorization':'Bearer '+KEY})
    return json.loads(urllib.request.urlopen(r,timeout=60).read().decode())

PUBLIC_FIELDS=('id','title','title_ar','company','governorate','city','category','employment_type','posted_at','expires_at','source','source_url','salary_min','salary_max','salary_currency','salary_period','salary_stated','application_contacts')
SNAPSHOT_FIELDS=('id','external_id','title','title_ar','company','governorate','city','category','employment_type','posted_at','expires_at','source','source_url','description','description_ar','salary_min','salary_max','salary_currency','salary_period','salary_stated','application_contacts')

def snapshot_jobs():
    """Full active DB snapshot for ingest changes, plus the public-feed projection."""
    today=cairo_today()
    rows=fetch_jobs()
    rows=[row for row in rows if is_unexpired(row,today)]
    snapshot=[{k:row.get(k) for k in SNAPSHOT_FIELDS} for row in rows]
    public=[{k:row.get(k) for k in PUBLIC_FIELDS} for row in rows]
    return {'cairo_date':today.isoformat(),'jobs':sorted(snapshot,key=lambda row:str(row.get('id') or '')),'public_jobs':sorted(public,key=lambda row:str(row.get('id') or ''))}

def snapshot_published_jobs():
    """Canonical snapshot from the currently published static feed."""
    path=os.path.join(ROOT,'data','jobs.json')
    with open(path,encoding='utf-8') as f: data=json.load(f)
    published_day=None
    try:
        generated=str(data.get('generated') or '').replace('Z','+00:00')
        stamp=datetime.datetime.fromisoformat(generated)
        if stamp.tzinfo is None: stamp=stamp.replace(tzinfo=datetime.timezone.utc)
        published_day=stamp.astimezone(zoneinfo.ZoneInfo('Africa/Cairo')).date().isoformat()
    except Exception:
        pass
    rows=data.get('jobs') or []
    snapshot=[{k:row.get(k) for k in PUBLIC_FIELDS} for row in rows]
    return {'cairo_date':published_day,'jobs':sorted(snapshot,key=lambda row:str(row.get('id') or ''))}

def cairo_today():
    return datetime.datetime.now(zoneinfo.ZoneInfo('Africa/Cairo')).date()

def is_unexpired(j, today=None):
    raw=str(j.get('expires_at') or '').strip()
    if not raw:
        return True
    try:
        expiry=datetime.date.fromisoformat(raw[:10])
    except (TypeError, ValueError):
        return True
    return expiry >= (today or cairo_today())

def ar_date(d):
    if not d: return ''
    try: dt=datetime.date.fromisoformat(d[:10])
    except Exception: return d
    diff=(cairo_today()-dt).days
    if diff<0: return dt.strftime('%d/%m/%Y')
    if diff==0: return 'النهاردة'
    if diff==1: return 'امبارح'
    if diff<7: return 'قبل %d أيام'%diff
    if diff<30: return 'قبل %d أسابيع'%max(2,diff//7)
    return dt.strftime('%d/%m/%Y')

def posted_date(d):
    if not d: return ''
    try: return datetime.date.fromisoformat(d[:10]).strftime('%d/%m/%Y')
    except Exception: return d

def slugify(t):
    t=unicodedata.normalize('NFKD',dec(t))
    t=re.sub(r'[^A-Za-z0-9\s-]',' ',t).strip().lower()
    t=re.sub(r'\s+','-',t)
    return t[:60].strip('-')

def job_url(j):
    s=slugify(j.get('title')) or 'job'
    return '/job/%s-%s/'%(s,str(j['id'])[:8])

def report_mailto(j):
    title=t_ar(j)
    governorate=dec(j.get('governorate') or 'مصر')
    page=BASE+job_url(j)
    source=safe_url(j.get('source_url'))
    subject='بلاغ عن إعلان وظيفة: %s - %s'%(title,governorate)
    body='الوظيفة: %s\nالشركة: %s\nالمحافظة: %s\nرابط الوظيفة على شغلنا: %s'%(title,dec(j.get('company') or ''),governorate,page)
    if source!='#':
        body+='\nرابط الإعلان الأصلي: '+source
    body+='\n\nتفاصيل البلاغ:\n'
    return 'mailto:%s?subject=%s&body=%s'%(CONTACT_EMAIL,urllib.parse.quote(subject,safe=''),urllib.parse.quote(body,safe=''))

def job_safety_block(j):
    return '<aside class="job-safety" aria-label="تنبيه من دفع الرسوم"><p><strong>ما تدفعش أي فلوس مقابل التقديم أو التعيين.</strong> لو الإعلان طلب منك رسوم، بلّغنا.</p><a class="report-link" href="%s">بلّغ عن الإعلان</a></aside>'%esc(report_mailto(j))

def initials(name):
    n=dec(name).strip()
    parts=n.split()[:2]
    return ''.join(p[0] for p in parts if p) or '؟'

GA_SNIPPET = """<script async src="https://www.googletagmanager.com/gtag/js?id=G-1N76YVYY2V"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-1N76YVYY2V');</script>"""

def head(title,desc,canonical,extra=''):
    # Keep the site name in every generated document title, including future sources.
    title_text=str(title or '')
    if 'شغلنا' not in title_text:
        title_text += ' — شغلنا'
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title_text)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
{GA_SNIPPET}
<meta property="og:type" content="website">
<meta property="og:site_name" content="شغلنا">
<meta property="og:title" content="{esc(title_text)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{BASE}/assets/li-cover-1128x191.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&family=Tajawal:wght@400;500;700&display=swap" rel="stylesheet">
<link rel="icon" href="/assets/favicon.ico" sizes="any">
<link rel="icon" type="image/svg+xml" href="/assets/logo-small.svg">
<link rel="apple-touch-icon" href="/assets/logo-128.png">
<link rel="stylesheet" href="/styles.css?v=29">{extra}"""


BLOG='https://sh8lna.blogspot.com/'
_BLOG_FALLBACK=[('إزاي تكتب CV يعدّي فلتر ATS في 2026 (خطوة بخطوة)','2026/12/cv-ats-2026.html'),
 ('أسئلة المقابلة الشائعة وإزاي تجاوبها صح (بأمثلة)','2026/12/blog-post.html'),
 ('وظايف المساحة في مصر: الشركات بتطلب إيه فعلاً','2026/12/blog-post_26.html'),
 ('إزاي تلاقي شغل قريب من محافظتك في مصر','2026/12/blog-post_211.html'),
 ('أخطاء بتخلي الشركة ترفضك من أول دقيقة','2026/12/blog-post_430.html'),
 ('شغلنا: موقع وظايف مصر وإزاي تستخدمه صح','2026/12/blog-post_725.html')]

from functools import lru_cache

@lru_cache(maxsize=1)
def blog_posts(limit=6):
    try:
        import urllib.request as _u
        req=_u.Request(BLOG+'feeds/posts/default?alt=json&max-results=%d'%limit, headers={'User-Agent':'Mozilla/5.0'})
        d=json.loads(_u.urlopen(req,timeout=8).read().decode('utf-8','ignore'))
        out=[]
        for e in d['feed'].get('entry',[])[:limit]:
            alt=[l['href'] for l in e['link'] if l['rel']=='alternate']
            if alt: out.append((e['title']['$t'], alt[0]))
        if out: return out
    except Exception:
        pass
    return [(t, BLOG+p) for t,p in _BLOG_FALLBACK[:limit]]

def related_blog_post(j, posts):
    category=dec(j.get('category') or '').lower()
    governorate=dec(j.get('governorate') or '').lower()
    job_text=' '.join(dec(j.get(k) or '') for k in ('title','title_ar','description','description_ar')).lower()
    if 'عن بعد' in job_text or 'remote' in job_text:
        patterns=[('العمل عن بعد','remote work')]
    elif governorate=='الإسكندرية':
        patterns=[('الإسكندرية','alexandria')]
    elif category=='خدمة عملاء ودعم':
        patterns=[('خدمة العملاء','call center')]
    elif category=='لوجستيات ومخازن':
        patterns=[('اللوجستيات','logistics')]
    elif category=='مالية ومحاسبة':
        patterns=[('المحاسبة','accounting')]
    elif category=='مبيعات':
        patterns=[('المبيعات','sales')]
    elif category=='مساحة':
        patterns=[('المساحة','surveying')]
    elif category=='تقنية معلومات وهندسة برمجيات':
        patterns=[('لينكد إن','linkedin profile')]
    elif category=='هندسة وصناعة' and any(x in job_text for x in ('construction','إنشاءات','مدني','civil')):
        patterns=[('الإنشاءات','construction jobs')]
    elif category=='هندسة وصناعة' and any(x in job_text for x in ('technician','فني','صيانة','maintenance','mechanic')):
        patterns=[('التخصصات الفنية','technical cv')]
    elif category=='إدارة ومكتبية' and any(x in job_text for x in ('junior','entry level','حديث التخرج','خريج')):
        patterns=[('أول شغل بعد التخرج','first job')]
    else:
        patterns=[]
    patterns.append(('قريب من محافظتك','near your governorate'))
    for terms in patterns:
        for title,url in posts:
            parsed=urllib.parse.urlparse(str(url))
            if parsed.scheme!='https' or parsed.hostname!='sh8lna.blogspot.com':
                continue
            lowered=dec(title).lower()
            if any(term in lowered for term in terms):
                return {'title':title,'url':url}
    return None

def related_blog_block(article):
    if not article:
        return ''
    url=str(article.get('url') or '')
    parsed=urllib.parse.urlparse(url)
    if parsed.scheme!='https' or parsed.hostname!='sh8lna.blogspot.com':
        return ''
    return '<aside class="related-blog"><span>دليل مرتبط من المدونة</span><a href="%s" target="_blank" rel="noopener noreferrer">%s</a></aside>'%(esc(url),esc(article.get('title') or ''))

def nav(active=''):
    def cls(k): return 'nav-link active' if active==k else 'nav-link'
    return f"""<header class="site-header"><div class="wrap header-inner">
<a class="brand" href="/" aria-label="شغلنا — الرئيسية"><img class="logo-img" src="/assets/logo.svg" alt="" width="42" height="42"><span class="brand-text"><span class="brand-name">شغلنا</span><span class="brand-tag">وظايف مصر</span></span></a>
<nav class="header-nav" aria-label="التنقل الرئيسي"><a href="/" class="{cls('home')}">الرئيسية</a><a href="/#/jobs" class="{cls('jobs')}">الوظايف</a><a href="/categories/" class="{cls('cats')}">التخصصات</a><a href="/#/saved" class="{cls('saved')}">المحفوظة</a><a href="https://sh8lna.blogspot.com/" class="nav-link" target="_blank" rel="noopener">المدونة</a><a href="/about/" class="{cls('about')}">عن الموقع</a></nav>
<a class="btn-ghost header-cta" href="/#/jobs">تصفّح الوظايف</a></div></header>"""

def footer(govs,cats):
    g=''.join('<a href="/jobs/%s/">وظائف %s</a>'%(s,esc(x)) for x,s in govs[:10])
    c=''.join('<a href="/jobs/%s/">%s</a>'%(s,esc(l)) for x,s,l in cats)
    return f"""<footer class="site-footer"><div class="wrap footer-grid">
<div class="footer-col"><div class="footer-brand"><img class="logo-img small" src="/assets/logo.svg" alt="" width="30" height="30"><span class="brand-name">شغلنا</span></div><p class="small">منصة وظايف مصرية بتجمع إعلانات حقيقية من مصادر عامة، وكل وظيفة بلينك التقديم الأصلي.</p><p class="small footer-contact"><a href="mailto:{CONTACT_EMAIL}">تواصل: {CONTACT_EMAIL}</a></p></div>
<div class="footer-col"><h4>الموقع</h4><a href="/">الرئيسية</a><a href="/#/jobs">كل الوظايف</a><a href="/#/saved">المحفوظة</a><a href="/about/">عن شغلنا</a><a href="/privacy/">سياسة الخصوصية</a></div>
<div class="footer-col"><h4>تصفّح</h4><div class="footer-links-mini">{c}</div></div>
<div class="footer-col"><h4>المحافظات</h4><div class="footer-links-mini">{g}</div></div></div>
<div class="wrap footer-blog"><h4>من المدونة</h4><div class="footer-blog-links">{''.join('<a href="%s">%s</a>'%(u,esc(t)) for t,u in blog_posts(6))}</div></div>
<div class="wrap footer-bottom"><p class="small muted">© {cairo_today().year} شغلنا — كل الوظايف ملك أصحابها، واللينكات بتودّي على المصدر الأصلي.</p></div></footer>"""

def card(j):
    fresh=''
    try:
        if j.get('posted_at') and (cairo_today()-datetime.date.fromisoformat(j['posted_at'][:10])).days<=3: fresh='<span class="badge-new">جديد</span>'
    except Exception: pass
    chips=[fresh,'<span class="chip gov">%s</span>'%esc(j['governorate'])]
    if j.get('category'): chips.append('<span class="chip">%s</span>'%esc(j['category']))
    if j.get('employment_type'): chips.append('<span class="chip type">%s</span>'%esc(j['employment_type']))
    return ('<article class="job-card"><div class="job-head"><div class="co-logo" aria-hidden="true">%s</div>'
            '<div><h3 class="job-title"><a href="%s">%s</a></h3>%s<p class="job-company">%s%s</p></div></div>'
            '<div class="chips">%s</div><div class="job-foot"><span>%s</span><a class="icon-btn" href="%s">التفاصيل</a></div></article>')%(
        esc(initials(j.get('company'))),job_url(j),esc(t_ar(j)),('' if not (j.get('title') and j.get('title_ar') and j.get('title')!=j.get('title_ar')) else '<p class="job-title-en" dir="ltr">%s</p>'%esc(j.get('title'))),esc(j.get('company') or 'شركة'),
        (' · '+esc(j['city'])) if j.get('city') else '', ''.join(chips),esc(posted_date(j.get('posted_at'))),job_url(j))

def listing_page(title,desc,h1,intro,rows,canonical,extra_head='',govs=(),cats=(),show_browse=True):
    body=''.join(card(j) for j in rows)
    browse=''
    if show_browse:
        browse=('<section class="section" style="padding-bottom:0"><div class="section-head"><h2 style="font-size:18px">تصفّح كمان</h2></div>'
          '<div class="tiles">'+''.join('<a class="tile" href="/jobs/%s/"><span>%s</span><span class="count">%d</span></a>'%(s,esc(x),n) for x,s,n in govs[:12])+''.join('<a class="tile" href="/jobs/%s/"><span>%s</span><span class="count">%d</span></a>'%(s,esc(l),n) for x,s,l,n in cats[:8])+'</div></section>')
    return f"""<!DOCTYPE html><html lang="ar" dir="rtl"><head>{head(title,desc,canonical,extra_head)}</head><body>
{nav('jobs')}<main class="wrap" style="padding-top:26px">
<nav class="crumbs small muted" aria-label="مسار"><a href="/">الرئيسية</a> / <span>{esc(h1)}</span></nav>
<div class="section-head" style="margin-top:10px"><div><h1 style="font-size:clamp(20px,3vw,28px);color:var(--navy);margin:0">{esc(h1)}</h1><p>{esc(intro)}</p></div><a class="link-more" href="/#/jobs">كل الوظايف ←</a></div>
<div class="jobs-grid">{body}</div>
{browse}
</main>{footer([(x,s) for x,s,n in govs],[(x,s,l) for x,s,l,n in cats])}</body></html>"""

def salary_label(j):
    if not j.get('salary_stated') or j.get('salary_min') is None:
        return ''
    def fmt(value):
        try:
            number=float(value)
            return format(int(number),',') if number.is_integer() else format(number,',.2f').rstrip('0').rstrip('.')
        except (TypeError,ValueError):
            return ''
    low=fmt(j.get('salary_min'))
    high=fmt(j.get('salary_max'))
    if not low: return ''
    amount=low if not high or low==high else low+'–'+high
    currency=str(j.get('salary_currency') or '').strip()
    if currency in ('$','€','£'):
        amount=currency+amount
    elif currency:
        amount=currency+' '+amount
    period={'hour':'للساعة','day':'لليوم','week':'للأسبوع','month':'للشهر','year':'للسنة'}.get(j.get('salary_period'))
    return (amount+(' '+period if period else '')).strip()

def apply_block(j):
    contacts=j.get('application_contacts') or []
    labels={'email':'قدّم بالإيميل','whatsapp':'كلّم على واتساب','phone':'اتصل على الرقم','linkedin':'تقديم على لينكد إن'}
    parts=[]
    for contact in contacts:
        if not isinstance(contact,dict): continue
        kind=contact.get('type')
        value=str(contact.get('value') or '')
        href=str(contact.get('href') or '')
        label=labels.get(kind)
        if not label or not value: continue
        if kind=='email' and re.fullmatch(r'[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}',value,re.I):
            href='mailto:'+value
        elif kind=='phone' and re.fullmatch(r'tel:\+\d{10,15}',href):
            pass
        elif kind=='whatsapp' and re.fullmatch(r'https://wa\.me/\d{10,15}',href):
            pass
        elif kind=='linkedin' and re.fullmatch(r'https://www\.linkedin\.com/(?:in|pub)/[A-Za-z0-9%._/-]+',href):
            pass
        else:
            href=''
        display=esc(value)
        if href:
            ext=' target="_blank" rel="noopener noreferrer nofollow"' if kind in ('whatsapp','linkedin') else ''
            parts.append('<a class="apply-btn" href="%s"%s>%s</a><span class="apply-detail" dir="auto">%s</span>'%(esc(href),ext,esc(label),display))
        else:
            parts.append('<span class="apply-contact-plain"><strong>%s:</strong> <bdi>%s</bdi></span>'%(esc(label),display))
    source=safe_url(j.get('source_url'))
    source_link='<a class="apply-source" href="%s" target="_blank" rel="noopener noreferrer nofollow">الإعلان الأصلي ↗</a>'%esc(source)
    if parts:
        return '<section class="apply-panel"><h2>طرق التقديم المذكورة في الإعلان</h2><div class="apply-links">%s</div><div class="apply-secondary">%s</div></section>'%(''.join(parts),source_link)
    return '<section class="apply-panel"><h2>التقديم</h2><p>الإعلان ما ذكرش وسيلة تواصل مباشرة نقدر نعرضها هنا. استخدم الإعلان الأصلي.</p><div class="apply-secondary">%s</div></section>'%source_link

def job_page(j, related_article=None, govs=(), cats=()):
    canonical=BASE+job_url(j)
    _en=dec(j.get('title') or '')
    _dual=(t_ar(j)+(' — '+_en if _en and _en!=t_ar(j) else ''))
    title='%s — %s | شغلنا'%(_dual,dec(j.get('company') or 'وظيفة'))
    desc=(d_ar(j) or 'تفاصيل الوظيفة ولينك التقديم الأصلي.')[:155].replace('\n',' ')
    posted=j.get('posted_at') or ''
    exp=j.get('expires_at') or ''
    ld={"@context":"https://schema.org","@type":"JobPosting","title":t_ar(j),
        "description":d_ar(j),
        "inLanguage":"ar",
        "datePosted":posted or None,
        "employmentType":j.get('employment_type') or None,
        "hiringOrganization":{"@type":"Organization","name":dec(j.get('company') or '')},
        "jobLocation":{"@type":"Place","address":{"@type":"PostalAddress","addressLocality":dec(j.get('city') or j.get('governorate') or ''),"addressRegion":dec(j.get('governorate') or ''),"addressCountry":"EG"}},
        "url":canonical,"directApply":True}
    if j.get('salary_stated') and j.get('salary_min') is not None and re.fullmatch(r'[A-Z]{3}',str(j.get('salary_currency') or '')):
        unit={'hour':'HOUR','day':'DAY','week':'WEEK','month':'MONTH','year':'YEAR'}.get(j.get('salary_period'))
        value={'@type':'QuantitativeValue','minValue':j.get('salary_min'),'maxValue':j.get('salary_max') or j.get('salary_min')}
        if unit: value['unitText']=unit
        ld['baseSalary']={'@type':'MonetaryAmount','currency':j['salary_currency'],'value':value}
    if exp: ld["validThrough"]=exp
    ld={k:v for k,v in ld.items() if v}
    chips=['<span class="chip gov">%s</span>'%esc(j['governorate'])]
    if j.get('category'): chips.append('<span class="chip">%s</span>'%esc(j['category']))
    if j.get('employment_type'): chips.append('<span class="chip type">%s</span>'%esc(j['employment_type']))
    if posted: chips.append('<span class="chip">نُشرت %s</span>'%esc(posted_date(posted)))
    if exp: chips.append('<span class="chip">آخر ميعاد %s</span>'%esc(ar_date(exp)))
    desc_html=''.join('<p>%s</p>'%esc(p) for p in re.split(r'\n{2,}|\r\n\r\n',d_ar(j) or 'التفاصيل الكاملة على صفحة الوظيفة الأصلية.') if p.strip())
    orig_html=('')
    if j.get('title_ar') and j.get('description'):
        orig_html='<details class="orig"><summary>النص الأصلي (إنجليزي)</summary><div class="desc" dir="ltr"><strong>%s</strong><br><br>%s</div></details>'%(esc(j.get('title') or ''),esc(j.get('description') or ''))
    return f"""<!DOCTYPE html><html lang="ar" dir="rtl"><head>{head(title,desc,canonical,'<script type="application/ld+json">%s</script>'%ldjson(ld))}</head><body>
{nav('')}<main class="detail-wrap"><div class="detail">
<nav class="crumbs small muted" aria-label="مسار"><a href="/">الرئيسية</a> / <a href="/jobs/{GOV_SLUG.get(j['governorate'],'')}/">وظائف {esc(j['governorate'])}</a> / <span>{esc(t_ar(j))}</span></nav>
<div class="job-head" style="margin-top:12px"><div class="co-logo" aria-hidden="true">{esc(initials(j.get('company')))}</div><div><h1>{esc(t_ar(j))}</h1>{('<p class="job-title-en" dir="ltr">%s</p>'%esc(j.get('title'))) if (j.get('title') and j.get('title_ar') and j.get('title')!=j.get('title_ar')) else ''}<p class="job-company">{esc(j.get('company') or '')}{(' · '+esc(j['city'])) if j.get('city') else ''}</p></div></div>
<div class="meta chips">{''.join(chips)}</div>
{('<div class="salary-block"><strong>الراتب المعلن</strong><span>%s</span></div>'%esc(salary_label(j))) if salary_label(j) else ''}
{job_safety_block(j)}
{apply_block(j)}
<div class="desc">{desc_html}</div>
{orig_html}
{related_blog_block(related_article)}
<div class="note">المصدر: {esc(j.get('source') or 'مصدر عام')} · الإعلان الأصلي هو المرجع لو فيه اختلاف أو تحديث.</div>
<a class="back-link" href="/#/jobs">← كل الوظايف</a>
</div></main>{footer([(x,s) for x,s,n in govs],[(x,s,l) for x,s,l,n in cats])}</body></html>"""

def write(path,content):
    os.makedirs(os.path.dirname(path),exist_ok=True)
    open(path,'w',encoding='utf-8').write(content)

def write_atomic(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = path + '.tmp'
    with open(temporary, 'w', encoding='utf-8') as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, path)

def build_new_jobs_only(root=None, rows=None, articles=None, eligible_external_ids=None):
    """Publish only active job IDs absent from the current static feed.

    Existing feed rows, detail pages, listings and sitemap entries are preserved.
    This is the scheduled add-only path; it avoids a full rebuild of hundreds of
    already-published pages and is safe to retry after an interrupted run.
    """
    root = root or ROOT
    feed_path = os.path.join(root, 'data', 'jobs.json')
    sitemap_path = os.path.join(root, 'sitemap.xml')
    with open(feed_path, encoding='utf-8') as f:
        feed = json.load(f)
    with open(sitemap_path, encoding='utf-8') as f:
        sitemap = f.read()
    if '</urlset>' not in sitemap:
        raise ValueError('sitemap.xml has no closing urlset')

    existing = feed.get('jobs') or []
    published_ids = {str(j.get('id')) for j in existing if j.get('id')}
    today = cairo_today()
    source_rows = fetch_jobs() if rows is None else rows
    active = [j for j in source_rows if j.get('id') and is_unexpired(j, today)]
    if eligible_external_ids is not None:
        eligible = {str(x) for x in eligible_external_ids if x}
        active = [j for j in active if str(j.get('external_id') or '') in eligible]
    additions = [j for j in active if str(j['id']) not in published_ids]
    if not additions:
        print('no unpublished active jobs; existing static output preserved')
        return 0
    additions, rejected = validate_apply_links(additions)
    for row, reasons in rejected:
        print('skip unpublished job because its apply route did not validate:',
              row.get('id'), '|', '; '.join(reasons))
    if not additions:
        print('no verified unpublished jobs; existing static output preserved')
        return 0
    if any(not j.get('governorate') for j in additions):
        raise ValueError('new job is missing governorate; no output written')

    by_gov, by_cat = {}, {}
    for j in active:
        if j.get('governorate'):
            by_gov.setdefault(j['governorate'], []).append(j)
        if j.get('category'):
            by_cat.setdefault(j['category'], []).append(j)
    govs = [(g, GOV_SLUG[g], len(by_gov[g])) for g in GOV_SLUG if by_gov.get(g)]
    cats = [(c, CAT_SLUG[c][0], CAT_SLUG[c][1], len(by_cat[c])) for c in CAT_SLUG if by_cat.get(c)]
    blog_entries = blog_posts(24) if articles is None else articles

    new_feed_rows = []
    new_pages = []
    new_urls = []
    for j in sorted(additions, key=lambda r: (r.get('posted_at') or ''), reverse=True):
        related = related_blog_post(j, blog_entries)
        item = {k: j.get(k) for k in ('id','title','title_ar','company','governorate','city','category','employment_type','posted_at','expires_at','source','source_url','salary_min','salary_max','salary_currency','salary_period','salary_stated','application_contacts')}
        item['job_page_url'] = job_url(j)
        item['related_blog_title'] = related.get('title') if related else None
        item['related_blog_url'] = related.get('url') if related else None
        new_feed_rows.append(item)
        page_path = os.path.join(root, job_url(j).strip('/'), 'index.html')
        page_html = job_page(j, related, govs, cats)
        new_pages.append((page_path, page_html))
        new_urls.append(job_url(j))

    updated_sitemap = sitemap
    missing_urls = [u for u in new_urls if BASE + u not in sitemap]
    if missing_urls:
        insertion = ''.join('  <url><loc>%s%s</loc></url>\n' % (BASE, u) for u in missing_urls)
        updated_sitemap = sitemap.replace('</urlset>', insertion + '</urlset>', 1)

    # Write each generated page atomically. If interrupted, a retry regenerates
    # pages for IDs not yet in the feed, then completes the sitemap and feed.
    for path, content in new_pages:
        write_atomic(path, content)
    if updated_sitemap != sitemap:
        write_atomic(sitemap_path, updated_sitemap)
    merged = new_feed_rows + existing
    output = {
        'generated': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'count': len(merged),
        'jobs': merged,
    }
    write_atomic(feed_path, json.dumps(output, ensure_ascii=False))
    print('added', len(new_feed_rows), 'new jobs; preserved', len(existing), 'published rows')
    return len(new_feed_rows)


def cleanup_stale_job_pages(jobs, job_root=None):
    """Remove generated detail pages whose jobs are no longer active."""
    job_root = job_root or os.path.join(ROOT, 'job')
    if not os.path.isdir(job_root):
        return 0
    active_slugs = {job_url(j).strip('/').split('/')[-1] for j in jobs}
    removed = 0
    for entry in os.scandir(job_root):
        if not entry.is_dir(follow_symlinks=False) or entry.name in active_slugs:
            continue
        index_path = os.path.join(entry.path, 'index.html')
        if not os.path.isfile(index_path) or os.path.islink(index_path):
            continue
        with open(index_path, encoding='utf-8') as page:
            content = page.read()
        # Only remove pages produced by this generator, never unrelated files.
        if '<main class="detail-wrap">' not in content or '<section class="apply-panel">' not in content:
            continue
        os.remove(index_path)
        try:
            os.rmdir(entry.path)
        except OSError:
            pass
        removed += 1
    if removed:
        print('removed stale job page routes', removed)
    return removed

def main(expiry_only=False):
    all_jobs=fetch_jobs()
    if expiry_only:
        # For a one-off expiry refresh, retain the currently published membership.
        # This prevents unrelated newly-active rows from appearing in the cleanup commit.
        with open(os.path.join(ROOT,'data','jobs.json'),encoding='utf-8') as f:
            published=json.load(f)
        published_ids={str(j.get('id')) for j in (published.get('jobs') or []) if j.get('id')}
        all_jobs=[j for j in all_jobs if str(j.get('id')) in published_ids]
    today=cairo_today()
    jobs=[j for j in all_jobs if is_unexpired(j,today)]
    print('jobs visible',len(jobs),'expired hidden',len(all_jobs)-len(jobs),'as of',today.isoformat())
    articles=blog_posts(24)
    by_gov,by_cat={},{}
    for j in jobs:
        by_gov.setdefault(j['governorate'],[]).append(j)
        if j.get('category'): by_cat.setdefault(j['category'],[]).append(j)
    govs=[(g,GOV_SLUG[g],len(by_gov[g])) for g in GOV_SLUG if by_gov.get(g)]
    cats=[(c,CAT_SLUG[c][0],CAT_SLUG[c][1],len(by_cat[c])) for c in CAT_SLUG if by_cat.get(c)]
    # static list data for the SPA (fast, CDN-cached, no runtime DB dependency)
    import time as _t
    slim=[]
    for j in jobs:
        related=related_blog_post(j,articles)
        item={k:j.get(k) for k in ('id','title','title_ar','company','governorate','city','category','employment_type','posted_at','expires_at','source','source_url','salary_min','salary_max','salary_currency','salary_period','salary_stated','application_contacts')}
        item['job_page_url']=job_url(j)
        item['related_blog_title']=related.get('title') if related else None
        item['related_blog_url']=related.get('url') if related else None
        slim.append(item)
    write(os.path.join(ROOT,'data','jobs.json'), json.dumps({'generated':_t.strftime('%Y-%m-%dT%H:%M:%SZ', _t.gmtime()),'count':len(slim),'jobs':slim},ensure_ascii=False))
    urls=['/','/about/','/privacy/']

    # job pages
    for j in jobs:
        related=related_blog_post(j,articles)
        write(os.path.join(ROOT,job_url(j).strip('/'),'index.html'),job_page(j,related,govs,cats))
        urls.append(job_url(j))
    for g,s,n in govs:
        rows=sorted(by_gov[g],key=lambda r:(r.get('posted_at') or ''),reverse=True)
        write(os.path.join(ROOT,'jobs',s,'index.html'),listing_page(
            'وظائف %s — شغلنا'%g,
            '%d وظيفة متاحة في %s، محدّثة اليوم، مع لينك التقديم الأصلي لكل وظيفة.'%(n,g),
            'وظائف %s'%g,
            '%d وظيفة حقيقية متاحة في %s دلوقتي، متجمّعة من مصادر عامة. اضغط على أي وظيفة تشوف تفاصيلها وتقدّم من صفحتها الأصلية.'%(n,g),
            rows,BASE+'/jobs/%s/'%s,govs=govs,cats=cats))
        urls.append('/jobs/%s/'%s)
    for c,s,l,n in cats:
        rows=sorted(by_cat[c],key=lambda r:(r.get('posted_at') or ''),reverse=True)
        write(os.path.join(ROOT,'jobs',s,'index.html'),listing_page(
            '%s في مصر — شغلنا'%l,
            '%d وظيفة في مجال %s في محافظات مصر، محدّثة اليوم، مع لينك التقديم الأصلي.'%(n,l.replace('وظائف ','')),
            '%s في مصر'%l,
            '%d وظيفة حقيقية في مجال %s على مستوى مصر، وكل وظيفة بلينك التقديم الأصلي.'%(n,l.replace('وظائف ','')),
            rows,BASE+'/jobs/%s/'%s,govs=govs,cats=cats))
        urls.append('/jobs/%s/'%s)
    # categories index (all categories with live counts)
    cat_rows=''.join('<a class="tile" href="/jobs/%s/"><span>%s</span><span class="count">%d</span></a>'%(s2,esc(l),n) for c,s2,l,n in cats)
    gov_rows=''.join('<a class="tile" href="/jobs/%s/"><span>%s</span><span class="count">%d</span></a>'%(s2,esc(g),n) for g,s2,n in govs)
    cat_html=listing_page('كل التخصصات — شغلنا',
        'كل تخصصات الوظايف على شغلنا بعدّاد وظايف لكل تخصص، من المساحة والهندسة للمحاسبة والمبيعات.',
        'كل التخصصات',
        'كل التصنيفات الموجودة على المنصة، وبعدد الوظايف المتاحة في كل واحد.',
        [], BASE+'/categories/', govs=govs, cats=cats, show_browse=False)
    insert='<div class="tiles">%s</div><h2 style="font-size:20px;color:var(--navy);margin:30px 0 12px">المحافظات</h2><div class="tiles">%s</div>'%(cat_rows,gov_rows)
    cat_html=cat_html.replace('</main>', insert+'</main>')
    write(os.path.join(ROOT,'categories','index.html'), cat_html)
    urls.append('/categories/')
    # about + privacy
    write(os.path.join(ROOT,'about','index.html'),listing_page('عن شغلنا','شغلنا بيجمع وظايف حقيقية من مصادر عامة وينشرها بالعربي في مكان واحد، وطرق التقديم اللي الإعلان ذكرها.','عن شغلنا','شغلنا بيجمع وظايف حقيقية من مصادر عامة — صفحات الشركات ومواقع التوظيف — وينشرها في مكان واحد بالعربي. كل وظيفة ليها وسائل التواصل اللي الإعلان ذكرها ورابط الإعلان الأصلي كاختيار إضافي، وإحنا مش بنستلم سير ذاتية.',[],BASE+'/about/',govs=govs,cats=cats))
    write(os.path.join(ROOT,'privacy','index.html'),listing_page('سياسة الخصوصية — شغلنا','شغلنا مش بيطلب حساب ولا بيانات شخصية. الوظايف المحفوظة بتتخزن على جهازك، والتقديم يتم بوسيلة التواصل المذكورة أو الصفحة الأصلية.','سياسة الخصوصية','شغلنا مش بيطلب منك حساب ولا بيانات شخصية عشان تستخدم الموقع. الوظايف المحفوظة بتتخزن على جهازك انت (LocalStorage) ومش بتتبعت لنا. التقديم بيتم باستخدام وسيلة التواصل اللي الإعلان ذكرها أو عبر صفحة الشركة أو موقع التوظيف الأصلي، وسياسة الخصوصية بتاعتهم هي اللي بتنطبق على بياناتك.',[],BASE+'/privacy/',govs=govs,cats=cats))
    # sitemap + robots
    sm=['<?xml version="1.0" encoding="UTF-8"?>','<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls: sm.append('  <url><loc>%s%s</loc></url>'%(BASE,u))
    sm.append('</urlset>')
    write(os.path.join(ROOT,'sitemap.xml'),'\n'.join(sm)+'\n')
    write(os.path.join(ROOT,'robots.txt'),'User-agent: *\nAllow: /\nDisallow: /admin/\nDisallow: /pipeline/\n\nSitemap: %s/sitemap.xml\n'%BASE)
    # footer links on home
    idx=os.path.join(ROOT,'index.html'); src=open(idx,encoding='utf-8').read()
    block=('<div class="footer-links">'+
      '<p class="small"><strong>وظايف بالمحافظة:</strong> '+' · '.join('<a href="/jobs/%s/">%s</a>'%(s,esc(g)) for g,s,n in govs)+'</p>'+
      '<p class="small"><strong>وظايف بالمجال:</strong> '+' · '.join('<a href="/jobs/%s/">%s</a>'%(s,esc(l)) for c,s,l,n in cats)+'</p></div>')
    if '<!--FOOTERLINKS-->' in src:
        src=re.sub(r'<!--FOOTERLINKS-->.*?<!--/FOOTERLINKS-->','<!--FOOTERLINKS-->'+block+'<!--/FOOTERLINKS-->',src,flags=re.S)
    open(idx,'w',encoding='utf-8').write(src)
    cleanup_stale_job_pages(jobs)
    print('pages',len(urls),'govs',len(govs),'cats',len(cats),'jobs',len(jobs))

if __name__ == '__main__':
    if '--snapshot-published-only' in sys.argv:
        print(json.dumps(snapshot_published_jobs(),ensure_ascii=False,sort_keys=True,separators=(',',':')))
    elif '--snapshot-only' in sys.argv:
        print(json.dumps(snapshot_jobs(),ensure_ascii=False,sort_keys=True,separators=(',',':')))
    elif '--expire-published-only' in sys.argv:
        main(expiry_only=True)
    elif '--add-new-only' in sys.argv:
        eligible = None
        if '--eligible-external-ids-file' in sys.argv:
            position = sys.argv.index('--eligible-external-ids-file')
            with open(sys.argv[position + 1],encoding='utf-8') as f:
                eligible = json.load(f)
        build_new_jobs_only(eligible_external_ids=eligible)
    else:
        main()
