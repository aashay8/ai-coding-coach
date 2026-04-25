from __future__ import annotations

# /me — learner progress stats and Ollama-powered problem recommendations.
#
# Both endpoints are scoped to the authenticated user. All DB access goes
# through raw SQL via sqlalchemy.text() because the `attempts` and
# `run_results` tables don't have ORM models in this tree yet.
import json
import logging
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.me import (
    DifficultyStats,
    RecentAttempt,
    SolvedProblem,
    StatsResponse,
    Suggestion,
    SuggestResponse,
)
from app.services.ollama_client import OllamaClient, OllamaError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/me", tags=["me"])

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_ALL_DIFFICULTIES = ("easy", "medium", "hard")


def _get_ollama(request: Request) -> OllamaClient:
    """Pull the shared OllamaClient off app.state (wired in create_app)."""
    client = getattr(request.app.state, "ollama", None)
    if client is None:
        raise RuntimeError("ollama missing from app.state; check create_app()")
    if not isinstance(client, OllamaClient):
        raise TypeError(f"app.state.ollama is not an OllamaClient: {type(client)!r}")
    return client


# ---------------------------------------------------------------------------
# GET /me/stats
# ---------------------------------------------------------------------------


@router.get("/stats", response_model=StatsResponse)
async def get_stats(
    session: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> StatsResponse:
    """Return aggregated progress metrics for the authenticated learner."""
    uid = user.id

    # --- total_attempted ---------------------------------------------------
    total_attempted_row = await session.execute(
        text("SELECT COUNT(DISTINCT problem_id) FROM attempts WHERE user_id = :uid"),
        {"uid": uid},
    )
    total_attempted: int = total_attempted_row.scalar() or 0

    # --- total_solved -------------------------------------------------------
    total_solved_row = await session.execute(
        text(
            """
            SELECT COUNT(DISTINCT a.problem_id)
            FROM attempts a
            JOIN run_results rr ON rr.attempt_id = a.id
            WHERE a.user_id = :uid AND rr.status = 'passed'
            """
        ),
        {"uid": uid},
    )
    total_solved: int = total_solved_row.scalar() or 0

    # --- by_difficulty ------------------------------------------------------
    diff_rows = await session.execute(
        text(
            """
            SELECT p.difficulty,
                   COUNT(DISTINCT a.problem_id) AS attempted,
                   COUNT(DISTINCT CASE WHEN rr.status = 'passed' THEN a.problem_id END) AS solved
            FROM attempts a
            JOIN problems p ON p.id = a.problem_id
            LEFT JOIN run_results rr ON rr.attempt_id = a.id
            WHERE a.user_id = :uid
            GROUP BY p.difficulty
            """
        ),
        {"uid": uid},
    )
    by_difficulty: dict[str, DifficultyStats] = {
        d: DifficultyStats(attempted=0, solved=0) for d in _ALL_DIFFICULTIES
    }
    for row in diff_rows.mappings().all():
        key = str(row["difficulty"]).lower()
        if key in by_difficulty:
            by_difficulty[key] = DifficultyStats(
                attempted=int(row["attempted"]),
                solved=int(row["solved"]),
            )

    # --- weak_tags ----------------------------------------------------------
    tag_rows = await session.execute(
        text(
            """
            SELECT tag,
                   COUNT(DISTINCT a.problem_id) AS attempted,
                   COUNT(DISTINCT CASE WHEN rr.status = 'passed' THEN a.problem_id END) AS solved
            FROM attempts a
            JOIN problems p ON p.id = a.problem_id
            JOIN LATERAL jsonb_array_elements_text(p.tags) AS tag ON true
            LEFT JOIN run_results rr ON rr.attempt_id = a.id
            WHERE a.user_id = :uid
            GROUP BY tag
            HAVING COUNT(DISTINCT a.problem_id) >= 2
            ORDER BY (
                COUNT(DISTINCT CASE WHEN rr.status = 'passed' THEN a.problem_id END)::float
                / COUNT(DISTINCT a.problem_id)
            ) ASC
            LIMIT 5
            """
        ),
        {"uid": uid},
    )
    weak_tags: list[str] = [str(r["tag"]) for r in tag_rows.mappings().all()]

    # --- recent_attempts ----------------------------------------------------
    recent_rows = await session.execute(
        text(
            """
            SELECT a.id, p.slug, p.title, p.difficulty, rr.status, a.created_at
            FROM attempts a
            JOIN problems p ON p.id = a.problem_id
            LEFT JOIN run_results rr ON rr.attempt_id = a.id
            WHERE a.user_id = :uid
            ORDER BY a.created_at DESC
            LIMIT 10
            """
        ),
        {"uid": uid},
    )
    recent_attempts: list[RecentAttempt] = [
        RecentAttempt(
            problem_slug=str(r["slug"]),
            problem_title=str(r["title"]),
            difficulty=str(r["difficulty"]).lower(),
            status=str(r["status"]) if r["status"] is not None else "unknown",
            submitted_at=r["created_at"],
        )
        for r in recent_rows.mappings().all()
    ]

    # --- hint_sessions ------------------------------------------------------
    hint_sessions_row = await session.execute(
        text("SELECT COUNT(*) FROM learner_sessions WHERE user_id = :uid"),
        {"uid": uid},
    )
    hint_sessions: int = hint_sessions_row.scalar() or 0

    # --- solved_problems ----------------------------------------------------
    solved_rows = await session.execute(
        text(
            """
            SELECT DISTINCT p.slug, p.title, p.difficulty
            FROM attempts a
            JOIN problems p ON p.id = a.problem_id
            JOIN run_results rr ON rr.attempt_id = a.id
            WHERE a.user_id = :uid AND rr.status = 'passed'
            ORDER BY p.title
            """
        ),
        {"uid": uid},
    )
    solved_problems: list[SolvedProblem] = [
        SolvedProblem(
            slug=str(r["slug"]),
            title=str(r["title"]),
            difficulty=str(r["difficulty"]).lower(),
        )
        for r in solved_rows.mappings().all()
    ]

    logger.info(
        "stats fetched",
        extra={
            "user_id": uid,
            "total_attempted": total_attempted,
            "total_solved": total_solved,
        },
    )

    return StatsResponse(
        total_attempted=total_attempted,
        total_solved=total_solved,
        by_difficulty=by_difficulty,
        weak_tags=weak_tags,
        recent_attempts=recent_attempts,
        hint_sessions=hint_sessions,
        solved_problems=solved_problems,
    )


# ---------------------------------------------------------------------------
# POST /me/suggest
# ---------------------------------------------------------------------------

_SUGGEST_SYSTEM = (
    "You are a coding interview coach. "
    "Return ONLY a JSON array, no markdown fences, no explanation."
)


def _build_suggest_prompt(
    total_solved: int,
    total_attempted: int,
    by_difficulty: dict[str, DifficultyStats],
    weak_tags: list[str],
    unsolved: list[dict[str, object]],
) -> str:
    easy = by_difficulty.get("easy", DifficultyStats(attempted=0, solved=0))
    med = by_difficulty.get("medium", DifficultyStats(attempted=0, solved=0))
    hard = by_difficulty.get("hard", DifficultyStats(attempted=0, solved=0))

    problems_block = "\n".join(
        f"- {p['slug']} | {p['title']} | {p['difficulty']} | {','.join(p['tags'])}"  # type: ignore[arg-type]
        for p in unsolved
    )

    return (
        f"Learner stats:\n"
        f"- Solved {total_solved} / {total_attempted} problems attempted\n"
        f"- Difficulty: easy {easy.solved}/{easy.attempted}, "
        f"medium {med.solved}/{med.attempted}, hard {hard.solved}/{hard.attempted}\n"
        f"- Weakest tag areas: {', '.join(weak_tags) or 'none yet'}\n\n"
        f"Unsolved problems available:\n{problems_block}\n\n"
        f"Pick the 3 best problems for this learner to try next. "
        f"For each, give a 1-2 sentence reason grounded in their stats.\n"
        f'Return exactly: [{{"slug":"...","title":"...","difficulty":"...","tags":[...],"reason":"..."}}]'
    )


def _parse_suggestions(raw: str) -> list[Suggestion]:
    """Extract the JSON array from the model response and validate each item."""
    start = raw.find("[")
    end = raw.rfind("]")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("no JSON array found in Ollama response")
    data = json.loads(raw[start : end + 1])
    if not isinstance(data, list):
        raise TypeError("parsed value is not a list")
    suggestions = []
    for item in data:
        if not isinstance(item, dict):
            continue
        suggestions.append(
            Suggestion(
                slug=str(item.get("slug", "")),
                title=str(item.get("title", "")),
                difficulty=str(item.get("difficulty", "")),
                tags=list(item.get("tags", [])),
                reason=str(item.get("reason", "")),
            )
        )
    return suggestions


def _fallback_suggestions(unsolved: list[dict[str, object]]) -> list[Suggestion]:
    """Return first 3 unsolved problems with a generic reason."""
    return [
        Suggestion(
            slug=str(p["slug"]),
            title=str(p["title"]),
            difficulty=str(p["difficulty"]),
            tags=[str(t) for t in cast(list[object], p.get("tags", []))],
            reason="Good problem to try next.",
        )
        for p in unsolved[:3]
    ]


@router.post("/suggest", response_model=SuggestResponse)
async def suggest_problems(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> SuggestResponse:
    """Return Ollama-ranked problem recommendations for the authenticated learner.

    If Ollama is unreachable or returns unparseable output, falls back to
    the first 3 unsolved problems with a generic reason — never 503s.
    """
    uid = user.id

    # Re-fetch stats needed for the prompt. These are cheap scalar queries.
    total_attempted_row = await session.execute(
        text("SELECT COUNT(DISTINCT problem_id) FROM attempts WHERE user_id = :uid"),
        {"uid": uid},
    )
    total_attempted: int = total_attempted_row.scalar() or 0

    total_solved_row = await session.execute(
        text(
            """
            SELECT COUNT(DISTINCT a.problem_id)
            FROM attempts a
            JOIN run_results rr ON rr.attempt_id = a.id
            WHERE a.user_id = :uid AND rr.status = 'passed'
            """
        ),
        {"uid": uid},
    )
    total_solved: int = total_solved_row.scalar() or 0

    diff_rows = await session.execute(
        text(
            """
            SELECT p.difficulty,
                   COUNT(DISTINCT a.problem_id) AS attempted,
                   COUNT(DISTINCT CASE WHEN rr.status = 'passed' THEN a.problem_id END) AS solved
            FROM attempts a
            JOIN problems p ON p.id = a.problem_id
            LEFT JOIN run_results rr ON rr.attempt_id = a.id
            WHERE a.user_id = :uid
            GROUP BY p.difficulty
            """
        ),
        {"uid": uid},
    )
    by_difficulty: dict[str, DifficultyStats] = {
        d: DifficultyStats(attempted=0, solved=0) for d in _ALL_DIFFICULTIES
    }
    for row in diff_rows.mappings().all():
        key = str(row["difficulty"]).lower()
        if key in by_difficulty:
            by_difficulty[key] = DifficultyStats(
                attempted=int(row["attempted"]),
                solved=int(row["solved"]),
            )

    tag_rows = await session.execute(
        text(
            """
            SELECT tag
            FROM attempts a
            JOIN problems p ON p.id = a.problem_id
            JOIN LATERAL jsonb_array_elements_text(p.tags) AS tag ON true
            LEFT JOIN run_results rr ON rr.attempt_id = a.id
            WHERE a.user_id = :uid
            GROUP BY tag
            HAVING COUNT(DISTINCT a.problem_id) >= 2
            ORDER BY (
                COUNT(DISTINCT CASE WHEN rr.status = 'passed' THEN a.problem_id END)::float
                / COUNT(DISTINCT a.problem_id)
            ) ASC
            LIMIT 5
            """
        ),
        {"uid": uid},
    )
    weak_tags: list[str] = [str(r["tag"]) for r in tag_rows.mappings().all()]

    # Fetch up to 40 unsolved problems for the prompt.
    unsolved_rows = await session.execute(
        text(
            """
            SELECT p.slug, p.title, p.difficulty, p.tags
            FROM problems p
            WHERE p.id NOT IN (
                SELECT DISTINCT a.problem_id
                FROM attempts a
                JOIN run_results rr ON rr.attempt_id = a.id
                WHERE a.user_id = :uid AND rr.status = 'passed'
            )
            ORDER BY p.id
            LIMIT 40
            """
        ),
        {"uid": uid},
    )
    unsolved: list[dict[str, object]] = [
        {
            "slug": str(r["slug"]),
            "title": str(r["title"]),
            "difficulty": str(r["difficulty"]).lower(),
            "tags": list(r["tags"]) if r["tags"] else [],
        }
        for r in unsolved_rows.mappings().all()
    ]

    if not unsolved:
        logger.info("suggest: no unsolved problems for user_id=%d", uid)
        return SuggestResponse(suggestions=[])

    ollama = _get_ollama(request)
    user_prompt = _build_suggest_prompt(
        total_solved=total_solved,
        total_attempted=total_attempted,
        by_difficulty=by_difficulty,
        weak_tags=weak_tags,
        unsolved=unsolved,
    )

    suggestions: list[Suggestion] = []
    try:
        raw = await ollama.generate(user_prompt, system=_SUGGEST_SYSTEM)
        suggestions = _parse_suggestions(raw)
        logger.info(
            "suggest: Ollama returned %d suggestions for user_id=%d",
            len(suggestions),
            uid,
        )
    except OllamaError as exc:
        logger.warning("suggest: Ollama unavailable, using fallback; error=%s", exc)
    except (ValueError, json.JSONDecodeError, KeyError) as exc:
        logger.warning("suggest: failed to parse Ollama response, using fallback; error=%s", exc)

    if len(suggestions) < 1:
        suggestions = _fallback_suggestions(unsolved)

    return SuggestResponse(suggestions=suggestions)
