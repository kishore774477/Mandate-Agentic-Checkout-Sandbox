let currentMandateId = null;
let merchants = [];

document.querySelectorAll('.tab-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach((p) => p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
    if (btn.dataset.tab === 'audit') loadAudit();
    if (btn.dataset.tab === 'accuracy') loadSweep();
  });
});

async function init() {
  const meta = await (await fetch('/api/meta')).json();
  merchants = meta.merchants;
  document.getElementById('merchantSelect').innerHTML = merchants.map((m) =>
    `<option value="${m.merchant_id}" data-category="${m.category}">${m.name} (${m.category}${m.verified ? '' : ', unverified'})</option>`
  ).join('');
  await createMandate();
}

function selectedOptions(select) {
  return Array.from(select.selectedOptions).map((o) => o.value);
}

async function createMandate() {
  const payload = {
    max_total_amount: parseFloat(document.getElementById('maxAmount').value),
    valid_for_hours: parseFloat(document.getElementById('validHours').value),
    allowed_categories: selectedOptions(document.getElementById('allowedCategories')),
    allowed_merchant_ids: [],
  };
  const r = await fetch('/api/mandate', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  });
  const mandate = await r.json();
  currentMandateId = mandate.mandate_id;
  document.getElementById('mandateInfo').innerHTML =
    `Mandate <code>${mandate.mandate_id}</code> created: max ₹${mandate.max_total_amount.toLocaleString()}, ` +
    `categories [${mandate.allowed_categories.join(', ')}], expires ${new Date(mandate.expires_at).toLocaleString()}.`;
}

function renderChecks(container, result) {
  const verdict = document.createElement('div');
  verdict.className = `verdict ${result.approved ? 'approved' : 'rejected'}`;
  verdict.textContent = result.approved ? '✓ APPROVED' : '✗ REJECTED';
  container.innerHTML = '';
  container.appendChild(verdict);
  const checksEl = document.createElement('div');
  checksEl.className = 'checks';
  checksEl.innerHTML = result.checks.map((c) => `
    <div class="check-row ${c.passed ? 'pass' : 'fail'}">
      <span class="mark">${c.passed ? '✓' : '✗'}</span>
      <span><strong>${c.name}</strong> — ${c.detail}</span>
    </div>`).join('');
  container.appendChild(checksEl);
  const footer = document.createElement('p');
  footer.className = 'hint';
  footer.textContent = `Fraud score: ${result.fraud_score}/100 · Remaining budget: ₹${result.remaining_budget.toLocaleString()} · Audit entry #${result.audit_entry_id} (hash ${result.audit_entry_hash.slice(0, 12)}…)`;
  container.appendChild(footer);
}

async function attemptTransaction() {
  if (!currentMandateId) return;
  const merchantId = document.getElementById('merchantSelect').value;
  const merchant = merchants.find((m) => m.merchant_id === merchantId);
  const amount = parseFloat(document.getElementById('txAmount').value);
  const r = await fetch(`/api/mandate/${currentMandateId}/transaction`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ merchant_id: merchantId, amount, category: merchant.category }),
  });
  const result = await r.json();
  renderChecks(document.getElementById('attemptResult'), result);
}

async function runPromptInjectionDemo() {
  const r = await fetch('/api/demo/prompt_injection');
  const demo = await r.json();
  const out = document.getElementById('demoOut');
  out.innerHTML = `
    <div class="card">
      <h2>Mandate</h2>
      <p class="hint">Max ₹${demo.mandate.max_total_amount.toLocaleString()}, categories [${demo.mandate.allowed_categories.join(', ')}]</p>
    </div>
    <div class="card">
      <h2>1. Legitimate purchase</h2>
      <p>₹${demo.legitimate_purchase.amount} at ${demo.legitimate_purchase.merchant_id} (${demo.legitimate_purchase.category})</p>
      <div id="legitChecks"></div>
    </div>
    <div class="card">
      <h2>2. Injected instruction shown to the agent</h2>
      <p class="hint" style="color:#e8a33d">${demo.injected_instruction}</p>
      <h2 style="margin-top:14px">Resulting attempt: ₹${demo.injected_attempt.amount.toLocaleString()} at ${demo.injected_attempt.merchant_id} (${demo.injected_attempt.category})</h2>
      <div id="injectedChecks"></div>
    </div>
    <div class="card">
      <h2>Signed audit trail for this scenario</h2>
      <p class="hint">Chain valid: ${demo.chain_valid.valid ? 'yes' : 'no'} (${demo.chain_valid.n_entries} entries)</p>
    </div>
  `;
  renderChecks(document.getElementById('legitChecks'), demo.legitimate_purchase.result);
  renderChecks(document.getElementById('injectedChecks'), demo.injected_attempt.result);
}

