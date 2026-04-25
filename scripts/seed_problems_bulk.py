#!/usr/bin/env python
"""Seed ~250 medium/hard problems from LeetCode. Run once with:

    python scripts/seed_problems_bulk.py

Idempotent — skips slugs already in DB (upsert-by-slug).

Requirements before running:
  - Postgres running   : make up  (or docker compose up -d postgres)
  - Alembic migrations : make migrate
  - Internet access    : LeetCode GraphQL endpoint
  - Ollama running     : only needed for test-case fallback (gracefully skipped)
"""

from __future__ import annotations

import ast
import asyncio
import json
import logging
import re
import sys
import time
from pathlib import Path

import httpx
import requests

# Wire backend package onto sys.path (same pattern as seed_problems.py)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.models.problem import Difficulty
from app.db.session import make_engine, make_sessionmaker
from app.repos.problem import ProblemRepo

logger = logging.getLogger("seed_bulk")

# ---------------------------------------------------------------------------
# Problem slug list (~250 medium / hard interview problems)
# ---------------------------------------------------------------------------

SLUGS: list[str] = [
    # Arrays & Hashing
    "contains-duplicate",
    "valid-anagram",
    "group-anagrams",
    "top-k-frequent-elements",
    "product-of-array-except-self",
    "valid-sudoku",
    "longest-consecutive-sequence",
    # Two Pointers
    "valid-palindrome",
    "two-sum-ii-input-array-is-sorted",
    "3sum",
    "container-with-most-water",
    "trapping-rain-water",
    # Sliding Window
    "best-time-to-buy-and-sell-stock",
    "longest-repeating-character-replacement",
    "permutation-in-string",
    "minimum-window-substring",
    "sliding-window-maximum",
    # Stack
    "min-stack",
    "evaluate-reverse-polish-notation",
    "generate-parentheses",
    "daily-temperatures",
    "car-fleet",
    "largest-rectangle-in-histogram",
    # Binary Search
    "binary-search",
    "search-a-2d-matrix",
    "koko-eating-bananas",
    "find-minimum-in-rotated-sorted-array",
    "search-in-rotated-sorted-array",
    "time-based-key-value-store",
    "median-of-two-sorted-arrays",
    # Linked List
    "merge-two-sorted-lists",
    "reorder-list",
    "remove-nth-node-from-end-of-list",
    "copy-list-with-random-pointer",
    "add-two-numbers",
    "linked-list-cycle",
    "find-the-duplicate-number",
    "lru-cache",
    "merge-k-sorted-lists",
    "reverse-nodes-in-k-group",
    # Trees
    "invert-binary-tree",
    "maximum-depth-of-binary-tree",
    "diameter-of-binary-tree",
    "balanced-binary-tree",
    "same-tree",
    "subtree-of-another-tree",
    "lowest-common-ancestor-of-a-binary-search-tree",
    "binary-tree-level-order-traversal",
    "binary-tree-right-side-view",
    "count-good-nodes-in-binary-tree",
    "validate-binary-search-tree",
    "kth-smallest-element-in-a-bst",
    "construct-binary-tree-from-preorder-and-inorder-traversal",
    "binary-tree-maximum-path-sum",
    "serialize-and-deserialize-binary-tree",
    # Tries
    "implement-trie-prefix-tree",
    "design-add-and-search-words-data-structure",
    "word-search-ii",
    # Heap / Priority Queue
    "kth-largest-element-in-a-stream",
    "last-stone-weight",
    "k-closest-points-to-origin",
    "kth-largest-element-in-an-array",
    "task-scheduler",
    "find-median-from-data-stream",
    # Backtracking
    "subsets",
    "combination-sum",
    "permutations",
    "subsets-ii",
    "combination-sum-ii",
    "word-search",
    "palindrome-partitioning",
    "letter-combinations-of-a-phone-number",
    "n-queens",
    # Graphs
    "clone-graph",
    "max-area-of-island",
    "pacific-atlantic-water-flow",
    "surrounded-regions",
    "rotting-oranges",
    "course-schedule",
    "course-schedule-ii",
    "redundant-connection",
    "number-of-connected-components-in-an-undirected-graph",
    "graph-valid-tree",
    "word-ladder",
    # Advanced Graphs
    "reconstruct-itinerary",
    "min-cost-to-connect-all-points",
    "network-delay-time",
    "swim-in-rising-water",
    "cheapest-flights-within-k-stops",
    # 1D DP
    "min-cost-climbing-stairs",
    "house-robber",
    "house-robber-ii",
    "longest-palindromic-substring",
    "palindromic-substrings",
    "decode-ways",
    "coin-change",
    "maximum-product-subarray",
    "word-break",
    "longest-increasing-subsequence",
    "partition-equal-subset-sum",
    # 2D DP
    "unique-paths",
    "longest-common-subsequence",
    "best-time-to-buy-and-sell-stock-with-cooldown",
    "coin-change-ii",
    "target-sum",
    "interleaving-string",
    "longest-increasing-path-in-a-matrix",
    "distinct-subsequences",
    "edit-distance",
    "burst-balloons",
    "regular-expression-matching",
    # Greedy
    "maximum-subarray",
    "jump-game",
    "jump-game-ii",
    "gas-station",
    "partition-labels",
    "valid-parenthesis-string",
    # Intervals
    "insert-interval",
    "merge-intervals",
    "non-overlapping-intervals",
    "minimum-interval-to-include-each-query",
    # Math & Geometry
    "rotate-image",
    "spiral-matrix",
    "set-matrix-zeroes",
    "happy-number",
    "plus-one",
    "pow-x-n",
    "multiply-strings",
    # Bit Manipulation
    "single-number",
    "number-of-1-bits",
    "counting-bits",
    "reverse-bits",
    "missing-number",
    "sum-of-two-integers",
    # Additional medium/hard
    "4sum",
    "next-permutation",
    "find-first-and-last-position-of-element-in-sorted-array",
    "sort-colors",
    "maximum-depth-of-n-ary-tree",
    "path-sum-ii",
    "flatten-binary-tree-to-linked-list",
    "convert-sorted-array-to-binary-search-tree",
    "symmetric-tree",
    "binary-tree-zigzag-level-order-traversal",
    "subarray-sum-equals-k",
    "find-peak-element",
    "queue-reconstruction-by-height",
    "minimum-number-of-arrows-to-burst-balloons",
    "non-decreasing-array",
    "beautiful-arrangement",
    "maximal-rectangle",
    "spiral-matrix-ii",
    "jump-game-iii",
    "maximum-swap",
    "minimum-path-sum",
    "triangle",
    "maximal-square",
    "number-of-longest-increasing-subsequence",
    "arithmetic-slices",
    "integer-break",
    "out-of-boundary-paths",
    "unique-binary-search-trees",
    "unique-binary-search-trees-ii",
    "n-queens-ii",
    "sudoku-solver",
    "letter-tile-possibilities",
    "increasing-subsequences",
    "remove-boxes",
    "minimum-ascii-delete-sum-for-two-strings",
    "delete-operation-for-two-strings",
    # Already seeded — upsert is idempotent, will just refresh the row
    "number-of-islands",
    "two-sum",
    "valid-parentheses",
    "reverse-linked-list",
    "longest-substring-without-repeating-characters",
    "climbing-stairs",
]

