"""A hash-chained, platform-signed audit log for every transaction
decision -- each entry links to the previous entry's hash and is signed,
so altering any past entry (changing an amount, hiding a rejection) is
detectable: the chain breaks from that point forward. This is the
"signed audit record" the plan card asks for, made genuinely tamper-
evident rather than just a plain log file.
"""
import hashlib
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone

from .crypto import keypair_from_seed, sign, verify

GENESIS_HASH = "0" * 64
_PLATFORM_PRIVATE, _PLATFORM_PUBLIC = keypair_from_seed("mandate-platform::audit-signer")


@dataclass
class AuditEntry:
    entry_id: int
    prev_hash: str
    mandate_id: str
    merchant_id: str
    amount: float
    category: str
    decision: str  # "approved" | "rejected"
    fraud_score: int
    checks: list
    timestamp: str
    entry_hash: str = ""
    signature: str = ""

    def _hashable_bytes(self) -> bytes:
        payload = asdict(self)
        payload.pop("entry_hash", None)
        payload.pop("signature", None)
        return json.dumps(payload, sort_keys=True).encode("utf-8")


class AuditLog:
    def __init__(self):
        self.entries = []

    def append(self, mandate_id: str, merchant_id: str, amount: float, category: str,
               decision: str, fraud_score: int, checks: list) -> AuditEntry:
        prev_hash = self.entries[-1].entry_hash if self.entries else GENESIS_HASH
        entry = AuditEntry(
            entry_id=len(self.entries), prev_hash=prev_hash, mandate_id=mandate_id,
            merchant_id=merchant_id, amount=amount, category=category, decision=decision,
            fraud_score=fraud_score, checks=checks, timestamp=datetime.now(timezone.utc).isoformat(),
        )
        entry.entry_hash = hashlib.sha256(entry._hashable_bytes()).hexdigest()
        entry.signature = sign(_PLATFORM_PRIVATE, bytes.fromhex(entry.entry_hash))
        self.entries.append(entry)
        return entry

    def tamper(self, entry_id: int, new_amount: float):
        """Simulates an attacker editing history directly (not re-signing),
        for the dashboard's tamper-detection demo."""
        if 0 <= entry_id < len(self.entries):
            self.entries[entry_id].amount = new_amount

    def verify_chain(self) -> dict:
        """Recomputes each entry's hash from its current (possibly
        tampered) fields and checks it against both its own stored
        signature AND the next entry's recorded prev_hash -- using the
        RECOMPUTED hash, not the stored entry_hash field, as what the next
        entry must link to. This is what makes tampering cascade: editing
        an entry's data changes its recomputed hash, which no longer
        matches what the following entry originally linked to, even though
        neither the tampered entry's own entry_hash field nor the
        following entry's prev_hash field were directly touched."""
        broken_at = None
        problems = []
        expected_prev = GENESIS_HASH
        for e in self.entries:
            recomputed_hash = hashlib.sha256(e._hashable_bytes()).hexdigest()
            hash_matches = recomputed_hash == e.entry_hash
            sig_valid = verify(_PLATFORM_PUBLIC, bytes.fromhex(e.entry_hash), e.signature)
            chain_linked = e.prev_hash == expected_prev
            if not (hash_matches and sig_valid and chain_linked):
                problems.append({
                    "entry_id": e.entry_id, "hash_matches": hash_matches,
                    "signature_valid": sig_valid, "chain_linked": chain_linked,
                })
                if broken_at is None:
                    broken_at = e.entry_id
            expected_prev = recomputed_hash
        return {"valid": len(problems) == 0, "n_entries": len(self.entries), "broken_at": broken_at, "problems": problems}
