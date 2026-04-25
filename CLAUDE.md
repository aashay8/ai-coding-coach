# CodeCoach — Agent Instructions

Read this file first. It is the only file you need to load at session start.
Use the knowledge graph below to decide which additional files to read for each task.

---

## Non-negotiables (hard stops)

1. **Local-only LLMs.** Ollama at `http://localhost:11434`. No cloud inference, ever.
2. **No paid APIs.** Free, local dependencies only.
3. **User code: Docker only.** Non-root, `--network none`, resource-capped, ephemeral container. Never on the host (`subprocess`/`exec`/`eval` on user strings = security bug).
4. **App runs on host** via Conda env `coding_coach` + Poetry. Docker is for sandbox + dev Postgres/Redis only.
5. **Postgres only.** No SQLite, MongoDB, DuckDB — not even for tests.
6. **Do not read/write files listed in `.claudeignore`.**

Violating any of the above: **stop and ask**.

---

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python 3.11, FastAPI, SQLAlchemy 2.0 async, asyncpg, Alembic, Pydantic v2 |
| Auth | JWT HS256, bcrypt (`bcrypt~=4.0.1` — pinned, see quirks below) |
| Cache | Redis 7+ |
| LLM | Ollama HTTP client (local only, `http://localhost:11434`) |
| Sandbox | `docker` Python SDK |
| Frontend | React 18 + Vite 5 + TypeScript, TanStack Query v5, Tailwind CSS v3, Monaco editor |
| Env | Conda env `coding_coach` + Poetry; `make dev` runs both services |

---

## Knowledge graph — what to read per task

| Task | Files to read first |
|---|---|
| Adding/changing a backend route | `backend/app/api/<router>.py`, `backend/app/schemas/`, `backend/app/repos/` |
| DB schema change / migration | `backend/app/db/models/`, latest file in `backend/alembic/versions/` |
| Hint service / LLM prompts | `backend/app/services/hint_service.py`, `docs/hint-ladder.md` |
| Sandbox / code execution | `backend/app/services/sandbox_runner.py`, `backend/app/services/validator.py`, `docs/security.md` |
| Auth flows | `backend/app/core/security.py`, `backend/app/api/auth.py` |
| Config / env vars | `backend/app/core/config.py`, `.env.example` |
| Frontend pages | `frontend/src/pages/*.tsx`, `frontend/src/api.ts` |
| Frontend components / hooks | `frontend/src/components/`, `frontend/src/hooks/` |
| Full request flows / data model | `docs/architecture.md` |
| API endpoints reference | `docs/api.md` (human), `http://localhost:8000/docs` (live Swagger) |
| Security threat model | `docs/security.md` |
| Hint ladder levels + aggressiveness | `docs/hint-ladder.md` |
| Local setup / prerequisites | `docs/setup.md` |

---

## Repository layout

```
backend/app/
├── api/          # HTTP routers (auth, problems, sessions, runs)
├── core/         # config, security, logging
├── db/models/    # SQLAlchemy models
├── schemas/      # Pydantic v2 request/response
├── services/     # hint_service, ollama_client, validator, sandbox_runner
├── repos/        # repository-pattern DB access
└── cache/        # Redis client

frontend/src/
├── pages/        # route-level components
├── components/   # reusable UI
├── api.ts        # typed API client (single source of truth for all backend calls)
└── auth.tsx      # auth context

docs/
├── architecture.md   # component diagram, request flows, data model
├── security.md       # sandbox threat model, hardening checklist
├── hint-ladder.md    # hint levels, aggressiveness spec, caching rules
├── api.md            # human-readable API reference
└── setup.md          # local dev walkthrough
```

---

## Working rules