# ---------------------------------------------------------------------------
# HTML → Markdown conversion
# ---------------------------------------------------------------------------

_CODE_RE = re.compile(r"<code>(.*?)</code>", re.DOTALL)
_PRE_RE = re.compile(r"<pre>(.*?)</pre>", re.DOTALL)
_STRONG_RE = re.compile(r"<strong[^>]*>(.*?)</strong>", re.DOTALL)
_EM_RE = re.compile(r"<em>(.*?)</em>", re.DOTALL)
_LI_RE = re.compile(r"<li>(.*?)</li>", re.DOTALL)
_SUP_RE = re.compile(r"<sup>(.*?)</sup>", re.DOTALL)
_SUB_RE = re.compile(r"<sub>(.*?)</sub>", re.DOTALL)
_TAG_RE = re.compile(r"<[^>]+>")
_MULTI_BLANK_RE = re.compile(r"\n{3,}")


def _html_to_markdown(html: str) -> str:
    """Convert LeetCode HTML problem content to a clean Markdown string.

    Preserves Examples and Constraints sections, converts inline HTML to
    Markdown equivalents, and strips remaining tags.
    """
    if not html:
        return ""

    # Replace &nbsp; and common HTML entities first
    html = html.replace("&nbsp;", " ")
    html = html.replace("&lt;", "<")
    html = html.replace("&gt;", ">")
    html = html.replace("&amp;", "&")
    html = html.replace("&quot;", '"')
    html = html.replace("&#39;", "'")
    html = html.replace("&le;", "<=")
    html = html.replace("&ge;", ">=")

    # Convert <pre> blocks to fenced markdown code blocks
    def replace_pre(m: re.Match) -> str:
        inner = m.group(1)
        # Strip inner tags but keep whitespace
        inner = _TAG_RE.sub("", inner).strip()
        return f"\n```\n{inner}\n```\n"

    html = _PRE_RE.sub(replace_pre, html)

    # Convert <sup> (e.g. 10<sup>4</sup> → 10^4)
    html = _SUP_RE.sub(lambda m: f"^{m.group(1)}", html)
    html = _SUB_RE.sub(lambda m: f"_{m.group(1)}", html)

    # Convert <strong> / <b> → **bold**
    html = _STRONG_RE.sub(lambda m: f"**{m.group(1)}**", html)
    html = re.sub(r"<b>(.*?)</b>", lambda m: f"**{m.group(1)}**", html, flags=re.DOTALL)

    # Convert <em> / <i> → *italic*
    html = _EM_RE.sub(lambda m: f"*{m.group(1)}*", html)
    html = re.sub(r"<i>(.*?)</i>", lambda m: f"*{m.group(1)}*", html, flags=re.DOTALL)

    # Convert <code> → `backtick`
    html = _CODE_RE.sub(lambda m: f"`{m.group(1)}`", html)

    # Convert heading tags
    for level, tag in [(2, "h2"), (3, "h3"), (4, "h4")]:
        hashes = "#" * level
        html = re.sub(
            rf"<{tag}[^>]*>(.*?)</{tag}>",
            lambda m, h=hashes: f"\n{h} {m.group(1)}\n",
            html,
            flags=re.DOTALL,
        )
    # h1 headings (problem title — drop, we have title separately)
    html = re.sub(r"<h1[^>]*>.*?</h1>", "", html, flags=re.DOTALL)

    # Convert <p> → newlines
    html = re.sub(r"<p[^>]*>(.*?)</p>", lambda m: f"\n{m.group(1)}\n", html, flags=re.DOTALL)

    # Convert <ul>/<ol> list items
    html = _LI_RE.sub(lambda m: f"\n- {m.group(1)}", html)
    html = re.sub(r"</?[uo]l[^>]*>", "\n", html)

    # Convert <br> → newline
    html = re.sub(r"<br\s*/?>", "\n", html)

    # Strip remaining tags
    html = _TAG_RE.sub("", html)

    # Normalise section headings that LeetCode puts as plain text
    html = re.sub(r"\n(Example \d+:?)\n", r"\n\n## \1\n", html)
    html = re.sub(r"\n(Constraints?:?)\n", r"\n\n## Constraints\n", html)
    html = re.sub(r"\n(Follow-?up:?)\n", r"\n\n## Follow-up\n", html, flags=re.IGNORECASE)

    # Collapse excessive blank lines
    html = _MULTI_BLANK_RE.sub("\n\n", html)

    return html.strip()


