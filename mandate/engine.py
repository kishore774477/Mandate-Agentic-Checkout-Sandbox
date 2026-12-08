"""The checkout engine: every transaction attempt is run through every
check -- mandate signature, expiry, merchant/category scope, remaining
budget, fraud score -- regardless of which one fails first, so the audit
record shows the full picture, not just the first blocking reason.
Approval only happens if every check passes; a rejected attempt is never
charged against the mandate's budget, but IS logged with a signed audit
entry -- this is what lets the "prompt-injected agent" demo prove the
rejection happened and why.
"""
from datetime import datetime, timedelta, timezone

from .audit import AuditLog
from .fraud import REJECT_THRESHOLD, score_transaction
from .mandates import Mandate, is_expired, verify_mandate_signature
from .merchants import MERCHANTS_BY_ID

# Rate limiting is a hard policy gate, not a statistical fraud signal --
# see README: an earlier version folded this into the fraud score, where a
# burst of several small, low-risk transactions didn't add up to enough
# points to cross the reject threshold on its own.
VELOCITY_WINDOW_MINUTES = 10
VELOCITY_LIMIT = 2  # at most this many PRIOR attempts under the same mandate in the window


class CheckoutEngine:
    def __init__(self):
        self.mandates = {}
        self.spend_by_mandate = {}
        self.attempt_history = {}
        self.audit_log = AuditLog()

    def register_mandate(self, mandate: Mandate):
        self.mandates[mandate.mandate_id] = mandate
        self.spend_by_mandate[mandate.mandate_id] = 0.0
        self.attempt_history[mandate.mandate_id] = []

    def attempt_transaction(self, mandate_id: str, merchant_id: str, amount: float, category: str,
                             timestamp: datetime = None) -> dict:
        timestamp = timestamp or datetime.now(timezone.utc)
        mandate = self.mandates.get(mandate_id)
        if mandate is None:
            raise ValueError(f"unknown mandate: {mandate_id}")

        merchant = MERCHANTS_BY_ID.get(merchant_id)
        checks = []

        sig_ok = verify_mandate_signature(mandate)
        checks.append({"name": "mandate_signature_valid", "passed": sig_ok,
                        "detail": "Mandate signature verifies against the issuing user's public key." if sig_ok
                        else "Mandate signature does NOT verify -- possible tampering."})

        expired = is_expired(mandate, timestamp)
        checks.append({"name": "mandate_not_expired", "passed": not expired,
                        "detail": f"Mandate expires at {mandate.expires_at}."})

        merchant_known = merchant is not None
        if merchant_known:
            if mandate.allowed_merchant_ids:
                merchant_allowed = merchant_id in mandate.allowed_merchant_ids
                scope_detail = f"Merchant must be one of {mandate.allowed_merchant_ids}."
            else:
                merchant_allowed = merchant.verified
                scope_detail = "No explicit merchant whitelist on this mandate; falling back to requiring a verified merchant."
            category_allowed = (not mandate.allowed_categories) or (category in mandate.allowed_categories)
            scope_ok = merchant_allowed and category_allowed
        else:
            scope_ok = False
            scope_detail = "Unknown merchant id."
        checks.append({"name": "merchant_and_category_in_scope", "passed": scope_ok, "detail": scope_detail})

        spent_so_far = self.spend_by_mandate[mandate_id]
        budget_ok = (spent_so_far + amount) <= mandate.max_total_amount
        checks.append({"name": "within_remaining_budget", "passed": budget_ok,
                        "detail": f"₹{spent_so_far:,.0f} already spent + ₹{amount:,.0f} requested vs max ₹{mandate.max_total_amount:,.0f}."})

        prior_attempts = self.attempt_history[mandate_id]
        window_start = timestamp - timedelta(minutes=VELOCITY_WINDOW_MINUTES)
        recent = [t for t in prior_attempts if window_start <= t <= timestamp]
        velocity_ok = len(recent) <= VELOCITY_LIMIT
        checks.append({"name": "velocity_within_limit", "passed": velocity_ok,
                        "detail": f"{len(recent)} prior attempt(s) under this mandate in the last {VELOCITY_WINDOW_MINUTES} minutes "
                                  f"(limit {VELOCITY_LIMIT})."})

        fraud_result = score_transaction(merchant_id, category, amount, timestamp)
        fraud_ok = fraud_result.score < REJECT_THRESHOLD
        checks.append({"name": "fraud_score_acceptable", "passed": fraud_ok,
                        "detail": f"Fraud score {fraud_result.score}/100 (reject threshold {REJECT_THRESHOLD}). " +
                                  ("; ".join(fraud_result.reasons) if fraud_result.reasons else "No red flags.")})

        approved = all(c["passed"] for c in checks)
        self.attempt_history[mandate_id].append(timestamp)

        if approved:
            self.spend_by_mandate[mandate_id] += amount

        entry = self.audit_log.append(
            mandate_id=mandate_id, merchant_id=merchant_id, amount=amount, category=category,
            decision="approved" if approved else "rejected", fraud_score=fraud_result.score, checks=checks,
        )

        return {
            "approved": approved, "checks": checks, "fraud_score": fraud_result.score,
            "remaining_budget": round(mandate.max_total_amount - self.spend_by_mandate[mandate_id], 2),
            "audit_entry_id": entry.entry_id, "audit_entry_hash": entry.entry_hash,
        }
