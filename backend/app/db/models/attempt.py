from __future__ import annotations

# Attempt records one learner submission (code + language) against a problem.
# RunResult records the sandbox outcome for that submission. They are kept in
# separate tables so a single Attempt row can accumulate re-run results in a
# future workflow without duplicating large code blobs.
from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin


class Attempt(Base, TimestampMixin):
    """One learner code submission for one problem.

    `submitted_at` is an alias for `created_at` (inherited from TimestampMixin)
    so the API layer can expose a semantically meaningful field name without
    adding a redundant column.
    """

    __tablename__ = "attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # CASCADE: if the user or problem is deleted, their run history goes too.
    # Attempt rows carry user-authored code, but that data has no value
    # detached from the account — delete-on-cascade is safer than orphan rows.
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    problem_id: Mapped[int] = mapped_column(
        ForeignKey("problems.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    code: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(
        String(50), nullable=False, default="python", server_default="python"
    )

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return (
            f"<Attempt id={self.id} user_id={self.user_id} "
            f"problem_id={self.problem_id} language={self.language!r}>"
        )


class RunResult(Base, TimestampMixin):
    """Sandbox outcome for one Attempt.

    `per_test_json` stores the full list of per-test-case dicts so we never
    have to re-run just to reconstruct what the learner saw. JSONB lets us
    query individual fields (e.g. error strings) cheaply if needed later.
    """

    __tablename__ = "run_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Cascade mirrors Attempt → if an attempt is deleted (user gone), the
    # result is meaningless — delete it too.
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Mirrors RunStatus enum values: passed / failed / rejected / etc.
    # Stored as VARCHAR rather than a DB enum so adding new statuses in Python
    # doesn't require an ALTER TYPE migration.
    status: Mapped[str] = mapped_column(String(50), nullable=False)

    passed_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    failed_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    total_duration_ms: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    # Full per-test results list as returned by the sandbox runner.
    per_test_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return (
            f"<RunResult id={self.id} attempt_id={self.attempt_id} "
            f"status={self.status!r} passed={self.passed_count}/{self.passed_count + self.failed_count}>"
        )