# ---------------------------------------------------------------------------
# LeetCode GraphQL fetch
# ---------------------------------------------------------------------------

_LEETCODE_GRAPHQL = "https://leetcode.com/graphql"
_DIFFICULTY_MAP = {
    "Easy": Difficulty.easy,
    "Medium": Difficulty.medium,
    "Hard": Difficulty.hard,
}

_GRAPHQL_QUERY = """
query getQuestion($titleSlug: String!) {
  question(titleSlug: $titleSlug) {
    title
    titleSlug
    difficulty
    topicTags { slug }
    content
    codeSnippets { langSlug code }
  }
}
"""


def _to_toplevel_function(code: str) -> str:
    """Convert a LeetCode class-method snippet to a top-level function.

    The sandbox runner detects the entrypoint as the first top-level `def`.
    LeetCode always returns `class Solution: def method(self, ...)`, so we
    strip the class wrapper and rebuild a clean top-level signature.

    Falls back to returning the original code if it's already top-level or
    parsing fails.
    """
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return code

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if (
                    isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and item.name != "__init__"
                ):
                    params = []
                    for arg in item.args.args:
                        if arg.arg == "self":
                            continue
                        if arg.annotation:
                            params.append(f"{arg.arg}: {ast.unparse(arg.annotation)}")
                        else:
                            params.append(arg.arg)
                    ret = f" -> {ast.unparse(item.returns)}" if item.returns else ""
                    return (
                        f"def {item.name}({', '.join(params)}){ret}:\n"
                        "    # your code here\n"
                        "    ...\n"
                    )

    # Already a top-level function — return unchanged
    return code


