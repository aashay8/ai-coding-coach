from __future__ import annotations

# Run a learner's submission against the hidden test cases of a problem,
# persist an Attempt + RunResult row, and return per-test results.
# Persistence failures are non-fatal: logged and swallowed so a DB hiccup
# never breaks code execution for the learner.
import ast
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_settings_dep
from app.core.config import Settings
from app.db.models.user import User
from app.db.session import get_db
from app.repos.attempt import AttemptRepo, RunResultRepo
from app.repos.problem import ProblemRepo
from app.schemas.run import Language, RunRequest, RunResponse, RunStatus
from app.services.sandbox_runner import SandboxRunner

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/problems", tags=["runs"])


def _extract_entrypoint(starter_code: str) -> str | None:
    """Return the name of the first top-level function defined in `starter_code`.

    Used so the runner knows which symbol to call without us hard-coding a
    naming convention or threading an extra column through the Problem model.
    Mismatches between slug and function name (`valid-parentheses` →
    `is_valid`) are common, so slug-based derivation isn't reliable.
    """
    try:
        tree = ast.parse(starter_code)
    except SyntaxError:
        return None
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            return node.name
    return None


def get_sandbox_runner(
    settings: Annotated[Settings, Depends(get_settings_dep)],
    request: Request,
) -> SandboxRunner:
    # Cache one runner per app — instantiating docker.from_env() is cheap but
    # not free, and there's no per-request state worth re-creating.
    runner = getattr(request.app.state, "sandbox_runner", None)
    if runner is None:
        runner = SandboxRunner(settings)
        request.app.state.sandbox_runner = runner
    return runner


@router.post("/{slug}/run", response_model=RunResponse)
async def run_submission(
    slug: str,
    payload: RunRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
    runner: Annotated[SandboxRunner, Depends(get_sandbox_runner)],
    _user: Annotated[User, Depends(get_current_user)],
) -> RunResponse:
    if payload.language is not Language.python:
        # Schema currently only allows python, but be explicit so the day we
        # add another language we don't silently route it to the python image.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"language {payload.language.value!r} is not supported yet",
        )

    problem = await ProblemRepo(session).get_by_slug(slug)
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found")

    starter = problem.starter_code.get("python", "")
    entrypoint = _extract_entrypoint(starter)
    if not entrypoint:
        # Authoring bug, not a learner bug — log so it's visible.
        logger.error("problem %s has no extractable python entrypoint", slug)
        return RunResponse(
            status=RunStatus.harness_error,
            message="problem starter code has no detectable python function to call",
        )

    result = await runner.run_python(
        user_code=payload.code,
        entrypoint=entrypoint,
        test_cases=problem.test_cases,
    )

    # Persist attempt + run result as a side effect. The try/except means a DB
    # hiccup never surfaces as a 500 to the learner — code execution is the
    # critical path; persistence is observability infrastructure.
    try:
        attempt = await AttemptRepo(session).create(
            user_id=_user.id,
            problem_id=problem.id,
            code=payload.code,
            language=payload.language.value,
        )
        await RunResultRepo(session).create(attempt_id=attempt.id, run_response=result)
        await session.commit()
    except Exception:
        logger.exception("failed to persist run result (non-fatal)")

    return result
