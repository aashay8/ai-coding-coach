#!/usr/bin/env bash
set -euo pipefail

# One-shot developer bootstrap for CodeCoach.
# Creates the `coding_coach` Conda env (if missing), installs Python deps via
# Poetry inside that env, installs pre-commit hooks, and — if a frontend scaffold
# exists — installs npm dependencies.

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

log() { printf "\033[1;36m==>\033[0m %s\n" "$*"; }
err() { printf "\033[1;31m!!\033[0m %s\n" "$*" >&2; }

# ─── Conda ────────────────────────────────────────────────────────────────────
if ! command -v conda >/dev/null 2>&1; then
  err "conda not found. Install Miniconda/Anaconda first: https://docs.conda.io/"
  exit 1
fi

CONDA_BASE="$(conda info --base)"
# shellcheck disable=SC1091
source "$CONDA_BASE/etc/profile.d/conda.sh"

if conda env list | awk '{print $1}' | grep -Fxq "coding_coach"; then
  log "Conda env 'coding_coach' exists — updating"
  conda env update --file environment.yml --prune
else
  log "Creating Conda env 'coding_coach'"
  conda env create --file environment.yml
fi

conda activate coding_coach

# ─── Poetry ───────────────────────────────────────────────────────────────────
if ! command -v poetry >/dev/null 2>&1; then
  err "poetry not available inside the Conda env. Check environment.yml."
  exit 1
fi

log "Installing Python dependencies (poetry install)"
poetry install --no-interaction

# ─── Pre-commit ───────────────────────────────────────────────────────────────
log "Installing pre-commit git hooks"
poetry run pre-commit install --install-hooks

# ─── Frontend (optional, only if scaffolded) ──────────────────────────────────
if [ -f frontend/package.json ]; then
  if ! command -v npm >/dev/null 2>&1; then
    err "npm not found. Install Node.js 20+: https://nodejs.org/"
    exit 1
  fi
  log "Installing frontend dependencies"
  (cd frontend && npm install)
else
  log "Frontend not scaffolded yet — skipping npm install"
fi

# ─── .env ─────────────────────────────────────────────────────────────────────
if [ ! -f .env ]; then
  log "Creating .env from .env.example (edit it to suit your setup)"
  cp .env.example .env
fi

cat <<'EOF'

✅ Setup complete.

Next steps:
  1. Ensure Ollama is running locally:    ollama serve
     and a coding model is pulled:        ollama pull qwen2.5-coder:7b
  2. Start dev services:                  make up
  3. Run migrations (once backend exists): make migrate
  4. Run the dev server:                  make dev

EOF