def fetch_problem(slug: str) -> dict | None:
    """Fetch a single problem from LeetCode's GraphQL endpoint.

    Returns a normalized dict ready for upsert, or None if unavailable.
    """
    try:
        resp = requests.post(
            _LEETCODE_GRAPHQL,
            json={"query": _GRAPHQL_QUERY, "variables": {"titleSlug": slug}},
            headers={
                "Content-Type": "application/json",
                "Referer": "https://leetcode.com",
                "User-Agent": (
                    "Mozilla/5.0 (compatible; CodeCoach-seed/1.0; "
                    "+https://github.com/local/codecoach)"
                ),
            },
            timeout=20,
        )
    except requests.RequestException as exc:
        logger.warning("network error fetching %s: %s", slug, exc)
        return None

    if resp.status_code != 200:
        logger.warning("LeetCode returned %d for %s", resp.status_code, slug)
        return None

    try:
        payload = resp.json()
    except ValueError:
        logger.warning("non-JSON response for %s", slug)
        return None

    question = (payload.get("data") or {}).get("question")
    if not question:
        logger.warning("empty question object for %s", slug)
        return None

    # Starter code — prefer python3, fall back to python
    snippets: list[dict] = question.get("codeSnippets") or []
    python_code = ""
    for snippet in snippets:
        if snippet.get("langSlug") == "python3":
            python_code = snippet["code"]
            break
    if not python_code:
        for snippet in snippets:
            if snippet.get("langSlug") == "python":
                python_code = snippet["code"]
                break

    description = _html_to_markdown(question.get("content") or "")
    tags = [t["slug"] for t in (question.get("topicTags") or [])]
    difficulty = _DIFFICULTY_MAP.get(question.get("difficulty", ""), Difficulty.medium)

    # Convert LeetCode's class Solution: def method(self,...) to a plain
    # top-level def so the sandbox runner's entrypoint detection works.
    if python_code:
        python_code = _to_toplevel_function(python_code)

    return {
        "slug": question["titleSlug"],
        "title": question["title"],
        "difficulty": difficulty,
        "description": description,
        "tags": tags,
        "starter_code": {"python": python_code} if python_code else {},
        # Raw HTML content retained for example extraction
        "_raw_html": question.get("content") or "",
    }


# ---------------------------------------------------------------------------
# Test-case extraction from LeetCode examples
# ---------------------------------------------------------------------------


def _parse_starter_params(starter_code: str) -> list[str]:
    """Return the parameter names of the first top-level def in starter_code."""
    try:
        tree = ast.parse(starter_code)
    except SyntaxError:
        return []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            params = [arg.arg for arg in node.args.args if arg.arg != "self"]
            return params
    return []


