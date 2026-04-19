from __future__ import annotations

# Auth-related payloads. Kept separate from schemas/user.py because tokens are
# an auth-layer concern, not a user-entity concern.
from pydantic import BaseModel


class Token(BaseModel):
    """OAuth2-style bearer token response."""

    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    """Decoded JWT claims we care about at the app layer."""

    sub: str
    exp: int
    iat: int
    type: str
