from __future__ import annotations

import pytest

from app.services.validator import MAX_SOURCE_BYTES, ValidationError, validate_python


def test_accepts_two_sum_solution() -> None:
    code = """
def two_sum(nums, target):
    seen = {}
    for i, n in enumerate(nums):
        if target - n in seen:
            return [seen[target - n], i]
        seen[n] = i
    return []
"""
    validate_python(code)


def test_accepts_imports_from_stdlib_we_allow() -> None:
    # math, collections, itertools, functools, typing — all common in answers
    # and not on the denylist.
    code = """
import math
from collections import Counter, defaultdict
from itertools import combinations
from functools import lru_cache

def f(xs):
    return Counter(xs).most_common(1)
"""
    validate_python(code)


@pytest.mark.parametrize(
    "snippet,reason_substring",
    [
        ("import subprocess\n", "subprocess"),
        ("from subprocess import Popen\n", "subprocess"),
        ("import socket\n", "socket"),
        ("from socket import socket\n", "socket"),
        ("import ctypes\n", "ctypes"),
        ("import threading\n", "threading"),
        ("import multiprocessing\n", "multiprocessing"),
        ("eval('1+1')\n", "eval"),
        ("exec('x=1')\n", "exec"),
        ("__import__('os')\n", "__import__"),
        ("compile('1', '<x>', 'eval')\n", "compile"),
        ("open('/etc/passwd').read()\n", "open"),
        ("import os; os.system('ls')\n", "os.system"),
        ("import os; os.popen('ls')\n", "os.popen"),
        ("import shutil; shutil.rmtree('/')\n", "shutil.rmtree"),
    ],
)
def test_rejects_dangerous_constructs(snippet: str, reason_substring: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        validate_python(snippet)
    assert reason_substring in str(exc_info.value)


def test_rejects_oversize_source() -> None:
    huge = "x = 1\n" * (MAX_SOURCE_BYTES // 4)
    with pytest.raises(ValidationError, match="exceeds"):
        validate_python(huge)


def test_rejects_syntax_error() -> None:
    with pytest.raises(ValidationError, match="syntax error"):
        validate_python("def broken(:\n")


def test_allows_os_path_join() -> None:
    # os itself isn't blocked — only its dangerous attributes. os.path.join
    # is the kind of thing learners legitimately reach for.
    code = "import os.path\nprint(os.path.join('a', 'b'))\n"
    validate_python(code)
