from __future__ import annotations

# Canonical starter problem set. Seed is idempotent (upsert-by-slug) so
# re-running just refreshes the rows in place. Descriptions mirror the
# LeetCode problem pages (fetched via the leetcode MCP server) rewritten
# as markdown with Problem / ## Examples / ## Constraints sections.
# Test cases use the LeetCode example inputs plus a handful of
# hand-authored edge cases (empty input, single element, small boundary
# smoke tests). We deliberately do NOT pull LeetCode's hidden official
# tests — they're not exposed via the public API.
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


TWO_SUM_DESCRIPTION = """\
Given an array of integers `nums` and an integer `target`, return *indices of the two numbers such that they add up to `target`*.

You may assume that each input would have **exactly one solution**, and you may not use the same element twice.

You can return the answer in any order.

## Examples

**Example 1**

- Input: `nums = [2, 7, 11, 15], target = 9`
- Output: `[0, 1]`
- Explanation: Because `nums[0] + nums[1] == 9`, we return `[0, 1]`.

**Example 2**

- Input: `nums = [3, 2, 4], target = 6`
- Output: `[1, 2]`

**Example 3**

- Input: `nums = [3, 3], target = 6`
- Output: `[0, 1]`

## Constraints

- `2 <= len(nums) <= 10^4`
- `-10^9 <= nums[i] <= 10^9`
- `-10^9 <= target <= 10^9`
- Exactly one valid answer exists.
- Return the pair of indices in ascending order so the grader can match.
"""

VALID_PARENTHESES_DESCRIPTION = """\
Given a string `s` containing just the characters `'('`, `')'`, `'{'`, `'}'`, `'['` and `']'`, determine if the input string is valid.

An input string is valid if:

1. Open brackets must be closed by the same type of brackets.
2. Open brackets must be closed in the correct order.
3. Every close bracket has a corresponding open bracket of the same type.

## Examples

**Example 1**

- Input: `s = "()"`
- Output: `True`

**Example 2**

- Input: `s = "()[]{}"`
- Output: `True`

**Example 3**

- Input: `s = "(]"`
- Output: `False`
- Explanation: `'('` is never closed by a matching `')'`.

**Example 4**

- Input: `s = "([])"`
- Output: `True`

**Example 5**

- Input: `s = "([)]"`
- Output: `False`
- Explanation: Brackets close in the wrong order.

## Constraints

- `1 <= len(s) <= 10^4`
- `s` consists of parentheses only: `()[]{}`.
"""

REVERSE_LINKED_LIST_DESCRIPTION = """\
Given the `head` of a singly linked list, reverse the list and return the reversed list.

For this exercise the grader passes the list as a plain Python `list[int]`
and expects a `list[int]` back in reversed order. Internally you may build a
`ListNode` chain, walk indices, or reverse the list directly — whichever
makes your solution clearest.

## Examples

**Example 1**

- Input: `head = [1, 2, 3, 4, 5]`
- Output: `[5, 4, 3, 2, 1]`

**Example 2**

- Input: `head = [1, 2]`
- Output: `[2, 1]`

**Example 3**

- Input: `head = []`
- Output: `[]`

## Constraints

- The number of nodes in the list is in the range `[0, 5000]`.
- `-5000 <= node value <= 5000`.

**Follow-up:** can you implement both an iterative and a recursive solution?
"""

LONGEST_SUBSTRING_DESCRIPTION = """\
Given a string `s`, find the length of the **longest substring** without duplicate characters.

A substring is a contiguous, non-empty slice of the string.

## Examples

**Example 1**

- Input: `s = "abcabcbb"`
- Output: `3`
- Explanation: The answer is `"abc"` with length 3.

**Example 2**

- Input: `s = "bbbbb"`
- Output: `1`
- Explanation: The answer is `"b"` with length 1.

**Example 3**

- Input: `s = "pwwkew"`
- Output: `3`
- Explanation: The answer is `"wke"` with length 3. `"pwke"` is a subsequence, not a substring.

## Constraints

- `0 <= len(s) <= 5 * 10^4`
- `s` consists of English letters, digits, symbols, and spaces.
"""

