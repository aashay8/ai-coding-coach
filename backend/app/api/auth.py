from __future__ import annotations

# Auth router: register + token endpoints. Local email+password, HS256 JWT.
# Nothing here talks to any cloud provider — the only identity system is
# this Postgres users table.
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_settings_dep
from app.core.config import Settings
from app.core.security import create_access_token, verify_password
from app.db.models.user import User
from app.db.session import get_db
from app.repos.user import UserRepo
from app.schemas.auth import Token
from app.schemas.user import UserCreate, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: UserCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Create a new user. Email must be unique (case-insensitive)."""
    repo = UserRepo(session)

    # Fast-path duplicate check — nicer error than waiting for the unique-
    # constraint violation. Still guarded below in case of a race.
    if await repo.get_by_email(payload.email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )
    try:
        user = await repo.create(email=payload.email, password=payload.password)
    except IntegrityError as e:
        # Unique violation from a concurrent insert with the same email.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        ) from e
    return user


@router.post("/token", response_model=Token)
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
) -> Token:
    """OAuth2 password-grant-style login. Returns a bearer JWT on success."""
    # OAuth2PasswordRequestForm uses the field name `username`; we overload it
    # to carry the email so standard Swagger UI / clients work unchanged.
    user = await UserRepo(session).get_by_email(form_data.username)
    if user is None or not verify_password(form_data.password, user.password_hash):
        # Identical error for "unknown email" and "wrong password" — don't
        # leak which accounts exist.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account disabled",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(subject=str(user.id), settings=settings)
    return Token(access_token=token)


@router.get("/me", response_model=UserRead)
async def read_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Return the authenticated user's profile — handy for the frontend to
    verify a stored token is still valid."""
    return current_user
