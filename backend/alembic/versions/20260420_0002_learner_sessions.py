"""learner_sessions — hint ladder state per user × problem

Revision ID: 0002_learner_sessions
Revises: 0001_initial
Create Date: 2026-04-20
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_learner_sessions"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Per-session bias on how fast the hint ladder may escalate. The DB-level
    # enum keeps bad values out even if a future caller skips Pydantic validation.
    aggressiveness = postgresql.ENUM(
        "subtle", "balanced", "explicit", name="aggressiveness"
    )
    aggressiveness.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "learner_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "problem_id",
            sa.Integer(),
            sa.ForeignKey("problems.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "aggressiveness",
            postgresql.ENUM(
                "subtle",
                "balanced",
                "explicit",
                name="aggressiveness",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "current_level",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_learner_sessions_user_id", "learner_sessions", ["user_id"])
    op.create_index("ix_learner_sessions_problem_id", "learner_sessions", ["problem_id"])


def downgrade() -> None:
    op.drop_index("ix_learner_sessions_problem_id", table_name="learner_sessions")
    op.drop_index("ix_learner_sessions_user_id", table_name="learner_sessions")
    op.drop_table("learner_sessions")
    postgresql.ENUM(name="aggressiveness").drop(op.get_bind(), checkfirst=True)
