#!/usr/bin/env bash
# Stop hook: when Claude finishes a turn, lint any backend Python or
# frontend TS that was modified versus HEAD. Blocks the turn (exit 2)
# with diagnostics if lint fails so Claude can fix before handing back.
# Skips silently when nothing relevant changed.
set -uo pipefail

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}"

# Collect modified/untracked files (respecting .gitignore).
mapfile -t changed < <(git status --porcelain=v1 2>/dev/null | awk '{print $2}')

py_files=()
ts_files=()
for f in "${changed[@]:-}"; do
  [[ -z "$f" ]] && continue
  [[ ! -f "$f" ]] && continue
  case "$f" in
    backend/*.py|backend/**/*.py) py_files+=("$f") ;;
    frontend/src/*.ts|frontend/src/*.tsx|frontend/src/**/*.ts|frontend/src/**/*.tsx) ts_files+=("$f") ;;
  esac
done

fail=0
output=""

if (( ${#py_files[@]} > 0 )) && command -v ruff >/dev/null 2>&1; then
  if ! ruff_out=$(ruff check "${py_files[@]}" 2>&1); then
    fail=1
    output+="ruff check failed on changed Python files:\n${ruff_out}\n\n"
  fi
fi

if (( ${#ts_files[@]} > 0 )) && [[ -x frontend/node_modules/.bin/tsc ]]; then
  # tsc --noEmit across the frontend project; per-file is unreliable with
  # path aliases, but the project compile is fast enough for incremental use.
  if ! tsc_out=$( (cd frontend && ./node_modules/.bin/tsc --noEmit) 2>&1); then
    fail=1
    output+="tsc --noEmit failed:\n${tsc_out}\n"
  fi
fi

if (( fail == 1 )); then
  printf 'lint-on-stop blocked the turn. Fix the issues below and try again.\n\n' >&2
  printf '%b' "$output" >&2
  exit 2
fi

exit 0
