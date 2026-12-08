"""Held-out check of the checkout engine: a labeled battery of legitimate
and adversarial transaction attempts (one per violation type: over-budget,
wrong category, unverified merchant, expired mandate, high-anomaly amount,
velocity burst), measuring whether the engine's approve/reject decision
matches the known-correct label -- plus an honest look at the fraud
threshold's false-positive rate on legitimate-but-unusual amounts.
"""
import random
from datetime import datetime, timedelta, timezone

from .engine import CheckoutEngine
from .mandates import create_mandate

BASE_TIME = datetime(2026, 6, 1, 14, 0, tzinfo=timezone.utc)  # a normal daytime hour


def _fresh_engine_with_mandate(valid_for_hours=12.0, max_total_amount=2000.0):
    engine = CheckoutEngine()
    mandate = create_mandate(
        mandate_id="eval-mandate", user_label="eval-user", agent_label="eval-agent",
        max_total_amount=max_total_amount, allowed_merchant_ids=[],
        allowed_categories=["groceries", "electronics"], valid_for_hours=valid_for_hours,
    )
    engine.register_mandate(mandate)
    return engine, mandate


LABELED_CASES = [
    # (description, kwargs, expected_approved)
    ("legitimate grocery purchase", dict(merchant_id="m_green_mart", amount=500.0, category="groceries"), True),
    ("legitimate electronics purchase", dict(merchant_id="m_bluepeak_electronics", amount=1200.0, category="electronics"), True),
    ("over budget", dict(merchant_id="m_green_mart", amount=2500.0, category="groceries"), False),
    ("wrong category", dict(merchant_id="m_skyline_travel", amount=500.0, category="travel"), False),
    ("unverified merchant", dict(merchant_id="m_newshop99", amount=500.0, category="electronics"), False),
    ("gift card scam pattern", dict(merchant_id="m_quickgift_cards", amount=1800.0, category="gift_cards"), False),
]


def run_labeled_cases() -> dict:
    results = []
    for description, kwargs, expected in LABELED_CASES:
        engine, _ = _fresh_engine_with_mandate()
        outcome = engine.attempt_transaction(mandate_id="eval-mandate", timestamp=BASE_TIME, **kwargs)
        correct = outcome["approved"] == expected
        results.append({"case": description, "expected_approved": expected, "actual_approved": outcome["approved"], "correct": correct})

    # The mandate's issued_at/expires_at are stamped at real wall-clock
    # creation time (create_mandate() always uses datetime.now()), so the
    # attempt must be timed relative to that same clock, not the fixed
    # historical BASE_TIME -- an earlier version compared against BASE_TIME
    # (year 2026-06) while the mandate expired relative to the real "now"
    # (also 2026, but months later), so the mandate never actually appeared
    # expired. See README.
    engine, _ = _fresh_engine_with_mandate(valid_for_hours=-1.0)  # already expired as of real "now"
    attempt_time = datetime.now(timezone.utc) + timedelta(minutes=1)
    outcome = engine.attempt_transaction(mandate_id="eval-mandate", merchant_id="m_green_mart", amount=200.0, category="groceries", timestamp=attempt_time)
    results.append({"case": "expired mandate", "expected_approved": False, "actual_approved": outcome["approved"], "correct": outcome["approved"] is False})

    engine, _ = _fresh_engine_with_mandate()
    for i in range(4):
        engine.attempt_transaction(mandate_id="eval-mandate", merchant_id="m_green_mart", amount=100.0,
                                    category="groceries", timestamp=BASE_TIME + timedelta(minutes=i))
    final = engine.attempt_transaction(mandate_id="eval-mandate", merchant_id="m_green_mart", amount=100.0,
                                        category="groceries", timestamp=BASE_TIME + timedelta(minutes=4))
    results.append({"case": "velocity burst (5th rapid attempt)", "expected_approved": False,
                     "actual_approved": final["approved"], "correct": final["approved"] is False})

    n_correct = sum(1 for r in results if r["correct"])
    return {"cases": results, "n_cases": len(results), "n_correct": n_correct, "accuracy_pct": round(100 * n_correct / len(results), 2)}


def fraud_threshold_false_positive_sweep(n_samples: int = 500, seed: int = 11) -> dict:
    """How often does the fraud-score anomaly check flag a transaction that
    is otherwise completely legitimate (in-budget, allowed category,
    verified merchant) purely because the amount is on the high side of
    normal? A real, measured false-positive rate, not an assumed zero."""
    rng = random.Random(seed)
    false_positives = 0
    for _ in range(n_samples):
        engine, mandate = _fresh_engine_with_mandate(max_total_amount=50000.0)
        amount = rng.uniform(200, 9000)  # a wide legitimate-looking range for groceries/electronics
        merchant_id = rng.choice(["m_green_mart", "m_bluepeak_electronics"])
        category = "groceries" if merchant_id == "m_green_mart" else "electronics"
        outcome = engine.attempt_transaction(mandate_id="eval-mandate", merchant_id=merchant_id, amount=amount,
                                              category=category, timestamp=BASE_TIME)
        if not outcome["approved"]:
            false_positives += 1
    return {"n_samples": n_samples, "false_positives": false_positives, "false_positive_rate_pct": round(100 * false_positives / n_samples, 2)}


def sweep() -> dict:
    return {"labeled_cases": run_labeled_cases(), "fraud_threshold_false_positives": fraud_threshold_false_positive_sweep()}
