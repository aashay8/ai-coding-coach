from __future__ import annotations

# A handful of interview-classic problems used to bootstrap a fresh database.
# The seed is idempotent: running it twice upserts by slug rather than
# inserting duplicates. Test cases are intentionally minimal and shaped as
# {"input": ..., "expected": ...} — the sandbox runner (M4) will refine the
# schema, but getting *something* persisted lets the frontend (M5) render
# problems end-to-end.
from typing import TypedDict

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.problem import Difficulty
from app.repos.problem import ProblemRepo


class SeedProblem(TypedDict):
    slug: str
    title: str
    difficulty: Difficulty
    description: str
    tags: list[str]
    starter_code: dict[str, str]
    test_cases: list[dict[str, object]]


SEED_PROBLEMS: list[SeedProblem] = [
    {
        "slug": "two-sum",
        "title": "Two Sum",
        "difficulty": Difficulty.easy,
        "description": (
            "Given an array of integers `nums` and an integer `target`, "
            "return the indices of the two numbers such that they add up to `target`.\n\n"
            "You may assume that each input would have exactly one solution, "
            "and you may not use the same element twice."
        ),
        "tags": ["array", "hashmap"],
        "starter_code": {
            "python": (
                "def two_sum(nums: list[int], target: int) -> list[int]:\n"
                "    # your code here\n"
                "    ...\n"
            ),
        },
        "test_cases": [
            {"input": {"nums": [2, 7, 11, 15], "target": 9}, "expected": [0, 1]},
            {"input": {"nums": [3, 2, 4], "target": 6}, "expected": [1, 2]},
            {"input": {"nums": [3, 3], "target": 6}, "expected": [0, 1]},
        ],
    },
    {
        "slug": "valid-parentheses",
        "title": "Valid Parentheses",
        "difficulty": Difficulty.easy,
        "description": (
            "Given a string `s` containing just the characters `()[]{}`, determine "
            "if the input string is valid. An input string is valid if brackets "
            "are closed in the correct order and every opening bracket has a "
            "corresponding closing bracket of the same type."
        ),
        "tags": ["string", "stack"],
        "starter_code": {
            "python": ("def is_valid(s: str) -> bool:\n" "    # your code here\n" "    ...\n"),
        },
        "test_cases": [
            {"input": {"s": "()"}, "expected": True},
            {"input": {"s": "()[]{}"}, "expected": True},
            {"input": {"s": "(]"}, "expected": False},
            {"input": {"s": "([)]"}, "expected": False},
        ],
    },
    {
        "slug": "reverse-linked-list",
        "title": "Reverse Linked List",
        "difficulty": Difficulty.easy,
        "description": (
            "Given the head of a singly linked list, reverse the list and return "
            "the reversed list's head. Solve it both iteratively and recursively."
        ),
        "tags": ["linked-list", "recursion"],
        "starter_code": {
            "python": (
                "class ListNode:\n"
                "    def __init__(self, val: int = 0, next: 'ListNode | None' = None) -> None:\n"
                "        self.val = val\n"
                "        self.next = next\n\n"
                "def reverse_list(head: ListNode | None) -> ListNode | None:\n"
                "    # your code here\n"
                "    ...\n"
            ),
        },
        "test_cases": [
            {"input": {"head": [1, 2, 3, 4, 5]}, "expected": [5, 4, 3, 2, 1]},
            {"input": {"head": [1, 2]}, "expected": [2, 1]},
            {"input": {"head": []}, "expected": []},
        ],
    },
    {
        "slug": "longest-substring-without-repeating-characters",
        "title": "Longest Substring Without Repeating Characters",
        "difficulty": Difficulty.medium,
        "description": (
            "Given a string `s`, find the length of the longest substring "
            "without repeating characters."
        ),
        "tags": ["string", "sliding-window", "hashmap"],
        "starter_code": {
            "python": (
                "def length_of_longest_substring(s: str) -> int:\n"
                "    # your code here\n"
                "    ...\n"
            ),
        },
        "test_cases": [
            {"input": {"s": "abcabcbb"}, "expected": 3},
            {"input": {"s": "bbbbb"}, "expected": 1},
            {"input": {"s": "pwwkew"}, "expected": 3},
            {"input": {"s": ""}, "expected": 0},
        ],
    },
    {
        "slug": "number-of-islands",
        "title": "Number of Islands",
        "difficulty": Difficulty.medium,
        "description": (
            "Given an `m x n` 2D binary grid where `'1'` represents land and "
            "`'0'` represents water, return the number of islands. An island "
            "is surrounded by water and formed by connecting adjacent lands "
            "horizontally or vertically."
        ),
        "tags": ["graph", "bfs", "dfs", "grid"],
        "starter_code": {
            "python": (
                "def num_islands(grid: list[list[str]]) -> int:\n"
                "    # your code here\n"
                "    ...\n"
            ),
        },
        "test_cases": [
            {
                "input": {
                    "grid": [
                        ["1", "1", "1", "1", "0"],
                        ["1", "1", "0", "1", "0"],
                        ["1", "1", "0", "0", "0"],
                        ["0", "0", "0", "0", "0"],
                    ]
                },
                "expected": 1,
            },
            {
                "input": {
                    "grid": [
                        ["1", "1", "0", "0", "0"],
                        ["1", "1", "0", "0", "0"],
                        ["0", "0", "1", "0", "0"],
                        ["0", "0", "0", "1", "1"],
                    ]
                },
                "expected": 3,
            },
        ],
    },
    {
        "slug": "climbing-stairs",
        "title": "Climbing Stairs",
        "difficulty": Difficulty.easy,
        "description": (
            "You are climbing a staircase that takes `n` steps to reach the top. "
            "Each time you can climb either 1 or 2 steps. In how many distinct "
            "ways can you climb to the top?"
        ),
        "tags": ["dp", "math"],
        "starter_code": {
            "python": ("def climb_stairs(n: int) -> int:\n" "    # your code here\n" "    ...\n"),
        },
        "test_cases": [
            {"input": {"n": 2}, "expected": 2},
            {"input": {"n": 3}, "expected": 3},
            {"input": {"n": 5}, "expected": 8},
        ],
    },
]


async def seed_problems(session: AsyncSession) -> int:
    """Upsert the canonical starter problem set. Returns the number of rows touched."""
    repo = ProblemRepo(session)
    count = 0
    for row in SEED_PROBLEMS:
        await repo.upsert_by_slug(
            slug=row["slug"],
            title=row["title"],
            difficulty=row["difficulty"],
            description=row["description"],
            tags=row["tags"],
            starter_code=row["starter_code"],
            test_cases=row["test_cases"],
        )
        count += 1
    return count
