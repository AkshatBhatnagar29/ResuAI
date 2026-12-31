'use strict';

/* ---------- State ---------- */

const state = {
  jobs: [],
  users: [],
  resumes: [],
  matches: new Map(), // job id -> match, for the selected student
  studentId: null,
  matchResult: null,
  editingStudent: null,
  loadError: null,
};

const $ = id => document.getElementById(id);
const DAY = 86_400_000;
const RUNWAY_DAYS = 28;

/* ---------- Helpers ---------- */

// Job text comes from emails and scraped pages, so everything that goes into
// innerHTML must pass through esc().
function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, c => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
  ));
}

function safeUrl(url) {
  try {
    const parsed = new URL(url);
    return ['http:', 'https:'].includes(parsed.protocol) ? parsed.href : null;
  } catch {
    return null;
  }
}

async function api(path, options = {}) {
  let res;
  try {
    res = await fetch(path, options);
  } catch (err) {
    if (err.name === 'TimeoutError') throw new Error('This is taking too long. Reload in a minute to see if it finished.');
    throw new Error('Cannot reach the server. Check that ResuAI is running.');
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.detail;
    // FastAPI sends a list of problems for invalid fields.
    const message = Array.isArray(detail)
      ? detail.map(d => `${d.loc?.at(-1)}: ${d.msg}`).join('. ')
      : detail;
    throw new Error(message || `The server returned an error (${res.status}).`);
  }
  return data;
}

function store(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(key);
    localStorage.setItem(key, value);
  } catch { /* storage is off, so the choice lasts for this visit only */ }
  return null;
}

function toast(message, isError = false) {
  const el = document.createElement('div');
  el.className = `toast${isError ? ' error' : ''}`;
  el.textContent = message;
  $('toasts').append(el);
  // Reopening the popover lifts it above any dialog that is open.
  if ($('toasts').matches(':popover-open')) $('toasts').hidePopover();
  $('toasts').showPopover();
  setTimeout(() => {
    el.remove();
    if (!$('toasts').children.length) $('toasts').hidePopover();
  }, isError ? 7000 : 3500);
}

