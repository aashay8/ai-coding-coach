#!/usr/bin/env bash
set -euo pipefail

# Run backend (and frontend, if scaffolded) with live reload. Ctrl-C stops both.

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

log() { printf "\033[1;36m==>\033[0m %s\n" "$*"; }
err() { printf "\033[1;31m!!\033[0m %s\n" "$*" >&2; }

if [ -z "${CONDA_DEFAULT_ENV:-}" ] || [ "$CONDA_DEFAULT_ENV" != "coding_coach" ]; then
  err "Activate the Conda env first: conda activate coding_coach"
  exit 1
fi

if ! command -v uvicorn >/dev/null 2>&1; then
  err "uvicorn not found. Run: poetry install"
  exit 1
fi

pids=()

cleanup() {
  log "Shutting down dev servers"
  for pid in "${pids[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

if [ -d backend/app ]; then
  log "Starting backend on http://127.0.0.1:${PORT:-8000}"
  (cd backend && poetry run uvicorn app.main:app --reload --host "${HOST:-127.0.0.1}" --port "${PORT:-8000}") &
  pids+=("$!")
else
  log "backend/app not scaffolded yet — skipping backend"
fi

if [ -f frontend/package.json ]; then
  log "Starting frontend on http://localhost:5173"
  (cd frontend && npm run dev) &
  pids+=("$!")
else
  log "frontend/ not scaffolded yet — skipping frontend"
fi

if [ ${#pids[@]} -eq 0 ]; then
  err "Nothing to run yet. Scaffold backend/ or frontend/ first."
  exit 1
fi

wait
