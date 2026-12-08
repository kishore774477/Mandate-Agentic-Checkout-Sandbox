"""The intent mandate: a signed, scoped authorization a user grants to a
shopping agent -- "spend at most X, only at these merchants/categories,
only until this time". Modeled on the emerging agent-payment-protocol
idea (Google AP2, Visa/Mastercard agentic tokens, OpenAI's Agentic
Commerce Protocol); this is a from-scratch illustrative sandbox, not an
implementation of any of those real specs -- see README.
"""
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, timezone

from .crypto import keypair_from_seed, public_bytes_hex, sign, verify


@dataclass
class Mandate:
    mandate_id: str
    user_label: str
    agent_label: str
    max_total_amount: float
    allowed_merchant_ids: list
    allowed_categories: list
    issued_at: str
    expires_at: str
    user_public_key: str = ""
    signature: str = ""

    def canonical_bytes(self) -> bytes:
        payload = asdict(self)
        payload.pop("signature", None)
        return json.dumps(payload, sort_keys=True).encode("utf-8")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_mandate(mandate_id: str, user_label: str, agent_label: str, max_total_amount: float,
                    allowed_merchant_ids: list, allowed_categories: list, valid_for_hours: float = 12.0) -> Mandate:
    private_key, public_key = keypair_from_seed(f"mandate-user::{user_label}")
    issued_at = _now_iso()
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=valid_for_hours)).isoformat()

    m = Mandate(
        mandate_id=mandate_id, user_label=user_label, agent_label=agent_label,
        max_total_amount=max_total_amount, allowed_merchant_ids=list(allowed_merchant_ids),
        allowed_categories=list(allowed_categories), issued_at=issued_at, expires_at=expires_at,
        user_public_key=public_bytes_hex(public_key),
    )
    m.signature = sign(private_key, m.canonical_bytes())
    return m


def verify_mandate_signature(m: Mandate) -> bool:
    from cryptography.hazmat.primitives.asymmetric import ed25519
    try:
        public_key = ed25519.Ed25519PublicKey.from_public_bytes(bytes.fromhex(m.user_public_key))
    except Exception:
        return False
    return verify(public_key, m.canonical_bytes(), m.signature)


def is_expired(m: Mandate, now: datetime = None) -> bool:
    now = now or datetime.now(timezone.utc)
    return now > datetime.fromisoformat(m.expires_at)