- Async end-to-end: `async def` routes, `AsyncSession`, `httpx.AsyncClient`.
- Type-hint every function signature. `from __future__ import annotations` at top of each file.
- Pydantic v2 for all request/response payloads — no bare dicts across boundaries.
- No `print()` — use `logging` configured in `app/core/logging.py`.
- Strict TS (`"strict": true`). TanStack Query for data fetching; Zod for network boundary validation.
- Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`, `perf:`).
- Run `make check` (ruff + mypy + pytest) before calling backend changes done.
- Run eslint + prettier before calling frontend changes done.
- If you touch UI, verify in a real browser (Playwright MCP). Type-checks alone are not proof.
- Ship implementation first, polish later. YAGNI strictly enforced.
- No comments that describe what code does — only WHY for non-obvious decisions.

---

## Security rules

- Sandbox is the real security boundary. Validator (`validator.py`) is defense in depth only.
- Never `shell=True` or pass user text as shell arguments. Use `docker` SDK kwargs.
- Never `docker run --privileged`, `--cap-add`, `--network host`, or `--pid=host`.
- Ollama responses are untrusted text: no `eval`, no SQL/shell injection, no `dangerouslySetInnerHTML`.
- Rate-limit Ollama per user; cache hints in Redis keyed by `sha256(problem_id | normalized_code | aggressiveness | level)`.

---

## Current status (as of 2026-04-25)

| Milestone | Status |
|---|---|
| M0–M5 | ✅ done — scaffolding, backend skeleton, auth, hint service, sandbox, frontend shell |
| M6 — Coach UX | ⏳ next — hint panel + aggressiveness picker wired to M3, session journal |
| M7 — Spaced revisit + polish | ⏳ later |

**M6 tasks (next up):**
- `frontend/src/api.ts` — add `createSession` and `getHint` typed wrappers
- `ProblemDetail.tsx` — "Get hint" button, aggressiveness picker (subtle/balanced/explicit), hint panel rendering Markdown
- Session journal view (inline panel: ladder level, "Next hint" → `advance=true`)

---

## Environment quirks

- **Use `conda activate coding_coach` before running Python.** `poetry run python` segfaults on this machine. Call `python` / `pytest` / `alembic` directly after activating.
- **bcrypt pinned at `~4.0.1`.** Passlib 1.7.4 reads `bcrypt.__about__`, which bcrypt ≥ 4.1 removed. Don't unpin without switching to argon2 or a newer passlib.
- **App factory is eager, not lifespan.** Engine, sessionmaker, Ollama client, Redis, HintService are built at import time in `backend/app/main.py` because `httpx.ASGITransport` skips the lifespan hook. Don't move that setup into `lifespan`.
- **Event loop scope.** `asyncio_default_fixture_loop_scope = "module"` in `pyproject.toml`. Async fixtures in `backend/tests/conftest.py` use `loop_scope="module"`. Test clients use `NullPool` — pooled asyncpg connections crash across pytest's per-test event loops.
- **Admin promotion is manual.** `UPDATE users SET is_admin = true WHERE email = '…'` — no endpoint by design.
- **Entrypoint extraction.** `POST /api/v1/problems/{slug}/run` finds the first top-level `def` in `starter_code["python"]` as the entrypoint. New problems must follow that convention or run returns `missing_entrypoint`. Test cases: `[{"input": {...kwargs}, "expected": <value>}]` — `input` is splatted as kwargs.
- **Data persistence.** Postgres + Redis bind-mount to `./data/` (git-ignored). Changing `POSTGRES_USER`/`_PASSWORD`/`_DB` requires `rm -rf data/postgres`.
- **Ruff segfaults locally** when run against `backend/`. `make check` is blocked on this. Frontend `npm run typecheck` is clean.

---

## Available MCP servers

| Server | Use |
|---|---|
| `context7` | Fresh docs for FastAPI, SQLAlchemy, React, Tailwind, TanStack Query, etc. |
| `playwright` | Drive a real browser for UI smoke-tests |
| `postgres` | Read-only SQL introspection against the dev DB |
| `leetcode` | Pull canonical problem text, examples, constraints, tags |

---

## Quick start

```bash
conda activate coding_coach
make sandbox-image       # one-time; needs Docker Desktop
make up && make migrate  # starts Postgres + Redis, applies migrations
python scripts/seed_problems.py
make dev                 # backend :8000, frontend :5173
```