async function withBusy(button, label, work) {
  const original = button.textContent;
  button.disabled = true;
  button.textContent = label;
  try {
    return await work();
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
const student = () => state.users.find(u => u.id === state.studentId);
const jobById = id => state.jobs.find(j => j.id === id);
const jobLabel = j => j ? `${j.company || 'Unknown company'}, ${j.role || 'role not given'}` : 'Deleted job';
const emptyNote = (title, text, action = '') =>
  `<div class="empty"><strong>${title}</strong><p>${text}</p>${action}</div>`;

/* ---------- Deadlines ---------- */

function startOfDay(date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate());
}

function deadlineOf(job) {
  if (!job.deadline_at) {
    return { level: 'none', days: Infinity, time: Infinity, short: 'No date', long: job.application_deadline || 'Not given' };
  }
  const at = new Date(job.deadline_at);
  const days = Math.round((startOfDay(at) - startOfDay(new Date())) / DAY);
  const closed = at < new Date();
  const level = closed ? 'closed' : days <= 2 ? 'urgent' : days <= 7 ? 'soon' : 'later';
  const short = closed ? 'Closed' : days === 0 ? 'Today' : days === 1 ? 'Tomorrow' : `${days} days`;
  const date = at.toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' });
  const time = at.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' });
  return { level, days, closed, time: at.getTime(), at, short, long: `${date}, ${time}` };
}

const isOpen = job => !deadlineOf(job).closed;

/* ---------- Fit ---------- */

const scoreLevel = score => (score >= 70 ? 'strong' : score >= 45 ? 'fair' : 'weak');
const scoreWord = score => ({ strong: 'Strong match', fair: 'Fair match', weak: 'Weak match' }[scoreLevel(score)]);

function belowCutoff(job) {
  const cgpa = student()?.cgpa;
  const cutoff = parseFloat(String(job.minimum_cgpa ?? '').match(/\d+(\.\d+)?/)?.[0]);
  // A cutoff above 10 is a percentage, which cannot be compared with a CGPA.
  return cgpa != null && cutoff <= 10 && cgpa < cutoff;
}

const typeOf = job => (job.job_type || '').toLowerCase().replace(/[^a-z]/g, '');

/* ---------- Loading ---------- */

async function loadAll() {
  const [jobs, users, resumes] = await Promise.allSettled([api('/jobs/'), api('/users'), api('/resumes/')]);
  state.loadError = [jobs, users, resumes].find(r => r.status === 'rejected')?.reason.message ?? null;
  if (jobs.status === 'fulfilled') state.jobs = jobs.value;
  if (users.status === 'fulfilled') state.users = users.value.sort((a, b) => a.id - b.id);
  if (resumes.status === 'fulfilled') state.resumes = resumes.value;

  if (!student()) {
    const saved = Number(store('student'));
    state.studentId = (state.users.find(u => u.id === saved) ?? state.users[0])?.id ?? null;
  }
  await loadMatches();

  $('server-status').textContent = state.loadError ? 'Server problem' : 'Server running';
  $('server-status').className = state.loadError ? 'down' : 'up';
  if (state.loadError) toast(state.loadError, true);
  render();
}

async function loadMatches() {
  const id = state.studentId;
  const hasResume = state.resumes.some(r => r.user_id === id);
  const matches = hasResume ? await api(`/ats/resume/${id}`).catch(() => []) : [];
  if (id !== state.studentId) return; // another student was picked meanwhile
  state.matches = new Map(matches.map(m => [m.job_id, m]));
}

async function loadLogs() {
  try {
    const logs = await api('/logs-data');
    for (const [id, text] of [['log-out', logs.out], ['log-err', logs.err]]) {
      $(id).textContent = text || 'Nothing here.';
      $(id).scrollTop = $(id).scrollHeight;
    }
  } catch (err) {
    $('log-out').textContent = err.message;
  }
}

/* ---------- Rendering ---------- */

function render() {
  renderPickers();
  renderHome();
  renderJobs();
  renderMatchView();
  renderResumes();
  renderStudents();
}

function renderPickers() {
  const options = state.users.map(u => `<option value="${u.id}">${esc(u.name)}</option>`).join('');
  for (const id of ['student-picker', 'match-student', 'upload-student']) {
    $(id).innerHTML = options || '<option value="">No students yet</option>';
    $(id).disabled = !options;
    if (state.studentId) $(id).value = state.studentId;
  }

  const selectedJob = $('match-job').value;
  $('match-job').innerHTML = [...state.jobs]
    .sort((a, b) => jobLabel(a).localeCompare(jobLabel(b)))
    .map(j => `<option value="${j.id}">${esc(jobLabel(j))}</option>`).join('') || '<option value="">No jobs yet</option>';
  if (jobById(Number(selectedJob))) $('match-job').value = selectedJob;

  const batches = [...new Set(state.jobs.flatMap(j => (j.batch || '').match(/20\d\d/g) || []))].sort();
  const batch = $('filter-batch').value;
  $('filter-batch').innerHTML = '<option value="">Any</option>' + batches.map(b => `<option>${b}</option>`).join('');
  if (batches.includes(batch)) $('filter-batch').value = batch;

  $('nav-jobs-count').textContent = state.jobs.filter(isOpen).length || '';
}

function matchBadge(job) {
  const match = state.matches.get(job.id);
  if (!match) return '<span class="score none">Not scored</span>';
  return `<span class="score ${scoreLevel(match.overall_score)}"><b>${match.overall_score}</b> match</span>`;
}

function jobRow(job) {
  const deadline = deadlineOf(job);
  const facts = [job.job_type, job.location, job.ctc || job.stipend].filter(Boolean)
    .map(f => `<span>${esc(f)}</span>`).join('');
  return `
    <button class="job-row ${deadline.level}" data-job="${job.id}">
      <span class="due"><b>${deadline.short}</b><small>${esc(deadline.at ? deadline.long : job.application_deadline || '')}</small></span>
      <span class="what">
        <b>${esc(job.company || 'Unknown company')}</b>
        <span>${esc(job.role || 'Role not given')}</span>
        <span class="facts">${facts}</span>
      </span>
      <span class="fit">
        ${matchBadge(job)}
        ${belowCutoff(job) ? `<small class="cutoff">Needs ${esc(job.minimum_cgpa)} CGPA</small>` : ''}
      </span>
    </button>`;
}

function noJobsNote() {
  return state.loadError
    ? emptyNote('Jobs could not be loaded', esc(state.loadError), '<button class="btn" data-action="refresh">Try again</button>')
    : emptyNote('No jobs yet', 'Placement mail is checked every 5 minutes. New jobs show up here on their own.');
}

function renderHome() {
  const open = state.jobs.filter(isOpen).sort((a, b) => deadlineOf(a).time - deadlineOf(b).time);
  const thisWeek = open.filter(j => deadlineOf(j).days <= 7).length;
  const today = open.filter(j => deadlineOf(j).days === 0).length;

  $('home-title').textContent = !state.jobs.length ? 'No deadlines yet'
    : today ? `${plural(today, 'deadline')} today`
    : thisWeek ? `${plural(thisWeek, 'deadline')} in the next 7 days`
    : 'Nothing due in the next 7 days';
  $('home-summary').textContent = state.jobs.length
    ? `${plural(open.length, 'open job')}, ${open.filter(j => j.calendar_synced).length} in your calendar.` : '';

  renderRunway(open);
  $('home-next').innerHTML = open.slice(0, 5).map(jobRow).join('')
    + (open.length > 5 ? `<a class="more" href="#jobs">See all ${open.length} open jobs</a>` : '')
    || noJobsNote();

  const who = student();
  $('home-best-title').textContent = who ? `Best matches for ${who.name.split(' ')[0]}` : 'Best matches';
  const best = open.filter(j => state.matches.has(j.id) && !belowCutoff(j))
    .sort((a, b) => state.matches.get(b.id).overall_score - state.matches.get(a.id).overall_score)
    .slice(0, 4);
  $('home-best').innerHTML = !who
    ? emptyNote('Add yourself first', 'Match scores need a student and a resume.', '<button class="btn" data-action="new-student">Add student</button>')
    : best.length ? `<ol class="best">${best.map(j => {
        const m = state.matches.get(j.id);
        const missing = m.missing_skills.slice(0, 3).map(esc).join(', ');
        return `<li><button data-job="${j.id}">
          <span class="meter ${scoreLevel(m.overall_score)}" style="--v:${m.overall_score}"><b>${m.overall_score}</b></span>
          <span><b>${esc(j.company)}</b><span>${esc(j.role)}</span><small>${missing ? `Missing ${missing}` : 'All listed skills covered'}</small></span>
        </button></li>`;
      }).join('')}</ol>`
    : state.resumes.some(r => r.user_id === who.id)
      ? emptyNote('No scores yet', 'Scores appear as jobs are compared with this resume.', '<a class="btn" href="#match">Check a match</a>')
      : emptyNote('No resume uploaded', `Upload ${esc(who.name.split(' ')[0])}'s resume to see which jobs fit.`, '<a class="btn" href="#resumes">Upload resume</a>');
}

function renderRunway(open) {
  const today = startOfDay(new Date());
  const dated = open.filter(j => deadlineOf(j).days < RUNWAY_DAYS);
  $('runway-wrap').hidden = !dated.length;

  const days = Array.from({ length: RUNWAY_DAYS }, (_, i) => {
    const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() + i);
    const month = i === 0 || d.getDate() === 1 ? d.toLocaleDateString('en-IN', { month: 'short' }) : '';
    const weekend = [0, 6].includes(d.getDay());
    return `<div class="day${weekend ? ' weekend' : ''}${i === 0 ? ' today' : ''}" style="grid-column:${i + 1}">
      <span>${month}</span><b>${d.getDate()}</b></div>`;
  }).join('');

  // Each flag is wider than its day, so overlapping ones move down a lane.
  const SPAN = 5;
  const lanes = [];
  const flags = dated.map(job => {
    const deadline = deadlineOf(job);
    const flip = deadline.days > RUNWAY_DAYS - SPAN;
    const start = flip ? deadline.days - SPAN + 1 : deadline.days;
    let lane = lanes.findIndex(end => end < start);
    if (lane === -1) lane = lanes.length;
    lanes[lane] = start + SPAN - 1;
    return `<button class="flag ${deadline.level}${flip ? ' flip' : ''}" data-job="${job.id}"
      style="grid-column:${start + 1} / span ${SPAN};grid-row:${lane + 2}"
      aria-label="${esc(jobLabel(job))}, due ${esc(deadline.long)}">${esc(job.company || 'Unknown')}</button>`;
  }).join('');

  $('runway').innerHTML = days + flags;
}

