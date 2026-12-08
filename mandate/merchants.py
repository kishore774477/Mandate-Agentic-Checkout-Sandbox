"""A small simulated merchant registry. 'verified' models a real merchant
whitelist/KYB (know-your-business) check; a handful of entries are
deliberately unverified or high risk-tier, including a gift-card reseller
-- gift cards are a classic real-world fraud/money-laundering vector, so
this is a realistic category to include, not an arbitrary one.
"""
from dataclasses import dataclass


@dataclass
class Merchant:
    merchant_id: str
    name: str
    category: str
    verified: bool
    risk_tier: str  # "low" | "medium" | "high"


MERCHANTS = [
    Merchant("m_bluepeak_electronics", "BluePeak Electronics", "electronics", True, "low"),
    Merchant("m_green_mart", "Green Mart Groceries", "groceries", True, "low"),
    Merchant("m_citywear", "CityWear Clothing", "clothing", True, "low"),
    Merchant("m_skyline_travel", "Skyline Travel Co.", "travel", True, "medium"),
    Merchant("m_streamflix", "StreamFlix Subscriptions", "subscriptions", True, "low"),
    Merchant("m_fresh_bakes", "Fresh Bakes Bakery", "groceries", True, "low"),
    Merchant("m_quickgift_cards", "QuickGift Card Resellers", "gift_cards", False, "high"),
    Merchant("m_newshop99", "NewShop99", "electronics", False, "medium"),
    Merchant("m_unknown_deals", "Unknown Deals Direct", "clothing", False, "high"),
    Merchant("m_voyage_hub", "Voyage Hub Travel", "travel", False, "high"),
]

MERCHANTS_BY_ID = {m.merchant_id: m for m in MERCHANTS}
