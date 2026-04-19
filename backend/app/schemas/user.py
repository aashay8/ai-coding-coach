from __future__ import annotations

# Pydantic v2 schemas for the User entity. Separate *Create*, *Read*, and
# internal shapes so the password never accidentally leaks out of a response.
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    """Payload for POST /auth/register."""

    email: EmailStr
    # 8 chars is the bare minimum; the sandboxed local-only threat model makes
    # strict password policy overkill, but we still reject trivial passwords.
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    """Payload for POST /auth/token when sent as JSON (form variant uses OAuth2PasswordRequestForm)."""

    email: EmailStr
    password: str


class UserRead(BaseModel):
    """Public user shape returned by the API. Never includes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    is_active: bool
    is_admin: bool
    created_at: datetime
