# Local setup (detailed)

> Short version is in the root [`README.md`](../README.md#local-setup). This doc is the
> full walkthrough.

## 1. Prerequisites

| Tool | Why | Install |
|---|---|---|
| Conda (Miniconda/Anaconda) | Manages the `coding_coach` Python env | https://docs.conda.io/ |
| Poetry | Python package manager inside the Conda env | https://python-poetry.org/ |
| Docker Desktop | User-code sandbox + dev Postgres/Redis | https://docker.com/ |
| Ollama | Local LLM inference | https://ollama.com/ |
| Node.js 20+ | Frontend tooling | `nvm install 20` or `fnm install 20` |
| `make` (optional) | Convenience targets | preinstalled on macOS/Linux |

After installing Docker and Ollama, verify they're running:

```bash
docker info >/dev/null && echo "docker ok"
curl -s http://localhost:11434/api/tags | head -c 80 && echo
```

Pull at least one coding model. Pick whatever fits your hardware:

```bash
ollama pull qwen2.5-coder:7b        # solid default, ~4–5 GB
# or
ollama pull deepseek-coder-v2:16b   # stronger, heavier
# or
ollama pull llama3.1:8b             # general purpose fallback
```

## 2. One-shot bootstrap

```bash
./scripts/setup.sh
```

This will:
1. Create (or update) the Conda env `coding_coach` from `environment.yml`.
2. Activate it and `poetry install` backend deps (FastAPI, SQLAlchemy 2.0, asyncpg,
   Alembic, Pydantic v2, Docker SDK, httpx, Redis, JWT, pytest, ruff, mypy).
3. Install pre-commit git hooks (`ruff`, `mypy`, `gitleaks`, whitespace/YAML/TOML).
4. If `frontend/package.json` exists, run `npm install` there.
5. Copy `.env.example` → `.env` (edit it to taste; it's git-ignored).

Everything below is also reachable via `make <target>` — run `make help` for the list.

## 3. Manual steps (if you skipped `setup.sh`)

```bash
conda env create -f environment.yml       # creates `coding_coach`
conda activate coding_coach
poetry install
poetry run pre-commit install
cp .env.example .env
```

## 4. Start Postgres + Redis for development

```bash
make up            # docker compose up -d postgres redis
```

The compose file is dev-only. In a real deployment you'd point at managed services, but
for CodeCoach's "runs entirely on your laptop" goal, dev compose is fine.

**Data persistence.** Both services bind-mount to `./data/postgres` and `./data/redis`
(git-ignored). `docker compose down` keeps the data; `docker compose down` followed by
`rm -rf data/postgres data/redis` wipes it. Do that when you change
`POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` in `.env` — Postgres refuses to
boot against a data directory that was initialized with a different role. Changing
just the host-side port (`POSTGRES_PORT`) doesn't require a wipe.

## 5. Run migrations

```bash
make migrate       # alembic upgrade head
```

`alembic.ini` lives at the repo root; `script_location = backend/alembic` points at the
migration scripts. The M2 initial migration (`20260418_0001_initial.py`) creates the
`users` and `problems` tables plus the `difficulty` enum. New revisions are created
with:

```bash
make revision m="add hint event table"
```

## 5.a Seed the starter problem set

```bash
poetry run python scripts/seed_problems.py
```

Idempotent: re-running upserts by slug instead of creating duplicates. The seed
is the normal way to promote a user to admin in dev too — register a user with
the email you want, then manually `UPDATE users SET is_admin = true WHERE
email = '...'` (there is no admin-promotion endpoint on purpose; admin state is
an operator concern).

## 6. Install frontend dependencies

```bash
cd frontend && npm install && cd ..
```
(Skipped automatically by `setup.sh` until the frontend is scaffolded in M5.)

## 7. Run everything

```bash
make dev           # ./scripts/dev.sh — backend + frontend with live reload
```

The script starts whichever of `backend/` and `frontend/` is scaffolded. Kill with
`Ctrl-C`; both child processes are cleaned up via a trap.

Manual path (two terminals):

```bash
# terminal 1
conda activate coding_coach
cd backend && poetry run uvicorn app.main:app --reload --port 8000

# terminal 2
cd frontend && npm run dev
```

Open http://localhost:5173.

### 7.a PM2 (optional)

If you'd rather manage both processes from one terminal:

```bash
npm install -g pm2
conda activate coding_coach          # PM2 inherits PATH — required
pm2 start ecosystem.config.cjs
pm2 logs                             # tail both
pm2 restart codecoach-backend        # bounce one after `poetry add`
pm2 stop all && pm2 delete all       # tear down
```

PM2 only manages the backend (uvicorn) and frontend (vite). Postgres, Redis, and Ollama
are out of scope — those live in `docker compose` or on the system. File watching is
handled by uvicorn `--reload` and Vite HMR, so PM2's own `watch` flag is intentionally
off in the config to avoid double-reload storms.

## 8. Build sandbox base images (one-time)

```bash
make sandbox-image      # docker build -f backend/sandbox/python.Dockerfile -t codecoach-sandbox-python:latest backend/sandbox
# add more languages as they are implemented
```

Rebuild whenever `backend/sandbox/python.Dockerfile` or `backend/sandbox/runner.py`
changes — the runner and harness are baked into the image.

The runner refuses to execute code if the required sandbox image is missing, with a
clear error message pointing back to this doc.

## 9. Day-to-day

```bash
make format            # ruff --fix + ruff format
make lint              # ruff check + format --check
make typecheck         # mypy strict
make test              # pytest
make test-cov          # pytest with coverage
make check             # lint + typecheck + test — same as CI

make revision m="add hint event table"
make migrate
```

Frontend equivalents (once scaffolded): `npm run lint`, `npm run typecheck`, `npm test`.

## Troubleshooting

- **`ConnectionRefusedError` calling Ollama** → is `ollama serve` running? Check
  `curl http://localhost:11434/api/tags`.
- **Model not found** → `ollama list`; pull the one referenced in `.env`.
- **Docker "permission denied"** on Linux → your user isn't in the `docker` group.
  Add it and re-login, or use rootless Docker.
- **Postgres fails to start** → port 5432 is probably already in use. Change the host
  port mapping in `docker-compose.yml` or stop the other Postgres.
- **Sandbox run hangs** → check `docker ps`; there should never be long-lived
  `codecoach-sandbox-*` containers. If there are, something bypassed the timeout —
  file a bug.
