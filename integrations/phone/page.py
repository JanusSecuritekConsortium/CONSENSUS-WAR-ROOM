"""The single page the phone opens. Everything shown from the server is placed with
textContent, never as HTML, so a proposal's text cannot inject markup."""

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>CONSENSUS</title>
<style>
  :root { --bg:#0b0f12; --panel:#141b20; --line:#2a3a44; --text:#d7e3ea; --muted:#8aa0ad; --accent:#f5a623;
          --ok:#5fd38d; --bad:#ff6b5e; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--text); font:16px/1.45 ui-monospace,Consolas,Menlo,monospace; }
  main { max-width:640px; margin:0 auto; padding:16px; }
  h1 { font-size:18px; letter-spacing:.12em; color:var(--accent); margin:8px 0 16px; }
  h2 { font-size:13px; letter-spacing:.1em; color:var(--muted); margin:24px 0 8px; }
  .panel { background:var(--panel); border:1px solid var(--line); padding:14px; margin-bottom:12px; }
  label { display:block; font-size:12px; color:var(--muted); margin:10px 0 4px; }
  input, select, textarea, button { width:100%; font:inherit; color:var(--text); background:var(--bg);
          border:1px solid var(--line); padding:12px; border-radius:0; }
  textarea { min-height:140px; resize:vertical; }
  label.check { display:flex; gap:8px; align-items:center; font-size:13px; }
  label.check input { width:auto; padding:0; margin:0; }
  button { background:var(--accent); color:#111; border-color:var(--accent); font-weight:bold; margin-top:12px; }
  button.quiet { background:transparent; color:var(--muted); border-color:var(--line); font-weight:normal; }
  button:disabled { opacity:.5; }
  .row { display:flex; gap:8px; align-items:center; justify-content:space-between; }
  .row button { width:auto; margin:0; padding:8px 12px; }
  .note { color:var(--muted); font-size:13px; min-height:1.4em; margin-top:8px; overflow-wrap:anywhere; }
  .bad { color:var(--bad); } .ok { color:var(--ok); }
  .ticket { border-top:1px solid var(--line); padding:10px 0; }
  .ticket:first-child { border-top:0; }
  .ticket .q { overflow-wrap:anywhere; }
  .ticket .meta { color:var(--muted); font-size:12px; margin-top:4px; }
  .verdict { font-weight:bold; margin-top:6px; }
  .reason { font-size:14px; margin-top:4px; overflow-wrap:anywhere; }
  [hidden] { display:none !important; }
</style>
</head>
<body>
<main>
  <h1>CONSENSUS</h1>

  <section id="login" class="panel" hidden>
    <label for="name">Operator</label>
    <select id="name"></select>
    <label for="pin">PIN</label>
    <input id="pin" type="password" autocomplete="current-password">
    <button id="signin">Sign in</button>
    <div id="loginNote" class="note"></div>
  </section>

  <section id="desk" hidden>
    <div class="row">
      <div id="who" class="note"></div>
      <button id="signout" class="quiet">Sign out</button>
    </div>
    <div class="panel">
      <label for="question">Proposal for the tribunal</label>
      <textarea id="question" maxlength="4000"></textarea>
      <label class="check"><input type="checkbox" id="proposalOnly"> Proposal only: no earlier votes, references or news</label>
      <button id="submit">Submit to tribunal</button>
      <div id="submitNote" class="note"></div>
    </div>
    <div class="row">
      <h2>RECENT</h2>
      <button id="refresh" class="quiet">Refresh</button>
    </div>
    <div id="tickets" class="panel"></div>
  </section>
</main>
<script>
const $ = id => document.getElementById(id);
// 10.20.0 (proposal 46): a half-dead connection gives up after 30 seconds instead of minutes.
const REQUEST_TIMEOUT_MS = 30000;
const api = async (path, options = {}) => {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), REQUEST_TIMEOUT_MS);
  try {
    let response;
    try {
      response = await fetch('/phone/v1' + path, {
        credentials: 'same-origin',
        headers: options.body ? {'Content-Type': 'application/json'} : {},
        ...options,
        signal: stop.signal,
      });
    } catch (error) {
      return {ok: false, status: 0, data: {detail: 'No connection to the PC. Press Refresh to see whether the vote started.'}};
    }
    let data = {};
    try { data = await response.json(); } catch (error) {
      // 10.20.2: a body cut off or stalled after good headers is a lost connection, not an empty success.
      if (response.ok) return {ok: false, status: 0, data: {detail: 'No connection to the PC. Press Refresh to see whether the vote started.'}};
    }
    return {ok: response.ok, status: response.status, data};
  } finally {
    clearTimeout(timer);
  }
};
const note = (id, text, kind) => { const el = $(id); el.textContent = text || ''; el.className = 'note ' + (kind || ''); };
const STATUS = {queued: 'Waiting to start', running: 'Deliberating', awaiting_answers: 'Waiting for your answers',
                answered: 'Answer received', declined: 'Finishing', finished: 'Finished', failed: 'Failed',
                cancelled: 'Cancelled'};
