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

## 2. Create the Conda environment

```bash
conda env create -f environment.yml    # creates `coding_coach`
conda activate coding_coach
```

The env file pins **Python 3.11** and Poetry. All other Python deps come from Poetry so
they can be diff-reviewed in `pyproject.toml` / `poetry.lock`.

## 3. Install backend dependencies

```bash
poetry install
```

This installs FastAPI, SQLAlchemy 2.0, asyncpg, Alembic, Pydantic v2, the Docker SDK,
the Ollama client, Redis client, pytest, ruff, and mypy. See `pyproject.toml` for the
pinned list.

## 4. Start Postgres + Redis for development

```bash
docker compose up -d postgres redis
```

The compose file is dev-only. In a real deployment you'd point at managed services, but
for CodeCoach's "runs entirely on your laptop" goal, dev compose is fine.

Default credentials are generated on first boot and written to `.env.local` (git-ignored).

## 5. Run migrations

```bash
alembic upgrade head
```

## 6. Install frontend dependencies

```bash
cd frontend
npm install
cd ..
```

## 7. Run everything

Simplest path:

```bash
./scripts/dev.sh
```

This starts the FastAPI backend with auto-reload **and** the Vite dev server, piping
both logs to the terminal. Kill with `Ctrl-C` — the script traps signals and shuts down
both processes.

Manual path (two terminals):

```bash
# terminal 1
conda activate coding_coach
uvicorn app.main:app --reload --port 8000

# terminal 2
cd frontend && npm run dev
```

Open http://localhost:5173.

## 8. Build sandbox base images (one-time)

```bash
docker build -t codecoach-sandbox-python:latest -f backend/sandbox/python.Dockerfile backend/sandbox/
# add more languages as they are implemented
```

The runner refuses to execute code if the required sandbox image is missing, with a
clear error message pointing back to this doc.

## 9. Day-to-day

```bash
# format + lint
poetry run ruff check --fix backend
poetry run ruff format backend
poetry run mypy backend/app
cd frontend && npm run lint && npm run typecheck

# tests
poetry run pytest
cd frontend && npm run test

# make a migration
alembic revision --autogenerate -m "add hint event table"
alembic upgrade head
```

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
