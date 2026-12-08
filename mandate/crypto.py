"""Ed25519 signing via the real `cryptography` library (never hand-rolled).
Deterministic keypairs derived from a label's SHA-256 hash, so demo
identities (a user, an agent, the platform) are reproducible across runs
without needing a key file.
"""
import hashlib

from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization


def keypair_from_seed(label: str):
    seed = hashlib.sha256(label.encode("utf-8")).digest()
    private_key = ed25519.Ed25519PrivateKey.from_private_bytes(seed)
    return private_key, private_key.public_key()


def public_bytes_hex(public_key) -> str:
    raw = public_key.public_bytes(
        encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
    )
    return raw.hex()


def sign(private_key, message: bytes) -> str:
    return private_key.sign(message).hex()


def verify(public_key, message: bytes, signature_hex: str) -> bool:
    try:
        public_key.verify(bytes.fromhex(signature_hex), message)
        return True
    except Exception:
        return False
