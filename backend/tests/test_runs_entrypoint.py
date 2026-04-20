from __future__ import annotations

# Unit tests for the entrypoint extractor used by /problems/{slug}/run. The
# end-to-end sandbox path is exercised separately under tests/test_sandbox.py
# (gated on Docker availability).
from app.api.runs import _extract_entrypoint


def test_extracts_first_top_level_function() -> None:
    src = "def two_sum(nums, target):\n    return []\n"
    assert _extract_entrypoint(src) == "two_sum"


def test_skips_classes_picks_following_function() -> None:
    src = (
        "class ListNode:\n"
        "    def __init__(self, val=0):\n"
        "        self.val = val\n"
        "\n"
        "def reverse_list(head):\n"
        "    return head\n"
    )
    assert _extract_entrypoint(src) == "reverse_list"


def test_handles_async_def() -> None:
    src = "async def solve(x):\n    return x\n"
    assert _extract_entrypoint(src) == "solve"


def test_returns_none_on_syntax_error() -> None:
    assert _extract_entrypoint("def broken(:\n") is None


def test_returns_none_when_no_function() -> None:
    assert _extract_entrypoint("x = 1\n") is None