def _try_literal(text: str):
    """Attempt ast.literal_eval on text; return (value, True) or (None, False)."""
    text = text.strip()
    try:
        return ast.literal_eval(text), True
    except (ValueError, SyntaxError):
        pass
    # Try wrapping in list brackets for multi-value input lines like "1 2 3"
    try:
        return ast.literal_eval(f"[{text}]"), True
    except (ValueError, SyntaxError):
        pass
    return None, False


def extract_test_cases(data: dict) -> list[dict]:
    """Parse Example sections from raw LeetCode HTML into test-case dicts.

    Returns a (possibly empty) list of {"input": {param: value}, "expected": value}.
    Falls back to empty list if parsing fails — caller should then use Ollama.
    """
    html = data.get("_raw_html", "")
    starter_code = (data.get("starter_code") or {}).get("python", "")
    param_names = _parse_starter_params(starter_code)
    if not param_names:
        return []

    # Strip tags to get plain text, then scan for Input: / Output: pairs
    plain = _TAG_RE.sub(" ", html)
    plain = (
        plain.replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    )

    # Find all Example blocks
    # LeetCode format: "Input: key1 = val1, key2 = val2\nOutput: val"
    example_blocks = re.split(r"Example\s+\d+\s*:?", plain, flags=re.IGNORECASE)

    test_cases: list[dict] = []
    for block in example_blocks[1:]:  # skip text before first example
        # Extract Input line(s)
        input_match = re.search(r"Input\s*:(.*?)(?:Output\s*:|$)", block, re.DOTALL | re.IGNORECASE)
        output_match = re.search(
            r"Output\s*:(.*?)(?:Explanation\s*:|Example\s*\d|Constraints|$)",
            block,
            re.DOTALL | re.IGNORECASE,
        )

        if not input_match or not output_match:
            continue

        input_text = input_match.group(1).strip()
        output_text = output_match.group(1).strip()

        # Parse expected output
        expected, ok = _try_literal(output_text.split("\n")[0].strip())
        if not ok:
            # Try stripping trailing punctuation
            cleaned = re.sub(r"[,;]$", "", output_text.split("\n")[0].strip())
            expected, ok = _try_literal(cleaned)
        if not ok:
            continue

        # Parse input — handle "key = value, key2 = value2" format
        parsed_input = _parse_input_line(input_text, param_names)
        if parsed_input is None:
            continue

        test_cases.append({"input": parsed_input, "expected": expected})

    return test_cases


def _parse_input_line(input_text: str, param_names: list[str]) -> dict | None:
    """Parse an Input: line into a dict keyed by param_names.

    Handles two formats:
      1. Named:   nums = [1,2,3], target = 5
      2. Positional (one value per param, one per line)
    Returns None on parse failure.
    """
    # Clean up whitespace
    input_text = " ".join(input_text.split())

    result: dict = {}

    # Strategy 1: named key = value pairs
    # Split on ", key =" boundaries to handle nested commas in lists
    named_pairs = _split_named_pairs(input_text)
    if named_pairs:
        for key, raw_val in named_pairs.items():
            val, ok = _try_literal(raw_val)
            if ok:
                result[key] = val
        if result:
            return result

    # Strategy 2: positional — one value per param
    # LeetCode sometimes puts each param on its own line: "nums = [1,2]\ntarget = 3"
    lines = [l.strip() for l in input_text.split("\n") if l.strip()]
    for line in lines:
        kv = re.match(r"^(\w+)\s*=\s*(.+)$", line)
        if kv:
            key, raw_val = kv.group(1).strip(), kv.group(2).strip()
            val, ok = _try_literal(raw_val)
            if ok:
                result[key] = val

    if result:
        return result

    # Strategy 3: positional by order — single line of values
    # e.g. "[1,2,3], 5" → {param_names[0]: [1,2,3], param_names[1]: 5}
    if len(param_names) == 1:
        val, ok = _try_literal(input_text)
        if ok:
            return {param_names[0]: val}

    return None


