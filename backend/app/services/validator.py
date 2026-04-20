from __future__ import annotations

# AST-based early-reject pass for Python submissions.
#
# IMPORTANT: this is *defense in depth*, not the trust boundary. The Docker
# sandbox is the boundary — see docs/security.md. A bypass here MUST NOT lead
# to host RCE because the container still drops capabilities, has no network,
# and runs as a non-root user with a read-only root FS.
#
# The denylist is small on purpose. Over-aggressive validation pushes legit
# learner code into "rejected" territory; over-permissive validation just
# means the container catches it. We aim for "reject things that have no
# business in an interview answer" (subprocess, sockets, ctypes) and let the
# rest through to the sandbox.
import ast
from dataclasses import dataclass

# Hard cap on submission size. Big enough for any real interview problem,
# small enough that pathological inputs (gigabyte source files crafted to
# exhaust the AST parser) get rejected before we touch ast.parse.
MAX_SOURCE_BYTES = 64 * 1024

# Top-level modules whose mere import is rejected. We block the package; any
# `from X import Y` form is also caught because the ImportFrom check inspects
# `.module`. Subpackages of these (e.g. `os.path`) are allowed implicitly via
# `os` itself, which we do NOT block — `os.path.join` is harmless and `os`
# system-call wrappers (system, popen, exec*) are caught at the call site.
_FORBIDDEN_IMPORTS = frozenset(
    {
        "subprocess",
        "socket",
        "ctypes",
        "multiprocessing",
        "asyncio",
        "threading",
        "signal",
        "resource",
        "pty",
    }
)

# Bare names that are never legitimate in an interview answer. eval/exec/
# compile/__import__ trivially defeat the AST denylist, so they go.
_FORBIDDEN_CALLS = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "__import__",
        "globals",
        "locals",
        "vars",
        "breakpoint",
        "open",
    }
)

# Attribute calls of the form `os.<name>` etc. — the things that turn a
# benign-looking import into a process-spawning primitive.
_FORBIDDEN_ATTR_CALLS: frozenset[tuple[str, str]] = frozenset(
    {
        ("os", "system"),
        ("os", "popen"),
        ("os", "exec"),
        ("os", "execv"),
        ("os", "execve"),
        ("os", "execvp"),
        ("os", "execvpe"),
        ("os", "spawn"),
        ("os", "spawnv"),
        ("os", "fork"),
        ("os", "kill"),
        ("os", "remove"),
        ("os", "rmdir"),
        ("os", "unlink"),
        ("shutil", "rmtree"),
    }
)


@dataclass(frozen=True)
class ValidationError(Exception):
    """Raised when source fails the validator. `reason` is safe to surface to
    the user — it explains why the code was rejected, not what tripped the
    detector internally."""

    reason: str

    def __str__(self) -> str:  # dataclass __str__ shows fields; keep it readable
        return self.reason


def validate_python(source: str) -> None:
    """Reject source that contains an obviously dangerous construct.

    Returns silently on accept. Raises ValidationError with a learner-readable
    `reason` on reject.
    """
    if len(source.encode("utf-8")) > MAX_SOURCE_BYTES:
        raise ValidationError(reason=f"source exceeds {MAX_SOURCE_BYTES} byte limit")

    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        raise ValidationError(reason=f"syntax error: {e.msg}") from e

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".", 1)[0]
                if top in _FORBIDDEN_IMPORTS:
                    raise ValidationError(reason=f"import of {alias.name!r} is not allowed")
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".", 1)[0]
            if top in _FORBIDDEN_IMPORTS:
                raise ValidationError(reason=f"import from {node.module!r} is not allowed")
        elif isinstance(node, ast.Call):
            _check_call(node)


def _check_call(node: ast.Call) -> None:
    func = node.func
    if isinstance(func, ast.Name) and func.id in _FORBIDDEN_CALLS:
        raise ValidationError(reason=f"call to {func.id!r} is not allowed")
    if (
        isinstance(func, ast.Attribute)
        and isinstance(func.value, ast.Name)
        and (func.value.id, func.attr) in _FORBIDDEN_ATTR_CALLS
    ):
        raise ValidationError(reason=f"call to {func.value.id}.{func.attr} is not allowed")
