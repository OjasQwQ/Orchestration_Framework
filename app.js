const $ = (id) => document.getElementById(id);
const statusEl = $('status');
const planEl = $('plan');
const traceEl = $('trace');
const finalEl = $('final');
const modeEl = $('mode');
const runBtn = $('run');
const promptEl = $('prompt');

function renderTrace(trace) {
  traceEl.innerHTML = '';
  (trace || []).forEach((t) => {
    const card = document.createElement('div');
    card.className = 'card';
    const title = document.createElement('h4');
    title.textContent = t.agent || 'agent';
    const task = document.createElement('div');
    task.className = 'meta';
    task.textContent = t.task || '';
    const badges = document.createElement('div');
    badges.className = 'badges';
    [t.status || 'unknown', `tools: ${(t.tool_calls || []).join(', ') || 'none'}`]
      .forEach((label) => {
        const badge = document.createElement('span');
        badge.className = 'badge';
        badge.textContent = label;
        badges.appendChild(badge);
      });
    const output = document.createElement('pre');
    output.textContent = JSON.stringify({ output: t.output, review: t.review }, null, 2);
    card.append(title, task, badges, output);
    traceEl.appendChild(card);
  });
}

async function orchestrate() {
  const problem = promptEl.value.trim();
  if (!problem) {
    statusEl.textContent = 'enter a task before orchestrating';
    promptEl.focus();
    return;
  }
  runBtn.disabled = true;
  statusEl.textContent = 'orchestrator analyzing, routing, verifying, and synthesizing';
  planEl.textContent = 'loading';
  traceEl.innerHTML = '';
  finalEl.textContent = 'loading';
  modeEl.textContent = '';
  try {
    const res = await fetch('/api/orchestrate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        problem,
        theme: $('theme').value.trim(),
        provider: $('provider').value || null,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'request failed');
    planEl.textContent = JSON.stringify(data.plan, null, 2);
    renderTrace(data.trace);
    finalEl.textContent = data.final || 'No synthesis was returned.';
    modeEl.textContent = `${data.meta?.provider || 'unknown'} · ${(data.meta?.mode || 'unknown').replaceAll('-', ' ')}`;
    statusEl.textContent = 'orchestration complete';
  } catch (e) {
    statusEl.textContent = 'error ' + (e.message || e);
  } finally {
    runBtn.disabled = false;
  }
}

runBtn.onclick = orchestrate;