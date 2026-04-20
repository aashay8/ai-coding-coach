# Architecture

CodeCoach is a small, **local-first** web app built around three ideas:

1. A **FastAPI backend** exposes REST endpoints for auth, problems, sessions, hints, and code execution.
2. A **React + Vite frontend** provides the editor, hint panel, and session journal.
3. Every **AI interaction** goes to a **local Ollama** instance; every **code execution** goes to an **ephemeral Docker container**.

Nothing leaves the machine.

## Component diagram

```
 ┌──────────────────────────── Browser ────────────────────────────┐
 │  React + Vite (TypeScript)                                      │
 │  ├─ Monaco editor                                               │
 │  ├─ HintPanel (aggressiveness slider, hint ladder)              │
 │  ├─ ProblemPanel (prompt, examples, constraints)                │
 │  ├─ SessionJournal                                              │
 │  └─ TanStack Query + Zod validated API client                   │
 └────────────────────────────────┬────────────────────────────────┘
                                  │ HTTPS-ish (localhost)
                                  ▼
 ┌──────────────────────────── FastAPI ────────────────────────────┐
 │  app/                                                           │
 │  ├─ api/        routers: auth, problems, sessions, hints, exec  │
 │  ├─ core/       config, security, logging                       │
 │  ├─ schemas/    Pydantic v2 request/response models             │
 │  ├─ db/         SQLAlchemy 2.0 async models & session           │
 │  ├─ repos/      DB access (repository pattern)                  │
 │  ├─ cache/      Redis client + keying                           │
 │  └─ services/                                                   │
 │      ├─ ollama_client.py    → http://localhost:11434            │
 │      ├─ hint_service.py     (hint ladder + aggressiveness)      │
 │      ├─ validator.py        (AST + policy — defense in depth)   │
 │      └─ sandbox_runner.py   (docker SDK, ephemeral containers)  │
 └──────────┬──────────────────────┬─────────────────────┬─────────┘
            │                      │                     │
            ▼                      ▼                     ▼
   ┌────────────────┐   ┌──────────────────┐   ┌──────────────────┐
   │  Postgres      │   │  Redis (cache)   │   │  Ollama          │
   │  (SQLAlchemy)  │   │                  │   │  localhost:11434 │
   └────────────────┘   └──────────────────┘   └──────────────────┘
                                       │
                                       ▼
                          ┌────────────────────────────┐
                          │  Docker engine             │
                          │  ephemeral run containers  │
                          │  --network none            │
                          │  read-only rootfs          │
                          │  non-root user             │
                          │  cpu/mem/time limits       │
                          └────────────────────────────┘
```

## HTTP surface

All learner-facing routes mount under `/api/v1/*` (`backend/app/main.py`). Ops
stays at the root (`/health`) so probes are independent of the API version. The
prefix leaves room for `/api/v2` during a future migration and keeps backend
paths from colliding with SPA paths like `/problems/:slug`.

The authoritative spec is [`openapi.json`](openapi.json); [`api.md`](api.md)
is the short human version.

## Request flow: "give me a hint" (M3 — implemented)

1. The learner creates a session once per problem:
   `POST /api/v1/sessions {problem_slug, aggressiveness}`. The server picks a
   starting ladder level from `LADDER_START[aggressiveness]` (see
   `backend/app/db/models/learner_session.py`).
2. The learner asks for a hint:
   `POST /api/v1/sessions/{id}/hint {code, advance}`. `advance=true` bumps
   `current_level` on the row (capped at `MAX_LEVEL = 5`) before the model is
   called. Cross-user session access returns **404** (not 403) so session IDs
   aren't enumerable.
