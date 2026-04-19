from __future__ import annotations

# Password hashing (bcrypt via passlib) and JWT issue/verify for the local
# email+password auth flow. HS256 with a shared secret is fine because the
# backend is the only token issuer and verifier in this local-only app.
from datetime import UTC, datetime, timedelta
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import Settings

# bcrypt is the only scheme we allow; no fallbacks means a misconfigured hash
# will fail loudly rather than silently upgrade across scheme rollouts.
_pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain: str) -> str:
    """Return a bcrypt hash of the given plaintext password."""
    return _pwd_ctx.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Constant-time compare plaintext to a previously-hashed password."""
    return _pwd_ctx.verify(plain, hashed)


def create_access_token(
    subject: str, settings: Settings, extra: dict[str, Any] | None = None
) -> str:
    """Sign a JWT access token. `subject` goes in the standard `sub` claim."""
    now = datetime.now(tz=UTC)
    expire = now + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "type": "access",
    }
    if extra:
        payload.update(extra)
    token: str = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return token


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Verify signature + expiry and return the claims dict. Raises JWTError on failure."""
    claims: dict[str, Any] = jwt.decode(
        token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
    )
    if claims.get("type") != "access":
        # Reject non-access tokens early; we may later add refresh tokens that
        # must not be accepted on protected API routes.
        raise JWTError("not an access token")
    return claims
