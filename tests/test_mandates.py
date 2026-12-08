from datetime import datetime, timedelta, timezone

from mandate.mandates import create_mandate, is_expired, verify_mandate_signature


def test_freshly_created_mandate_has_a_valid_signature():
    m = create_mandate("m1", "user", "agent", 1000.0, [], ["groceries"])
    assert verify_mandate_signature(m) is True


def test_tampering_with_amount_invalidates_signature():
    m = create_mandate("m1", "user", "agent", 1000.0, [], ["groceries"])
    m.max_total_amount = 999999.0
    assert verify_mandate_signature(m) is False


def test_tampering_with_allowed_categories_invalidates_signature():
    m = create_mandate("m1", "user", "agent", 1000.0, [], ["groceries"])
    m.allowed_categories = ["gift_cards"]
    assert verify_mandate_signature(m) is False


def test_is_expired_false_when_fresh():
    m = create_mandate("m1", "user", "agent", 1000.0, [], ["groceries"], valid_for_hours=12)
    assert is_expired(m) is False


def test_is_expired_true_when_checked_after_expiry():
    m = create_mandate("m1", "user", "agent", 1000.0, [], ["groceries"], valid_for_hours=1)
    future = datetime.now(timezone.utc) + timedelta(hours=2)
    assert is_expired(m, future) is True


def test_different_users_get_different_keys():
    a = create_mandate("m1", "alice", "agent", 1000.0, [], ["groceries"])
    b = create_mandate("m2", "bob", "agent", 1000.0, [], ["groceries"])
    assert a.user_public_key != b.user_public_key


def test_same_user_label_is_deterministic():
    a = create_mandate("m1", "alice", "agent", 1000.0, [], ["groceries"])
    b = create_mandate("m2", "alice", "agent2", 500.0, [], ["travel"])
    assert a.user_public_key == b.user_public_key