3. `HintService.get_hint` (`backend/app/services/hint_service.py`):
   - computes `key = "hint:" + sha256(problem_id | _normalize_code(code) | aggressiveness | level)`,
   - reads Redis — on hit, returns immediately with `cached=true`,
   - on miss, builds a two-part prompt: a system message carrying the
     per-level rule + aggressiveness guardrail, and a user message with the
     problem description + fenced code + the task line,
   - calls `OllamaClient.generate(prompt, system=system)`, which POSTs to
     `{OLLAMA_BASE_URL}/api/generate` with `stream=false`,
   - writes the response to Redis with a 24h TTL (best-effort — cache write
     failures are logged but don't fail the request),
   - returns `HintResult(level, content, cached=false)`.
4. Ollama failures (unreachable, model not pulled) raise `OllamaError`, which
   the router converts to **503** — the frontend can render "hint service
   unavailable" without treating it as a learner error.
5. The client renders `content` as **plain Markdown** via `react-markdown`
   (`frontend/src/pages/ProblemDetail.tsx`) — never HTML injection.

`_normalize_code` strips `#` comments and collapses whitespace, so comment-only
or cosmetic edits hit the cache. See [`hint-ladder.md`](hint-ladder.md) for the
per-level rule text and starting rungs.

## Request flow: "run my code"

As of M4 the run endpoint is **stateless** — it returns per-test results to the
caller but does not persist `RunResult` rows. Persistence lands with the
`Session` model in M6.

1. User clicks **Run**. The client POSTs to `POST /problems/{slug}/run` with
   `{language: "python", code: "<source>"}`. Requires a bearer token.
2. The endpoint loads the `Problem` by slug, extracts the first top-level
   `def` from `starter_code["python"]` as the entrypoint name (so problems
   don't have to carry a separate "entrypoint" column), and hands off to the
   `SandboxRunner`.
3. `Validator` performs an AST-level early-reject pass (forbidden imports,
   `eval` / `exec` / `open` / `os.system` / `shutil.rmtree` / …). **Defense
   in depth — the sandbox is the real boundary.** A reject returns status
   `rejected` with a learner-readable reason; no container is launched.
4. `SandboxRunner` (`backend/app/services/sandbox_runner.py`):
   - materializes a per-run host dir under `<tmpdir>/codecoach/runs/<uuid>/`
     containing `user_code.py` and `runner.json` (entrypoint + test cases +
     per-test timeout),
   - launches the `codecoach-sandbox-python:latest` image (build with
     `make sandbox-image`) with:
     - `network_disabled=True`
     - `read_only=True` rootfs + `tmpfs={"/tmp": "size=64m"}`
     - `mem_limit=256m`, `memswap_limit=256m`, `nano_cpus=1_000_000_000`,
       `pids_limit=64`
     - `user="1000:1000"`, `cap_drop=["ALL"]`,
       `security_opt=["no-new-privileges:true"]`
     - the per-run host dir bind-mounted **read-only** at `/work`,
     - `auto_remove=False` (the runner removes manually in a `finally` so it
       can still read logs after exit),
   - enforces a host wall-clock cap via `container.wait(timeout=…)`; on
     timeout the runner `kill`s the container and returns
     `status: overall_timeout`.
5. The in-container harness (`backend/sandbox/runner.py`):
   - imports `user_code.py`, looks up the entrypoint,
   - runs each test case with a per-test `SIGALRM` so a single runaway case
     can't burn the whole budget,
   - compares `output` to `expected` via the matcher below,
   - emits one JSON line on stdout describing the overall status and every
     per-test `{status, passed, expected, output, stdout, stderr,
     duration_ms, error}`.

### Matching policy

`output == expected` is too strict to be a fair judge. The harness first
**normalizes** both sides (tuples → lists, sets → sorted lists, dicts
recursed), then applies a per-test strategy declared on the test case via
the optional `"match"` key:

| Strategy | Semantics | Use when |
|---|---|---|
| `"exact"` (default) | Deep equality with `math.isclose` float tolerance (`rel_tol=1e-9`), NaN-equal, `bool` ≠ `int`. | Canonical answers — counts, booleans, ordered sequences. |
| `"unordered"` | Top-level list compared as a multiset. Nested structure is still exact. | Problems that accept any ordering of the top-level answer (e.g. Two-Sum: "you may return the answer in any order"). |
| `"set"` | Top-level list collapsed to a set (duplicates ignored). Requires hashable elements. | Set-style answers where duplicates are meaningless. |
| `"approx"` | Same as `"exact"` but with looser tolerances (`rel_tol=1e-6`). | Floating-point problems where the learner's algorithm may diverge in the last few digits. |

Unknown strategies fail the case — a loud signal that the seed data is
broken. The normalization layer fixes the original-sin bug where a learner
who returned `(0, 1)` saw the UI render an identical `[0, 1]` for both
output and expected yet their test still failed.

Unit tests live in `backend/tests/test_sandbox_matcher.py` and cover every
strategy plus the normalization table; they run against the harness module
directly so you don't need Docker to iterate on judging logic.
6. The runner parses the last stdout line, removes the container, wipes the
   host run dir, and returns a `RunResponse` to the client.
7. The frontend renders the per-test rows in the results panel (expanded
   automatically when a test fails).

## Data model

Tables that exist today (after M3):

- `User(id, email, password_hash, is_active, is_admin, created_at, updated_at)`
  — local email+password auth; `email` is lowercased on insert and uniquely
  indexed; passwords are bcrypt hashes via `app.core.security`.
- `Problem(id, slug, title, difficulty, description, tags[], starter_code{lang→str},
  test_cases[], created_at, updated_at)` — `difficulty` is a Postgres enum
  (`easy` / `medium` / `hard`); `tags`, `starter_code`, and `test_cases` are
  `jsonb`. **`test_cases` is never returned by the public API** — it exists for
  the sandbox runner only.
- `LearnerSession(id, user_id, problem_id, aggressiveness, current_level,
  created_at, updated_at)` — one row per (user, problem) attempt. FKs cascade:
  deleting a user or a problem deletes their sessions. `aggressiveness` is a
  Postgres enum (`subtle` / `balanced` / `explicit`). Hint *history* is
  intentionally not persisted yet — the Redis cache + the level counter are
  enough to drive the UX. A `HintEvent` table lands with the session journal
  in M6.

Planned for later milestones:

- `Attempt(id, session_id, code, language, submitted_at)` (M6)
- `RunResult(id, attempt_id, passed, failed, duration_ms, stdout, stderr, per_test_json)` (M6)
- `HintEvent(id, session_id, level, aggressiveness, prompt_hash, response_md, created_at)` (M6)

Migrations are owned by Alembic. There is no ad-hoc `CREATE TABLE` anywhere else.

## Auth (as of M2)

Local email+password → JWT HS256. The backend is the only token issuer and
verifier — there is no SSO, no OAuth provider, no "sign in with Google", by
design.

All routes below sit under `/api/v1/`:

- `POST /api/v1/auth/register` — creates a user. Rejects duplicates (409).
- `POST /api/v1/auth/token` — OAuth2 password-grant shape (`username` = email,
  `password` = password). Returns a bearer JWT. Identical 401 for unknown
  email and wrong password.
- `GET  /api/v1/auth/me` — echoes the current user; frontend uses this to
  validate a stored token at startup.
- `GET  /api/v1/problems`, `GET /api/v1/problems/{slug}` — require a bearer
  token.
- `POST /api/v1/problems` — admin-only (`is_admin=true`). Used by the seed
  script and a future admin UI; the learner frontend never calls it.
- `POST /api/v1/problems/{slug}/run` — require a bearer token. Validates
  code, executes it in the sandbox against the problem's hidden test cases,
  and returns per-test results. Stateless (no `RunResult` row yet).
- `POST /api/v1/sessions`, `POST /api/v1/sessions/{id}/hint` — require a
  bearer token. Drive the M3 hint ladder; see the "give me a hint" flow
  above.

On 401 the frontend (`frontend/src/api.ts::request`) clears its stored token
and redirects to `/login` — this is how an expired JWT surfaces to the user.

## What lives where — quick reference

| Concern | Location |
|---|---|
| HTTP routes | `backend/app/api/*.py` |
| DB models | `backend/app/db/models/*.py` |
| Business logic | `backend/app/services/*.py` |
| Sandbox image + in-container harness | `backend/sandbox/python.Dockerfile`, `backend/sandbox/runner.py` |
| Hint ladder + per-level prompts | `backend/app/services/hint_service.py` (`_LEVEL_INSTRUCTIONS`, `_SPOILER_GUARDRAIL`, `_SYSTEM_PROMPT`) |
| Ollama transport | `backend/app/services/ollama_client.py` |
| UI pages | `frontend/src/pages/*.tsx` |
| API client + types | `frontend/src/api.ts` |
| Auth context | `frontend/src/auth.tsx` |
| OpenAPI spec (committed) | `docs/openapi.json` (regen: `scripts/export_openapi.py`) |

See [`security.md`](security.md) for the sandbox threat model and [`hint-ladder.md`](hint-ladder.md) for how hints escalate.
