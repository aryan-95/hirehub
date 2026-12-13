'use strict';
const $app = document.getElementById('app');
const state = {
  token: localStorage.getItem('token'),
  user: JSON.parse(localStorage.getItem('user') || 'null'),
};
const served = {};
const filters = { q: '', location: '', job_type: '', remote: false, page: 1 };
const STATUSES = ['applied', 'reviewing', 'interview', 'offered', 'rejected'];

// ---------- helpers ----------
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const money = n => '$' + Number(n).toLocaleString();
const salary = j => j.salary_min && j.salary_max ? `${money(j.salary_min)} - ${money(j.salary_max)}`
  : j.salary_min ? `from ${money(j.salary_min)}` : j.salary_max ? `up to ${money(j.salary_max)}` : '';
const ago = iso => {
  const s = (Date.now() - new Date(iso)) / 1000;
  if (s < 3600) return Math.max(1, Math.round(s / 60)) + 'm ago';
  if (s < 86400) return Math.round(s / 3600) + 'h ago';
  return Math.round(s / 86400) + 'd ago';
};
const isRecruiter = () => state.user?.role === 'recruiter';
const isCandidate = () => state.user?.role === 'candidate';

function toast(msg, err = false) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.className = 'show' + (err ? ' err' : '');
  clearTimeout(toast.t); toast.t = setTimeout(() => t.className = '', 3200);
}

function errText(data, fallback) {
  const d = data?.detail;
  if (Array.isArray(d)) return d.map(e => `${(e.loc || []).slice(-1)[0]}: ${e.msg}`).join('; ');
  return d || fallback;
}