NUMBER_OF_ISLANDS_DESCRIPTION = """\
Given an `m x n` 2D binary grid `grid` which represents a map of `'1'`s (land) and `'0'`s (water), return **the number of islands**.

An **island** is surrounded by water and is formed by connecting adjacent lands horizontally or vertically. You may assume all four edges of the grid are surrounded by water.

## Examples

**Example 1**

- Input:
  ```
  grid = [
    ["1","1","1","1","0"],
    ["1","1","0","1","0"],
    ["1","1","0","0","0"],
    ["0","0","0","0","0"]
  ]
  ```
- Output: `1`

**Example 2**

- Input:
  ```
  grid = [
    ["1","1","0","0","0"],
    ["1","1","0","0","0"],
    ["0","0","1","0","0"],
    ["0","0","0","1","1"]
  ]
  ```
- Output: `3`

## Constraints

- `m == len(grid)`
- `n == len(grid[0])`
- `1 <= m, n <= 300`
- `grid[i][j]` is `'0'` or `'1'`.
"""

CLIMBING_STAIRS_DESCRIPTION = """\
You are climbing a staircase. It takes `n` steps to reach the top.

Each time you can climb either `1` or `2` steps. In how many distinct ways can you climb to the top?

## Examples

**Example 1**

- Input: `n = 2`
- Output: `2`
- Explanation: Two ways — `1 + 1` or `2`.

**Example 2**

- Input: `n = 3`
- Output: `3`
- Explanation: Three ways — `1 + 1 + 1`, `1 + 2`, or `2 + 1`.

## Constraints

- `1 <= n <= 45`
"""