function filteredJobs() {
  const form = new FormData($('filters'));
  const query = $('search').value.trim().toLowerCase();
  const list = state.jobs.filter(j =>
    (form.get('closed') || isOpen(j))
    && (!query || [j.company, j.role, j.location, ...j.skills_required].some(t => (t || '').toLowerCase().includes(query)))
    && (!form.get('type') || typeOf(j).includes(form.get('type')))
    && (!form.get('batch') || (j.batch || '').includes(form.get('batch'))));

  const byDeadline = (a, b) => {
    const [x, y] = [deadlineOf(a), deadlineOf(b)];
    if (!!x.closed !== !!y.closed) return x.closed ? 1 : -1;
    return x.time === y.time ? 0 : x.closed ? y.time - x.time : x.time - y.time;
  };
  const score = j => state.matches.get(j.id)?.overall_score ?? -1;
  return list.sort({
    deadline: byDeadline,
    match: (a, b) => score(b) - score(a) || byDeadline(a, b),
    newest: (a, b) => new Date(b.created_at) - new Date(a.created_at),
  }[form.get('sort')]);
}

function renderJobs() {
  const list = filteredJobs();
  const closed = state.jobs.filter(j => !isOpen(j)).length;
  $('jobs-summary').textContent = state.jobs.length
    ? `${plural(list.length, 'job')} shown${closed && !$('filters').elements.closed.checked ? `, ${closed} closed hidden` : ''}.` : '';
  $('jobs-list').innerHTML = list.map(jobRow).join('')
    || (state.jobs.length
      ? emptyNote('No jobs match', 'Try a shorter search or fewer filters.', '<button class="btn" data-action="clear-filters">Clear filters</button>')
      : noJobsNote());
}

