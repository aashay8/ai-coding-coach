from __future__ import annotations

# Public-facing schemas for the run-code endpoint. The wire shape is intentionally
# flat so the frontend can render results without deep destructuring.
import enum
from typing import Any

from pydantic import BaseModel, Field


class Language(str, enum.Enum):
    """Languages the sandbox image currently supports. Python only for now;
    add a new entry when a corresponding Dockerfile lands under backend/sandbox."""

    python = "python"


class RunStatus(str, enum.Enum):
    """Outcome of a whole submission. `passed` and `failed` are per-test-case
    aggregates; everything else means we never produced a useful per-test
    table (validator rejected the source, container blew up, harness crashed,
    etc.). The frontend should render `message` when status is not in
    {passed, failed}."""

    passed = "passed"
    failed = "failed"
    rejected = "rejected"  # validator said no
    import_error = "import_error"  # user code failed at import
    missing_entrypoint = "missing_entrypoint"
    overall_timeout = "overall_timeout"  # host wall-clock killed the container
    harness_error = "harness_error"  # we couldn't parse the runner's output


class TestResultStatus(str, enum.Enum):
    passed = "passed"
    failed = "failed"
    error = "error"  # user code raised
    timeout = "timeout"  # per-test SIGALRM fired


class TestResult(BaseModel):
    """Result for one test case. `expected`/`output` are typed as Any because
    problems vary (ints, lists, strings, …) and re-serializing through Pydantic
    is more friction than payoff at this stage."""

    status: TestResultStatus
    passed: bool
    expected: Any = None
    output: Any = None
    stdout: str = ""
    stderr: str = ""
    duration_ms: int = 0
    error: str | None = None


class RunRequest(BaseModel):
    language: Language = Language.python
    code: str = Field(min_length=1, max_length=64 * 1024)


class RunResponse(BaseModel):
    status: RunStatus
    results: list[TestResult] = Field(default_factory=list)
    # Human-readable message for non-{passed,failed} statuses. Always safe to
    # render as text; never contains untrusted HTML or shell metacharacters
    # because it's either a validator reason or a python traceback.
    message: str | None = None
    # Total wall-clock time the host spent on this submission, including image
    # pull-on-first-run and container startup overhead. Useful for debugging,
    # not for grading.
    total_duration_ms: int = 0
