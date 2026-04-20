# Handoff — resume here in a new session

## State of the world (last verified 2026-04-20)

- **M0 / M1 / M2 / M4** are ✅ on disk. M4 is uncommitted on `main` pending a
  real end-to-end run (needs Docker Desktop + `make sandbox-image`).
- **M5 core flow** is ✅ on disk (also uncommitted): Tailwind, TanStack
  Query, Monaco editor, `/problems` list, `/problems/:slug` split-pane detail
  with Run button + per-test results panel.
- Ruff currently **segfaults** locally (`poetry run ruff check backend` →
  SIGSEGV). Environment issue, not code. `make check` is blocked until this
  is debugged. Frontend `npm run typecheck` is clean.

## How to confirm in 30 seconds

```bash
git log --oneline -6
make sandbox-image                              # one-time docker build
make up && make migrate
poetry run python scripts/seed_problems.py
make dev                                        # backend on :8000, frontend on :5173
# browse: http://localhost:5173
```

## What's NOT done (pick one and start)

### Seed data enrichment (recommended *first* — blocks nothing, big UX win)
- [ ] Use the **`leetcode` MCP server** (configured in `.mcp.json`, provided by
      `@jinzcdev/leetcode-mcp-server@latest`) to fetch canonical problem data for each
      slug in `backend/app/services/problem_seed.py` (`two-sum`, `valid-parentheses`,
      `reverse-linked-list`, `longest-substring-without-repeating-characters`,
      `number-of-islands`, `climbing-stairs`).
- [ ] Rewrite each `description` as markdown with three sections:
      1. Problem statement (first paragraph from LeetCode)
      2. `## Examples` — at least 2 worked examples with input / output / explanation
      3. `## Constraints` — bulleted list from the LeetCode problem page
- [ ] Expand `test_cases` to cover the examples shown on the LeetCode page **plus**
      a few edge cases (empty input, single element, max-constraint smoke test).
      Keep the existing shape: `[{"input": {...kwargs}, "expected": <value>}, ...]`
      — `input` is splatted as kwargs into the entrypoint (see `backend/sandbox/runner.py::_run_one`).
- [ ] After editing, re-run `poetry run python scripts/seed_problems.py` — the seed
      is idempotent (upserts by slug) so this just refreshes rows in place.
- [ ] **Do NOT** import or hard-code LeetCode's hidden official tests — they aren't
      exposed via the GraphQL API anyway. Only use the examples on the public
      problem page + hand-authored edge cases.
- [ ] Verify in the UI: `make dev`, open `/problems/two-sum`, confirm description
      renders with Examples + Constraints sections (currently `pre-wrap`, so
      markdown shows as plain text — see also the "markdown rendering" follow-up
      in M5 polish).

### M3 — Ollama hint service (recommended next *after* seed enrichment)
- [ ] `backend/app/services/ollama_client.py` — thin async HTTP client for
      `http://localhost:11434/api/generate` and `/api/tags`. Retries +
      timeouts.
- [ ] `backend/app/services/hint_service.py` — ladder-level prompt templates
      (`nudge` → `concept` → `pseudocode` → `targeted` → `explanation`) and
      aggressiveness knob (`subtle` / `balanced` / `explicit`).
