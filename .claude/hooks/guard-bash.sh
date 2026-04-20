#!/usr/bin/env bash
# PreToolUse hook for Bash: block destructive commands unless the user
# has explicitly authorized them. Uses python shlex to tokenize the
# command so patterns only match on literal command tokens, not on
# content inside quoted strings or heredocs (which would false-positive
# on commit messages, docstrings, etc.). Exit 2 = blocked; stderr goes
# back to Claude as feedback.
set -euo pipefail

payload=$(cat)
cmd=$(printf '%s' "$payload" | jq -r '.tool_input.command // ""')
[[ -z "$cmd" ]] && exit 0

python3 - "$cmd" <<'PY'
import shlex, sys, re

cmd = sys.argv[1]

# Strip heredoc bodies so their content can't trigger matches.
cmd_stripped = re.sub(
    r"<<-?\s*['\"]?(\w+)['\"]?.*?^\1\s*$",
    "",
    cmd,
    flags=re.DOTALL | re.MULTILINE,
)

try:
    tokens = shlex.split(cmd_stripped, posix=True, comments=False)
except ValueError:
    # Unparseable; fall back to a conservative raw-string check.
    tokens = cmd_stripped.split()

def block(reason):
    sys.stderr.write(f"BLOCKED by guard-bash: {reason}\nCommand: {cmd}\n")
    sys.exit(2)

def has_sequence(seq):
    n = len(seq)
    for i in range(len(tokens) - n + 1):
        window = tokens[i:i + n]
        if all(re.fullmatch(pat, tok) for pat, tok in zip(seq, window)):
            return True
    return False

# rm with -rf / -fr and a broad target
for i, tok in enumerate(tokens):
    if tok != "rm":
        continue
    flags = []
    targets = []
    for t in tokens[i + 1:]:
        if t.startswith("-") and not t.startswith("--"):
            flags.append(t)
        elif t == "--":
            continue
        else:
            targets.append(t)
    if any(("r" in f and "f" in f) for f in flags):
        broad = {"/", "~", "$HOME", ".", "*", "./", "./*", "/*", "~/", "~/*"}
        if any(tgt in broad or tgt.startswith("/") or tgt.startswith("~") for tgt in targets):
            block("destructive rm -rf on broad path. Ask the user to confirm explicitly.")

if has_sequence([r"git", r"reset", r"--hard"]):
    block("git reset --hard discards work. Ask the user before proceeding.")

if has_sequence([r"git", r"clean", r"-[a-zA-Z]*f[a-zA-Z]*"]):
    block("git clean -f deletes untracked files. Ask the user first.")

if has_sequence([r"git", r"checkout", r"\."]) or has_sequence([r"git", r"restore", r"\."]):
    block("wholesale checkout/restore overwrites local changes. Ask first.")

if has_sequence([r"git", r"push"]):
    idx = tokens.index("push")
    push_args = tokens[idx:]
    forced = any(a in ("--force", "-f", "--force-with-lease") for a in push_args)
    targets_main = any(a in ("main", "master") for a in push_args)
    if forced and targets_main:
        block("force-push to main/master is forbidden without explicit authorization.")
    if forced:
        block("force-push requires explicit user authorization.")

if "--no-verify" in tokens or "--no-gpg-sign" in tokens:
    block("hook/signing bypass flags are forbidden unless the user explicitly asked.")

if has_sequence([r"docker", r"system", r"prune"]):
    if any(a.startswith("-") and "a" in a.lstrip("-") for a in tokens):
        block("docker system prune -a wipes images globally. Confirm with user first.")

# Destructive SQL at top-level tokens (DROP TABLE / TRUNCATE TABLE / DROP DATABASE)
upper = [t.upper() for t in tokens]
for verb in ("DROP", "TRUNCATE"):
    for obj in ("TABLE", "DATABASE", "SCHEMA"):
        if has_sequence([verb, obj]):
            block(f"destructive SQL ({verb} {obj}) requires explicit user authorization.")

sys.exit(0)
PY
