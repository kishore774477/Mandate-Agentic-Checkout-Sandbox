"""A hybrid fraud scorer: rule-based red flags (merchant trust, odd hour)
combined with a statistical signal (amount z-score against an illustrative
per-category baseline), producing one composite score with an itemized
reasons list -- not a single opaque bit. Baselines below are illustrative
synthetic figures (INR), not fitted to real transaction data -- see README
Limitations. Velocity (transaction rate limiting) is a separate, hard
policy gate in engine.py, not part of this statistical score -- see
README on why that moved after testing found a gap.
"""
from dataclasses import dataclass
from datetime import datetime, timezone

from .merchants import MERCHANTS_BY_ID

CATEGORY_BASELINE = {
    "electronics": (3500.0, 2500.0),
    "groceries": (800.0, 400.0),
    "clothing": (1500.0, 900.0),
    "travel": (6000.0, 4000.0),
    "subscriptions": (500.0, 200.0),
    "gift_cards": (2000.0, 1500.0),
}

REJECT_THRESHOLD = 50


@dataclass
class FraudResult:
    score: int
    reasons: list


def _amount_zscore_points(category: str, amount: float) -> tuple:
    mean, std = CATEGORY_BASELINE.get(category, (1000.0, 800.0))
    z = (amount - mean) / std if std > 0 else 0.0
    if z > 2.5:
        return 25, f"Amount is a {z:.1f}-sigma outlier for {category} (mean ₹{mean:,.0f})."
    if z > 1.5:
        return 12, f"Amount is a {z:.1f}-sigma outlier for {category} (mean ₹{mean:,.0f})."
    return 0, None


def score_transaction(merchant_id: str, category: str, amount: float, timestamp: datetime) -> FraudResult:
    reasons = []
    score = 0
    merchant = MERCHANTS_BY_ID.get(merchant_id)

    if merchant is None:
        return FraudResult(score=100, reasons=["Unknown merchant id."])

    if not merchant.verified:
        score += 30
        reasons.append(f"Merchant '{merchant.name}' is not in the verified merchant registry.")

    if merchant.risk_tier == "high":
        score += 20
        reasons.append(f"Merchant risk tier is HIGH.")
    elif merchant.risk_tier == "medium":
        score += 10
        reasons.append(f"Merchant risk tier is MEDIUM.")

    z_points, z_reason = _amount_zscore_points(category, amount)
    if z_points:
        score += z_points
        reasons.append(z_reason)

    hour = timestamp.astimezone(timezone.utc).hour
    if hour < 5 or hour >= 23:
        score += 10
        reasons.append(f"Transaction attempted at an unusual hour ({hour:02d}:00 UTC).")

    return FraudResult(score=min(100, score), reasons=reasons)