- [ ] Redis cache keyed by `sha256(problem_id, code_norm, aggressiveness, level)`.
- [ ] `POST /sessions/{id}/hint` endpoint. Needs a `Session` model first.
- [ ] New Alembic revision for `sessions` + `hint_events` tables.
- [ ] Tests with a fake Ollama server (httpx's `MockTransport`).

### M4-followups — sandbox polish + tests
- [ ] Docker-gated integration test (`backend/tests/test_sandbox.py`) that
      actually runs a real container against the `two-sum` problem and
      asserts network-disabled / non-root / timeout behaviour.
- [ ] Wire `make check` to skip / run that test based on `docker info`.
- [ ] Persist runs to a `run_results` table once the `Session` model lands
      (today's endpoint is stateless on purpose).

### M5 — follow-up polish (deferred per user preference)
- [ ] Port login/register pages from legacy CSS to Tailwind.
- [ ] Delete `frontend/src/pages/Home.tsx` (unused after router change).
- [ ] Markdown rendering for `Problem.description` (currently `pre-wrap`).
- [ ] Keyboard shortcut for Run (e.g. ⌘⏎).
- [ ] Generate TS types from `/openapi.json` so `api.ts` stays in sync.
- [ ] Vitest + Testing Library for the list/detail components.
- [ ] Optional shadcn/ui adoption — confirm with user before pulling it in.

### Ruff segfault
- [ ] Root-cause the local `ruff check backend` SIGSEGV. Try: reinstall ruff
      in the conda env, pin version, run under `arch -arm64` / `arch -x86_64`
      to rule out rosetta, or bisect files.

## MCP servers available to the next session

- `context7` — library docs (FastAPI, React, etc.)
- `playwright` — drive a real browser for UI smoke-tests
- `postgres` — read-only SQL introspection against the dev DB
- `leetcode` — **newly added** (`@jinzcdev/leetcode-mcp-server`). Use its tools to
  fetch problem text, examples, constraints, and tags. No credentials needed for
  public problems. First thing to do in a fresh session: run `/mcp` and approve it if
  it isn't already green.

## Things the next session should be aware of

- **User preference (persisted):** ship runnable end-to-end features first,
  polish/tests/lint later. See `AGENTS.md §4.2` and memory
  `feedback_implementation_first.md`. Don't spend a session porting working
  pages to Tailwind before the next feature works.
- **Sandbox image** is NOT auto-built. If a learner presses Run before
  `make sandbox-image`, the API returns `status: harness_error` with a
  message pointing at the exact build command.
- **bcrypt pin**: `bcrypt ~4.0.1` in `pyproject.toml`. Passlib 1.7.4's bcrypt
  backend reads `bcrypt.__about__` which was removed in bcrypt 5.x. Don't
  unpin without switching to argon2 or a newer passlib.
- **Testcontainer loop scope**: `asyncio_default_fixture_loop_scope = "module"`
  in `pyproject.toml`; every async fixture in `backend/tests/conftest.py`
  sets `loop_scope="module"`. Test clients use `NullPool` because pooled
  asyncpg connections crash across pytest's per-test event loops.
- **App factory pattern**: `backend/app/main.py` builds the engine +
  sessionmaker **eagerly** (outside lifespan) because httpx `ASGITransport`
  skips the lifespan hook. Don't move engine creation into lifespan.
- **Runs router** (`backend/app/api/runs.py`) shares `prefix="/problems"`
  with the problems router. FastAPI resolves by method+path; keep that in
  mind when adding more nested routes.
- **Entrypoint extraction**: `/problems/{slug}/run` finds the first
  top-level `def` in `starter_code["python"]` and calls that on the user's
  submission. New problems must follow that convention or the run returns
  `missing_entrypoint`.
- **Test cases shape**: `[{"input": {...kwargs}, "expected": <value>}, ...]`.
  `input` is splatted as keyword args into the entrypoint; see
  `backend/sandbox/runner.py::_run_one`.
- **Admin promotion** is intentional DB-only: `UPDATE users SET is_admin =
  true WHERE email = '...'`. No endpoint for this; operator concern.
- **Data persistence**: Postgres + Redis bind-mount to `./data/` (git-ignored).
  Changing `POSTGRES_USER`/`_PASSWORD`/`_DB` requires `rm -rf data/postgres`.

## Files that are the best entry points for each concern

| If you want to… | Start with |
|---|---|
| Understand the backend shape | [backend/app/main.py](backend/app/main.py) |
| Add a new endpoint | copy [backend/app/api/problems.py](backend/app/api/problems.py) |
| Add a new model | [backend/app/db/models/problem.py](backend/app/db/models/problem.py) + the initial Alembic revision |
| Understand auth | [backend/app/core/security.py](backend/app/core/security.py) + [backend/app/api/deps.py](backend/app/api/deps.py) |
| Touch the sandbox path | [backend/app/services/sandbox_runner.py](backend/app/services/sandbox_runner.py) + [backend/sandbox/runner.py](backend/sandbox/runner.py) + [backend/sandbox/python.Dockerfile](backend/sandbox/python.Dockerfile) |
| Change the validator | [backend/app/services/validator.py](backend/app/services/validator.py) + [backend/tests/test_validator.py](backend/tests/test_validator.py) |
| Run something end-to-end | [scripts/dev.sh](scripts/dev.sh) or [ecosystem.config.cjs](ecosystem.config.cjs) |
| Understand the sandbox contract | [docs/security.md](docs/security.md) |
| Understand hints (before M3) | [docs/hint-ladder.md](docs/hint-ladder.md) |
| Problem browser UI | [frontend/src/pages/ProblemsList.tsx](frontend/src/pages/ProblemsList.tsx) |
| Editor + Run panel | [frontend/src/pages/ProblemDetail.tsx](frontend/src/pages/ProblemDetail.tsx) |
| Frontend API contract | [frontend/src/api.ts](frontend/src/api.ts) |
