/* شغلنا — jobs board reading public listings from Supabase. */
(function () {
  'use strict';

  var SB = 'https://ulixfegclxrfyqznfxsg.supabase.co';
  var KEY = 'sb_publishable_zo1RzDcldgsBGg8PeJc4hA_rUCBhFJt';
  var app = document.getElementById('app');

  var jobs = [];
  var state = { q: '', gov: '', cat: '' };
  var GOVS = ['القاهرة','الجيزة','الإسكندرية','القليوبية','الشرقية','الدقهلية','الغربية','المنوفية','البحيرة','كفر الشيخ','دمياط','بورسعيد','الإسماعيلية','السويس','شمال سيناء','جنوب سيناء','بني سويف','الفيوم','المنيا','أسيوط','سوهاج','قنا','الأقصر','أسوان','البحر الأحمر','الوادي الجديد','مطروح'];

  function dec(s) {
    var v = String(s == null ? '' : s);
    for (var i = 0; i < 3 && v.indexOf('&') !== -1; i++) {
      var n = v
        .replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>')
        .replace(/&quot;/g, '"').replace(/&#0?39;/g, "'").replace(/&apos;/g, "'")
        .replace(/&nbsp;/g, ' ');
      if (n === v) break;
      v = n;
    }
    return v;
  }

  function esc(s) {
    return dec(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function arDate(d) {
    if (!d) return '';
    try {
      var dt = new Date(d + 'T00:00:00');
      var diff = Math.floor((Date.now() - dt.getTime()) / 86400000);
      if (diff <= 0) return 'النهاردة';
      if (diff === 1) return 'امبارح';
      if (diff < 7) return 'قبل ' + diff + ' أيام';
      if (diff < 30) return 'قبل ' + Math.floor(diff / 7) + ' أسابيع';
      return dt.toLocaleDateString('ar-EG', { day: 'numeric', month: 'long' });
    } catch (e) { return ''; }
  }

  async function loadJobs() {
    var url = SB + '/rest/v1/jobs?select=id,title,company,governorate,city,category,employment_type,posted_at,source,source_url,description&is_active=eq.true&order=posted_at.desc.nullslast&limit=500';
    var r = await fetch(url, { headers: { apikey: KEY, Authorization: 'Bearer ' + KEY } });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
  }

  function filtered() {
    var q = state.q.trim().toLowerCase();
    return jobs.filter(function (j) {
      if (state.gov && j.governorate !== state.gov) return false;
      if (state.cat && j.category !== state.cat) return false;
      if (q) {
        var hay = [j.title, j.company, j.city, j.category, j.description].join(' ').toLowerCase();
        if (hay.indexOf(q) === -1) return false;
      }
      return true;
    });
  }

  function cats() {
    var s = {};
    jobs.forEach(function (j) { if (j.category) s[j.category] = (s[j.category] || 0) + 1; });
    return Object.keys(s).sort(function (a, b) { return s[b] - s[a]; });
  }

  function govs() {
    var s = {};
    jobs.forEach(function (j) { if (j.governorate) s[j.governorate] = (s[j.governorate] || 0) + 1; });
    return Object.keys(s).sort(function (a, b) { return s[b] - s[a]; });
  }

  function card(j) {
    return '<article class="job-card">' +
      '<div class="job-top"><h3 class="job-title"><a href="#/job/' + esc(j.id) + '">' + esc(j.title) + '</a></h3></div>' +
      '<div class="job-company">' + esc(j.company || 'شركة') + '</div>' +
      '<div class="chips">' +
        '<span class="chip gov">' + esc(j.governorate || 'مصر') + '</span>' +
        (j.category ? '<span class="chip">' + esc(j.category) + '</span>' : '') +
        (j.employment_type ? '<span class="chip">' + esc(j.employment_type) + '</span>' : '') +
      '</div>' +
      '<div class="job-foot"><span>' + arDate(j.posted_at) + '</span>' +
        '<a class="job-link" href="#/job/' + esc(j.id) + '">شوف التفاصيل</a></div>' +
    '</article>';
  }

  function listView() {
    var f = filtered();
    var gs = govs(), cs = cats();
    var govOpts = ['<option value="">كل المحافظات</option>'].concat(gs.map(function (g) {
      return '<option value="' + esc(g) + '"' + (state.gov === g ? ' selected' : '') + '>' + esc(g) + '</option>';
    })).join('');
    var catOpts = ['<option value="">كل المجالات</option>'].concat(cs.map(function (c) {
      return '<option value="' + esc(c) + '"' + (state.cat === c ? ' selected' : '') + '>' + esc(c) + '</option>';
    })).join('');

    app.innerHTML =
      '<section class="cover"><div class="wrap">' +
        '<h1>لاقي شغلك في أي محافظة</h1>' +
        '<p>وظايف حقيقية متجمّعة من مصادر عامة، ومحدّثة كل يوم — وكل وظيفة بلينك التقديم الأصلي.</p>' +
        '<div class="search-box"><input id="q" type="search" placeholder="دوّر على وظيفة أو شركة…" value="' + esc(state.q) + '" aria-label="بحث"><button id="qbtn">دوّر</button></div>' +
        '<div class="cover-stats"><span>' + jobs.length + ' وظيفة متاحة</span><span>' + gs.length + ' محافظة</span><span>آخر تحديث: النهاردة</span></div>' +
      '</div></section>' +
      '<div class="wrap">' +
        '<div class="filters"><div class="filters-row">' +
          '<div class="field"><label for="gov">المحافظة</label><select id="gov">' + govOpts + '</select></div>' +
          '<div class="field"><label for="cat">المجال</label><select id="cat">' + catOpts + '</select></div>' +
          '<div class="field"><label for="qs">بحث بالاسم</label><input id="qs" type="search" placeholder="مثال: محاسب" value="' + esc(state.q) + '"></div>' +
          '<button class="reset" id="reset">امسح الفلاتر</button>' +
        '</div></div>' +
        '<div class="result-line"><span id="count">' + f.length + ' وظيفة</span><span>' + (state.gov || state.cat || state.q ? 'نتايج مفلترة' : 'كل الوظايف') + '</span></div>' +
        '<div class="jobs">' + (f.length ? f.map(card).join('') : '<div class="empty">مفيش وظايف مطابقة للفلتر ده. جرّب محافظة تانية أو امسح الفلاتر.</div>') + '</div>' +
      '</div>';

    var q = document.getElementById('q'), qs = document.getElementById('qs');
    function apply() {
      state.q = (qs.value || q.value || '').trim();
      render();
    }
    document.getElementById('qbtn').onclick = function () { state.q = (q.value || '').trim(); render(); };
    q.addEventListener('keydown', function (e) { if (e.key === 'Enter') { state.q = q.value.trim(); render(); } });
    qs.addEventListener('keydown', function (e) { if (e.key === 'Enter') apply(); });
    qs.addEventListener('change', apply);
    document.getElementById('gov').onchange = function () { state.gov = this.value; render(); };
    document.getElementById('cat').onchange = function () { state.cat = this.value; render(); };
    document.getElementById('reset').onclick = function () { state = { q: '', gov: '', cat: '' }; render(); };
  }

  function detailView(id) {
    var j = null;
    for (var i = 0; i < jobs.length; i++) if (jobs[i].id === id) j = jobs[i];
    if (!j) {
      app.innerHTML = '<div class="wrap"><div class="detail"><h1>الوظيفة مش موجودة</h1><p class="small">يمكن الوظيفة اتشالت أو اللينك قديم.</p><a class="back-link" href="#/">رجوع لكل الوظايف</a></div></div>';
      return;
    }
    document.title = j.title + ' — شغلنا';
    app.innerHTML = '<div class="wrap"><div class="detail">' +
      '<h1>' + esc(j.title) + '</h1>' +
      '<div class="job-company">' + esc(j.company || '') + '</div>' +
      '<div class="meta chips">' +
        '<span class="chip gov">' + esc(j.governorate || 'مصر') + '</span>' +
        (j.city ? '<span class="chip gov">' + esc(j.city) + '</span>' : '') +
        (j.category ? '<span class="chip">' + esc(j.category) + '</span>' : '') +
        (j.employment_type ? '<span class="chip">' + esc(j.employment_type) + '</span>' : '') +
        (j.posted_at ? '<span class="chip">نُشرت ' + arDate(j.posted_at) + '</span>' : '') +
      '</div>' +
      '<a class="apply-btn" href="' + esc(j.source_url) + '" target="_blank" rel="noopener nofollow">قدّم على الوظيفة</a>' +
      '<div class="desc">' + esc(j.description || 'التفاصيل الكاملة على صفحة الوظيفة الأصلية.') + '</div>' +
      '<div class="note">الوظيفة دي متجمّعة من ' + esc(j.source || 'مصدر عام') + '. التقديم بيتم على الصفحة الأصلية، وإحنا مش بنستلم سيرة ذاتية.</div>' +
      '<a class="back-link" href="#/">رجوع لكل الوظايف</a>' +
    '</div></div>';
  }

  function aboutView() {
    document.title = 'عن شغلنا';
    app.innerHTML = '<div class="wrap"><div class="detail">' +
      '<h1>عن شغلنا</h1>' +
      '<p>شغلنا بيجمع وظايف حقيقية من مصادر عامة — صفحات الشركات، LinkedIn، ومواقع التوظيف — وينشرها في مكان واحد بالعربي، مفلترة بالمحافظة والمجال.</p>' +
      '<p>كل وظيفة هنا ليها لينك للتقديم على الصفحة الأصلية. إحنا مش بنستلم سير ذاتية ولا بناخد بيانات من المتقدمين، ومش بنطلب منك تسجل عشان تشوف الوظايف.</p>' +
      '<p>لو لقيت وظيفة اتقفلت أو فيها معلومة غلط، ابعتلنا وهنشيلها.</p>' +
      '<a class="back-link" href="#/">← كل الوظايف</a>' +
    '</div></div>';
  }

  function route() {
    var h = (location.hash || '#/').replace(/^#/, '');
    if (h.indexOf('/job/') === 0) return detailView(decodeURIComponent(h.slice(5)));
    if (h === '/about') return aboutView();
    return listView();
  }

  function render() { route(); }

  document.getElementById('year').textContent = new Date().getFullYear();

  (async function boot() {
    try {
      jobs = await loadJobs();
    } catch (e) {
      app.innerHTML = '<div class="wrap"><div class="empty">مش قادرين نجيب الوظايف دلوقتي. حدّث الصفحة وجرّب تاني.</div></div>';
      return;
    }
    route();
    window.addEventListener('hashchange', function () { document.title = 'شغلنا — وظايف في كل محافظات مصر'; route(); window.scrollTo(0, 0); });
  })();
})();
