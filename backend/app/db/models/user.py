from __future__ import annotations

# User model for local email+password auth. Passwords are stored as bcrypt
# hashes via app.core.security; this table never sees plaintext.
from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Lowercased at the service layer before persistence so that uniqueness is
    # case-insensitive without us needing a functional index.
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)

    # bcrypt hash; never the plaintext. Length 255 is plenty for any bcrypt output.
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    # Soft-disable flag. We check this at login so disabling a user doesn't
    # require deleting their session history.
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    # Only admins may seed / edit problems. Keep as a simple bool until we have
    # a real need for a richer role model.
    is_admin: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<User id={self.id} email={self.email!r}>"
