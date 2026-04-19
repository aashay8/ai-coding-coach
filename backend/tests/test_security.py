from __future__ import annotations

# Unit tests for password hashing + JWT encode/decode. These don't need a DB,
# so they're plain (non-integration) tests.
import pytest
from jose import JWTError

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def _settings() -> Settings:
    # JWT_SECRET / DATABASE_URL are required; we don't hit the DB here.
    return Settings(
        DATABASE_URL="postgresql+asyncpg://x:x@127.0.0.1:1/x",
        JWT_SECRET="unit-test-secret",
    )


def test_hash_and_verify_password_roundtrip() -> None:
    plain = "hunter2-correct-horse"
    hashed = hash_password(plain)
    assert hashed != plain
    assert verify_password(plain, hashed) is True
    assert verify_password("wrong", hashed) is False


def test_access_token_roundtrip() -> None:
    settings = _settings()
    token = create_access_token(subject="42", settings=settings)
    claims = decode_access_token(token, settings)
    assert claims["sub"] == "42"
    assert claims["type"] == "access"


def test_decode_rejects_tampered_token() -> None:
    settings = _settings()
    token = create_access_token(subject="42", settings=settings)
    # Flip the FIRST char of the signature — its bits are fully meaningful.
    # (The last base64url char of a 43-char sig has 2 padding bits, so flipping
    # it between 'a' and 'b' may leave the decoded signature unchanged.)
    head, body, sig = token.rsplit(".", 2)
    flipped = "B" if sig[0] != "B" else "C"
    tampered = f"{head}.{body}.{flipped}{sig[1:]}"
    with pytest.raises(JWTError):
        decode_access_token(tampered, settings)


def test_decode_rejects_non_access_type() -> None:
    settings = _settings()
    token = create_access_token(subject="42", settings=settings, extra={"type": "refresh"})
    with pytest.raises(JWTError):
        decode_access_token(token, settings)