const chips = (items, kind = '') => `<ul class="chips ${kind}">${items.map(s => `<li>${esc(s)}</li>`).join('')}</ul>`;

function matchDetail(match, job) {
  const parts = [['Skills', match.skill_score], ['Experience', match.experience_score], ['Education', match.education_score],
    ['Keywords', match.keyword_score], ['Certifications', match.certification_score]];
  return `
    <div class="result">
      <div class="result-head">
        <span class="meter big ${scoreLevel(match.overall_score)}" style="--v:${match.overall_score}"><b>${match.overall_score}</b></span>
        <div><h2>${scoreWord(match.overall_score)}</h2><p>${esc(jobLabel(job))}</p></div>
      </div>
      <dl class="bars">${parts.map(([label, value]) =>
        `<dt>${label}</dt><dd><span class="bar ${scoreLevel(value)}" style="--v:${value}"></span><b>${value}</b></dd>`).join('')}</dl>
      ${match.analysis ? `<p class="analysis">${esc(match.analysis)}</p>` : ''}
      ${match.missing_skills.length ? `<h3>Missing from the resume</h3>${chips(match.missing_skills, 'missing')}` : ''}
      ${match.matched_skills.length ? `<h3>Already covered</h3>${chips(match.matched_skills, 'covered')}` : ''}
      ${match.suggestions.length ? `<h3>What to change</h3><ul class="suggestions">${match.suggestions.map(s => `<li>${esc(s)}</li>`).join('')}</ul>` : ''}
    </div>`;
}

function renderMatchView() {
  const matches = [...state.matches.values()].sort((a, b) => b.overall_score - a.overall_score);
  const shown = state.matches.get(state.matchResult) ?? matches[0];
  $('match-result').innerHTML = shown ? matchDetail(shown, jobById(shown.job_id))
    : emptyNote('Nothing scored yet', 'Pick a student with a resume and a job, then check the match.');
  $('match-list').innerHTML = matches.length
    ? `<ul class="scored">${matches.map(m => `<li><button data-match="${m.job_id}"${m === shown ? ' aria-current="true"' : ''}>
        <span>${esc(jobLabel(jobById(m.job_id)))}</span><span class="score ${scoreLevel(m.overall_score)}"><b>${m.overall_score}</b></span>
      </button></li>`).join('')}</ul>`
    : '<p class="muted">Scores for this student will be listed here.</p>';
}

