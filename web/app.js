// Ledgerline web app: Ask, Results and Glossary screens over the FastAPI backend (src/sqlagent/api.py).
(() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const nf = (o) => new Intl.NumberFormat('en', o);
  const MINUS = '−';

  const VERSIONS = [
    { id: 'baseline', label: 'Baseline', note: 'Schema and question only. Always answers.' },
    { id: 'glossary', label: '+ Glossary', note: 'Adds the business glossary. Always answers.' },
    { id: 'ambiguity', label: '+ Ask or refuse', note: 'Decides first: answer, ask one question, or refuse.' },
    { id: 'checks', label: '+ Result checks', note: 'Checks empty results, dates and join fan-out, then repairs or warns.' },
  ];
  const EXAMPLES = [
    { kind: 'clear', q: 'What was total revenue in 2025?' },
    { kind: 'clear', q: 'How many active customers do we have in each country?' },
    { kind: 'ambiguous', q: 'What was our best product in 2025?' },
    { kind: 'unanswerable', q: 'How much did we spend on marketing in Q4 2025?' },
  ];
  const OUTCOME = {
    correct: { label: 'Correct', cls: 'pos' },
    handled: { label: 'Handled', cls: 'pos' },
    wrong: { label: 'Wrong', cls: 'neg' },
    guessed: { label: 'Guessed', cls: 'neg' },
    unnecessary_ask: { label: 'Asked needlessly', cls: '' },
    gave_up: { label: 'Gave up', cls: '' },
  };
  const ACTION = {
    answer: { label: 'Answered', cls: 'pos' },
    ask: { label: 'Needs detail', cls: 'warn' },
    refuse: { label: 'Cannot answer', cls: '' },
    gave_up: { label: 'Gave up', cls: 'neg' },
  };

  const state = { version: 'checks', current: null, session: [], split: 'dev', results: {}, picked: null, busy: false };

  // ---------- formatting ----------
  const isNum = (v) => typeof v === 'number' && Number.isFinite(v);
  function fmtValue(v, col = '') {
    if (v === null || v === undefined) return '<span class="dash">—</span>';
    if (typeof v === 'boolean') return v ? 'true' : 'false';
    if (isNum(v)) {
      const pct = /pct|percent|rate|share|growth|margin/i.test(col);
      if (Number.isInteger(v)) return nf({ maximumFractionDigits: 0 }).format(v).replace('-', MINUS);
      return nf({ minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(v).replace('-', MINUS) + (pct && Math.abs(v) <= 100 ? '' : '');
    }
    return esc(v);
  }
  const human = (col) => String(col).replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase());
  const unitFor = (col) => (/pct|percent|growth/i.test(col) ? '%' : '');
  const secs = (s) => `${nf({ minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(s)} s`;

  // SQL, highlighted by token. Each token is escaped on its own, so data never becomes markup.
  const KW = /^(select|from|where|and|or|not|join|left|right|inner|outer|full|on|using|group|by|order|having|limit|with|as|case|when|then|else|end|distinct|in|is|null|between|like|ilike|union|all|desc|asc|over|partition|count|sum|avg|min|max|coalesce|round|extract|date_trunc|date_part|cast|interval|date|exists|filter|nullif|true|false)$/i;
  function highlight(sql) {
    return String(sql).split(/('(?:[^']|'')*'|\b\d+(?:\.\d+)?\b|\b[a-z_]+\b)/i).map((tok) => {
      if (!tok) return '';
      if (tok.startsWith("'")) return `<span class="str">${esc(tok)}</span>`;
      if (/^\d/.test(tok)) return `<span class="numlit">${esc(tok)}</span>`;
      if (KW.test(tok)) return `<span class="kw">${esc(tok.toUpperCase())}</span>`;
      return esc(tok);
    }).join('');
  }
  function prettySql(sql) {
    // one clause per line, so a long query reads top to bottom
    if (/\n/.test(sql)) return sql.trim();
    return sql.replace(/\s+(FROM|WHERE|GROUP BY|ORDER BY|HAVING|LIMIT|LEFT JOIN|JOIN|UNION ALL|UNION)\s+/gi, '\n$1 ').trim();
  }

  // ---------- API ----------
  // Empty when the API serves this page; on Vercel, config.js points at the hosted API.
  const API = String(window.API_BASE || '').replace(/\/$/, '');
  document.querySelectorAll('a[href="/docs"]').forEach((a) => { a.href = API + '/docs'; });
  async function api(path, body) {
    const res = await fetch(API + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
    if (!res.ok) {
      let detail = `${res.status} ${res.statusText}`;
      try { const j = await res.json(); detail = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail); } catch { /* not json */ }
      throw new Error(detail);
    }
    return (res.headers.get('content-type') || '').includes('json') ? res.json() : res.text();
  }

  // ---------- router ----------
  const screens = ['ask', 'results', 'glossary'];
  function route() {
    const name = screens.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'ask';
    for (const s of screens) $(`#screen-${s}`).hidden = s !== name;
    document.querySelectorAll('.rail-item[data-screen]').forEach((a) => { if (a.dataset.screen === name) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    document.title = { ask: 'Ask', results: 'Evaluation results', glossary: 'Glossary' }[name] + ' · Ledgerline';
    if (name === 'results') loadResults(state.split);
    if (name === 'glossary') loadGlossary();
  }

  // ---------- Ask screen ----------
  function renderVersionTabs() {
    const tabs = $('#version-tabs');
    tabs.innerHTML = VERSIONS.map((v) => `<button role="tab" data-version="${v.id}" aria-selected="${v.id === state.version}">${esc(v.label)}</button>`).join('');
    $('#version-note').textContent = VERSIONS.find((v) => v.id === state.version).note;
  }
  $('#version-tabs').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-version]');
    if (!b) return;
    state.version = b.dataset.version;
    renderVersionTabs();
  });
  $('#version-tabs').addEventListener('keydown', (e) => {
    if (!['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
    const i = VERSIONS.findIndex((v) => v.id === state.version) + (e.key === 'ArrowRight' ? 1 : -1);
    state.version = VERSIONS[(i + VERSIONS.length) % VERSIONS.length].id;
    renderVersionTabs();
    $(`#version-tabs [data-version="${state.version}"]`).focus();
  });

  $('#examples').insertAdjacentHTML('beforeend', EXAMPLES.map((x) =>
    `<button class="example" type="button" data-q="${esc(x.q)}">${esc(x.q)} <span class="kind">${x.kind}</span></button>`).join(''));
  $('#examples').addEventListener('click', (e) => {
    const b = e.target.closest('.example');
    if (!b) return;
    $('#question').value = b.dataset.q;
    ask(b.dataset.q);
  });
  $('#ask-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const q = $('#question').value.trim();
    if (q) ask(q);
  });

  async function ask(question, clarification = null, thread = []) {
    if (state.busy) return;
    state.busy = true;
    $('#ask-btn').disabled = true;
    $('#ask-btn').textContent = 'Working';
    const version = state.version;
    renderLoading(question, thread);
    try {
      const r = await api('/ask', { question, version, clarification });
      const item = { question, version, result: r, thread, at: new Date() };
      state.current = item;
      state.session.unshift(item);
      renderAnswer(item);
      renderSession();
    } catch (err) {
      renderError(question, err.message);
    } finally {
      state.busy = false;
      $('#ask-btn').disabled = false;
      $('#ask-btn').textContent = 'Ask';
    }
  }

  function setPill(action) {
    const a = ACTION[action];
    $('#answer-pill').innerHTML = a ? `<span class="pill ${a.cls}">${a.label}</span>` : '';
  }

  function threadHtml(thread) {
    if (!thread.length) return '';
    return `<div class="thread">${thread.map((t) => `<p>The agent asked <span>${esc(t.asked)}</span></p><p>You replied <span>${esc(t.reply)}</span></p>`).join('')}</div>`;
  }

  function renderLoading(question, thread) {
    setPill(null);
    $('#answer-meta').textContent = '';
    $('#answer-body').innerHTML = `${threadHtml(thread)}<p class="asked">${esc(question)}</p><div class="skeleton" style="width:38%;height:40px"></div><div class="skeleton" style="width:62%"></div><div class="skeleton" style="width:54%"></div>`;
    renderTrace(null, true);
    $('#receipt-body').innerHTML = '';
    $('#copy-sql').hidden = true;
  }

  function renderError(question, message) {
    setPill('gave_up');
    $('#answer-body').innerHTML = `<p class="asked">${esc(question)}</p><div class="error">The request did not complete: ${esc(message)}</div><p class="hint-line">If this says the language model is unavailable, the free API tier may be at its per-minute limit. Wait a minute and ask again.</p>`;
    renderTrace(null, false);
  }

  function renderAnswer(item) {
    const r = item.result;
    setPill(r.action);
    const calls = `${r.llm_calls} model call${r.llm_calls === 1 ? '' : 's'} · ${secs(r.latency_s)}`;
    $('#answer-meta').textContent = calls;
    let html = threadHtml(item.thread) + `<p class="asked">${esc(item.question)}</p>`;

    if (r.action === 'answer') {
      if (r.warnings.length) {
        html += `<div class="warnings">${r.warnings.map((w) => `<div class="warning"><b>Check</b><span>${esc(w.replace(/^check: /, ''))}</span></div>`).join('')}</div>`;
      }
      const single = r.rows.length === 1 && r.columns.length <= 3;
      if (single) {
        html += `<div class="figure-row">${r.columns.map((c, i) => {
          const v = r.rows[0][i];
          return `<div><p class="figure-label">${esc(human(c))}</p><p class="figure">${fmtValue(v, c)}${isNum(v) && unitFor(c) ? `<small>${unitFor(c)}</small>` : ''}</p></div>`;
        }).join('')}</div>`;
      } else if (!r.rows.length) {
        html += `<div class="empty">The query ran and returned no rows.</div>`;
      } else {
        const numeric = r.columns.map((_, i) => r.rows.every((row) => row[i] === null || isNum(row[i])));
        html += `<div class="result-table"><table><thead><tr>${r.columns.map((c, i) => `<th class="${numeric[i] ? 'n' : ''}">${esc(human(c))}</th>`).join('')}</tr></thead><tbody>${
          r.rows.map((row) => `<tr>${row.map((v, i) => `<td class="${numeric[i] ? 'n' : ''}">${fmtValue(v, r.columns[i])}</td>`).join('')}</tr>`).join('')
        }</tbody></table></div><div class="result-foot"><span class="num">${nf().format(r.rows.length)} row${r.rows.length === 1 ? '' : 's'}${r.truncated ? ' shown (cut at the row limit)' : ''}</span><span>Values as returned by the query</span></div>`;
      }
    } else if (r.action === 'ask') {
      html += `<p class="statement">${esc(r.message)}</p>
        <form class="reply" id="reply-form"><label class="visually-hidden" for="reply">Your answer</label>
        <input id="reply" maxlength="1000" required placeholder="Your answer, for example: by revenue"><button class="btn" type="submit">Send</button></form>`;
    } else if (r.action === 'refuse') {
      html += `<p class="statement">${esc(r.message)}</p><p class="hint-line">The data covers orders, order lines, customers, products and returns from 2024-01-01 to 2025-12-31.</p>`;
    } else {
      html += `<div class="error">${esc(r.message)}</div>`;
    }
    const body = $('#answer-body');
    body.innerHTML = html;
    body.classList.remove('arrive'); void body.offsetWidth; body.classList.add('arrive');

    const form = $('#reply-form');
    if (form) {
      $('#reply').focus();
      form.addEventListener('submit', (e) => {
        e.preventDefault();
        const reply = $('#reply').value.trim();
        if (!reply) return;
        ask(item.question, { asked: r.message, reply }, [...item.thread, { asked: r.message, reply }]);
      });
    }
    renderTrace(item, false);
    renderReceipt(item);
  }

  // The trust trace: every step the answer passed, with what happened at each.
  function renderTrace(item, busy) {
    const decides = ['ambiguity', 'checks'].includes(item ? item.version : state.version);
    const checks = (item ? item.version : state.version) === 'checks';
    let steps;
    if (busy) {
      steps = [['Decide', decides ? 'thinking' : 'always answers', decides ? 'busy' : 'idle'],
        ['Write SQL', 'thinking', 'busy'], ['Safety check', 'waiting', 'idle'], ['Run read-only', 'waiting', 'idle'],
        ['Result checks', checks ? 'waiting' : 'not in this version', 'idle']];
    } else if (!item) {
      steps = [['Decide', decides ? 'answer, ask or refuse' : 'always answers', 'idle'], ['Write SQL', '—', 'idle'],
        ['Safety check', 'one SELECT only', 'idle'], ['Run read-only', '5 s limit, 500 rows', 'idle'],
        ['Result checks', checks ? 'empty, dates, fan-out' : 'not in this version', 'idle']];
    } else {
      const r = item.result;
      const blocked = r.attempts.filter((a) => a.error_kind === 'unsafe').length;
      const failed = r.attempts.filter((a) => a.error && a.error_kind !== 'unsafe').length;
      const answered = r.action === 'answer';
      const skipped = r.action === 'ask' || r.action === 'refuse';
      const rc = r.receipt ? r.receipt.checks : 'not run';
      steps = [
        ['Decide', decides ? { answer: 'answer', ask: 'ask a question', refuse: 'refuse', gave_up: 'answer' }[r.action] : 'always answers', decides ? (skipped ? 'info' : 'ok') : 'idle'],
        ['Write SQL', skipped ? 'skipped' : `${r.attempts.length} attempt${r.attempts.length === 1 ? '' : 's'}${r.check_rounds ? ' + 1 repair' : ''}`, skipped ? 'idle' : answered ? 'ok' : 'stop'],
        ['Safety check', skipped ? 'skipped' : blocked ? `${blocked} blocked` : 'passed', skipped ? 'idle' : blocked && !answered ? 'stop' : blocked ? 'warn' : 'ok'],
        ['Run read-only', skipped ? 'skipped' : answered ? `${nf().format(r.rows.length)} row${r.rows.length === 1 ? '' : 's'}${failed ? `, ${failed} error${failed === 1 ? '' : 's'} fixed` : ''}` : 'failed', skipped ? 'idle' : answered ? 'ok' : 'stop'],
        ['Result checks', !checks ? 'not in this version' : skipped ? 'skipped' : rc, !checks || skipped ? 'idle' : rc === 'passed' ? 'ok' : rc === 'flagged' ? 'warn' : 'idle'],
      ];
    }
    $('#trace').innerHTML = steps.map(([name, what, st]) => `<li class="step" data-state="${st}"><span class="dot" aria-hidden="true"></span><span class="name">${name}</span><span class="what">${esc(what)}</span></li>`).join('');
  }

  function renderReceipt(item) {
    const r = item.result, rc = r.receipt;
    const box = $('#receipt-body');
    $('#copy-sql').hidden = !(rc && rc.sql);
    if (!rc) {
      box.innerHTML = r.action === 'gave_up' && r.attempts.length
        ? `<h3>Last query tried</h3><pre class="sql">${highlight(prettySql(r.attempts[r.attempts.length - 1].sql))}</pre><h3>Why it stopped</h3><ul class="plain-list"><li>${esc(r.attempts[r.attempts.length - 1].error || '')}</li></ul>`
        : `<p class="muted">No query was run, so there is nothing to show. ${r.action === 'ask' ? 'Answer the question to continue.' : ''}</p>`;
      return;
    }
    const list = (items, cls) => items.length ? `<ul class="${cls}">${items.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : '<p class="muted">None</p>';
    box.innerHTML = `
      <h3>Tables read</h3>${list(rc.tables, 'code-list')}
      <h3>Filters applied</h3>${list(rc.filters, 'code-list')}
      <h3>Assumptions</h3>${rc.assumptions.length ? list(rc.assumptions, 'plain-list') : `<p class="muted">${item.version === 'baseline' ? 'The baseline does not report assumptions.' : 'None stated'}</p>`}
      <h3>Query</h3><pre class="sql" id="sql-text">${highlight(prettySql(rc.sql))}</pre>
      <div class="receipt-foot"><span>${item.version} version</span><span class="num">~$${nf({ minimumFractionDigits: 4, maximumFractionDigits: 4 }).format(r.cost_usd)}</span></div>`;
  }
  $('#copy-sql').addEventListener('click', async () => {
    const sql = state.current && state.current.result.receipt && state.current.result.receipt.sql;
    if (!sql) return;
    try { await navigator.clipboard.writeText(sql); $('#copy-sql').textContent = 'Copied'; } catch { $('#copy-sql').textContent = 'Select and copy'; }
    setTimeout(() => { $('#copy-sql').textContent = 'Copy SQL'; }, 1400);
  });

  function summary(r) {
    if (r.action === 'answer') {
      if (r.rows.length === 1 && r.columns.length === 1) return `<span class="num">${fmtValue(r.rows[0][0], r.columns[0])}</span>`;
      return `<span class="num">${nf().format(r.rows.length)}</span> row${r.rows.length === 1 ? '' : 's'}`;
    }
    return `<span class="muted">${esc(r.message).slice(0, 80)}</span>`;
  }
  function renderSession() {
    const n = state.session.length;
    $('#session-meta').textContent = `${n} question${n === 1 ? '' : 's'} · newest first`;
    $('#session-body').innerHTML = `<table><thead><tr><th>Time</th><th>Question</th><th>Version</th><th>Result</th><th class="n">Answer</th><th class="n">Time taken</th></tr></thead><tbody>${
      state.session.map((it, i) => `<tr class="clickable" data-i="${i}" tabindex="0"><td class="num muted">${it.at.toTimeString().slice(0, 5)}</td><td><span class="q truncate" style="display:inline-block">${esc(it.question)}</span></td><td>${esc(it.version)}</td><td><span class="pill ${ACTION[it.result.action].cls}">${ACTION[it.result.action].label}</span></td><td class="n">${summary(it.result)}</td><td class="n">${secs(it.result.latency_s)}</td></tr>`).join('')
    }</tbody></table>`;
  }
  $('#session-body').addEventListener('click', (e) => pickSession(e.target.closest('tr[data-i]')));
  $('#session-body').addEventListener('keydown', (e) => { if (e.key === 'Enter') pickSession(e.target.closest('tr[data-i]')); });
  function pickSession(tr) {
    if (!tr) return;
    const it = state.session[+tr.dataset.i];
    state.current = it;
    renderAnswer(it);
    $('#answer').scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
  }

  async function loadSchema() {
    try {
      const s = await api('/api/schema');
      $('#ask-sub').innerHTML = `Orders <span class="num">${s.from}</span> to <span class="num">${s.to}</span>, as of <span class="num">${s.as_of}</span> · ${s.tables.length} tables`;
      if (state.current) return;
      $('#answer-body').innerHTML = `<p class="schema-intro">Ask in plain words. The agent writes one read-only query, shows you what it read and assumed, asks when a question can mean two things, and says so when the data cannot answer.</p>
        <table class="schema"><thead><tr><th>Table</th><th>Columns</th><th class="n">Rows</th></tr></thead><tbody>${
          s.tables.map((t) => `<tr><td>shop.${esc(t.name)}</td><td><span class="cols">${esc([...t.key, ...t.columns.filter((c) => !t.key.includes(c))].join(', '))}</span></td><td class="n">${nf().format(t.rows)}</td></tr>`).join('')
        }</tbody></table>`;
      $('#answer-pill').innerHTML = '<span class="pill">Waiting for a question</span>';
    } catch (err) {
      $('#answer-body').innerHTML = `<div class="error">Could not reach the database: ${esc(err.message)}</div>`;
    }
  }

  // ---------- Results screen ----------
  $('#split-tabs').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-split]');
    if (!b) return;
    state.split = b.dataset.split;
    state.picked = null;
    document.querySelectorAll('#split-tabs button').forEach((x) => x.setAttribute('aria-selected', x === b));
    loadResults(state.split);
  });

  const pct = (n, d) => (d ? (100 * n) / d : 0);
  const pctText = (n, d) => (d ? `${nf({ minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(pct(n, d))}%` : '—');

  async function loadResults(split) {
    const body = $('#results-body');
    try {
      const data = state.results[split] || (state.results[split] = await api(`/api/results?split=${split}`));
      renderResults(data);
    } catch (err) {
      body.innerHTML = `<div class="panel"><div class="error">Could not load results: ${esc(err.message)}</div></div>`;
    }
  }

  function renderResults(data) {
    const runs = data.versions;
    const body = $('#results-body');
    const n = data.split === 'dev' ? 40 : 20;
    if (!runs.length) {
      $('#results-sub').textContent = `No saved runs for the ${data.split === 'dev' ? 'dev' : 'held-out'} set yet`;
      body.innerHTML = `<div class="panel"><div class="empty">${data.split === 'holdout' ? 'The held-out set is scored once, at the end, with every version frozen.' : 'Run scripts/score.py to save a run.'} Each saved run appears here.</div></div>`;
      return;
    }
    const models = [...new Set(runs.map((r) => r.model))];
    const dates = runs.map((r) => r.run_at.slice(0, 10)).sort();
    $('#results-sub').innerHTML = `Silent wrong rate by version on <span class="num">${runs[0].metrics.questions}</span> questions · ${esc(models.join(', '))} · runs <span class="num">${dates[0]}</span>${dates.at(-1) !== dates[0] ? ` to <span class="num">${dates.at(-1)}</span>` : ''}`;

    const sw = (r) => pct(r.metrics.silent_wrong, r.metrics.questions);
    const base = runs.find((r) => r.version === 'baseline');
    const best = runs.reduce((a, b) => (sw(b) < sw(a) ? b : a));
    const last = runs[runs.length - 1];
    const max = Math.max(...runs.map(sw), 1);
    const lbl = (id) => VERSIONS.find((v) => v.id === id).label;

    const lead = `<section class="panel span-5" aria-labelledby="lead-title">
      <header><h2 id="lead-title">Silent wrong rate</h2><span class="meta">wrong or guessed, with no warning</span></header>
      <p class="lead-figure">${pctText(last.metrics.silent_wrong, last.metrics.questions)}<small>${esc(lbl(last.version))}</small></p>
      <p class="lead-line">${base && last !== base ? `Down <span class="down">${nf({ maximumFractionDigits: 1 }).format(sw(base) - sw(last))} points</span> from ${pctText(base.metrics.silent_wrong, base.metrics.questions)} with the baseline: ${last.metrics.silent_wrong} of ${last.metrics.questions} answers are still confidently wrong.` : 'Only one version scored so far.'}</p>
      <div class="bars">${runs.map((r) => `<div class="bar-row ${r === base ? 'lead' : ''} ${r === best && r !== base ? 'best' : ''}"><span class="label">${esc(lbl(r.version))}</span><span class="track"><span class="fill" style="width:${(100 * sw(r)) / max}%"></span></span><span class="value">${pctText(r.metrics.silent_wrong, r.metrics.questions)} <small>${r.metrics.silent_wrong}/${r.metrics.questions}</small></span></div>`).join('')}</div>
    </section>`;

    const m = (r, k) => r.metrics[k];
    const rows = [
      ['Correct answers (clear)', (r) => `${pctText(m(r, 'correct'), m(r, 'clear'))} <span class="muted">${m(r, 'correct')}/${m(r, 'clear')}</span>`],
      ['Asked or refused (unclear)', (r) => `${pctText(m(r, 'handled'), m(r, 'ambiguous_or_unanswerable'))} <span class="muted">${m(r, 'handled')}/${m(r, 'ambiguous_or_unanswerable')}</span>`],
      ['Asked when it did not need to', (r) => `${m(r, 'unnecessary_ask')}`],
      ['Answers with a warning', (r) => `${m(r, 'warned_answers') ?? 0}`],
      ['Gave up', (r) => `${m(r, 'gave_up')}`],
      ['Model calls per question', (r) => nf({ minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(m(r, 'avg_llm_calls'))],
      ['Seconds per question', (r) => nf({ minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(m(r, 'avg_latency_s'))],
      ['Tokens per question', (r) => nf().format(m(r, 'avg_input_tokens') + m(r, 'avg_output_tokens'))],
      ['Cost of the run', (r) => `$${nf({ minimumFractionDigits: 3, maximumFractionDigits: 3 }).format(m(r, 'total_cost_usd'))}`],
    ];
    const metrics = `<section class="panel span-7" aria-labelledby="metrics-title">
      <header><h2 id="metrics-title">Every measure</h2><span class="meta">each version adds one safeguard to the one before</span></header>
      <div class="table-wrap"><table class="metrics"><thead><tr><th>Measure</th>${runs.map((r) => `<th class="n ${r === last ? 'current' : ''}">${esc(lbl(r.version))}</th>`).join('')}</tr></thead><tbody>${
        rows.map(([name, f]) => `<tr><td>${name}</td>${runs.map((r) => `<td class="n ${r === last ? 'current' : ''}">${f(r)}</td>`).join('')}</tr>`).join('')
      }</tbody></table></div></section>`;

    // the outcome matrix: every question in every version
    const ids = runs[0].results.map((x) => x.id);
    const byId = Object.fromEntries(runs.map((r) => [r.version, Object.fromEntries(r.results.map((x) => [x.id, x]))]));
    const cellClass = (x) => (x.warnings && x.warnings.length && (x.outcome === 'wrong' || x.outcome === 'guessed') ? 'warned' : x.outcome);
    const firstOf = (type) => ids.findIndex((id) => byId[runs[0].version][id].type === type);
    const ticks = ids.map((id, i) => (i === firstOf('clear') || i === firstOf('ambiguous') || i === firstOf('unanswerable') ? id : '')).map((t) => `<span>${t}</span>`).join('');
    const matrix = `<section class="panel span-12" aria-labelledby="matrix-title">
      <header><h2 id="matrix-title">Every question, every version</h2>
        <div class="legend"><span><i style="background:#2f6f5b"></i>Correct, or asked/refused</span><span><i style="background:var(--negative)"></i>Silently wrong or guessed</span><span><i style="background:var(--warning)"></i>Wrong, but warned</span><span><i style="background:#5b5d66"></i>Gave up or asked needlessly</span></div></header>
      <div class="matrix" style="--n:${ids.length}">
        ${runs.map((r) => `<div class="matrix-row"><span class="label">${esc(lbl(r.version))}</span><div class="cells">${ids.map((id) => {
          const x = byId[r.version][id];
          if (!x) return '<span></span>';
          const on = state.picked && state.picked.id === id && state.picked.version === r.version;
          return `<button class="cell ${cellClass(x)}" data-v="${r.version}" data-id="${id}" aria-pressed="${!!on}" aria-label="${esc(`${id} ${lbl(r.version)}: ${OUTCOME[x.outcome].label}`)}" title="${esc(`${id} · ${x.question}`)}"></button>`;
        }).join('')}</div></div>`).join('')}
        <div class="matrix-axis"><span></span><div class="ticks">${ticks}</div></div>
      </div>
      <div id="pick-detail"></div>
    </section>`;

    body.innerHTML = `<div class="grid">${lead}${metrics}${matrix}</div>`;
    body.querySelectorAll('.fill').forEach((f) => { f.style.transform = 'scaleX(0)'; requestAnimationFrame(() => requestAnimationFrame(() => { f.style.transform = ''; })); });
    body.querySelector('.matrix').addEventListener('click', (e) => {
      const c = e.target.closest('.cell');
      if (!c) return;
      state.picked = { id: c.dataset.id, version: c.dataset.v };
      body.querySelectorAll('.cell').forEach((x) => x.setAttribute('aria-pressed', x === c));
      renderPick(byId, runs, lbl);
    });
    if (!state.picked) {
      const worst = last.results.find((x) => x.silent_wrong) || last.results[0];
      state.picked = { id: worst.id, version: last.version };
      body.querySelector(`.cell[data-v="${last.version}"][data-id="${worst.id}"]`)?.setAttribute('aria-pressed', 'true');
    }
    renderPick(byId, runs, lbl);
  }

  function renderPick(byId, runs, lbl) {
    const { id, version } = state.picked;
    const x = byId[version][id];
    if (!x) return;
    const across = runs.map((r) => byId[r.version][id]).filter(Boolean);
    $('#pick-detail').innerHTML = `<div class="detail arrive">
      <div><p class="meta"><span class="num">${esc(id)}</span> · ${esc(x.type)} question · ${esc(lbl(version))}</p>
        <p class="q">${esc(x.question)}</p>
        <dl><dt>Outcome</dt><dd><span class="pill ${OUTCOME[x.outcome].cls}">${OUTCOME[x.outcome].label}</span>${x.silent_wrong ? ' <span class="muted">silent</span>' : ''}</dd>
        <dt>Why</dt><dd>${esc(x.reason)}</dd>
        ${x.message ? `<dt>Agent said</dt><dd>${esc(x.message)}</dd>` : ''}
        ${x.warnings && x.warnings.length ? `<dt>Warnings</dt><dd>${x.warnings.map(esc).join('<br>')}</dd>` : ''}
        <dt>Across versions</dt><dd>${across.map((a, i) => `${esc(lbl(runs[i].version))}: ${OUTCOME[a.outcome].label}`).join(' · ')}</dd></dl></div>
      <div>${x.sql ? `<pre class="sql">${highlight(prettySql(x.sql))}</pre>` : '<div class="empty">No query: the agent asked or refused.</div>'}</div></div>`;
  }

  // ---------- Glossary screen ----------
  let glossaryLoaded = false;
  async function loadGlossary() {
    if (glossaryLoaded) return;
    try {
      const md = await api('/api/glossary');
      $('#glossary-body').innerHTML = markdown(md);
      glossaryLoaded = true;
    } catch (err) {
      $('#glossary-body').innerHTML = `<div class="error">Could not load the glossary: ${esc(err.message)}</div>`;
    }
  }
  // a small markdown reader for the glossary: headings, tables, lists, code, bold and inline code
  function inline(s) {
    return esc(s).replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>').replace(/\*([^*]+)\*/g, '<em>$1</em>');
  }
  function markdown(md) {
    const out = []; const lines = md.split(/\r?\n/); let i = 0;
    while (i < lines.length) {
      const l = lines[i];
      if (l.startsWith('```')) { const buf = []; i++; while (i < lines.length && !lines[i].startsWith('```')) buf.push(lines[i++]); i++; out.push(`<pre>${highlight(buf.join('\n'))}</pre>`); continue; }
      if (/^#{2,3} /.test(l)) { const h = l.startsWith('###') ? 'h3' : 'h2'; out.push(`<${h}>${inline(l.replace(/^#+ /, ''))}</${h}>`); i++; continue; }
      if (l.startsWith('|')) {
        const rows = []; while (i < lines.length && lines[i].startsWith('|')) rows.push(lines[i++]);
        const cells = (r) => r.split('|').slice(1, -1).map((c) => c.trim());
        out.push(`<table><thead><tr>${cells(rows[0]).map((c) => `<th>${inline(c)}</th>`).join('')}</tr></thead><tbody>${rows.slice(2).map((r) => `<tr>${cells(r).map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>`);
        continue;
      }
      if (/^- /.test(l)) { const items = []; while (i < lines.length && /^- /.test(lines[i])) items.push(lines[i++].slice(2)); out.push(`<ul>${items.map((x) => `<li>${inline(x)}</li>`).join('')}</ul>`); continue; }
      if (l.trim()) { const buf = []; while (i < lines.length && lines[i].trim() && !/^(#|\||- |```)/.test(lines[i])) buf.push(lines[i++]); out.push(`<p>${inline(buf.join(' '))}</p>`); continue; }
      i++;
    }
    return out.join('');
  }

  // ---------- start ----------
  renderVersionTabs();
  renderTrace(null, false);
  $('#receipt-body').innerHTML = '<p class="muted">Each answer lists the tables it read, the filters it applied, what it assumed and the exact query, so you can check it.</p>';
  loadSchema();
  window.addEventListener('hashchange', route);
  route();
})();