async function api(path, { method = 'GET', body } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (state.token) headers.Authorization = 'Bearer ' + state.token;
  const r = await fetch(path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  const sb = r.headers.get('x-served-by');
  if (sb) { const [svc, pod] = sb.split('/'); served[svc] = pod; renderFooter(); }
  const data = await r.json().catch(() => null);
  if (r.status === 401 && state.token) { logout(); toast('Session expired, please log in again', true); }
  if (!r.ok) throw new Error(errText(data, r.statusText));
  return data;
}

function setSession(auth) {
  state.token = auth.access_token; state.user = auth.user;
  localStorage.setItem('token', state.token); localStorage.setItem('user', JSON.stringify(state.user));
}
function logout() {
  state.token = null; state.user = null;
  localStorage.removeItem('token'); localStorage.removeItem('user');
  renderNav(); location.hash = '#/';
}

// ---------- chrome ----------
function renderNav() {
  const here = location.hash || '#/';
  const link = (href, label, cls = '') => `<a href="${href}" class="${cls} ${here === href ? 'active' : ''}">${label}</a>`;
  let html = link('#/', 'Jobs');
  if (isCandidate()) html += link('#/applications', 'My applications');
  if (isRecruiter()) html += link('#/my-jobs', 'Dashboard') + link('#/post', 'Post a job', 'cta');
  html += state.user
    ? `<span style="color:var(--muted);padding:0 6px">${esc(state.user.full_name)}</span><button data-action="logout">Log out</button>`
    : link('#/login', 'Log in') + link('#/register', 'Sign up', 'cta');
  document.getElementById('nav').innerHTML = html;
}

function renderFooter() {
  const pods = Object.entries(served).map(([s, p]) => `${esc(s)}<code>${esc(p)}</code>`).join(' ');
  document.getElementById('footer').innerHTML = pods ? `Served by pods: ${pods}` : 'HireHub';
}

// ---------- views ----------
function jobCard(j) {
  return `<article class="card job">
    <div>
      <h2><a href="#/jobs/${j.id}">${esc(j.title)}</a></h2>
      <div class="meta"><span>${esc(j.company)}</span><span>📍 ${esc(j.location)}${j.remote ? ' · Remote' : ''}</span>
        <span>${esc(j.job_type)}</span>${salary(j) ? `<span>💰 ${salary(j)}</span>` : ''}<span>${ago(j.created_at)}</span></div>
      <div class="chips">${j.skills.map(s => `<span class="chip">${esc(s)}</span>`).join('')}</div>
    </div>
  </article>`;
}

async function jobsPage() {
  $app.innerHTML = `
    <section class="hero">
      <h1>Find a job you'll love</h1><p>Search open roles from companies that are hiring right now.</p>
      <form class="filters" data-form="search">
        <input name="q" placeholder="Title, company or keyword" value="${esc(filters.q)}">
        <input name="location" placeholder="Location" value="${esc(filters.location)}">
        <select name="job_type">
          <option value="">Any type</option>
          ${['full-time', 'part-time', 'contract', 'internship'].map(t => `<option ${filters.job_type === t ? 'selected' : ''}>${t}</option>`).join('')}
        </select>
        <label class="check"><input type="checkbox" name="remote" ${filters.remote ? 'checked' : ''}> Remote</label>
        <button class="btn" style="background:#fff;color:var(--brand)">Search</button>
      </form>
    </section>
    <div id="results"><div class="empty">Loading…</div></div>`;
  await loadJobs();
}

async function loadJobs() {
  const p = new URLSearchParams({ page: filters.page, page_size: 8 });
  ['q', 'location', 'job_type'].forEach(k => filters[k] && p.set(k, filters[k]));
  if (filters.remote) p.set('remote', 'true');
  const box = document.getElementById('results');
  try {
    const d = await api('/api/jobs?' + p);
    const pages = Math.max(1, Math.ceil(d.total / d.page_size));
    box.innerHTML = d.items.length
      ? `<p class="sub">${d.total} open role${d.total === 1 ? '' : 's'}</p>${d.items.map(jobCard).join('')}
         <div class="pager"><button class="btn ghost" data-action="page" data-d="-1" ${d.page <= 1 ? 'disabled' : ''}>← Prev</button>
         <span>Page ${d.page} of ${pages}</span>
         <button class="btn ghost" data-action="page" data-d="1" ${d.page >= pages ? 'disabled' : ''}>Next →</button></div>`
      : '<div class="empty">No jobs match your search.</div>';
  } catch (e) { box.innerHTML = `<div class="empty">Could not load jobs: ${esc(e.message)}</div>`; }
}

async function jobDetail(id) {
  $app.innerHTML = '<div class="empty">Loading…</div>';
  let j;
  try { j = await api('/api/jobs/' + id); } catch (e) { $app.innerHTML = `<div class="empty">${esc(e.message)}</div>`; return; }
  let applied = false;
  if (isCandidate()) {
    try { applied = (await api('/api/applications/mine')).some(a => a.job_id === j.id); } catch { /* ignore */ }
  }
  let action;
  if (j.status !== 'open') action = '<p><span class="badge closed">This job is closed</span></p>';
  else if (!state.user) action = `<p><a class="btn" href="#/login">Log in to apply</a></p>`;
  else if (isRecruiter()) action = j.recruiter_id === state.user.id ? `<a class="btn ghost" href="#/my-jobs/${j.id}">View applicants</a>` : '';
  else if (applied) action = '<p><span class="badge offered">✓ You have applied</span> <a href="#/applications">Track status</a></p>';
  else action = `<form data-form="apply" data-job="${j.id}">
      <label>Cover letter (optional)</label><textarea name="cover_letter" maxlength="3000" placeholder="Tell them why you're a great fit…"></textarea>
      <p><button class="btn">Submit application</button></p></form>`;
  $app.innerHTML = `<a href="#/">← All jobs</a>
    <div class="card" style="margin-top:12px">
      <div class="row"><h1>${esc(j.title)}</h1><span class="badge ${j.status}">${j.status}</span></div>
      <div class="meta"><span>${esc(j.company)}</span><span>📍 ${esc(j.location)}${j.remote ? ' · Remote' : ''}</span>
        <span>${esc(j.job_type)}</span>${salary(j) ? `<span>💰 ${salary(j)}</span>` : ''}<span>${ago(j.created_at)}</span></div>
      <div class="chips">${j.skills.map(s => `<span class="chip">${esc(s)}</span>`).join('')}</div>
      <div class="desc">${esc(j.description)}</div>
      ${action}
    </div>`;
}

function authPage(mode) {
  const reg = mode === 'register';
  $app.innerHTML = `<div class="card narrow"><h1>${reg ? 'Create your account' : 'Welcome back'}</h1>
    <p class="sub">${reg ? 'Join HireHub as a candidate or a recruiter.' : 'Log in to continue.'}</p>
    <form data-form="${mode}">
      ${reg ? `<label>Full name</label><input name="full_name" required minlength="2">
      <label>I am a…</label><select name="role"><option value="candidate">Candidate (looking for jobs)</option><option value="recruiter">Recruiter (hiring)</option></select>` : ''}
      <label>Email</label><input name="email" type="email" required autocomplete="email">
      <label>Password</label><input name="password" type="password" required minlength="${reg ? 8 : 1}" maxlength="72" autocomplete="${reg ? 'new-password' : 'current-password'}">
      <p><button class="btn" style="width:100%">${reg ? 'Sign up' : 'Log in'}</button></p>
    </form>
    <p class="sub">${reg ? 'Have an account? <a href="#/login">Log in</a>' : 'New here? <a href="#/register">Sign up</a>'}</p></div>`;
}

function postJobPage() {
  if (!isRecruiter()) { $app.innerHTML = '<div class="empty">Only recruiters can post jobs. <a href="#/register">Sign up as a recruiter</a></div>'; return; }
  $app.innerHTML = `<h1>Post a job</h1><p class="sub">Reach candidates in minutes.</p>
    <form class="card" data-form="postjob">
      <div class="grid2"><div><label>Job title</label><input name="title" required minlength="3" maxlength="120"></div>
      <div><label>Company</label><input name="company" required minlength="2" maxlength="80"></div>
      <div><label>Location</label><input name="location" required minlength="2" maxlength="80"></div>
      <div><label>Type</label><select name="job_type"><option>full-time</option><option>part-time</option><option>contract</option><option>internship</option></select></div>
      <div><label>Salary min</label><input name="salary_min" type="number" min="0"></div>
      <div><label>Salary max</label><input name="salary_max" type="number" min="0"></div></div>
      <label class="check" style="color:var(--text);margin-top:12px"><input type="checkbox" name="remote"> Remote friendly</label>
      <label>Skills (comma separated)</label><input name="skills" placeholder="Python, AWS, Kubernetes">
      <label>Description (min 20 characters)</label><textarea name="description" required minlength="20" maxlength="5000"></textarea>
      <p><button class="btn">Publish job</button></p>
    </form>`;
}

async function myJobsPage() {
  if (!isRecruiter()) { $app.innerHTML = '<div class="empty">Recruiters only.</div>'; return; }
  $app.innerHTML = '<div class="empty">Loading…</div>';
  const [jobs, st] = await Promise.all([api('/api/jobs/mine'), api('/api/applications/stats')]);
  $app.innerHTML = `<h1>Recruiter dashboard</h1><p class="sub">Your jobs and hiring pipeline.</p>
    <div class="stats"><div class="stat"><b>${jobs.length}</b><span>jobs posted</span></div>
      <div class="stat"><b>${st.total}</b><span>applications</span></div>
      ${STATUSES.map(s => `<div class="stat"><b>${st.by_status[s]}</b><span>${s}</span></div>`).join('')}</div>
    ${jobs.length ? jobs.map(j => `<div class="card row"><div><h2><a href="#/jobs/${j.id}">${esc(j.title)}</a> <span class="badge ${j.status}">${j.status}</span></h2>
      <div class="meta"><span>${esc(j.company)}</span><span>${esc(j.location)}</span><span>${ago(j.created_at)}</span></div></div>
      <div><a class="btn ghost" href="#/my-jobs/${j.id}">${st.by_job[j.id] || 0} applicant${(st.by_job[j.id] || 0) === 1 ? '' : 's'}</a>
      ${j.status === 'open' ? `<button class="btn danger" data-action="close" data-id="${j.id}">Close</button>` : ''}</div></div>`).join('')
      : '<div class="empty">You have not posted any jobs yet. <a href="#/post">Post your first job</a></div>'}`;
}

async function applicantsPage(jobId) {
  if (!isRecruiter()) { $app.innerHTML = '<div class="empty">Recruiters only.</div>'; return; }
  const [apps, job] = await Promise.all([api('/api/applications/job/' + jobId), api('/api/jobs/' + jobId)]);
  $app.innerHTML = `<a href="#/my-jobs">← Dashboard</a><h1 style="margin-top:10px">Applicants for ${esc(job.title)}</h1>
    <p class="sub">${apps.length} applicant${apps.length === 1 ? '' : 's'}</p>
    ${apps.length ? apps.map(a => `<div class="card"><div class="row"><div><h2>${esc(a.candidate_name)}</h2>
      <div class="meta"><a href="mailto:${esc(a.candidate_email)}">${esc(a.candidate_email)}</a><span>applied ${ago(a.created_at)}</span></div></div>
      <select class="inline" data-change="status" data-id="${a.id}">${STATUSES.map(s => `<option ${a.status === s ? 'selected' : ''}>${s}</option>`).join('')}</select></div>
      ${a.cover_letter ? `<div class="desc">${esc(a.cover_letter)}</div>` : ''}</div>`).join('')
      : '<div class="empty">No applications yet.</div>'}`;
}

async function myApplicationsPage() {
  if (!isCandidate()) { $app.innerHTML = '<div class="empty">Log in as a candidate to see your applications.</div>'; return; }
  const apps = await api('/api/applications/mine');
  $app.innerHTML = `<h1>My applications</h1><p class="sub">Track where you stand.</p>
    ${apps.length ? apps.map(a => `<div class="card row"><div><h2><a href="#/jobs/${a.job_id}">${esc(a.job_title)}</a></h2>
      <div class="meta"><span>${esc(a.company)}</span><span>applied ${ago(a.created_at)}</span><span>updated ${ago(a.updated_at)}</span></div></div>
      <span class="badge ${a.status}">${a.status}</span></div>`).join('')
      : '<div class="empty">No applications yet. <a href="#/">Browse jobs</a></div>'}`;
}

// ---------- router ----------
async function route() {
  renderNav();
  const h = location.hash.replace(/^#/, '') || '/';
  try {
    let m;
    if (h === '/') await jobsPage();
    else if (h === '/login') authPage('login');
    else if (h === '/register') authPage('register');
    else if (h === '/post') postJobPage();
    else if (h === '/my-jobs') await myJobsPage();
    else if (h === '/applications') await myApplicationsPage();
    else if ((m = h.match(/^\/jobs\/(\d+)$/))) await jobDetail(m[1]);
    else if ((m = h.match(/^\/my-jobs\/(\d+)$/))) await applicantsPage(m[1]);
    else $app.innerHTML = '<div class="empty">Page not found.</div>';
  } catch (e) { $app.innerHTML = `<div class="empty">Something went wrong: ${esc(e.message)}</div>`; }
  window.scrollTo(0, 0);
}

// ---------- events ----------
// form helper: robust lookup by name (avoids clashes like form.title / form.location)
const fld = (f, n) => f.querySelector(`[name="${n}"]`);
const forms = {
  async search(f) {
    Object.assign(filters, { q: fld(f, 'q').value.trim(), location: fld(f, 'location').value.trim(),
      job_type: fld(f, 'job_type').value, remote: fld(f, 'remote').checked, page: 1 });
    await loadJobs();
  },
  async login(f) {
    setSession(await api('/api/auth/login', { method: 'POST', body: { email: fld(f, 'email').value, password: fld(f, 'password').value } }));
    toast('Welcome back!'); location.hash = isRecruiter() ? '#/my-jobs' : '#/';
  },
  async register(f) {
    setSession(await api('/api/auth/register', { method: 'POST', body: {
      email: fld(f, 'email').value, password: fld(f, 'password').value,
      full_name: fld(f, 'full_name').value, role: fld(f, 'role').value } }));
    toast('Account created'); location.hash = isRecruiter() ? '#/post' : '#/';
  },
  async apply(f) {
    await api('/api/applications', { method: 'POST', body: { job_id: +f.dataset.job, cover_letter: fld(f, 'cover_letter').value } });
    toast('Application submitted!'); await route();
  },
  async postjob(f) {
    const v = n => fld(f, n).value, num = n => v(n) === '' ? null : +v(n);
    await api('/api/jobs', { method: 'POST', body: {
      title: v('title'), company: v('company'), location: v('location'), job_type: v('job_type'),
      remote: fld(f, 'remote').checked, salary_min: num('salary_min'), salary_max: num('salary_max'),
      skills: v('skills').split(',').map(s => s.trim()).filter(Boolean), description: v('description') } });
    toast('Job published'); location.hash = '#/my-jobs';
  },
};
const actions = {
  logout() { logout(); toast('Logged out'); },
  async page(el) { filters.page = Math.max(1, filters.page + +el.dataset.d); await loadJobs(); window.scrollTo(0, 0); },
  async close(el) { if (!confirm('Close this job? Candidates will no longer be able to apply.')) return; await api('/api/jobs/' + el.dataset.id, { method: 'DELETE' }); toast('Job closed'); await myJobsPage(); },
};
const changes = {
  async status(el) { await api(`/api/applications/${el.dataset.id}/status`, { method: 'PATCH', body: { status: el.value } }); toast('Status updated'); },
};
const guard = fn => async (...a) => { try { await fn(...a); } catch (e) { toast(e.message, true); } };

document.addEventListener('submit', e => {
  const name = e.target.dataset.form; if (!name) return;
  e.preventDefault(); guard(forms[name])(e.target);
});
document.addEventListener('click', e => {
  const el = e.target.closest('[data-action]'); if (el) guard(actions[el.dataset.action])(el);
});
document.addEventListener('change', e => {
  const name = e.target.dataset?.change; if (name) guard(changes[name])(e.target);
});
window.addEventListener('hashchange', route);
route();
