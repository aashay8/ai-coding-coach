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
    passed = (not timed_out) and (error is None) and (output == expected)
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
        )
        for tc in test_cases
    ]
    overall = "passed" if results and all(r["passed"] for r in results) else "failed"
    _emit({"status": overall, "results": results})
    return 0


if __name__ == "__main__":
    sys.exit(main())