function renderResumes() {
  $('resume-list').innerHTML = state.resumes.map(r => {
    const owner = state.users.find(u => u.id === r.user_id);
    const skills = r.parsed_resume?.skills ?? [];
    return `<article class="resume">
      <div>
        <h2>${esc(owner?.name ?? `Student ${r.user_id}`)}</h2>
        <p class="muted">${esc(r.file_name)}, updated ${new Date(r.updated_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</p>
        ${r.parsed_resume ? chips(skills.slice(0, 12)) + (skills.length > 12 ? `<p class="muted">and ${skills.length - 12} more skills</p>` : '')
          : '<p class="cutoff">This resume was saved but not read. Read it again to get match scores.</p>'}
      </div>
      <div class="actions">
        ${r.parsed_resume ? '' : `<button class="btn" data-action="reparse" data-id="${r.user_id}">Read again</button>`}
        <button class="btn danger" data-action="delete-resume" data-id="${r.id}">Delete</button>
      </div>
    </article>`;
  }).join('') || emptyNote('No resumes yet', 'Upload one to start getting match scores.');
}

function renderStudents() {
  $('student-list').innerHTML = state.users.length ? `
    <div class="table-wrap"><table>
      <thead><tr><th>Name</th><th>Email</th><th>Branch</th><th>Graduates</th><th class="num">CGPA</th><th>Resume</th><th><span class="sr-only">Actions</span></th></tr></thead>
      <tbody>${state.users.map(u => `<tr>
        <th scope="row">${esc(u.name)}</th><td>${esc(u.email)}</td><td>${esc(u.branch || 'Not set')}</td>
        <td>${u.graduation_year ?? 'Not set'}</td><td class="num">${u.cgpa ?? 'Not set'}</td>
        <td>${state.resumes.some(r => r.user_id === u.id) ? 'Uploaded' : 'None'}</td>
        <td><button class="btn quiet" data-action="edit-student" data-id="${u.id}">Edit<span class="sr-only"> ${esc(u.name)}</span></button></td>
      </tr>`).join('')}</tbody>
    </table></div>`
    : emptyNote('No students yet', 'Add yourself to get match scores.', '<button class="btn" data-action="new-student">Add student</button>');
}

/* ---------- Job drawer ---------- */

function renderJobDialog(job) {
  const deadline = deadlineOf(job);
  const match = state.matches.get(job.id);
  const apply = safeUrl(job.apply_url);
  const facts = [['Pay', job.ctc], ['Stipend', job.stipend], ['Type', job.job_type], ['Location', job.location],
    ['CGPA cutoff', job.minimum_cgpa], ['Batch', job.batch], ['Branches', job.eligible_branches.join(', ')]].filter(f => f[1]);

  $('job-body').innerHTML = `
    <div class="drawer-head ${deadline.level}">
      <button class="icon-btn" data-action="close-dialog" aria-label="Close"><svg viewBox="0 0 24 24" width="20" height="20" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18" /></svg></button>
      <p class="due-line"><b>${deadline.short}</b> ${esc(deadline.long)}</p>
      <h2 id="job-title">${esc(job.company || 'Unknown company')}</h2>
      <p>${esc(job.role || 'Role not given')}</p>
      <div class="actions">
        ${apply ? `<a class="btn primary" href="${esc(apply)}" target="_blank" rel="noopener noreferrer">Apply</a>` : ''}
        ${job.calendar_synced
          ? `<button class="btn" data-action="calendar-remove" data-id="${job.id}">Remove from calendar</button>`
          : job.deadline_at ? `<button class="btn" data-action="calendar-add" data-id="${job.id}">Add to calendar</button>` : ''}
      </div>
    </div>
    <div class="drawer-body">
      ${belowCutoff(job) ? `<p class="notice">${esc(student().name)} has a CGPA of ${student().cgpa}. This job asks for ${esc(job.minimum_cgpa)}.</p>` : ''}
      <dl class="facts-list">${facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>
      <div class="fit-line">
        ${match ? `${matchBadge(job)}<button class="btn quiet" data-action="open-match" data-id="${job.id}">See why</button>`
          : `<span class="muted">Not scored for ${esc(student()?.name ?? 'anyone')} yet.</span>${student() ? `<button class="btn quiet" data-action="open-match" data-id="${job.id}">Check match</button>` : ''}`}
      </div>
      ${job.skills_required.length ? `<h3>Skills</h3>${chips(job.skills_required)}` : ''}
      ${job.selection_process.length ? `<h3>Selection rounds</h3><ol class="rounds">${job.selection_process.map(s => `<li>${esc(s)}</li>`).join('')}</ol>` : ''}
      ${job.job_description ? `<h3>About the role</h3><p class="description">${esc(job.job_description)}</p>` : ''}
    </div>`;
}

