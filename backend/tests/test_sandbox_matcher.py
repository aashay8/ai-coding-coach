from __future__ import annotations

# Unit tests for the sandbox runner's match policy. The harness itself runs
# inside Docker, but the matcher is pure Python with no I/O — we import
# sandbox/runner.py as a module here so we can exercise every strategy
# without building the image.
import importlib.util
import sys
from pathlib import Path

import pytest

_HARNESS_PATH = Path(__file__).resolve().parent.parent / "sandbox" / "runner.py"


def _load_harness():
    """Load backend/sandbox/runner.py as a module by path.

    It isn't a package (no __init__.py next to it — the sandbox image copies
    the file in directly), so a normal import won't find it.
    """
    spec = importlib.util.spec_from_file_location("_codecoach_sandbox_runner", _HARNESS_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


harness = _load_harness()


# ─── _normalize_for_compare ─────────────────────────────────────────────────


def test_normalize_tuple_to_list() -> None:
    assert harness._normalize_for_compare((0, 1)) == [0, 1]


def test_normalize_nested_tuples() -> None:
    assert harness._normalize_for_compare(((1, 2), (3, 4))) == [[1, 2], [3, 4]]


def test_normalize_set_sorted() -> None:
    # Sorted by JSON repr so order is deterministic.
    assert harness._normalize_for_compare({3, 1, 2}) == [1, 2, 3]


def test_normalize_mixed_type_set_does_not_raise() -> None:
    out = harness._normalize_for_compare({1, "a"})
    assert sorted(out, key=str) == sorted([1, "a"], key=str)


def test_normalize_dict_values_recursed() -> None:
    assert harness._normalize_for_compare({"a": (1, 2)}) == {"a": [1, 2]}


# ─── exact strategy ─────────────────────────────────────────────────────────


def test_exact_tuple_equals_list() -> None:
    # This is THE bug that triggered the whole rewrite: tuple output vs list
    # expected now matches.
    assert harness._match((0, 1), [0, 1], "exact") is True


def test_exact_int_equals_float_tolerance() -> None:
    # 0.1 + 0.2 is the canonical float-gotcha. Exact tolerance accepts it.
    assert harness._match(0.1 + 0.2, 0.3, "exact") is True


def test_exact_nan_equal() -> None:
    assert harness._match(float("nan"), float("nan"), "exact") is True


def test_exact_bool_vs_int_rejected() -> None:
    # In Python `True == 1`; the matcher treats bool as a distinct type
    # because returning True when 1 was expected is almost always a bug.
    assert harness._match(True, 1, "exact") is False
    assert harness._match(1, True, "exact") is False


def test_exact_nested_lists() -> None:
    assert harness._match([[1, 2], [3, 4]], [[1, 2], [3, 4]], "exact") is True
    assert harness._match([[1, 2], [3, 4]], [[1, 2], [4, 3]], "exact") is False


def test_exact_dict() -> None:
    assert harness._match({"a": 1, "b": 2}, {"b": 2, "a": 1}, "exact") is True
    assert harness._match({"a": 1}, {"a": 1, "b": 2}, "exact") is False


def test_exact_list_length_mismatch() -> None:
    assert harness._match([1, 2], [1, 2, 3], "exact") is False


def test_exact_reverse_linked_list_order_matters() -> None:
    # Order-sensitive problems must still fail on wrong order.
    assert harness._match([1, 2, 3], [3, 2, 1], "exact") is False


# ─── unordered strategy ─────────────────────────────────────────────────────


def test_unordered_two_sum_either_order() -> None:
    # The whole reason this strategy exists — LeetCode's two-sum allows
    # returning the indices in any order.
    assert harness._match([1, 0], [0, 1], "unordered") is True
    assert harness._match((1, 0), [0, 1], "unordered") is True


def test_unordered_rejects_duplicates_mismatch() -> None:
    # Multiset — [1, 1, 2] != [1, 2, 2].
    assert harness._match([1, 1, 2], [1, 2, 2], "unordered") is False


def test_unordered_non_list_fails() -> None:
    assert harness._match(42, [42], "unordered") is False


def test_unordered_with_nested_structures() -> None:
    # Pairs in any order, but each pair's internal order must match exactly
    # — unordered only sorts the top level.
    assert harness._match([[1, 2], [3, 4]], [[3, 4], [1, 2]], "unordered") is True
    assert harness._match([[1, 2], [3, 4]], [[2, 1], [3, 4]], "unordered") is False


# ─── set strategy ──────────────────────────────────────────────────────────


def test_set_collapses_duplicates() -> None:
    assert harness._match([1, 1, 2], [1, 2], "set") is True


def test_set_unhashable_falls_back_to_false() -> None:
    # Seed authors should pick "unordered" for nested structures.
    assert harness._match([[1, 2]], [[1, 2]], "set") is False


# ─── approx strategy ───────────────────────────────────────────────────────


def test_approx_tolerates_larger_float_drift() -> None:
    # Exact's 1e-9 would reject this; approx's 1e-6 accepts.
    assert harness._match(1.000001, 1.0, "approx") is True
    assert harness._match(1.000001, 1.0, "exact") is False


# ─── unknown strategy ─────────────────────────────────────────────────────


def test_unknown_strategy_fails_loud() -> None:
    assert harness._match([1], [1], "bogus") is False


# ─── smoke test of _run_one against a real local function ─────────────────


def test_run_one_passes_with_tuple_return_under_unordered(monkeypatch: pytest.MonkeyPatch) -> None:
    # Simulate a learner who returns a tuple in the wrong order for two-sum.
    # Under unordered match, it should still pass.
    def solution(nums: list[int], target: int) -> tuple[int, int]:
        # Deliberately reversed relative to the seed's expected [0, 1].
        return (1, 0)

    result = harness._run_one(
        solution,
        {"nums": [2, 7, 11, 15], "target": 9},
        [0, 1],
        per_test_seconds=2,
        match_strategy="unordered",
    )
    assert result["passed"] is True
    assert result["status"] == "passed"


def test_run_one_fails_on_wrong_answer() -> None:
    def solution(nums: list[int], target: int) -> list[int]:
        return [9, 9]

    result = harness._run_one(
        solution,
        {"nums": [2, 7, 11, 15], "target": 9},
        [0, 1],
        per_test_seconds=2,
        match_strategy="exact",
    )
    assert result["passed"] is False
    assert result["status"] == "failed"