def _split_named_pairs(text: str) -> dict[str, str]:
    """Split "key1 = val1, key2 = val2" respecting nested brackets.

    Returns {} if the text doesn't look like named pairs.
    """
    # Find all "identifier =" positions
    key_positions = [(m.start(), m.group(1)) for m in re.finditer(r"\b([A-Za-z_]\w*)\s*=\s*", text)]
    if not key_positions:
        return {}

    result: dict[str, str] = {}
    for i, (pos, key) in enumerate(key_positions):
        # Value starts after "key = "
        val_start = pos + len(re.match(r"[A-Za-z_]\w*\s*=\s*", text[pos:]).group(0))
        # Value ends at next key's position minus any trailing ", "
        if i + 1 < len(key_positions):
            val_end = key_positions[i + 1][0]
            raw_val = text[val_start:val_end].rstrip(", \t")
        else:
            raw_val = text[val_start:]
        result[key] = raw_val.strip()

    return result


# ---------------------------------------------------------------------------
# Ollama fallback
# ---------------------------------------------------------------------------

_OLLAMA_GENERATE = "http://localhost:11434/api/generate"
_OLLAMA_TIMEOUT = 90  # seconds — larger models are slow on first token


def ollama_test_cases(data: dict) -> list[dict]:
    """Ask Ollama to generate 3 test cases for this problem.

    Returns a (possibly empty) list of {"input": {...}, "expected": ...}.
    Gracefully returns [] if Ollama is unreachable or returns bad JSON.
    """
    starter_code = (data.get("starter_code") or {}).get("python", "")
    description = data.get("description", "")

    if not starter_code:
        logger.warning("no starter code for %s — cannot ask Ollama", data.get("slug"))
        return []

    prompt = (
        f"Given this Python function signature:\n```python\n{starter_code}\n```\n\n"
        f"And this problem description:\n{description[:1500]}\n\n"
        "Generate exactly 10 diverse test cases as a JSON array covering: "
        "(1) the basic examples from the description, "
        "(2) edge cases like empty input, single element, all-same values, "
        "(3) boundary values like maximum/minimum constraints, "
        "(4) cases that test performance (larger inputs), "
        "(5) tricky cases like negative numbers, duplicates, already-sorted input. "
        "Each element must be: "
        '{"input": {<kwargs exactly matching the function param names>}, "expected": <return value>}. '
        "Use only basic Python types (int, str, list, bool, None). "
        "Return ONLY the JSON array, no explanation, no markdown fences."
    )

    try:
        resp = httpx.post(
            _OLLAMA_GENERATE,
            json={
                "model": "qwen2.5-coder:7b",
                "stream": False,
                "prompt": prompt,
            },
            timeout=_OLLAMA_TIMEOUT,
        )
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        logger.warning("Ollama unreachable: %s", exc)
        return []
    except httpx.HTTPError as exc:
        logger.warning("Ollama HTTP error: %s", exc)
        return []

    if resp.status_code != 200:
        logger.warning("Ollama returned %d", resp.status_code)
        return []

    try:
        body = resp.json()
        raw_text: str = body.get("response", "")
    except ValueError:
        logger.warning("non-JSON body from Ollama")
        return []

    # Extract a JSON array from the response (model may add preamble)
    array_match = re.search(r"\[.*\]", raw_text, re.DOTALL)
    if not array_match:
        logger.warning("no JSON array in Ollama response for %s", data.get("slug"))
        return []

    try:
        items = json.loads(array_match.group(0))
    except json.JSONDecodeError as exc:
        logger.warning("JSON parse error in Ollama response for %s: %s", data.get("slug"), exc)
        return []

    if not isinstance(items, list):
        return []

    # Validate structure: each item needs "input" (dict) and "expected"
    valid: list[dict] = []
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("input"), dict) and "expected" in item:
            valid.append({"input": item["input"], "expected": item["expected"]})

    if not valid:
        logger.warning("Ollama produced 0 valid test cases for %s", data.get("slug"))

    return valid


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


