#!/usr/bin/env bash
# PreToolUse hook for Edit / Write / NotebookEdit: block writes that
# resolve outside the project root (or an explicit allowlist). Defense
# in depth on top of .claude/settings.json permissions rules — catches
# symlink escapes and relative paths that glob rules can miss.
set -euo pipefail

payload=$(cat)
tool=$(printf '%s' "$payload" | jq -r '.tool_name // ""')

case "$tool" in
  Edit|Write|NotebookEdit) ;;
  *) exit 0 ;;
esac

target=$(printf '%s' "$payload" | jq -r '.tool_input.file_path // .tool_input.notebook_path // ""')
[[ -z "$target" ]] && exit 0

project="${CLAUDE_PROJECT_DIR:-$PWD}"

# Resolve the real path, tolerating files that don't exist yet (Write).
resolve() {
  local p="$1"
  if [[ -e "$p" ]]; then
    python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$p"
  else
    local parent
    parent=$(dirname "$p")
    [[ -e "$parent" ]] || { printf '%s' "$p"; return; }
    local real_parent
    real_parent=$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$parent")
    printf '%s/%s' "$real_parent" "$(basename "$p")"
  fi
}

real=$(resolve "$target")
project_real=$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$project")

# Allow writes inside the project root.
if [[ "$real" == "$project_real"* ]]; then
  exit 0
fi

# Allow writes into the auto-memory directory.
memory_root="$HOME/.claude/projects"
if [[ "$real" == "$memory_root"* ]]; then
  exit 0
fi

printf 'BLOCKED by guard-paths: %s to %s is outside the project root (%s).\n' \
  "$tool" "$real" "$project_real" >&2
printf 'If this is intentional, ask the user to temporarily lift the guard or run the edit themselves.\n' >&2
exit 2