function openJob(id) {
  const job = jobById(id);
  if (!job) return;
  renderJobDialog(job);
  if (!$('job-dialog').open) $('job-dialog').showModal();
  $('job-dialog').scrollTop = 0;
}

function openStudentDialog(user = null) {
  const form = $('student-form');
  state.editingStudent = user?.id ?? null;
  form.reset();
  for (const input of form.elements) if (input.name) input.value = user?.[input.name] ?? '';
  form.elements.email.disabled = !!user; // the API does not allow changing it
  $('student-title').textContent = user ? 'Edit student' : 'Add student';
  $('student-save').textContent = user ? 'Save changes' : 'Add student';
  $('student-error').textContent = '';
  $('student-dialog').showModal();
}

/* ---------- Actions ---------- */

const actions = {
  'toggle-menu': () => setMenu(!document.body.classList.contains('menu-open')),
  'close-menu': () => setMenu(false),
  'close-dialog': button => button.closest('dialog').close(),
  'new-student': () => openStudentDialog(),
  'edit-student': button => openStudentDialog(state.users.find(u => u.id === Number(button.dataset.id))),
  'reload-logs': loadLogs,

  refresh: async button => {
    button.disabled = true;
    await loadAll();
    button.disabled = false;
    if (!state.loadError) toast('Up to date');
  },

  'toggle-theme': () => {
    const root = document.documentElement;
    const dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    root.dataset.theme = dark ? 'light' : 'dark';
    store('theme', root.dataset.theme);
  },

  'clear-filters': () => {
    $('filters').reset();
    $('search').value = '';
    renderJobs();
  },

  'open-match': button => {
    const id = Number(button.dataset.id);
    $('job-dialog').close();
    $('match-job').value = id;
    location.hash = 'match';
    if (state.matches.has(id)) {
      state.matchResult = id;
      renderMatchView();
    } else {
      $('match-form').requestSubmit();
    }
  },

  'calendar-add': button => changeCalendar(button, 'POST', `/calendar/sync/${button.dataset.id}`, 'Adding', 'Added to calendar'),
  'calendar-remove': button => changeCalendar(button, 'DELETE', `/calendar/${button.dataset.id}`, 'Removing', 'Removed from calendar'),

  'delete-resume': async button => {
    if (!confirm('Delete this resume and its match scores?')) return;
    await api(`/resumes/${button.dataset.id}`, { method: 'DELETE' });
    toast('Resume deleted');
    await loadAll();
  },

  reparse: async button => {
    await withBusy(button, 'Reading', () => api(`/resumes/parse/${button.dataset.id}?force=true`, { method: 'POST' }));
    toast('Resume read');
    await loadAll();
  },
};

async function changeCalendar(button, method, path, busy, done) {
  await withBusy(button, busy, () => api(path, { method }));
  const job = await api(`/jobs/${button.dataset.id}`);
  state.jobs = state.jobs.map(j => (j.id === job.id ? job : j));
  render();
  renderJobDialog(job);
  toast(done);
}

async function submitMatch(event) {
  event.preventDefault();
  const jobId = Number($('match-job').value);
  if (!state.studentId || !jobId) return toast('Add a student and wait for a job first', true);
  const studentId = state.studentId;
  try {
    const match = await withBusy(event.target.querySelector('button'), 'Checking, up to 30 seconds', () =>
      api(`/ats/match/${studentId}/${jobId}`, { method: 'POST', signal: AbortSignal.timeout(90_000) }));
    if (studentId !== state.studentId) return;
    state.matches.set(jobId, match);
    state.matchResult = jobId;
    render();
  } catch (err) {
    toast(err.message, true);
  }
}

