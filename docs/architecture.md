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

## Request flow: "give me a hint"

1. User clicks **Hint** in the frontend. The client POSTs to `/api/sessions/{id}/hint`
   with the current code, problem id, aggressiveness, and the next hint level.
2. `HintService`:
   - computes a cache key = `sha256(problem_id, code_norm, aggressiveness, level)`,
   - checks Redis for a cached hint,
   - on miss, builds a prompt from the problem + code + ladder-level template,
   - calls `OllamaClient.chat(model, messages, options)`,
   - stores the response in Redis with a TTL,
   - writes a `HintEvent` row to Postgres for the session journal,
   - returns the hint.
3. The client renders the hint as **plain text/Markdown** — never HTML injection.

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
   - emits one JSON line on stdout describing the overall status and every
     per-test `{status, passed, expected, output, stdout, stderr,
     duration_ms, error}`.
6. The runner parses the last stdout line, removes the container, wipes the
   host run dir, and returns a `RunResponse` to the client.
7. The frontend renders the per-test rows in the results panel (expanded
   automatically when a test fails).

## Data model

Tables that exist today (after M2):

- `User(id, email, password_hash, is_active, is_admin, created_at, updated_at)`
  — local email+password auth; `email` is lowercased on insert and uniquely
  indexed; passwords are bcrypt hashes via `app.core.security`.
- `Problem(id, slug, title, difficulty, description, tags[], starter_code{lang→str},
  test_cases[], created_at, updated_at)` — `difficulty` is a Postgres enum
  (`easy` / `medium` / `hard`); `tags`, `starter_code`, and `test_cases` are
  `jsonb`. **`test_cases` is never returned by the public API** — it exists for
  the M4 sandbox runner only.

Planned for later milestones:

- `Session(id, user_id, problem_id, started_at, last_activity_at, status)` (M6)
- `Attempt(id, session_id, code, language, submitted_at)` (M4/M6)
- `RunResult(id, attempt_id, passed, failed, duration_ms, stdout, stderr, per_test_json)` (M4)
- `HintEvent(id, session_id, level, aggressiveness, prompt_hash, response_md, created_at)` (M3)

Migrations are owned by Alembic. There is no ad-hoc `CREATE TABLE` anywhere else.

## Auth (as of M2)

Local email+password → JWT HS256. The backend is the only token issuer and
verifier — there is no SSO, no OAuth provider, no "sign in with Google", by
design.

- `POST /auth/register` — creates a user. Rejects duplicates (409).
- `POST /auth/token` — OAuth2 password-grant shape (`username` = email,
  `password` = password). Returns a bearer JWT. Identical 401 for unknown
  email and wrong password.
- `GET  /auth/me` — echoes the current user; frontend uses this to validate
  a stored token at startup.
- `GET  /problems`, `GET /problems/{slug}` — require a bearer token.
- `POST /problems` — admin-only (`is_admin=true`). Used by the seed script
  and a future admin UI; the learner frontend never calls it.
- `POST /problems/{slug}/run` — require a bearer token. Validates code,
  executes it in the sandbox against the problem's hidden test cases, and
  returns per-test results. Stateless (no `RunResult` row yet).

## What lives where — quick reference

| Concern | Location |
|---|---|
| HTTP routes | `backend/app/api/*.py` |
| DB models | `backend/app/db/models/*.py` |
| Business logic | `backend/app/services/*.py` |
| Sandbox image + in-container harness | `backend/sandbox/python.Dockerfile`, `backend/sandbox/runner.py` |
| AI prompt templates (planned, M3) | `backend/app/services/prompts/*.md` |
| UI pages | `frontend/src/pages/*.tsx` |
| API client + types | `frontend/src/api.ts` |
| Auth context | `frontend/src/auth.tsx` |

See [`security.md`](security.md) for the sandbox threat model and [`hint-ladder.md`](hint-ladder.md) for how hints escalate.