SEED_PROBLEMS: list[SeedProblem] = [
    {
        "slug": "two-sum",
        "title": "Two Sum",
        "difficulty": Difficulty.easy,
        "description": TWO_SUM_DESCRIPTION,
        "tags": ["array", "hash-table"],
        "starter_code": {
            "python": (
                "def two_sum(nums: list[int], target: int) -> list[int]:\n"
                "    # your code here\n"
                "    ...\n"
            ),
        },
        # Two-Sum explicitly says "you may return the answer in any order", so
        # `[1, 0]` is as valid as `[0, 1]`. Every case uses match="unordered"
        # to compare the returned indices as a multiset.
        "test_cases": [
            # LeetCode examples 1-3.
            {
                "input": {"nums": [2, 7, 11, 15], "target": 9},
                "expected": [0, 1],
                "match": "unordered",
            },
            {"input": {"nums": [3, 2, 4], "target": 6}, "expected": [1, 2], "match": "unordered"},
            {"input": {"nums": [3, 3], "target": 6}, "expected": [0, 1], "match": "unordered"},
            # Minimum-length input (constraint boundary).
            {"input": {"nums": [1, 2], "target": 3}, "expected": [0, 1], "match": "unordered"},
            # Negatives + zero pairing.
            {
                "input": {"nums": [-3, 4, 3, 90], "target": 0},
                "expected": [0, 2],
                "match": "unordered",
            },
            # Duplicate zeros.
            {
                "input": {"nums": [0, 4, 3, 0], "target": 0},
                "expected": [0, 3],
                "match": "unordered",
            },
        ],
    },
    {
        "slug": "valid-parentheses",
        "title": "Valid Parentheses",
        "difficulty": Difficulty.easy,
        "description": VALID_PARENTHESES_DESCRIPTION,
        "tags": ["string", "stack"],
        "starter_code": {
            "python": ("def is_valid(s: str) -> bool:\n    # your code here\n    ...\n"),
        },
        "test_cases": [
            # LeetCode examples 1-5.
            {"input": {"s": "()"}, "expected": True},
            {"input": {"s": "()[]{}"}, "expected": True},
            {"input": {"s": "(]"}, "expected": False},
            {"input": {"s": "([])"}, "expected": True},
            {"input": {"s": "([)]"}, "expected": False},
            # Single-char edge cases (constraint boundary len==1).
            {"input": {"s": "("}, "expected": False},
            {"input": {"s": "]"}, "expected": False},
            # Deeply nested, all three bracket types.
            {"input": {"s": "{[()]}"}, "expected": True},
        ],
    },
    {
        "slug": "reverse-linked-list",
        "title": "Reverse Linked List",
        "difficulty": Difficulty.easy,
        "description": REVERSE_LINKED_LIST_DESCRIPTION,
        "tags": ["linked-list", "recursion"],
        "starter_code": {
            "python": (
                "def reverse_list(head: list[int]) -> list[int]:\n"
                "    # `head` is the list of node values in original order.\n"
                "    # Return the values reversed.\n"
                "    ...\n"
            ),
        },
        "test_cases": [
            # LeetCode examples 1-3.
            {"input": {"head": [1, 2, 3, 4, 5]}, "expected": [5, 4, 3, 2, 1]},
            {"input": {"head": [1, 2]}, "expected": [2, 1]},
            {"input": {"head": []}, "expected": []},
            # Single element — boundary of [0, 5000] nodes range.
            {"input": {"head": [7]}, "expected": [7]},
            # Negative values (constraint allows -5000..5000).
            {"input": {"head": [-5, 0, 5]}, "expected": [5, 0, -5]},
        ],
    },
    {
        "slug": "longest-substring-without-repeating-characters",
        "title": "Longest Substring Without Repeating Characters",
        "difficulty": Difficulty.medium,
        "description": LONGEST_SUBSTRING_DESCRIPTION,
        "tags": ["hash-table", "string", "sliding-window"],
        "starter_code": {
            "python": (
                "def length_of_longest_substring(s: str) -> int:\n"
                "    # your code here\n"
                "    ...\n"
            ),
        },
        "test_cases": [
            # LeetCode examples 1-3.
            {"input": {"s": "abcabcbb"}, "expected": 3},
            {"input": {"s": "bbbbb"}, "expected": 1},
            {"input": {"s": "pwwkew"}, "expected": 3},
            # Empty string (constraint lower bound).
            {"input": {"s": ""}, "expected": 0},
            # Single char.
            {"input": {"s": "a"}, "expected": 1},
            # Spaces and symbols count as characters.
            {"input": {"s": " "}, "expected": 1},
            # Classic off-by-one case ("dvdf" → "vdf").
            {"input": {"s": "dvdf"}, "expected": 3},
        ],
    },
    {
        "slug": "number-of-islands",
        "title": "Number of Islands",
        "difficulty": Difficulty.medium,
        "description": NUMBER_OF_ISLANDS_DESCRIPTION,
        "tags": ["array", "depth-first-search", "breadth-first-search", "union-find", "matrix"],
        "starter_code": {
            "python": (
                "def num_islands(grid: list[list[str]]) -> int:\n"
                "    # your code here\n"
                "    ...\n"
            ),
        },
        "test_cases": [
            # LeetCode example 1.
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
            # LeetCode example 2.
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
            # 1x1 land — smallest possible island.
            {"input": {"grid": [["1"]]}, "expected": 1},
            # 1x1 water — constraint says m,n >= 1 but zero islands.
            {"input": {"grid": [["0"]]}, "expected": 0},
            # Diagonals don't connect — classic trap.
            {
                "input": {
                    "grid": [
                        ["1", "0", "1"],
                        ["0", "1", "0"],
                        ["1", "0", "1"],
                    ]
                },
                "expected": 5,
            },
        ],
    },
    {
        "slug": "climbing-stairs",
        "title": "Climbing Stairs",
        "difficulty": Difficulty.easy,
        "description": CLIMBING_STAIRS_DESCRIPTION,
        "tags": ["math", "dynamic-programming", "memoization"],
        "starter_code": {
            "python": ("def climb_stairs(n: int) -> int:\n    # your code here\n    ...\n"),
        },
        "test_cases": [
            # LeetCode examples 1-2.
            {"input": {"n": 2}, "expected": 2},
            {"input": {"n": 3}, "expected": 3},
            # Lower constraint boundary.
            {"input": {"n": 1}, "expected": 1},
            # Mid-range sanity.
            {"input": {"n": 5}, "expected": 8},
            # Upper constraint boundary — Fibonacci(46).
            {"input": {"n": 45}, "expected": 1134903170},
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