const RUNNING = ['queued', 'running', 'awaiting_answers', 'answered', 'declined'];

function ticketView(item) {
  const box = document.createElement('div'); box.className = 'ticket'; box.dataset.ticket = item.ticket;
  const add = (cls, text) => { const el = document.createElement('div'); el.className = cls; el.textContent = text; box.appendChild(el); return el; };
  add('q', item.question);
  let meta = (STATUS[item.status] || item.status) + ' · ' + (item.submitted_by || 'unknown') + ' · ' + (item.requested_at || '').replace('T', ' ').slice(0, 16);
  if ((item.status === 'running' || item.status === 'awaiting_answers') && item.elapsed_minutes != null) meta += ' · ' + item.elapsed_minutes + ' min';
  add('meta', meta);
  if (item.progress) add('meta', item.progress);
  if (item.result) {
    const confidence = item.result.confidence != null ? ' (' + Math.round(item.result.confidence * 100) + '%)' : '';
    add('verdict', 'Verdict: ' + (item.result.verdict || '?') + confidence);
    if (item.result.reason) add('reason', item.result.reason);
    // 10.20.0 (proposal 48): each voter's vote and the model that gave it, marked when a backup answered.
    // 10.20.2: a voter skipped after another failed reads "not asked", not a vote.
    (item.result.voters || []).forEach(voter => add('meta', voter.not_asked ? voter.agent + ': not asked' : voter.agent + ': ' + (voter.vote || '?')
      + (voter.confidence != null ? ' ' + Math.round(voter.confidence * 100) + '%' : '')
      + (voter.model ? ' (' + voter.model + (voter.backup ? ', a backup model' : '') + ')' : '')));
    const points = item.result.decision_points || {};
    [['settled', 'Settled'], ['decide', 'For you to decide'], ['suggestions', 'Suggestions (optional)']].forEach(([key, title]) => {
      if ((points[key] || []).length) { add('meta', title + ':'); points[key].forEach(text => add('reason', '- ' + text)); }
    });
    if ((item.result.next_steps || []).length) {
      add('meta', 'Next steps:'); item.result.next_steps.forEach(text => add('reason', '- ' + text));
    }
    if (item.result.left_out) add('meta', item.result.left_out);
  }
  if (item.error) add('reason bad', item.error);
  if (item.voter_questions) { box.dataset.questionSet = item.question_set || ''; box.appendChild(answerForm(item)); }
  if (item.cancelling) add('reason', 'Cancelling: it stops within seconds.');
  else if (RUNNING.includes(item.status)) box.appendChild(cancelButton(item));
  return box;
}

function cancelButton(item) {
  const stop = document.createElement('button'); stop.className = 'quiet'; stop.textContent = 'Cancel this vote';
  stop.onclick = async () => {
    if (!confirm('Cancel this vote? It stops with no verdict.')) return;
    stop.disabled = true;
    const {ok, status: code, data} = await api('/proposals/' + item.ticket + '/cancel', {method: 'POST'});
    if (code === 401) return showLogin();
    if (ok) return loadTickets();
    stop.disabled = false; stop.textContent = (data && data.detail) || 'Could not cancel.';
  };
  return stop;
}

function answerForm(item) {
  const form = document.createElement('div'); form.className = 'asks';
  const add = (cls, text) => { const el = document.createElement('div'); el.className = cls; el.textContent = text; form.appendChild(el); };
  add('verdict', 'The voters could not agree. Their questions for you:');
  item.voter_questions.forEach(entry => entry.asks.forEach(ask => add('reason', entry.agent + ': ' + ask)));
  const text = document.createElement('textarea'); text.maxLength = 4000; text.placeholder = 'Your answers';
  const send = document.createElement('button'); send.textContent = 'Send answers and rerun';
  const stop = document.createElement('button'); stop.className = 'quiet'; stop.textContent = 'Do not answer: finish the vote';
  const status = document.createElement('div'); status.className = 'note';
  const reply = async body => {
    send.disabled = stop.disabled = true;
    const {ok, status: code, data} = await api('/proposals/' + item.ticket + '/answer', {method: 'POST', body: JSON.stringify({...body, question_set: item.question_set})});
    if (code === 401) return showLogin();
    if (ok) { text.value = ''; return loadTickets(); }  // sent: the redraw must not bring it back
    send.disabled = stop.disabled = false; status.textContent = data.detail || 'Could not send.'; status.className = 'note bad';
  };
  send.onclick = () => text.value.trim() ? reply({answer: text.value.trim()}) : (status.textContent = 'Write an answer first.');
  stop.onclick = () => reply({stop: true});
  [text, send, stop, status].forEach(el => form.appendChild(el));
  return form;
}