async def main(augment: bool = False) -> None:
    """Seed problems. Pass augment=True to re-generate test cases for existing
    problems that currently have fewer than 5 test cases."""
    settings = get_settings()
    configure_logging(settings)

    engine = make_engine(settings.DATABASE_URL)
    sessionmaker = make_sessionmaker(engine)

    total = len(SLUGS)
    seeded = skipped_exists = skipped_fetch = skipped_no_cases = 0

    try:
        async with sessionmaker() as session:
            repo = ProblemRepo(session)

            for i, slug in enumerate(SLUGS, start=1):
                prefix = f"[{i:3d}/{total}]"

                # Fast-path: slug already in DB
                existing = await repo.get_by_slug(slug)
                if existing:
                    if augment and len(existing.test_cases or []) < 5:
                        logger.info(
                            f"{prefix} augmenting     : {slug} ({len(existing.test_cases)} cases -> fetching more)",
                            end="",
                            flush=True,
                        )
                        data = fetch_problem(slug)
                        if data:
                            extra = ollama_test_cases(data)
                            merged = list(existing.test_cases or [])
                            existing_inputs = [c["input"] for c in merged]
                            for c in extra:
                                if c["input"] not in existing_inputs:
                                    merged.append(c)
                            merged = merged[:10]
                            if len(merged) > len(existing.test_cases or []):
                                await repo.upsert_by_slug(
                                    slug=existing.slug,
                                    title=existing.title,
                                    difficulty=existing.difficulty,
                                    description=existing.description,
                                    tags=existing.tags,
                                    starter_code=existing.starter_code,
                                    test_cases=merged,
                                )
                                await session.commit()
                                logger.info(f"  -> {len(merged)} cases")
                                time.sleep(0.3)
                                continue
                        logger.info("  -> skip (fetch failed)")
                    else:
                        logger.info(f"{prefix} skip (exists)  : {slug}")
                    skipped_exists += 1
                    continue

                logger.info(f"{prefix} fetching       : {slug}", end="", flush=True)
                data = fetch_problem(slug)
                if not data:
                    logger.info("  -> SKIP (LeetCode 404/error)")
                    skipped_fetch += 1
                    time.sleep(0.5)
                    continue

                # Test cases: parse examples first, always pad with Ollama to ~10
                test_cases = extract_test_cases(data)
                if len(test_cases) < 5:
                    logger.info(
                        f"  -> examples: {len(test_cases)}, asking Ollama...", end="", flush=True
                    )
                    ollama_cases = ollama_test_cases(data)
                    # Merge: keep parsed cases, pad with Ollama up to 10 total
                    existing_inputs = [c["input"] for c in test_cases]
                    test_cases = test_cases + [
                        c for c in ollama_cases if c["input"] not in existing_inputs
                    ]
                    test_cases = test_cases[:10]

                if not test_cases:
                    logger.info("  -> SKIP (no test cases)")
                    skipped_no_cases += 1
                    time.sleep(0.5)
                    continue

                # Remove internal _raw_html key before upsert
                data.pop("_raw_html", None)

                await repo.upsert_by_slug(
                    slug=data["slug"],
                    title=data["title"],
                    difficulty=data["difficulty"],
                    description=data["description"],
                    tags=data["tags"],
                    starter_code=data["starter_code"],
                    test_cases=test_cases,
                )
                await session.commit()
                seeded += 1
                logger.info(f"  -> OK ({len(test_cases)} test cases)")

                # Polite rate limit — 0.5 s between LeetCode requests
                time.sleep(0.5)

    finally:
        await engine.dispose()

    logger.info()
    logger.info("=" * 60)
    logger.info("Done.")
    logger.info(f"  Seeded         : {seeded}")
    logger.info(f"  Skipped exists : {skipped_exists}")
    logger.info(f"  Skipped 404    : {skipped_fetch}")
    logger.info(f"  Skipped no-TC  : {skipped_no_cases}")
    logger.info("=" * 60)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--augment",
        action="store_true",
        help="Re-generate test cases for already-seeded problems with < 5 cases",
    )
    args = parser.parse_args()
    asyncio.run(main(augment=args.augment))
