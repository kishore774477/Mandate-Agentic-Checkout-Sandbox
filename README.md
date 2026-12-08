# Mandate — Agentic Checkout Sandbox

**Day 19 of 30** — a signed, scoped intent mandate bounds what an AI shopping agent can spend. Every
purchase attempt is checked against it and against a hybrid fraud score — and logged in a
tamper-evident audit trail whether the agent behaves or not. This is modeled on the emerging
agent-payment-protocol idea (Google AP2, Visa/Mastercard agentic tokens, OpenAI's Agentic Commerce
Protocol); it does not implement any of those real specs.

> ⚠ **Test mode only.** All money, merchants and transactions are simulated locally. Nothing here
> calls a real payment network, bank or card processor.

Open: http://127.0.0.1:8280 · API docs: http://127.0.0.1:8280/docs

## What makes it different

| | "The agent promises not to overspend" | Mandate |
|---|---|---|
| Enforcement | Relies on the agent behaving well | A deterministic gate the agent cannot talk its way past — signature, expiry, scope, budget, rate limit, fraud score |
| Prompt injection | Not addressed | The flagship demo: an agent shown adversarial instructions still gets rejected, because the rejection never depended on the agent at all |
| Audit trail | A log file, editable by anyone with file access | Hash-chained and signed; editing a past entry breaks the chain from that point forward, provably |
| Fraud scoring | A single opaque risk number | A composite score with an itemized reasons list, same philosophy as other days in this series |

## What you build (per the plan card)

- `mandate/mandates.py` — Ed25519-signed intent mandates: max total spend, allowed merchants/categories,
  an expiry.
- `mandate/merchants.py` — a simulated merchant registry with a verification flag and risk tier.
- `mandate/fraud.py` — a hybrid fraud scorer: rule-based merchant-trust signals plus a statistical
  amount-anomaly check against an illustrative per-category baseline.
- `mandate/engine.py` — the checkout gate: every attempt runs through signature, expiry,
  merchant/category scope, remaining budget, rate limit, and fraud-score checks, regardless of which
  one fails first.
- `mandate/audit.py` — a hash-chained, platform-signed audit log with a working tamper-detection demo.
- `mandate/scenarios.py` — the plan card's demo: a prompt-injected agent tries to overspend.
- `mandate/evaluate.py` — a labeled battery of legitimate/adversarial transactions plus a
  false-positive sweep on the fraud threshold.

## Quickstart

```powershell
start.bat
```
or
```powershell
cd "Mandate-Agentic-Checkout-Sandbox"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

## Run the tests

```powershell
python -m pytest -q
```
36 tests covering mandate signing/tamper-detection, the fraud scorer, every check in the engine
(including that rejected attempts never spend the budget but are still audited), the hash-chained
audit log's cascading tamper detection, and the API.

## What this project found, including the parts that were less clean than hoped

- **Velocity (rate limiting) started as a fraud-score point contributor, and that was a real gap.**
  The held-out evaluation initially expected a burst of 5 rapid, small, low-risk transactions to get
  blocked — it didn't. Tracing why: velocity added only 15 points to the composite fraud score, well
  under the 50-point reject threshold, because the rest of the transaction (verified merchant,
  in-budget amount, allowed category) looked completely normal. Fixed by moving rate limiting out of
  the statistical fraud score entirely and making it its own hard policy gate (`velocity_within_limit`
  in `engine.py`), alongside budget and scope — the same category of check, not a fraud heuristic.
  After the fix, the labeled-case battery (8 cases, one per violation type) scores **100% accuracy**.
- **The "expired mandate" test initially passed for the wrong reason.** It compared mandate expiry
  against a fixed historical test timestamp (year 2026-06) while mandates are always stamped with
  real wall-clock creation time — so the mandate never actually looked expired relative to that fixed
  timestamp. Fixed to check expiry relative to real "now" instead; see the comment in
  `evaluate.py::run_labeled_cases`.
- **Tampering an audit entry needed to cascade to prove it, and the first version didn't.** The audit
  chain originally checked each entry's own hash and the *next* entry's `prev_hash` field against the
  tampered entry's **stored** (unchanged) hash field — so tampering an entry's data only flagged that
  one entry, not its successor, understating the blast radius. Fixed `verify_chain()` to compare
  against each entry's **recomputed** hash instead: tampering entry N now also breaks entry N+1's
  chain link, visible as a distinct "chain linked: BROKEN" column in the Audit trail tab, not folded
  into the hash/signature columns.
- **The prompt-injection demo and the audit trail were initially two different ledgers.** The demo
  endpoint created its own throwaway `CheckoutEngine`, so its audit entries never appeared in the
  Audit trail tab a user would check afterward — a real design gap caught by a test asserting the
  audit log grew after running the demo. Fixed by having the demo run against the server's shared
  engine instance.

## Limitations

- **The fraud scorer's category baselines are illustrative synthetic figures**, not fitted to any
  real transaction dataset — see `mandate/fraud.py`.
- **Merchant verification, risk tiers, and the whole merchant registry are simulated**, not a real
  KYB (know-your-business) check against any registry.
- **This models the idea of an agent-payment mandate protocol, not any real one.** Google AP2,
  Visa/Mastercard agentic tokens and OpenAI's Agentic Commerce Protocol all differ in their actual
  wire formats and cryptographic details; this project borrows the concept (a signed, scoped
  authorization checked independently of the agent) without implementing any of those specs.
- **The "prompt injection" is a scripted scenario**, not a real LLM agent that was actually
  prompt-injected — it demonstrates that the checkout gate doesn't depend on agent behavior, not that
  this project has solved prompt injection generally.
- **In-memory state only.** The checkout engine, mandates, and audit log all live in process memory
  with no persistence — restarting the server clears everything.
