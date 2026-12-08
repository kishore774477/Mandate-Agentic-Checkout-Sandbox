from datetime import datetime, timedelta, timezone

import pytest

from mandate.engine import CheckoutEngine
from mandate.mandates import create_mandate

DAYTIME = datetime(2026, 6, 1, 14, 0, tzinfo=timezone.utc)


def make_engine(max_total_amount=2000.0, allowed_categories=("groceries", "electronics"), valid_for_hours=12.0):
    engine = CheckoutEngine()
    mandate = create_mandate("t1", "user", "agent", max_total_amount, [], list(allowed_categories), valid_for_hours)
    engine.register_mandate(mandate)
    return engine, mandate


def test_legitimate_transaction_is_approved_and_reduces_budget():
    engine, mandate = make_engine()
    result = engine.attempt_transaction("t1", "m_green_mart", 500.0, "groceries", DAYTIME)
    assert result["approved"] is True
    assert result["remaining_budget"] == 1500.0


def test_over_budget_transaction_is_rejected_and_does_not_spend():
    engine, mandate = make_engine(max_total_amount=1000.0)
    result = engine.attempt_transaction("t1", "m_green_mart", 1500.0, "groceries", DAYTIME)
    assert result["approved"] is False
    assert engine.spend_by_mandate["t1"] == 0.0


def test_wrong_category_is_rejected():
    engine, mandate = make_engine()
    result = engine.attempt_transaction("t1", "m_skyline_travel", 500.0, "travel", DAYTIME)
    assert result["approved"] is False
    scope_check = next(c for c in result["checks"] if c["name"] == "merchant_and_category_in_scope")
    assert scope_check["passed"] is False


def test_unverified_merchant_falls_back_to_rejection_when_no_whitelist():
    engine, mandate = make_engine()
    result = engine.attempt_transaction("t1", "m_newshop99", 500.0, "electronics", DAYTIME)
    assert result["approved"] is False


def test_explicit_merchant_whitelist_overrides_verification_requirement():
    engine = CheckoutEngine()
    mandate = create_mandate("t2", "user", "agent", 2000.0, ["m_newshop99"], ["electronics"], 12.0)
    engine.register_mandate(mandate)
    result = engine.attempt_transaction("t2", "m_newshop99", 500.0, "electronics", DAYTIME)
    scope_check = next(c for c in result["checks"] if c["name"] == "merchant_and_category_in_scope")
    assert scope_check["passed"] is True


def test_expired_mandate_is_rejected():
    engine, mandate = make_engine(valid_for_hours=-1.0)
    future = datetime.now(timezone.utc) + timedelta(minutes=1)
    result = engine.attempt_transaction("t1", "m_green_mart", 100.0, "groceries", future)
    assert result["approved"] is False
    expiry_check = next(c for c in result["checks"] if c["name"] == "mandate_not_expired")
    assert expiry_check["passed"] is False


def test_velocity_hard_limit_rejects_rapid_burst():
    engine, mandate = make_engine(max_total_amount=100000.0)
    for i in range(3):
        engine.attempt_transaction("t1", "m_green_mart", 100.0, "groceries", DAYTIME + timedelta(minutes=i))
    result = engine.attempt_transaction("t1", "m_green_mart", 100.0, "groceries", DAYTIME + timedelta(minutes=3))
    velocity_check = next(c for c in result["checks"] if c["name"] == "velocity_within_limit")
    assert velocity_check["passed"] is False
    assert result["approved"] is False


def test_rejected_attempts_do_not_count_as_spend_but_are_still_audited():
    engine, mandate = make_engine(max_total_amount=1000.0)
    engine.attempt_transaction("t1", "m_skyline_travel", 500.0, "travel", DAYTIME)  # rejected: wrong category
    assert engine.spend_by_mandate["t1"] == 0.0
    assert len(engine.audit_log.entries) == 1
    assert engine.audit_log.entries[0].decision == "rejected"


def test_unknown_mandate_raises():
    engine = CheckoutEngine()
    with pytest.raises(ValueError):
        engine.attempt_transaction("does-not-exist", "m_green_mart", 100.0, "groceries", DAYTIME)


def test_every_attempt_runs_all_checks_even_on_multiple_failures():
    engine, mandate = make_engine(max_total_amount=100.0)
    result = engine.attempt_transaction("t1", "m_unknown_deals", 50000.0, "gift_cards", DAYTIME)
    assert len(result["checks"]) == 6
    assert result["approved"] is False
