from __future__ import annotations

# Shared FastAPI dependencies for the API layer — mainly auth resolution.
# Keeping these in one place avoids circular imports between routers.
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import decode_access_token
from app.db.models.user import User
from app.db.session import get_db
from app.repos.user import UserRepo

# tokenUrl is purely for Swagger UI — the real endpoint path must match the
# auth router's prefix + path. All API routers mount under /api/v1 in main.py
# (see comment there), so the token endpoint lives at /api/v1/auth/token.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")


def get_settings_dep(request: Request) -> Settings:
    """Pull the per-app Settings off app.state so tests can override it."""
    settings: Settings = request.app.state.settings
    return settings


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Resolve the bearer token to a User row, or raise 401."""
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        claims = decode_access_token(token, settings)
    except JWTError:
        raise credentials_exc from None

    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub.isdigit():
        raise credentials_exc

    user = await UserRepo(session).get_by_id(int(sub))
    if user is None or not user.is_active:
        # Disabled users should also get 401, not 403 — we don't want to reveal
        # which accounts exist.
        raise credentials_exc
    return user


async def get_current_admin(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Wrap get_current_user with an is_admin check for admin-only routes."""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user
