# CodeCoach

A privacy-first, budget-friendly coding tutor for **interview-style practice**.
Write code in the browser, get AI-powered hints and explanations from a **local Ollama model**,
and run your solution inside an **isolated Docker sandbox** — never on the host.

> **Core values (never violated):**
> - 100% local & private — no cloud LLMs (no OpenAI / Anthropic / Gemini / Grok / …). Only Ollama at `http://localhost:11434`.
> - Budget-friendly — no paid APIs, anywhere.
> - Secure by default — user-submitted code executes only inside short-lived, resource-capped, network-disabled Docker containers.
> - Runs locally via a Conda env (`coding_coach`) with Poetry-managed Python dependencies.

---

## Table of contents

- [Status snapshot](#status-snapshot)
- [Features (full vision)](#features-full-vision)
- [Architecture at a glance](#architecture-at-a-glance)
- [Tech stack](#tech-stack)
- [Repository layout](#repository-layout)
- [Local setup](#local-setup)
- [API reference](#api-reference)
- [Recommended MCP servers for development](#recommended-mcp-servers-for-development)
- [Roadmap](#roadmap)
- [Contributing & agent rules](#contributing--agent-rules)

---

## Status snapshot

Milestones M0–M5 + M3 are **implemented and runnable locally**. See the
[Roadmap](#roadmap) for what's next.

What works today:
- **Local email+password auth** (`/api/v1/auth/*`), JWT bearer, auto-logout on 401.
- **Problem library** — 6 seeded problems (two-sum, valid-parentheses,
  reverse-linked-list, longest-substring-without-repeating-characters,
  number-of-islands, climbing-stairs) with markdown descriptions (problem /
  examples / constraints) and hidden test cases.
- **LeetCode-style browser + editor** — list + filter + split-pane detail
  page, Monaco editor, Tailwind + typography-rendered markdown.
- **Sandboxed Run** — `POST /api/v1/problems/{slug}/run` executes the learner's
  code in a non-root, network-less, CPU/memory/time-capped Docker container.
- **Hint service (M3)** — `POST /api/v1/sessions` + `POST /api/v1/sessions/{id}/hint`
  walk a 6-level ladder (silent → full explanation) against a local Ollama model,
  with an aggressiveness knob and Redis-cached responses keyed by
  `sha256(problem_id, normalized_code, aggressiveness, level)`.

What's still planned:
- **Frontend hint panel** — backend is live; the UI button + aggressiveness
  picker are the next piece.
- **Session journal** — persist each hint/run per session.
- **Spaced revisit** — resurface problems the learner struggled on.

## Features (full vision)

- **Problem library** — curated interview-style problems (arrays, strings, graphs, DP, system-design-lite, …) with difficulty, tags, and hidden test cases.
- **In-browser editor** — Monaco-powered editor with syntax highlighting, multi-language starter templates, and autosave.
- **AI Coach (local)** — progressive hints from a local Ollama model:
  - *Nudge* → *Conceptual hint* → *Pseudocode* → *Targeted code suggestion* → *Full explanation*.
  - User-adjustable **hint aggressiveness** (e.g. `subtle`, `balanced`, `explicit`).
- **Safe code execution** — server validates code, ships it to an ephemeral Docker container (no network, read-only FS except `/tmp`, CPU + memory + wall-time caps, non-root user), streams stdout/stderr + test results back.
- **Session journal** — every attempt, hint used, and outcome is logged so the learner can review their pattern of struggle & growth.
- **Spaced revisit** — problems the learner stumbled on resurface on a spaced-repetition-ish schedule.
- **Auth** — simple local email+password JWT auth; everything stays on-device.

## Architecture at a glance

```
┌────────────────────────┐      ┌──────────────────────────────┐
│  React + Vite (TS)     │◀───▶│  FastAPI backend             │
│  TanStack Query, Zod   │ HTTP │  (Pydantic v2, SQLAlchemy)   │
│  Monaco editor         │      └──────┬──────────┬────────────┘
└────────────────────────┘             │          │
                                       │          │
                                       ▼          ▼
                              ┌───────────┐  ┌─────────────┐
                              │ Postgres  │  │ Redis cache │
                              └───────────┘  └─────────────┘
                                       │
                                       ▼
            ┌──────────────────────────────────────────────┐
            │  Services                                    │
            │  ├─ OllamaClient  → http://localhost:11434   │
            │  ├─ HintService   (progressive hint ladder)  │
            │  ├─ Validator     (AST + regex allowlist)    │
            │  └─ SandboxRunner (docker SDK, ephemeral)    │
            └──────────────────────────────────────────────┘
                                       │
                                       ▼
                              ┌───────────────────┐
                              │  Docker engine    │
                              │  (user-code only) │
                              └───────────────────┘
```

See [`docs/architecture.md`](docs/architecture.md) and [`docs/security.md`](docs/security.md) for deeper dives.

## Tech stack

**Backend**
- FastAPI (Python **3.11+**)
- PostgreSQL via **SQLAlchemy 2.0 + asyncpg**
- **Alembic** for migrations
- **Docker SDK** (`docker` Python lib) for the sandbox
- **Ollama** (HTTP client) — local models only
- Pydantic v2
- Simple JWT auth (FastAPI dependency, `pyjwt` or `python-jose`)

**Frontend**
- **React + Vite + TypeScript**
- **TanStack Query**, **Zod**, React Hook Form
- **Tailwind CSS** (shadcn/ui optional — confirm before adopting)
- Monaco editor (code editor)

**Infra / dev**
- **Conda** env `coding_coach` → **Poetry** for Python packages inside it
- **Docker** for the user-code sandbox (and optionally Postgres + Redis in dev via `docker-compose.yml`)
- **Postgres** is the only database

**LLM**
- **Ollama** (local) only. Suggested starter models: `qwen2.5-coder`, `deepseek-coder-v2`, `llama3.1` — user picks whichever fits their hardware.

## Repository layout

> Directories below will be fleshed out in later iterations. This is the **target** layout — it is intentionally documented up front so contributors (human and AI) align on conventions from day one.

```
coding_coach_2/
├── README.md                  # this file
├── AGENTS.md                  # generic coding-agent rules (Cursor, Windsurf, Claude, etc.)
├── CLAUDE.md                  # Claude-Code-specific pointer (delegates to AGENTS.md)
├── .editorconfig
├── .gitignore
├── Makefile                   # standardized dev commands (`make help`)
├── environment.yml            # Conda env definition (`coding_coach`)
├── pyproject.toml             # Poetry deps + ruff/mypy/pytest/coverage config
├── .pre-commit-config.yaml    # pre-commit hooks (ruff, mypy, gitleaks, hygiene)
├── .env.example               # documented environment variables
├── docker-compose.yml         # Postgres + Redis (dev services only)
├── .github/
│   ├── workflows/ci.yml       # lint + typecheck + tests on PR / push
│   ├── dependabot.yml         # grouped weekly dep updates
│   └── PULL_REQUEST_TEMPLATE.md
│
├── docs/
│   ├── architecture.md        # component diagram + request flow
│   ├── security.md            # sandbox threat model & hardening checklist
│   ├── hint-ladder.md         # hint aggressiveness spec
│   └── setup.md               # detailed local-dev walkthrough
│
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI entrypoint
│   │   ├── api/               # HTTP routers (auth, problems, sessions, hints, execute)
│   │   ├── core/              # config, security, logging
│   │   ├── db/                # SQLAlchemy base, session, models
│   │   ├── schemas/           # Pydantic v2 request/response models
│   │   ├── services/          # ollama_client, hint_service, validator, sandbox_runner
│   │   ├── repos/             # repository-pattern data access
│   │   └── cache/             # redis client & keying helpers
│   ├── alembic/               # migrations
│   ├── sandbox/               # Dockerfiles for exec containers (python, node, ...)
│   └── tests/
│
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── routes/
│   │   ├── components/        # Editor, HintPanel, ProblemPanel, ui/
│   │   ├── features/          # auth, problems, sessions, hints
│   │   ├── lib/               # api client, queryClient, zod schemas
│   │   └── hooks/
│   └── tests/
│
└── scripts/
    ├── setup.sh               # one-shot: conda env + poetry install + npm install
    └── dev.sh                 # run backend + frontend concurrently
```

## Local setup

> Full walkthrough in [`docs/setup.md`](docs/setup.md). Short version below.

**Prerequisites**
- macOS / Linux (Windows via WSL2)
- [Miniconda / Anaconda](https://docs.conda.io/)
- [Poetry](https://python-poetry.org/)
- [Docker Desktop](https://www.docker.com/) (running)
- [Ollama](https://ollama.com/) running locally with at least one coding model pulled, e.g. `ollama pull qwen2.5-coder`
- Node.js 20+ (via `nvm` or `fnm`)

**Bootstrap**

```bash
# One-shot: creates the Conda env, installs Poetry deps, installs pre-commit hooks,
# copies .env.example → .env. Idempotent — safe to re-run.
./scripts/setup.sh

# Start dev services (Postgres + Redis, bind-mounted to ./data/)
make up

# Apply migrations (first time only; later only when new revisions land)
make migrate

# Seed the starter problem set (idempotent upsert-by-slug)
poetry run python scripts/seed_problems.py

# Install frontend deps (first time only)
cd frontend && npm install && cd ..

# Run backend + frontend with live reload
make dev
```

**Dev data lives in `./data/`.** Postgres and Redis are bind-mounted to `./data/postgres`
and `./data/redis` (git-ignored). To wipe state when you change credentials or want a
clean slate: `docker compose down && rm -rf data/postgres data/redis && make up`.

**PM2 option.** If you prefer a process manager over two terminals, an
[`ecosystem.config.cjs`](ecosystem.config.cjs) is included:

```bash
npm install -g pm2
conda activate coding_coach   # PM2 inherits PATH — poetry must resolve from this env
pm2 start ecosystem.config.cjs
pm2 status                    # see both apps
pm2 logs                      # tail combined logs
pm2 stop all && pm2 delete all
```

PM2 only manages the backend (uvicorn) and frontend (vite) — Postgres, Redis, and
Ollama stay under `docker compose` / system services.

**Frontend.** [`frontend/`](frontend/) is a Vite + React + TypeScript app.
Routes: `/login`, `/register`, `/problems` (list, filterable by
difficulty/tag), `/problems/:slug` (LeetCode-style split pane — description
left, Monaco editor + Run button + per-test results right). JWT is kept in
`localStorage`; Vite proxies `/auth`, `/problems`, `/health` to
`localhost:8000` so no CORS headaches in dev. Stack: Tailwind CSS,
TanStack Query, `@monaco-editor/react`, `react-router-dom`.

**Run user code.** Before the first **Run**, build the sandbox image once:

```bash
make sandbox-image      # docker build backend/sandbox → codecoach-sandbox-python:latest
```

Docker Desktop must be running. Each submission is executed in an ephemeral
container with no network, read-only FS, non-root user, dropped capabilities,
and CPU/memory/wall-clock caps — see [`docs/security.md`](docs/security.md).

**Common Make targets**

| Target | What it does |
|---|---|
| `make install` | `poetry install` + (if present) `npm install` in `frontend/` |
| `make up` / `make down` | Start / stop dev Postgres + Redis |
| `make migrate` | `alembic upgrade head` |
| `make lint` / `make format` | Ruff lint / auto-fix + format |
| `make typecheck` | `mypy` on `backend/app` |
| `make test` / `make test-cov` | Pytest (+ coverage) |
| `make check` | `lint` + `typecheck` + `test` — same as CI |
| `make dev` | Run backend + frontend (if scaffolded) with reload |

`make help` lists all targets.

## Recommended MCP servers for development

Model Context Protocol (MCP) servers let your coding agent reach tools and data beyond file editing.
The list below sticks to **free, local, and privacy-respecting** servers — consistent with CodeCoach's values.

| MCP server | Why it helps here | Notes |
|---|---|---|
| **Postgres MCP** (`@modelcontextprotocol/server-postgres` or `crystaldba/postgres-mcp`) | Inspect schema, run read-only queries, verify migrations without leaving the agent. | Point it at the dev DB connection string from `docker-compose.yml`. |
| **Filesystem MCP** (`@modelcontextprotocol/server-filesystem`) | Scoped read/write to the repo for agents that don't have native file tools. | Claude Code already has file tools — skip it there. |
| **Git MCP** (`@modelcontextprotocol/server-git` or `cyanheads/git-mcp-server`) | Diff/log/blame from the agent — useful once the repo has history. | Read-only mode recommended. |
| **Docker MCP** (e.g. `ckreiling/mcp-server-docker`) | Inspect containers, images, and logs while debugging the sandbox runner. | Keep it read-only; do **not** let the agent spawn containers autonomously. |
| **Fetch MCP** (`@modelcontextprotocol/server-fetch`) | Pull a single URL's contents (docs pages) on demand. | Prefer over a generic "web search" — less surprise network traffic. |
| **Context7 MCP** (`@upstash/context7-mcp`) | Fresh, version-pinned docs for FastAPI, SQLAlchemy, React, Vite, TanStack Query, etc. Cuts down on hallucinated APIs. | Free tier is sufficient. |
| **Playwright MCP** (`@playwright/mcp` / `microsoft/playwright-mcp`) | Drive the frontend in a real browser for smoke-testing the editor + hint panel. | Useful once the UI exists. |
| **Ollama MCP** (e.g. `rawveg/ollama-mcp` or community equivalents) | List local models, check that the model CodeCoach expects is actually pulled, warm it up. | Optional — a direct HTTP call works too. |

**Explicitly avoided:** any MCP server that requires a paid API key, ships data to a third party, or proxies cloud LLMs.

See [`docs/mcp.md`](docs/mcp.md) for the current config. A project-scope
[`.mcp.json`](.mcp.json) ships with Context7, Playwright, and Postgres wired up via
`npx` — Claude Code will prompt to approve them on first load.

## API reference

- Live Swagger UI — <http://localhost:8000/docs> (when `make dev` is running).
- Committed OpenAPI spec — [`docs/openapi.json`](docs/openapi.json). Regenerate with
  `poetry run python scripts/export_openapi.py`.
- Human-friendly overview — [`docs/api.md`](docs/api.md).
- All learner-facing routes mount under `/api/v1/*`. `/health` stays at the root.

## Roadmap

1. **M0 — Scaffolding** ✅ — docs + rules only.
2. **M1 — Backend skeleton** ✅ — FastAPI app factory, Pydantic settings, JSON logging, async SQLAlchemy session, `GET /health` (DB + Redis + Ollama status), Alembic async plumbing, testcontainer-backed test suite.
3. **M2 — Auth + problems** ✅ — `User` / `Problem` models, initial Alembic migration, bcrypt password hashing, HS256 JWT, `/auth/register` + `/auth/token` + `/auth/me`, `/problems` list/detail (authed) + admin-only create, and a seed script (`scripts/seed_problems.py`) that idempotently loads a starter problem set.
4. **M3 — Ollama hint service** ✅ — `OllamaClient`, 6-level hint ladder, `subtle`/`balanced`/`explicit` aggressiveness, Redis-cached responses, `POST /api/v1/sessions` + `POST /api/v1/sessions/{id}/hint`. Frontend hint panel lands in M6.
5. **M4 — Sandbox runner** ✅ — AST validator + Docker execution with non-root user, `--network none`, read-only FS, CPU/memory/PIDs/wall-clock caps; `POST /problems/{slug}/run` returns per-test results. Build the image once via `make sandbox-image`.
6. **M5 — Frontend shell** ✅ — Vite + React + TS scaffold, Tailwind (with `@tailwindcss/typography` for markdown descriptions), TanStack Query, login/register, `/problems` browser (filter by difficulty/tag), and `/problems/:slug` LeetCode-style split pane with Monaco editor + Run button + per-test results. 401s auto-redirect to `/login`.
7. **M6 — Coach UX** — hint panel, aggressiveness slider, session journal, "Get hint" button wired to the M3 backend.
8. **M7 — Spaced revisit + polish** — scheduled re-surfacing, keyboard shortcuts, a11y pass.

## Contributing & agent rules

- Human contributors: read [`docs/architecture.md`](docs/architecture.md) and [`docs/security.md`](docs/security.md) first.
- Coding agents (Cursor, Windsurf, Claude Code, Aider, Cline, Codex-style, …): read **[`AGENTS.md`](AGENTS.md)** before making changes. It is the single source of truth for conventions, and overrides any conflicting default behavior.