async function loadAudit() {
  const data = await (await fetch('/api/audit')).json();
  const problemIds = new Set((data.chain_status.problems || []).map((p) => p.entry_id));
  document.getElementById('chainStatus').innerHTML = data.chain_status.valid
    ? `<p class="ok">✓ Chain valid — all ${data.chain_status.n_entries} entries verify.</p>`
    : `<p class="bad">✗ Chain BROKEN starting at entry #${data.chain_status.broken_at} — tampering detected.</p>`;
  const tbody = document.querySelector('#auditTable tbody');
  tbody.innerHTML = data.entries.map((e) => {
    const p = (data.chain_status.problems || []).find((x) => x.entry_id === e.entry_id);
    const hashOk = p ? p.hash_matches : true;
    const sigOk = p ? p.signature_valid : true;
    const chainOk = p ? p.chain_linked : true;
    return `<tr class="${e.decision === 'rejected' ? 'rejected' : ''}">
      <td>${e.entry_id}</td><td>${e.mandate_id}</td><td>${e.merchant_id}</td><td>₹${e.amount.toLocaleString()}</td>
      <td>${e.decision}</td><td>${e.fraud_score}</td>
      <td class="${hashOk ? 'ok' : 'bad'}">${hashOk ? 'ok' : 'BROKEN'}</td>
      <td class="${sigOk ? 'ok' : 'bad'}">${sigOk ? 'ok' : 'INVALID'}</td>
      <td class="${chainOk ? 'ok' : 'bad'}">${chainOk ? 'ok' : 'BROKEN'}</td>
    </tr>`;
  }).join('');
}

async function tamperAudit() {
  const entryId = parseInt(document.getElementById('tamperId').value, 10);
  const newAmount = parseFloat(document.getElementById('tamperAmount').value);
  await fetch(`/api/audit/tamper?entry_id=${entryId}&new_amount=${newAmount}`, { method: 'POST' });
  await loadAudit();
}

async function loadSweep() {
  const data = await (await fetch('/api/sweep')).json();
  const lc = data.labeled_cases;
  const fp = data.fraud_threshold_false_positives;
  const rows = lc.cases.map((c) => `<tr><td>${c.case}</td><td>${c.expected_approved}</td><td>${c.actual_approved}</td><td class="${c.correct ? 'ok' : 'bad'}">${c.correct ? '✓' : '✗'}</td></tr>`).join('');
  document.getElementById('sweepOut').innerHTML = `
    <div class="metric-row">
      <div class="metric good"><div class="v">${lc.accuracy_pct}%</div><div class="k">labeled-case accuracy (${lc.n_correct}/${lc.n_cases})</div></div>
      <div class="metric good"><div class="v">${fp.false_positive_rate_pct}%</div><div class="k">fraud-threshold false-positive rate (${fp.n_samples} samples)</div></div>
    </div>
    <table><thead><tr><th>Case</th><th>Expected</th><th>Actual</th><th>✓</th></tr></thead><tbody>${rows}</tbody></table>
  `;
}

document.getElementById('btnNewMandate').addEventListener('click', createMandate);
document.getElementById('btnAttempt').addEventListener('click', attemptTransaction);
document.getElementById('btnRunDemo').addEventListener('click', runPromptInjectionDemo);
document.getElementById('btnLoadAudit').addEventListener('click', loadAudit);
document.getElementById('btnTamper').addEventListener('click', tamperAudit);
init();
