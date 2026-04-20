"""Sandbox harness — runs INSIDE the Docker container, never on the host.

Contract with the host (backend/app/services/sandbox_runner.py):
  * /work/user_code.py  — the learner's source, mounted read-only
  * /work/runner.json   — {"entrypoint": "func_name", "test_cases": [...],
                           "per_test_seconds": 5}
  * stdout              — a single JSON object describing the outcome of every
                          test case. The host parses this; nothing else on
                          stdout is contractual.

This file is baked into the image (see python.Dockerfile). The container is
launched with --network none, --read-only, dropped capabilities, etc. — see
docs/security.md for the full hardening list. The host enforces a wall-clock
cap on the *whole* container; the per-test SIGALRM below is a finer-grained
guard so a single bad test case doesn't burn the whole budget.
"""

from __future__ import annotations

import importlib.util
import io
import json
import math
import signal
import sys
import time
import traceback
import types
from collections.abc import Callable
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any

WORK_DIR = Path("/work")
USER_CODE_PATH = WORK_DIR / "user_code.py"
CONFIG_PATH = WORK_DIR / "runner.json"
DEFAULT_PER_TEST_SECONDS = 5


class _PerTestTimeoutError(Exception):
    """Raised by the SIGALRM handler to abort a single test case."""


def _alarm_handler(_signum: int, _frame: types.FrameType | None) -> None:
    raise _PerTestTimeoutError


# ─────────────────────────────────────────────────────────────────────────────
# Matching
# ─────────────────────────────────────────────────────────────────────────────
#
# Judging a coding-problem submission is not plain `==`:
#   * Tuples and lists should be treated as the same shape — `(0, 1) != [0, 1]`
#     in Python but both serialize to `[0, 1]` as JSON, so a learner who
#     returns a tuple sees the UI show "output matches expected" yet fails.
#   * Sets, frozensets and dict_keys/values are iterable-equivalents of lists;
#     users reach for them for the right reasons (dedupe, membership) and the
#     judge shouldn't punish it.
#   * Float equality needs tolerance. `0.1 + 0.2 != 0.3` literally. NaN != NaN
#     in Python but "both NaN" is usually the intended match.
#   * Some problems allow multiple correct answers (e.g. two-sum — the problem
#     statement says "you may return the answer in any order"). Those need a
#     per-test `match` strategy, not a universal rule.
#
# We split the logic into two layers:
#   1. `_normalize_for_compare` — shape coercion that never changes semantics:
#      tuple→list, set→sorted list, dict values recursed. Applied to BOTH
#      sides before anything else looks at them.
#   2. `_match(actual, expected, strategy)` — the policy layer. Strategies:
#        - "exact"     (default) deep equality with float tolerance + NaN-equal.
#        - "approx"    exact, but with looser float tolerances.
#        - "unordered" top-level list compared as a multiset (order ignored).
#        - "set"       top-level list compared as a set (dupes collapsed).
#      Unknown strategies fail the test loudly so seed-data bugs surface.
#
# Test cases carry an optional `"match"` key; default is `"exact"`.

# Tolerances used inside `_deep_equal`. "approx" substitutes looser values at
# the call site. 1e-9 / 1e-12 matches `math.isclose`'s Python defaults.
_EXACT_REL_TOL = 1e-9
_EXACT_ABS_TOL = 1e-12
_APPROX_REL_TOL = 1e-6
_APPROX_ABS_TOL = 1e-9


def _normalize_for_compare(value: Any) -> Any:
    """Coerce tuples/sets/frozensets → sorted lists, recurse into containers.

    Shape-only normalization — does not make `1` equal `"1"` or round floats.
    Sorts set/frozenset contents so comparison is deterministic; members must
    be sortable (fine for the primitives our test cases use).
    """
    if isinstance(value, list | tuple):
        return [_normalize_for_compare(v) for v in value]
    if isinstance(value, set | frozenset):
        # Sort by JSON repr so we can order mixed-type members (e.g. {1, "a"})
        # without a TypeError.
        normalized = [_normalize_for_compare(v) for v in value]
        return sorted(normalized, key=lambda x: json.dumps(x, sort_keys=True, default=str))
    if isinstance(value, dict):
        return {k: _normalize_for_compare(v) for k, v in value.items()}
    return value


def _deep_equal(a: Any, b: Any, *, rel_tol: float, abs_tol: float) -> bool:  # noqa: PLR0911
    """Deep equality with float tolerance and NaN-equal semantics.

    Assumes `a` and `b` have already been run through `_normalize_for_compare`.
    `bool` is intentionally treated as distinct from `int` here — in Python
    `True == 1` is True, but for a judge, returning `True` when `1` was
    expected is almost always a bug in the user's code worth surfacing.
    """
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b

    if isinstance(a, float) or isinstance(b, float):
        try:
            af = float(a)
            bf = float(b)
        except (TypeError, ValueError):
            return False
        if math.isnan(af) and math.isnan(bf):
            return True
        return math.isclose(af, bf, rel_tol=rel_tol, abs_tol=abs_tol)

    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False
        return all(
            _deep_equal(x, y, rel_tol=rel_tol, abs_tol=abs_tol) for x, y in zip(a, b, strict=False)
        )

    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            return False
        return all(_deep_equal(a[k], b[k], rel_tol=rel_tol, abs_tol=abs_tol) for k in a)

    return a == b


