import { createClient } from 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm';

const SB = 'https://ulixfegclxrfyqznfxsg.supabase.co';
const KEY = 'sb_publishable_zo1RzDcldgsBGg8PeJc4hA_rUCBhFJt';
const ALLOWED = 'zayed9540@gmail.com';
const db = createClient(SB, KEY, { auth: { persistSession: true, detectSessionInUrl: true } });

const $ = (id) => document.getElementById(id);
const msg = (t, cls = '') => { const m = $('msg'); m.textContent = t || ''; m.className = cls; };
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

let jobs = [];
let session = null;

function show(view) {
  $('login').classList.toggle('hidden', view !== 'login');
  $('panel').classList.toggle('hidden', view !== 'panel');
  $('signout').classList.toggle('hidden', view !== 'panel');
}

async function boot() {
  const { data } = await db.auth.getSession();
  session = data.session;
  if (session && session.user && session.user.email === ALLOWED) {
    show('panel');
    $('who').textContent = session.user.email;
    await load();
  } else {
    if (session) await db.auth.signOut();
    show('login');
  }
}

$('sendlink').onclick = async () => {
  const email = ($('email').value || '').trim();
  if (email !== ALLOWED) { msg('الإيميل ده مش مسموح.', 'err'); return; }
  msg('بنجهّز اللينك…');
  const { error } = await db.auth.signInWithOtp({
    email,
    options: { emailRedirectTo: location.origin + '/admin/', shouldCreateUser: false }
  });
  if (error) { msg('مش قادر أبعت اللينك: ' + error.message, 'err'); return; }
  msg('اتبعت لينك الدخول على ' + email + '. افتح الإيميل واضغط اللينك.', 'ok');
};

$('googlebtn').onclick = async () => {
  msg('بنجهّز الدخول بجوجل…');
  const { error } = await db.auth.signInWithOAuth({
    provider: 'google',
    options: { redirectTo: location.origin + '/admin/' }
  });
  if (error) msg('مش قادر أفتح جوجل: ' + error.message, 'err');
};

$('signout').onclick = async () => { await db.auth.signOut(); location.reload(); };

async function load() {
  msg('بنحمّل الوظايف…');
  const { data, error } = await db.from('jobs')
    .select('id,title,title_ar,company,governorate,city,category,employment_type,posted_at,is_active,source,source_url,description,description_ar')
    .order('created_at', { ascending: false })
    .limit(Number($('limit').value) || 200);
  if (error) { msg('خطأ في التحميل: ' + error.message, 'err'); return; }
  jobs = data || [];
  msg('');
  render();
}

function render() {
  const q = ($('q').value || '').trim().toLowerCase();
  const f = $('filter').value;
  const list = jobs.filter((j) => {
    if (f === 'active' && !j.is_active) return false;
    if (f === 'inactive' && j.is_active) return false;
    if (!q) return true;
    return [j.title, j.title_ar, j.company, j.governorate, j.category].join(' ').toLowerCase().includes(q);
  });
  $('rows').innerHTML = list.map((j) => `<tr>
    <td>${esc(j.title_ar || j.title)}<div class="small-note">${esc(j.title || '')}</div></td>
    <td>${esc(j.company || '')}</td>
    <td>${esc(j.governorate || '')}</td>
    <td>${esc(j.category || '')}</td>
    <td>${esc(j.posted_at || '')}</td>
    <td><span class="pill ${j.is_active ? 'on' : 'off'}">${j.is_active ? 'نشطة' : 'معطّلة'}</span></td>
    <td style="white-space:nowrap">
      <button class="btn-sm" data-edit="${esc(j.id)}">تعديل</button>
      <button class="btn-sm" data-toggle="${esc(j.id)}">${j.is_active ? 'تعطيل' : 'تنشيط'}</button>
      <button class="btn-sm danger" data-del="${esc(j.id)}">حذف</button>
    </td></tr>`).join('') || '<tr><td colspan="7" class="muted">مفيش نتايج</td></tr>';
  $('count').textContent = list.length + ' من ' + jobs.length + ' صف';
}

$('q').oninput = render;
$('filter').onchange = render;
$('limit').onchange = load;

$('rows').addEventListener('click', async (e) => {
  const b = e.target.closest('button'); if (!b) return;
  const id = b.dataset.edit || b.dataset.toggle || b.dataset.del;
  const j = jobs.find((x) => String(x.id) === String(id));
  if (!j) return;
  if (b.dataset.edit) { fill(j); return; }
  if (b.dataset.toggle) {
    const { error } = await db.from('jobs').update({ is_active: !j.is_active }).eq('id', j.id);
    if (error) return msg('مش قادر أعدّل: ' + error.message, 'err');
    j.is_active = !j.is_active; render(); msg('اتحدّثت الحالة.', 'ok'); return;
  }
  if (b.dataset.del) {
    if (!confirm('متأكد إنك عايز تحذف "' + (j.title_ar || j.title) + '"؟ الحذف نهائي.')) return;
    const { error } = await db.from('jobs').delete().eq('id', j.id);
    if (error) return msg('مش قادر أحذف: ' + error.message, 'err');
    jobs = jobs.filter((x) => String(x.id) !== String(j.id)); render(); msg('اتحذفت.', 'ok');
  }
});

function fill(j) {
  $('formTitle').textContent = 'تعديل وظيفة';
  $('f-id').value = j.id;
  ['title', 'title_ar', 'company', 'governorate', 'city', 'category', 'employment_type', 'posted_at', 'source_url', 'source', 'description', 'description_ar']
    .forEach((k) => { const el = $('f-' + k); if (el) el.value = j[k] || ''; });
  window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' });
}

function reset() {
  $('formTitle').textContent = 'إضافة وظيفة';
  $('jobform').reset();
  $('f-id').value = '';
}
$('resetbtn').onclick = reset;
$('newbtn').onclick = reset;

$('jobform').onsubmit = async (e) => {
  e.preventDefault();
  const id = $('f-id').value;
  const body = {};
  ['title', 'title_ar', 'company', 'governorate', 'city', 'category', 'employment_type', 'posted_at', 'source_url', 'source', 'description', 'description_ar']
    .forEach((k) => { const el = $('f-' + k); if (el && el.value.trim() !== '') body[k] = el.value.trim(); });
  if (!body.title) { msg('العنوان مطلوب.', 'err'); return; }
  if (!id) {
    body.is_active = true;
    body.external_id = 'manual-' + Date.now();
    const { error } = await db.from('jobs').insert(body);
    if (error) return msg('مش قادر أضيف: ' + error.message, 'err');
    msg('اتضافت الوظيفة.', 'ok');
  } else {
    const { error } = await db.from('jobs').update(body).eq('id', id);
    if (error) return msg('مش قادر أحفظ: ' + error.message, 'err');
    msg('اتحفظت التعديلات.', 'ok');
  }
  reset();
  await load();
};

boot();