async function submitResume(event) {
  event.preventDefault();
  const file = $('resume-file').files[0];
  const note = $('upload-note');
  const userId = $('upload-student').value;
  note.className = 'form-note error';
  if (!userId) return void (note.textContent = 'Add a student first.');
  if (!file) return void (note.textContent = 'Choose a PDF first.');
  if (file.size > 5 * 1024 * 1024) return void (note.textContent = 'This file is over 5 MB. Export a smaller PDF.');
  note.textContent = '';

  const body = new FormData();
  body.append('file', file);
  try {
    await withBusy(event.target.querySelector('button.primary'), 'Reading resume, up to a minute', () =>
      api(`/resumes/upload/${userId}`, { method: 'POST', body, signal: AbortSignal.timeout(120_000) }));
    note.className = 'form-note';
    note.textContent = 'Resume uploaded. Job scores are being updated and will appear over the next few minutes.';
    $('resume-file').value = '';
    showFileName();
  } catch (err) {
    note.textContent = err.message;
  }
  await loadAll();
}

async function submitStudent(event) {
  event.preventDefault();
  const form = event.target;
  const invalid = [...form.elements].find(el => el.willValidate && !el.checkValidity());
  if (invalid) {
    const label = invalid.closest('label').firstChild.textContent.trim();
    $('student-error').textContent = `${label}: ${invalid.validationMessage}`;
    return invalid.focus();
  }
  const data = Object.fromEntries(new FormData(form));
  for (const key of Object.keys(data)) data[key] = data[key].trim() || null;
  for (const key of ['cgpa', 'graduation_year']) if (data[key] !== null) data[key] = Number(data[key]);

  const id = state.editingStudent;
  try {
    const saved = await api(id ? `/users/${id}` : '/users', {
      method: id ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!id) selectStudentId(saved.id);
    $('student-dialog').close();
    toast(id ? 'Changes saved' : 'Student added');
    await loadAll();
  } catch (err) {
    $('student-error').textContent = err.message;
  }
}

function selectStudentId(id) {
  state.studentId = id;
  state.matchResult = null;
  store('student', id);
}

async function selectStudent(event) {
  selectStudentId(Number(event.target.value));
  await loadMatches();
  render();
}

function showFileName() {
  $('file-name').textContent = $('resume-file').files[0]?.name ?? 'Choose a PDF or drop it here';
}

/* ---------- Navigation ---------- */

function setMenu(open) {
  document.body.classList.toggle('menu-open', open);
  document.querySelector('.menu-btn').setAttribute('aria-expanded', open);
}

function showView() {
  const wanted = location.hash.slice(1);
  if (wanted === 'main') return; // skip link
  const name = $(`view-${wanted}`) ? wanted : 'home';
  document.querySelectorAll('.view').forEach(v => { v.hidden = v.id !== `view-${name}`; });
  document.querySelectorAll('.sidebar nav a').forEach(a => {
    if (a.hash === `#${name}`) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  });
  setMenu(false);
  scrollTo(0, 0);
  if (name === 'activity') loadLogs();
}

/* ---------- Events ---------- */

document.addEventListener('click', async event => {
  if (event.target.matches('dialog')) return event.target.close(); // backdrop
  const el = event.target.closest('[data-action], [data-job], [data-match]');
  if (!el) return;
  if (el.dataset.job) return openJob(Number(el.dataset.job));
  if (el.dataset.match) {
    state.matchResult = Number(el.dataset.match);
    return renderMatchView();
  }
  try {
    await actions[el.dataset.action](el);
  } catch (err) {
    toast(err.message, true);
  }
});

$('search').addEventListener('input', () => {
  if (location.hash !== '#jobs') location.hash = 'jobs';
  renderJobs();
});
$('filters').addEventListener('change', renderJobs);
$('filters').addEventListener('submit', e => e.preventDefault());
$('match-form').addEventListener('submit', submitMatch);
$('upload-form').addEventListener('submit', submitResume);
$('student-form').addEventListener('submit', submitStudent);
$('student-picker').addEventListener('change', selectStudent);
$('match-student').addEventListener('change', selectStudent);
$('resume-file').addEventListener('change', showFileName);

$('dropzone').addEventListener('dragover', e => { e.preventDefault(); $('dropzone').classList.add('over'); });
$('dropzone').addEventListener('dragleave', () => $('dropzone').classList.remove('over'));
$('dropzone').addEventListener('drop', e => {
  e.preventDefault();
  $('dropzone').classList.remove('over');
  const file = e.dataTransfer.files[0];
  if (!file?.name.toLowerCase().endsWith('.pdf')) return toast('Only PDF files work here', true);
  $('resume-file').files = e.dataTransfer.files;
  showFileName();
});

window.addEventListener('hashchange', showView);
showView();
loadAll();