def _sort_key(x: Any) -> str:
    """Stable ordering key for heterogeneous lists (used by "unordered")."""
    return json.dumps(x, sort_keys=True, default=str)


def _match(actual: Any, expected: Any, strategy: str) -> bool:  # noqa: PLR0911
    """Apply `strategy` to normalized `actual`/`expected`. Unknown → False."""
    a = _normalize_for_compare(actual)
    e = _normalize_for_compare(expected)

    if strategy == "exact":
        return _deep_equal(a, e, rel_tol=_EXACT_REL_TOL, abs_tol=_EXACT_ABS_TOL)

    if strategy == "approx":
        return _deep_equal(a, e, rel_tol=_APPROX_REL_TOL, abs_tol=_APPROX_ABS_TOL)

    if strategy == "unordered":
        # Top-level list compared as a multiset. Nested structures inside the
        # elements still use exact deep-equality after sorting.
        if not (isinstance(a, list) and isinstance(e, list)):
            return False
        if len(a) != len(e):
            return False
        return _deep_equal(
            sorted(a, key=_sort_key),
            sorted(e, key=_sort_key),
            rel_tol=_EXACT_REL_TOL,
            abs_tol=_EXACT_ABS_TOL,
        )

    if strategy == "set":
        # Top-level collapse-to-set comparison (duplicates ignored). Elements
        # must be hashable after normalization; if not, fall back to False —
        # the seed data should pick "unordered" instead.
        if not (isinstance(a, list) and isinstance(e, list)):
            return False
        try:
            return set(a) == set(e)
        except TypeError:
            return False

    # Unknown strategy — surface loudly by failing the case. A comment in the
    # error field would be nicer but the caller owns the result shape.
    return False


def _load_user_module() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location("user_code", USER_CODE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load user code")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_one(
    func: Callable[..., Any],
    kwargs: dict[str, Any],
    expected: Any,
    per_test_seconds: int,
    match_strategy: str,
) -> dict[str, Any]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    signal.signal(signal.SIGALRM, _alarm_handler)
    signal.alarm(per_test_seconds)
    started = time.perf_counter()
    output: Any = None
    error: str | None = None
    status = "passed"
    timed_out = False
    try:
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            output = func(**kwargs)
    except _PerTestTimeoutError:
        timed_out = True
        status = "timeout"
        error = f"exceeded {per_test_seconds}s per-test wall-clock cap"
    except Exception:
        status = "error"
        error = traceback.format_exc(limit=10)
    finally:
        signal.alarm(0)
    duration_ms = int((time.perf_counter() - started) * 1000)
    passed = (not timed_out) and (error is None) and _match(output, expected, match_strategy)
    if status == "passed" and not passed:
        status = "failed"
    return {
        "status": status,
        "passed": passed,
        "expected": expected,
        "output": output if not timed_out and error is None else None,
        "stdout": stdout_buf.getvalue(),
        "stderr": stderr_buf.getvalue(),
        "duration_ms": duration_ms,
        "error": error,
    }


def _emit(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, default=str))
    sys.stdout.write("\n")
    sys.stdout.flush()


def main() -> int:
    try:
        config = json.loads(CONFIG_PATH.read_text())
    except Exception as e:
        _emit({"status": "harness_error", "error": f"could not read config: {e!s}", "results": []})
        return 0

    entrypoint = str(config.get("entrypoint", ""))
    test_cases = list(config.get("test_cases", []))
    per_test_seconds = int(config.get("per_test_seconds", DEFAULT_PER_TEST_SECONDS))

    try:
        module = _load_user_module()
    except Exception:
        _emit(
            {
                "status": "import_error",
                "error": traceback.format_exc(limit=10),
                "results": [],
            }
        )
        return 0

    func = getattr(module, entrypoint, None)
    if not callable(func):
        _emit(
            {
                "status": "missing_entrypoint",
                "error": f"function {entrypoint!r} not found in submission",
                "results": [],
            }
        )
        return 0

    results = [
        _run_one(
            func,
            dict(tc.get("input", {})),
            tc.get("expected"),
            per_test_seconds,
            # Default to "exact" when the test case doesn't specify; keeps
            # existing seed data working without a schema migration.
            str(tc.get("match", "exact")),
        )
        for tc in test_cases
    ]
    overall = "passed" if results and all(r["passed"] for r in results) else "failed"
    _emit({"status": overall, "results": results})
    return 0


if __name__ == "__main__":
    sys.exit(main())