async function loadTickets(auto) {
  const {ok, status, data} = await api('/proposals');
  if (status === 401) return showLogin();
  // An answer may have been started while the automatic refresh was under way: keep it.
  if (auto === true && writingAnswer()) return;
  // 10.38.4: a manual refresh, a refused proposal or a cancel redraws the list too: keep each typed, unsent answer.
  // A vote can ask twice: the text comes back only under the same questions (proposal 106).
  const list = $('tickets'), typed = {}, asked = {};
  list.querySelectorAll('.ticket').forEach(box => {
    const answer = box.querySelector('textarea');
    if (answer && answer.value.trim()) {
      typed[box.dataset.ticket] = answer.value; asked[box.dataset.ticket] = box.dataset.questionSet || '';
    }
  });
  if (!ok && Object.keys(typed).length) return note('submitNote', 'Could not load.', 'bad');
  list.textContent = '';
  if (!ok) { list.textContent = 'Could not load.'; return; }
  if (!data.proposals.length) { list.textContent = 'Nothing submitted from the phone yet.'; return; }
  data.proposals.forEach(item => {
    const box = list.appendChild(ticketView(item)), answer = box.querySelector('textarea');
    if (answer && typed[item.ticket] && asked[item.ticket] === (item.question_set || '')) answer.value = typed[item.ticket];
  });
}

async function showLogin() {
  $('desk').hidden = true; $('login').hidden = false;
  const {ok, data} = await api('/operators');
  const select = $('name'); select.textContent = '';
  (ok ? data.operators : []).forEach(name => { const option = document.createElement('option'); option.textContent = name; select.appendChild(option); });
}

async function showDesk(name) {
  $('login').hidden = true; $('desk').hidden = false; $('pin').value = '';
  $('who').textContent = 'Signed in: ' + name;
  await loadTickets();
}

$('signin').onclick = async () => {
  note('loginNote', 'Checking...');
  const {ok, data} = await api('/login', {method: 'POST', body: JSON.stringify({name: $('name').value, pin: $('pin').value})});
  if (ok) { note('loginNote', ''); showDesk(data.name); } else { note('loginNote', data.detail || 'Sign-in failed.', 'bad'); $('pin').value = ''; }
};
$('pin').addEventListener('keydown', event => { if (event.key === 'Enter') $('signin').click(); });
$('signout').onclick = async () => { await api('/logout', {method: 'POST'}); $('tickets').textContent = ''; showLogin(); };
$('refresh').onclick = () => loadTickets();
$('submit').onclick = async () => {
  const question = $('question').value.trim();
  if (!question) return note('submitNote', 'Write a proposal first.', 'bad');
  $('submit').disabled = true; note('submitNote', 'Sending...');
  const proposal_only = $('proposalOnly').checked;
  const {ok, status, data} = await api('/proposals', {method: 'POST', body: JSON.stringify({question, proposal_only})});
  $('submit').disabled = false;
  if (status === 401) return showLogin();
  if (ok) { $('question').value = ''; $('proposalOnly').checked = false; note('submitNote', 'Submitted. Local models can take up to an hour.', 'ok'); loadTickets(); }
  else {
    note('submitNote', data.detail || 'Could not submit.', 'bad');
    if (data.ticket) { await loadTickets(); openTicket(data.ticket); }
  }
};

// A phone vote waiting for answers blocks a new one: show it and put the cursor in its answer box.
function openTicket(ticket) {
  const box = [...document.querySelectorAll('.ticket')].find(el => el.dataset.ticket === ticket);
  if (!box) return;
  box.scrollIntoView({behavior: 'smooth', block: 'center'});
  const answer = box.querySelector('textarea');
  if (answer) answer.focus();
}

(async () => { const {ok, data} = await api('/me'); ok ? showDesk(data.name) : showLogin(); })();
// The refresh redraws the list, so it waits while an answer to the voters is being written.
const writingAnswer = () => [...document.querySelectorAll('.asks textarea')].some(el => el.value.trim() || el === document.activeElement);
setInterval(() => { if (!$('desk').hidden && document.visibilityState === 'visible' && !writingAnswer()) loadTickets(true); }, 30000);
</script>
</body>
</html>
"""
