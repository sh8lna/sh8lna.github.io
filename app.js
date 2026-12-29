/* شغلنا — واجهة الوظايف (Supabase public read + localStorage للحفظ) */
(function () {
  'use strict';
  var SB = 'https://ulixfegclxrfyqznfxsg.supabase.co';
  var KEY = 'sb_publishable_zo1RzDcldgsBGg8PeJc4hA_rUCBhFJt';
  var app = document.getElementById('app');
  var jobs = [];
  var state = { q: '', company: '', gov: '', cat: '', type: '', days: '', salaryStatedOnly: false, sort: 'new' };
  var SAVED = 'sh8lna_saved', VIEWED = 'sh8lna_viewed';
  var SITE_CONTACT = 'zayed9540@gmail.com';

  function dec(s){var v=String(s==null?'':s);for(var i=0;i<3&&v.indexOf('&')!==-1;i++){var n=v.replace(/&amp;/g,'&').replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&quot;/g,'"').replace(/&#0?39;/g,"'").replace(/&apos;/g,"'").replace(/&nbsp;/g,' ');if(n===v)break;v=n;}return v;}
  function esc(s){return dec(s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  function safeUrl(u){var s=String(u==null?'':u).trim();return /^https?:\/\//i.test(s)?s:'#';}
  function cairoToday(){
    try{
      var p={};new Intl.DateTimeFormat('en-CA',{timeZone:'Africa/Cairo',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).forEach(function(x){if(x.type!=='literal')p[x.type]=x.value;});
      return p.year+'-'+p.month+'-'+p.day;
    }catch(e){return new Date().toISOString().slice(0,10);}
  }
  function isUnexpired(j){var d=String(j&&j.expires_at||'').slice(0,10);return !/^\d{4}-\d{2}-\d{2}$/.test(d)||d>=cairoToday();}
  function jobPageUrl(j){
    var p=String(j&&j.job_page_url||'');
    if(/^\/job\/[A-Za-z0-9-]+\/$/.test(p))return location.origin+p;
    var title=dec(j&&j.title||'').normalize('NFKD').replace(/[^A-Za-z0-9\s-]/g,' ').trim().toLowerCase().replace(/\s+/g,'-').slice(0,60).replace(/-+$/,'')||'job';
    return location.origin+'/job/'+title+'-'+String(j&&j.id||'').slice(0,8)+'/';
  }
  function reportHref(j){
    var title=tAr(j),governorate=String(j.governorate||'مصر'),source=safeUrl(j.source_url);
    var subject='بلاغ عن إعلان وظيفة: '+title+' - '+governorate;
    var lines=['الوظيفة: '+title,'الشركة: '+String(j.company||''),'المحافظة: '+governorate,'رابط الوظيفة على شغلنا: '+jobPageUrl(j)];
    if(source!=='#')lines.push('رابط الإعلان الأصلي: '+source);
    lines.push('','تفاصيل البلاغ:');
    return 'mailto:'+SITE_CONTACT+'?subject='+encodeURIComponent(subject)+'&body='+encodeURIComponent(lines.join('\n'));
  }
  function jobSafetyBlock(j){return '<aside class="job-safety" aria-label="تنبيه من دفع الرسوم"><p><strong>ما تدفعش أي فلوس مقابل التقديم أو التعيين.</strong> لو الإعلان طلب منك رسوم، بلّغنا.</p><a class="report-link" href="'+esc(reportHref(j))+'">بلّغ عن الإعلان</a></aside>';}
  function relatedBlogBlock(j){
    var title=String(j.related_blog_title||''),url=String(j.related_blog_url||'');
    if(!title||!/^https:\/\/sh8lna\.blogspot\.com\//.test(url))return '';
    return '<aside class="related-blog"><span>دليل مرتبط من المدونة</span><a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+esc(title)+'</a></aside>';
  }
  function $(id){return document.getElementById(id);}
  function ls(k){try{return JSON.parse(localStorage.getItem(k)||'[]');}catch(e){return [];}}
  function lsSet(k,v){try{localStorage.setItem(k,JSON.stringify(v));}catch(e){}}
  function savedIds(){return ls(SAVED);}
  function isSaved(id){return savedIds().indexOf(id)!==-1;}
  function toggleSave(id){
    var a=savedIds(),i=a.indexOf(id);
    if(i===-1){a.unshift(id);toast('اتحفظت في المحفوظة');}else{a.splice(i,1);toast('اتشالت من المحفوظة');}
    lsSet(SAVED,a.slice(0,200));render();
  }
  function pushViewed(id){
    var a=ls(VIEWED).filter(function(x){return x!==id;});
    a.unshift(id);lsSet(VIEWED,a.slice(0,50));
  }
  function arDate(d){
    if(!d)return '';
    try{var dt=new Date(d+'T00:00:00');var diff=Math.floor((Date.now()-dt.getTime())/86400000);
      if(diff<=0)return 'النهاردة';if(diff===1)return 'امبارح';if(diff<7)return 'قبل '+diff+' أيام';
      if(diff<30)return 'قبل '+Math.floor(diff/7)+' أسابيع';
      return dt.toLocaleDateString('ar-EG',{day:'numeric',month:'long',year:'numeric'});}catch(e){return '';}
  }
  function postedDate(d){
    if(!d)return '';
    var s=String(d).slice(0,10);
    var m=/^([0-9]{4})-([0-9]{2})-([0-9]{2})$/.exec(s);
    return m?m[3]+'/'+m[2]+'/'+m[1]:String(d);
  }
  function daysAgo(d){if(!d)return 9999;try{return Math.floor((Date.now()-new Date(d+'T00:00:00').getTime())/86400000);}catch(e){return 9999;}}
  function initials(name){
    var n=dec(name||'?').trim();if(!n)return '؟';
    var parts=n.split(/\s+/).slice(0,2);
    return parts.map(function(p){return p.charAt(0);}).join('');
  }
  function toast(msg){
    var t=document.createElement('div');t.className='toast';t.textContent=msg;
    document.body.appendChild(t);setTimeout(function(){t.remove();},2200);
  }
  var toastCss='.toast{position:fixed;inset-inline:0;bottom:24px;margin:auto;width:max-content;background:#0b1b34;color:#fff;padding:10px 18px;border-radius:999px;font-size:13px;z-index:99;box-shadow:0 10px 30px rgba(0,0,0,.25)}';
  (function(){var s=document.createElement('style');s.textContent=toastCss;document.head.appendChild(s);})();

  async function loadJobs(){
    try{
      var r=await fetch('data/jobs.json?v='+Date.now());
      if(r.ok){var d=await r.json();if(d&&d.jobs&&d.jobs.length)return d.jobs.filter(isUnexpired);}
    }catch(e){}
    var url=SB+'/rest/v1/jobs?select=id,title,title_ar,company,governorate,city,category,employment_type,posted_at,expires_at,source,source_url,salary_min,salary_max,salary_currency,salary_period,salary_stated,application_contacts&is_active=eq.true&order=posted_at.desc.nullslast&limit=1000';
    var r2=await fetch(url,{headers:{apikey:KEY,Authorization:'Bearer '+KEY}});
    if(!r2.ok)throw new Error('HTTP '+r2.status);
    return (await r2.json()).filter(isUnexpired);
  }

  function tAr(j){return dec(j.title_ar||j.title||'');}
  function dAr(j){return j.description_ar||j.description||'';}
  function counts(key){var s={};jobs.forEach(function(j){if(j[key])s[j[key]]=(s[j[key]]||0)+1;});return s;}
  function sortedKeys(obj){return Object.keys(obj).sort(function(a,b){return obj[b]-obj[a];});}

  function filtered(){
    var q=state.q.trim().toLowerCase(),co=state.company.trim().toLowerCase();
    var out=jobs.filter(function(j){
      if(state.gov&&j.governorate!==state.gov)return false;
      if(state.cat&&j.category!==state.cat)return false;
      if(state.type&&j.employment_type!==state.type)return false;
      if(state.salaryStatedOnly&&!(j.salary_stated&&j.salary_min!=null))return false;
      if(state.days&&daysAgo(j.posted_at)>Number(state.days))return false;
      if(co&&String(j.company||'').toLowerCase().indexOf(co)===-1)return false;
      if(q){var hay=[j.title,j.title_ar,j.company,j.city,j.category,j.employment_type,j.governorate].join(' ').toLowerCase();if(hay.indexOf(q)===-1)return false;}
      return true;
    });
    out.sort(function(a,b){
      var A=a.posted_at||'',B=b.posted_at||'';
      if(state.sort==='old')return A<B?-1:A>B?1:0;
      return A>B?-1:A<B?1:0;
    });
    return out;
  }

  function card(j){
    var saved=isSaved(j.id),fresh=daysAgo(j.posted_at)<=3;
    return '<article class="job-card fade-up">'+
      '<div class="job-head"><div class="co-logo" aria-hidden="true">'+esc(initials(j.company))+'</div>'+
        '<div><h3 class="job-title"><a href="#/job/'+esc(j.id)+'">'+esc(tAr(j))+'</a></h3>'+
        ((j.title&&j.title_ar&&j.title!==j.title_ar)?'<p class="job-title-en" dir="ltr">'+esc(j.title)+'</p>':'')+
        '<p class="job-company">'+esc(j.company||'شركة')+(j.city?' · '+esc(j.city):'')+'</p></div></div>'+
      '<div class="chips">'+(fresh?'<span class="badge-new">جديد</span>':'')+
        '<span class="chip gov">'+esc(j.governorate||'مصر')+'</span>'+
        (j.category?'<span class="chip">'+esc(j.category)+'</span>':'')+
        (j.employment_type?'<span class="chip type">'+esc(j.employment_type)+'</span>':'')+
      '</div>'+
      '<div class="job-foot"><span>'+esc(postedDate(j.posted_at))+'</span><div class="card-actions">'+
        '<button class="icon-btn'+(saved?' on':'')+'" data-save="'+esc(j.id)+'" aria-pressed="'+saved+'" title="حفظ الوظيفة">'+(saved?'محفوظة':'حفظ')+'</button>'+
        '<button class="icon-btn" data-share="'+esc(j.id)+'" title="مشاركة">مشاركة</button>'+
        '<a class="icon-btn" href="#/job/'+esc(j.id)+'">التفاصيل</a>'+
      '</div></div></article>';
  }

  function searchPanel(){
    var g=counts('governorate'),c=counts('category');
    return '<section class="hero"><div class="wrap">'+
      '<h1>شغلنا، مستقبلك المهني يبدأ من هنا</h1>'+
      '<p class="lead">اكتشف أحدث فرص العمل في جميع محافظات مصر — وتفاصيل الإعلان وطرق التواصل اللي ذكرها.</p>'+
      '<div class="search-panel">'+
        '<div class="fld"><label for="sq">اسم الوظيفة</label><input id="sq" type="search" placeholder="مثال: محاسب، مهندس مدني" value="'+esc(state.q)+'"></div>'+
        '<div class="fld"><label for="sco">اسم الشركة</label><input id="sco" type="search" placeholder="مثال: Amazon" value="'+esc(state.company)+'"></div>'+
        '<div class="fld"><label for="sgov">المحافظة</label><select id="sgov"><option value="">كل المحافظات</option>'+sortedKeys(g).map(function(k){return '<option'+(state.gov===k?' selected':'')+'>'+esc(k)+'</option>';}).join('')+'</select></div>'+
        '<div class="fld"><label for="scat">المجال</label><select id="scat"><option value="">كل المجالات</option>'+sortedKeys(c).map(function(k){return '<option'+(state.cat===k?' selected':'')+'>'+esc(k)+'</option>';}).join('')+'</select></div>'+
        '<button class="btn" id="sgo">ابحث</button>'+
      '</div>'+
      '<div class="hero-cats"><span class="label">التخصصات:</span>'+sortedKeys(c).map(function(k){return '<a class="hero-cat" href="#/cat/'+encodeURIComponent(k)+'">'+esc(k)+' <b>'+c[k]+'</b></a>';}).join('')+'</div>'+
      '<div class="hero-stats"><span><b>'+jobs.length+'</b> وظيفة متاحة</span><span><b>'+Object.keys(g).length+'</b> محافظة</span><span><b>'+Object.keys(c).length+'</b> مجال</span></div>'+
    '</div></section>';
  }

  function tiles(obj,prefix,limit){
    var keys=sortedKeys(obj);if(limit)keys=keys.slice(0,limit);
    return '<div class="tiles">'+keys.map(function(k){
      return '<a class="tile" href="#/'+prefix+'/'+encodeURIComponent(k)+'"><span>'+esc(k)+'</span><span class="count">'+obj[k]+'</span></a>';
    }).join('')+'</div>';
  }

  function homeView(){
    var g=counts('governorate'),c=counts('category');
    var newest=jobs.slice().sort(function(a,b){return (b.posted_at||'')>(a.posted_at||'')?1:-1;}).slice(0,6);
    var featured=jobs.filter(function(j){return j.company&&j.description&&daysAgo(j.posted_at)<=14;}).slice(0,4);
    app.innerHTML=searchPanel()+
      '<section class="section"><div class="wrap"><div class="section-head"><div><h2>وظايف مضافة حديثاً</h2><p>آخر الإعلانات اللي وصلت للمنصة</p></div><a class="link-more" href="#/jobs">كل الوظايف ←</a></div>'+
        '<div class="jobs-grid">'+newest.map(card).join('')+'</div></div></section>'+
      (featured.length?'<section class="section" style="padding-top:0"><div class="wrap"><div class="section-head"><div><h2>وظايف مختارة</h2><p>إعلانات حديثة بتفاصيل كاملة وشركة معروفة</p></div></div><div class="jobs-grid">'+featured.map(card).join('')+'</div></div></section>':'')+
      '<section class="section" style="padding-top:0"><div class="wrap"><div class="section-head"><div><h2>التخصصات الأكثر طلباً</h2><p>اضغط على أي مجال تشوف وظايفه</p></div></div>'+tiles(c,'cat')+'</div></section>'+
      '<section class="section" style="padding-top:0"><div class="wrap"><div class="section-head"><div><h2>تصفّح حسب المحافظة</h2><p>الـ27 محافظة، وكل واحدة فيها وظايفها</p></div></div>'+tiles(g,'gov')+'</div></section>'+
      '<section class="section" style="padding-top:0"><div class="wrap"><div class="section-head"><div><h2>إزاي تستخدم شغلنا</h2><p>تلات خطوات وبس</p></div></div><div class="steps">'+
        '<div class="step"><div class="n">1</div><h3>ابحث</h3><p class="small muted">اختار محافظتك ومجالك، أو اكتب اسم الوظيفة أو الشركة.</p></div>'+
        '<div class="step"><div class="n">2</div><h3>افتح التفاصيل</h3><p class="small muted">اقرا الوصف والمهام والشروط، واحفظ الوظيفة لو عايز ترجع لها.</p></div>'+
        '<div class="step"><div class="n">3</div><h3>قدّم من المصدر</h3><p class="small muted">زرار التقديم بيوديك على صفحة الشركة الأصلية، وهناك تبعت بياناتك.</p></div>'+
      '</div></div></section>'+
      '<section class="section" style="padding-top:0"><div class="wrap"><div class="section-head"><div><h2>ليه شغلنا؟</h2></div></div><div class="why">'+
        '<div class="why-item"><h3>وظايف حقيقية بس</h3><p>كل إعلان متجمّع من مصدر عام ومعاه لينك أصلي. مفيش وظايف مكتوبة بالإيد.</p></div>'+
        '<div class="why-item"><h3>كل مصر مش القاهرة بس</h3><p>الـ27 محافظة موجودة، مش المدينتين الكبار بس.</p></div>'+
        '<div class="why-item"><h3>مفيش تسجيل ولا CV</h3><p>مش بنطلب منك حساب ولا سيرة ذاتية. بتدوّر وتقدّم من عند الشركة.</p></div>'+
        '<div class="why-item"><h3>مجاني بالكامل</h3><p>مفيش نسخة مدفوعة ولا إعلانات بتطلب بياناتك.</p></div>'+
      '</div></div></section>';
    wireSearch();
  }

  function wireSearch(){
    function apply(){
      state.q=($('sq')||{}).value||'';state.company=($('sco')||{}).value||'';
      state.gov=($('sgov')||{}).value||'';state.cat=($('scat')||{}).value||'';
      location.hash='#/jobs';
    }
    if($('sgo'))$('sgo').onclick=apply;
    ['sq','sco'].forEach(function(id){var el=$(id);if(el)el.addEventListener('keydown',function(e){if(e.key==='Enter')apply();});});
    ['sgov','scat'].forEach(function(id){var el=$(id);if(el)el.addEventListener('change',apply);});
  }

  function jobsView(){
    var f=filtered(),g=counts('governorate'),c=counts('category'),types=counts('employment_type');
    var statedSalaryCount=jobs.filter(function(j){return j.salary_stated&&j.salary_min!=null;}).length;
    var opts=function(obj,cur,all){return '<option value="">'+all+'</option>'+sortedKeys(obj).map(function(k){return '<option'+(cur===k?' selected':'')+'>'+esc(k)+'</option>';}).join('');};
    app.innerHTML='<div class="wrap jobs-layout">'+
      '<aside class="filters"><h3>فلترة النتايج</h3>'+
        '<div class="fld"><label for="fq">اسم الوظيفة</label><input id="fq" type="search" placeholder="اكتب كلمة…" value="'+esc(state.q)+'"></div>'+
        '<div class="fld"><label for="fco">الشركة</label><input id="fco" type="search" placeholder="اسم الشركة" value="'+esc(state.company)+'"></div>'+
        '<div class="fld"><label for="fgov">المحافظة</label><select id="fgov">'+opts(g,state.gov,'كل المحافظات')+'</select></div>'+
        '<div class="fld"><label for="fcat">المجال</label><select id="fcat">'+opts(c,state.cat,'كل المجالات')+'</select></div>'+
        '<div class="fld"><label for="ftype">نوع الوظيفة</label><select id="ftype">'+opts(types,state.type,'الكل')+'</select></div>'+
        (statedSalaryCount>=10?'<div class="fld salary-filter"><label>الراتب</label><label class="check-row" for="fsalary"><input id="fsalary" type="checkbox"'+(state.salaryStatedOnly?' checked':'')+'> وظائف مكتوب فيها راتب فقط</label><small>يعرض الوظائف اللي الإعلان نفسه ذكر فيها رقم راتب.</small></div>':'')+
        '<div class="fld"><label for="fdays">تاريخ النشر</label><select id="fdays"><option value="">كل التواريخ</option><option value="1"'+(state.days==='1'?' selected':'')+'>آخر 24 ساعة</option><option value="7"'+(state.days==='7'?' selected':'')+'>آخر 7 أيام</option><option value="30"'+(state.days==='30'?' selected':'')+'>آخر 30 يوم</option></select></div>'+
        '<button class="reset" id="freset">مسح كل الفلاتر</button>'+
      '</aside>'+
      '<div><div class="result-bar"><span class="count">'+f.length+' وظيفة'+(state.gov?' في '+esc(state.gov):'')+'</span>'+
        '<select id="fsort"><option value="new"'+(state.sort==='new'?' selected':'')+'>الأحدث أولاً</option><option value="old"'+(state.sort==='old'?' selected':'')+'>الأقدم أولاً</option></select></div>'+
        (f.length?'<div class="jobs-grid">'+f.map(card).join('')+'</div>':
        '<div class="empty"><h3>مفيش نتايج مطابقة</h3><p>جرّب تشيل بعض الفلاتر أو تدوّر باسم تاني.</p><button class="btn" id="eReset" style="margin-top:8px">امسح الفلاتر</button></div>')+
      '</div></div>';
    function sync(){
      state.q=$('fq').value;state.company=$('fco').value;state.gov=$('fgov').value;
      state.cat=$('fcat').value;state.type=$('ftype').value;state.days=$('fdays').value;
      state.salaryStatedOnly=$('fsalary')?$('fsalary').checked:false;
      render();
    }
    var t;
    $('fq').addEventListener('input',function(){clearTimeout(t);t=setTimeout(sync,220);});
    $('fco').addEventListener('input',function(){clearTimeout(t);t=setTimeout(sync,220);});
    ['fgov','fcat','ftype','fdays','fsalary'].forEach(function(id){var el=$(id);if(el)el.addEventListener('change',sync);});
    $('fsort').onchange=function(){state.sort=this.value;render();};
    $('freset').onclick=function(){state={q:'',company:'',gov:'',cat:'',type:'',days:'',salaryStatedOnly:false,sort:'new'};render();};
    if($('eReset'))$('eReset').onclick=function(){state={q:'',company:'',gov:'',cat:'',type:'',days:'',salaryStatedOnly:false,sort:'new'};render();};
  }

  async function loadOne(id){
    var u=SB+'/rest/v1/jobs?select=id,title,title_ar,description,description_ar,salary_min,salary_max,salary_currency,salary_period,salary_stated,application_contacts&id=eq.'+encodeURIComponent(id)+'&limit=1';
    var r=await fetch(u,{headers:{apikey:KEY,Authorization:'Bearer '+KEY}});
    if(!r.ok)return null;
    var a=await r.json();return a[0]||null;
  }

  function salaryLabel(j){
    if(!j||!j.salary_stated||j.salary_min==null)return '';
    function fmt(v){var n=Number(v);if(!isFinite(n))return '';return n.toLocaleString('en-US',{maximumFractionDigits:2});}
    var low=fmt(j.salary_min),high=fmt(j.salary_max);
    if(!low)return '';
    var amount=(!high||low===high)?low:low+'–'+high;
    var currency=String(j.salary_currency||'').trim();
    if(currency==='$'||currency==='€'||currency==='£')amount=currency+amount;
    else if(currency)amount=currency+' '+amount;
    var period={hour:'للساعة',day:'لليوم',week:'للأسبوع',month:'للشهر',year:'للسنة'}[j.salary_period]||'';
    return amount+(period?' '+period:'');
  }
  function applyBlock(j){
    var contacts=Array.isArray(j.application_contacts)?j.application_contacts:[];
    var labels={email:'قدّم بالإيميل',whatsapp:'كلّم على واتساب',phone:'اتصل على الرقم',linkedin:'تقديم على لينكد إن'};
    var items=contacts.map(function(c){
      if(!c||typeof c!=='object')return '';
      var kind=c.type,value=String(c.value||''),href='';
      if(kind==='email'&&/^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$/i.test(value))href='mailto:'+value;
      else if(kind==='phone'&&/^tel:\+\d{10,15}$/.test(String(c.href||'')))href=c.href;
      else if(kind==='whatsapp'&&/^https:\/\/wa\.me\/\d{10,15}$/.test(String(c.href||'')))href=c.href;
      else if(kind==='linkedin'&&/^https:\/\/www\.linkedin\.com\/(?:in|pub)\/[A-Za-z0-9%._/-]+$/.test(String(c.href||'')))href=c.href;
      if(!labels[kind]||!value)return '';
      if(href){var ext=(kind==='whatsapp'||kind==='linkedin')?' target="_blank" rel="noopener noreferrer nofollow"':'';return '<div class="apply-item"><a class="apply-btn" href="'+esc(href)+'"'+ext+'>'+labels[kind]+'</a><span class="apply-detail" dir="auto">'+esc(value)+'</span></div>';}
      return '<div class="apply-contact-plain"><strong>'+labels[kind]+':</strong> <bdi>'+esc(value)+'</bdi></div>';
    }).filter(Boolean).join('');
    var source='<a class="apply-source" href="'+esc(safeUrl(j.source_url))+'" target="_blank" rel="noopener noreferrer nofollow">الإعلان الأصلي ↗</a>';
    if(items)return '<section class="apply-panel"><h2>طرق التقديم المذكورة في الإعلان</h2><div class="apply-links">'+items+'</div><div class="apply-secondary">'+source+'</div></section>';
    return '<section class="apply-panel"><h2>التقديم</h2><p>الإعلان ما ذكرش وسيلة تواصل مباشرة نقدر نعرضها هنا. استخدم الإعلان الأصلي.</p><div class="apply-secondary">'+source+'</div></section>';
  }

  async function detailView(id){
    var j=null;for(var i=0;i<jobs.length;i++)if(String(jobs[i].id)===String(id))j=jobs[i];
    if(!j){app.innerHTML='<div class="detail-wrap"><div class="detail"><h1>الوظيفة مش موجودة</h1><p class="small muted">يمكن الوظيفة اتشالت أو اللينك قديم.</p><a class="back-link" href="#/jobs">رجوع للوظايف</a></div></div>';return;}
    pushViewed(j.id);
    if(!j.description){var extra=await loadOne(id);if(extra){j.description=extra.description;j.description_ar=extra.description_ar;j.title_ar=j.title_ar||extra.title_ar;j.salary_min=extra.salary_min;j.salary_max=extra.salary_max;j.salary_currency=extra.salary_currency;j.salary_period=extra.salary_period;j.salary_stated=extra.salary_stated;j.application_contacts=extra.application_contacts;}}
    document.title=tAr(j)+' — '+(j.company||'شغلنا');
    var saved=isSaved(j.id);
    app.innerHTML='<div class="detail-wrap"><div class="detail">'+
      '<div class="job-head"><div class="co-logo" aria-hidden="true">'+esc(initials(j.company))+'</div><div>'+
        '<h1>'+esc(tAr(j))+'</h1>'+((j.title&&j.title_ar&&j.title!==j.title_ar)?'<p class="job-title-en" dir="ltr">'+esc(j.title)+'</p>':'')+'<p class="job-company">'+esc(j.company||'')+(j.city?' · '+esc(j.city):'')+'</p></div></div>'+
      '<div class="meta chips">'+
        '<span class="chip gov">'+esc(j.governorate||'مصر')+'</span>'+
        (j.category?'<span class="chip">'+esc(j.category)+'</span>':'')+
        (j.employment_type?'<span class="chip type">'+esc(j.employment_type)+'</span>':'')+
        (j.posted_at?'<span class="chip">نُشرت '+esc(postedDate(j.posted_at))+'</span>':'')+
        (j.expires_at?'<span class="chip">آخر ميعاد '+esc(arDate(j.expires_at))+'</span>':'')+
      '</div>'+
      (salaryLabel(j)?'<div class="salary-block"><strong>الراتب المعلن</strong><span>'+esc(salaryLabel(j))+'</span></div>':'')+jobSafetyBlock(j)+applyBlock(j)+
      '<div class="detail-actions"><button class="icon-btn'+(saved?' on':'')+'" data-save="'+esc(j.id)+'">'+(saved?'محفوظة':'حفظ الوظيفة')+'</button>'+
        '<button class="icon-btn" data-share="'+esc(j.id)+'">مشاركة</button>'+
        '<button class="icon-btn" data-copy="'+esc(j.id)+'">نسخ الرابط</button></div>'+
      '<div class="desc">'+esc(dAr(j)||'التفاصيل الكاملة على صفحة الوظيفة الأصلية.')+'</div>'+
      ((j.title_ar&&j.description)?'<details class="orig"><summary>النص الأصلي (إنجليزي)</summary><div class="desc" dir="ltr">'+esc(j.title)+'<br><br>'+esc(j.description)+'</div></details>':'')+
      relatedBlogBlock(j)+
      '<div class="note">المصدر: '+esc(j.source||'مصدر عام')+' · الإعلان الأصلي هو المرجع لو فيه اختلاف أو تحديث.</div>'+
      '<a class="back-link" href="#/jobs">← رجوع للوظايف</a>'+
    '</div></div>';
  }

  function savedView(){
    var ids=savedIds(),list=ids.map(function(id){return jobs.filter(function(j){return String(j.id)===String(id);})[0];}).filter(Boolean);
    document.title='الوظايف المحفوظة — شغلنا';
    app.innerHTML='<div class="wrap" style="padding-top:26px"><div class="section-head"><div><h2>الوظايف المحفوظة</h2><p>محفوظة على الجهاز ده بس، من غير حساب</p></div></div>'+
      (list.length?'<div class="jobs-grid">'+list.map(card).join('')+'</div>':'<div class="empty"><h3>مفيش وظايف محفوظة</h3><p>اضغط «حفظ» على أي وظيفة وهتلاقيها هنا.</p><a class="btn" href="#/jobs" style="margin-top:8px">تصفّح الوظايف</a></div>')+'</div>';
  }

  function aboutView(){
    document.title='عن شغلنا';
    app.innerHTML='<div class="detail-wrap"><div class="detail"><h1>عن شغلنا</h1>'+
      '<p>شغلنا منصة وظايف مصرية بتجمع إعلانات حقيقية من مصادر عامة — صفحات الوظايف في مواقع الشركات، ومواقع التوظيف المعروفة — وبتنشرها في مكان واحد بالعربي، مفلترة بالمحافظة والمجال.</p>'+
      '<p>كل وظيفة هنا ليها تفاصيلها ووسيلة التواصل اللي الإعلان ذكرها، ورابط الإعلان الأصلي كاختيار إضافي. إحنا مش بنستلم سير ذاتية، ومش بناخد بيانات من المتقدمين، ومش بنطلب منك تسجّل عشان تشوف الوظايف.</p>'+
      '<p>مفيش وظيفة مكتوبة بإيدينا: اللي مش موجود في مصدر حقيقي مش بيتنشر. ولو لقيت إعلان اتقفل أو فيه معلومة غلط، اللينك الأصلي هو المرجع.</p>'+
      '<a class="back-link" href="#/">← الرئيسية</a></div></div>';
  }

  function privacyView(){
    document.title='سياسة الخصوصية — شغلنا';
    app.innerHTML='<div class="detail-wrap"><div class="detail"><h1>سياسة الخصوصية</h1>'+
      '<p>شغلنا مش بيطلب منك حساب ولا بيانات شخصية عشان تستخدم الموقع. مفيش نماذج تسجيل ولا رفع سيرة ذاتية.</p>'+
      '<p><strong>الوظايف المحفوظة</strong> بتتخزن على جهازك انت (LocalStorage) ومش بتتبعت لنا. لو مسحت بيانات المتصفح، بتمسح معاها.</p>'+
      '<p><strong>التقديم</strong> بيتم باستخدام وسيلة التواصل اللي الإعلان ذكرها أو عبر صفحة الشركة أو موقع التوظيف الأصلي. سياسة الخصوصية بتاعتهم هي اللي بتنطبق على بياناتك.</p>'+
      '<p><strong>قياس الزيارات</strong>: الموقع مستضاف على GitHub Pages، ومفيش عندنا تتبّع شخصي ولا إعلانات.</p>'+
      '<a class="back-link" href="#/">← الرئيسية</a></div></div>';
  }

  function fillFooter(){
    var g=counts('governorate'),c=counts('category');
    if($('footer-govs'))$('footer-govs').innerHTML=sortedKeys(g).slice(0,10).map(function(k){return '<a href="#/gov/'+encodeURIComponent(k)+'">'+esc(k)+'</a>';}).join('');
    if($('footer-cats'))$('footer-cats').innerHTML=sortedKeys(c).map(function(k){return '<a href="#/cat/'+encodeURIComponent(k)+'">'+esc(k)+'</a>';}).join('');
  }

  function setNav(name){
    document.querySelectorAll('.nav-link').forEach(function(a){a.classList.toggle('active',a.getAttribute('data-nav')===name);});
  }

  function route(){
    var h=(location.hash||'#/').replace(/^#/,'');
    document.title='شغلنا — وظايف مصر في مكان واحد';
    if(h.indexOf('/job/')===0){setNav('');return detailView(decodeURIComponent(h.slice(5)));}
    if(h.indexOf('/gov/')===0){state.gov=decodeURIComponent(h.slice(5));setNav('jobs');return jobsView();}
    if(h.indexOf('/cat/')===0){state.cat=decodeURIComponent(h.slice(5));setNav('jobs');return jobsView();}
    if(h==='/jobs'){setNav('jobs');return jobsView();}
    if(h==='/saved'){setNav('saved');return savedView();}
    if(h==='/about'){setNav('about');return aboutView();}
    if(h==='/privacy'){setNav('');return privacyView();}
    setNav('home');return homeView();
  }

  function render(){route();}
  document.addEventListener('click',function(e){
    var t=e.target.closest('[data-save],[data-share],[data-copy]');if(!t)return;
    var id=t.getAttribute('data-save')||t.getAttribute('data-share')||t.getAttribute('data-copy');
    var j=jobs.filter(function(x){return String(x.id)===String(id);})[0];
    if(t.hasAttribute('data-save')){e.preventDefault();toggleSave(id);return;}
    var link=location.origin+location.pathname+'#/job/'+id;
    if(t.hasAttribute('data-copy')){e.preventDefault();navigator.clipboard&&navigator.clipboard.writeText(link);toast('اتنسخ اللينك');return;}
    if(t.hasAttribute('data-share')){
      e.preventDefault();
      var data={title:(j&&j.title)||'وظيفة على شغلنا',text:(j?j.title+' — '+(j.company||''):'وظيفة على شغلنا'),url:link};
      if(navigator.share){navigator.share(data).catch(function(){});}
      else if(navigator.clipboard){navigator.clipboard.writeText(link);toast('اتنسخ اللينك للمشاركة');}
      return;
    }
  });

  var y=$('year');if(y)y.textContent=new Date().getFullYear();

  (async function boot(){
    try{jobs=await loadJobs();}
    catch(e){app.innerHTML='<div class="wrap"><div class="empty"><h3>مش قادرين نجيب الوظايف دلوقتي</h3><p>حدّث الصفحة وجرّب تاني.</p></div></div>';return;}
    fillFooter();
    route();
    window.addEventListener('hashchange',function(){route();window.scrollTo({top:0,behavior:'instant'});});
  })();
})();
