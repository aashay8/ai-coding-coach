from __future__ import annotations

# A LearnerSession represents one learner's ongoing attempt at one problem,
# plus the hint ladder state for it. "Session" alone would collide too
# readily with SQLAlchemy's AsyncSession parameter name used throughout the
# API layer — prefix it with the role to keep type signatures readable.
#
# We intentionally keep hint history out of this table for now (see TODO.md
# M3 follow-ups). `current_level` + `aggressiveness` is enough to drive the
# ladder and cache hits.
import enum

from sqlalchemy import Enum as SAEnum, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin


class Aggressiveness(str, enum.Enum):
    """Per-session bias that controls how fast the hint ladder escalates."""

    subtle = "subtle"
    balanced = "balanced"
    explicit = "explicit"


# Starting rung on the ladder for each aggressiveness, per docs/hint-ladder.md.
LADDER_START: dict[Aggressiveness, int] = {
    Aggressiveness.subtle: 0,
    Aggressiveness.balanced: 1,
    Aggressiveness.explicit: 2,
}

# Ladder is 0 (silent) .. 5 (full explanation). Above 5 we clamp.
MAX_LEVEL = 5


class LearnerSession(Base, TimestampMixin):
    __tablename__ = "learner_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # FK with CASCADE — if a user or problem goes away, their sessions go too.
    # Sessions carry no learner-authored content we need to preserve, so
    # cascade is safer than ON DELETE SET NULL + orphan rows to garbage-collect.
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    problem_id: Mapped[int] = mapped_column(
        ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True
    )

    aggressiveness: Mapped[Aggressiveness] = mapped_column(
        SAEnum(Aggressiveness, name="aggressiveness"),
        nullable=False,
    )
    current_level: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return (
            f"<LearnerSession id={self.id} user_id={self.user_id} "
            f"problem_id={self.problem_id} level={self.current_level}>"
        )
