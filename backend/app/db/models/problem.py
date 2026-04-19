from __future__ import annotations

# Problem model — the curated interview-style problems the learner works on.
# Hidden test cases live alongside the problem and are never exposed through
# the public API; only the sandbox runner reads them.
import enum

from sqlalchemy import Enum as SAEnum, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin


class Difficulty(str, enum.Enum):
    """Keep the ladder small on purpose — more buckets make tagging harder."""

    easy = "easy"
    medium = "medium"
    hard = "hard"


class Problem(Base, TimestampMixin):
    __tablename__ = "problems"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # URL-friendly stable identifier (e.g. "two-sum"). Unique so that the
    # frontend can deep-link without leaking sequential IDs.
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)

    # SQLAlchemy emits a Postgres ENUM type; alembic autogenerate handles it.
    difficulty: Mapped[Difficulty] = mapped_column(
        SAEnum(Difficulty, name="difficulty"),
        nullable=False,
        index=True,
    )

    # Markdown prompt shown to the learner.
    description: Mapped[str] = mapped_column(Text, nullable=False)

    # Tags are a free-form list of strings ("array", "hashmap", "graph", ...).
    # JSONB keeps filtering cheap without a separate join table for now.
    tags: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )

    # Starter code keyed by language: {"python": "def solve(...): ...", ...}.
    starter_code: Mapped[dict[str, str]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )

    # Hidden test cases: list of {"input": ..., "expected": ...} or a language-
    # specific runner config. Shape is intentionally loose at this stage; the
    # sandbox runner (M4) will pin down the schema.
    #
    # NOTE: this column MUST NOT be serialized into any public API response.
    test_cases: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<Problem id={self.id} slug={self.slug!r} difficulty={self.difficulty}>"
