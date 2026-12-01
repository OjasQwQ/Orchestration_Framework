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
    card.innerHTML = `
      <h4>${t.agent}</h4>
      <div class="meta">${t.task}</div>
      <div class="badges">
        <span class="badge">${t.status}</span>
        <span class="badge">tool ${((t.tool_calls || []).join(', '))}</span>
      </div>
      <pre>${JSON.stringify({ output: t.output, review: t.review }, null, 2)}</pre>
    `;
    traceEl.appendChild(card);
  });
}

async function orchestrate() {
  const problem = promptEl.value.trim();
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
      body: JSON.stringify({ problem }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'request failed');
    planEl.textContent = JSON.stringify(data.plan, null, 2);
    renderTrace(data.trace);
    finalEl.textContent = JSON.stringify(data.final, null, 2);
    modeEl.textContent = (data.meta?.mode || 'unknown').replaceAll('-', ' ');
    statusEl.textContent = 'orchestration complete';
  } catch (e) {
    statusEl.textContent = 'error ' + (e.message || e);
  } finally {
    runBtn.disabled = false;
  }
}

runBtn.onclick = orchestrate;