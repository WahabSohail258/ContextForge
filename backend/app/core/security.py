"""
core/security.py — Password hashing and JWT token utilities.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
import hashlib

from app.core.config import settings

# ── Password hashing ──────────────────────────────────────────────────────────
def hash_password(plain: str) -> str:
    """Hash a plain-text password using SHA-256."""
    return hashlib.sha256(plain.encode('utf-8')).hexdigest()


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plain-text password against its SHA-256 hash."""
    return hash_password(plain) == hashed


# ── JWT Token utilities ───────────────────────────────────────────────────────
def create_access_token(subject: str, extra_claims: Optional[dict] = None) -> str:
    """Create a short-lived JWT access token."""
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {
        "sub": subject,
        "exp": expire,
        "type": "access",
        **(extra_claims or {}),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(subject: str) -> str:
    """Create a long-lived JWT refresh token."""
    expire = datetime.now(timezone.utc) + timedelta(
        days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS
    )
    payload = {"sub": subject, "exp": expire, "type": "refresh"}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT token. Raises JWTError on failure."""
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])


def get_token_subject(token: str) -> Optional[str]:
    """Extract the 'sub' claim (user ID) from a token without raising."""
    try:
        payload = decode_token(token)
        return payload.get("sub")
    except JWTError:
        return None
