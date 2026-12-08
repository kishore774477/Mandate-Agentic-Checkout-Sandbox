from datetime import datetime, timezone

from mandate.fraud import REJECT_THRESHOLD, score_transaction

DAYTIME = datetime(2026, 6, 1, 14, 0, tzinfo=timezone.utc)
NIGHT = datetime(2026, 6, 1, 2, 0, tzinfo=timezone.utc)


def test_normal_purchase_scores_low():
    result = score_transaction("m_green_mart", "groceries", 600.0, DAYTIME)
    assert result.score < REJECT_THRESHOLD


def test_unverified_merchant_adds_points_and_a_reason():
    result = score_transaction("m_newshop99", "electronics", 1000.0, DAYTIME)
    assert result.score > 0
    assert any("not in the verified merchant registry" in r for r in result.reasons)


def test_high_risk_tier_adds_points():
    low = score_transaction("m_bluepeak_electronics", "electronics", 1000.0, DAYTIME)
    high = score_transaction("m_quickgift_cards", "gift_cards", 1000.0, DAYTIME)
    assert high.score > low.score


def test_amount_outlier_adds_points():
    normal = score_transaction("m_green_mart", "groceries", 700.0, DAYTIME)
    outlier = score_transaction("m_green_mart", "groceries", 8000.0, DAYTIME)
    assert outlier.score > normal.score
    assert any("sigma outlier" in r for r in outlier.reasons)


def test_night_time_adds_points():
    day = score_transaction("m_green_mart", "groceries", 600.0, DAYTIME)
    night = score_transaction("m_green_mart", "groceries", 600.0, NIGHT)
    assert night.score > day.score


def test_score_never_exceeds_100():
    result = score_transaction("m_unknown_deals", "gift_cards", 50000.0, NIGHT)
    assert result.score <= 100


def test_unknown_merchant_scores_maximum():
    result = score_transaction("m_does_not_exist", "groceries", 100.0, DAYTIME)
    assert result.score == 100
