from __future__ import annotations

# Repository pattern for User. Keeps SQL out of the route handlers so the API
# layer stays focused on HTTP concerns and auth logic is easy to test.
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models.user import User


class UserRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        # Emails are stored lowercased; callers must match that invariant.
        stmt = select(User).where(User.email == email.lower())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, *, email: str, password: str, is_admin: bool = False) -> User:
        """Insert a new user. Raises IntegrityError if the email is already taken."""
        user = User(
            email=email.lower(),
            password_hash=hash_password(password),
            is_admin=is_admin,
        )
        self.session.add(user)
        # Flush so the caller sees the PK + defaults before the enclosing
        # transaction commits. Commit itself is the caller's responsibility.
        await self.session.flush()
        await self.session.refresh(user)
        return user
