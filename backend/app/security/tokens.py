"""Cryptographically random token generation and hashing utilities."""

import hashlib
import secrets


def generate_invitation_token() -> str:
    """Generate a high-entropy URL-safe invitation token (never log or store raw)."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Compute a SHA-256 hex digest of a token for secure database lookup."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def token_fingerprint(raw_token: str) -> str:
    """Return a non-reversible short fingerprint for audit correlation only."""
    digest = hash_token(raw_token)
    return digest[:12]
