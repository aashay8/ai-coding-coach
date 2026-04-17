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

1. User clicks **Run**. The client POSTs to `/api/sessions/{id}/execute` with the code
   and the problem id (which determines test cases).
2. `Validator` performs a cheap AST / regex check (no host side effects, reasonable
   size, forbidden imports). **This is defense in depth, not the trust boundary.**
3. `SandboxRunner`:
   - picks the right base image (e.g. `codecoach-sandbox-python:latest`),
   - creates a per-run temp dir on the host and mounts it as a writable `/work`,
   - launches a container with:
     - `network_disabled=True`
     - `read_only=True` with a small tmpfs at `/tmp`
     - `mem_limit="256m"`, `nano_cpus=1_000_000_000` (1 vCPU), `pids_limit=64`
     - `user="1000:1000"` (non-root)
     - wall-clock timeout (e.g. 10 s) enforced by the runner,
     - `auto_remove=True`,
   - writes the user's code + the hidden test harness into the temp dir,
   - streams stdout/stderr back over WebSocket / SSE,
   - parses the harness's JSON result and returns `(passed, failed, per-test output)`.
4. The per-run temp dir is removed. The container is `--rm`'d.

Every step above logs to the session journal so the learner can review their run history.

## Data model (first pass)

- `User(id, email, password_hash, created_at)`
- `Problem(id, slug, title, difficulty, tags[], statement_md, starter_code{lang→str}, test_harness{lang→str}, hidden_tests_json)`
- `Session(id, user_id, problem_id, started_at, last_activity_at, status)`
- `Attempt(id, session_id, code, language, submitted_at)`
- `RunResult(id, attempt_id, passed, failed, duration_ms, stdout, stderr, per_test_json)`
- `HintEvent(id, session_id, level, aggressiveness, prompt_hash, response_md, created_at)`

Migrations are owned by Alembic. There is no ad-hoc `CREATE TABLE` anywhere else.

## What lives where — quick reference

| Concern | Location |
|---|---|
| HTTP routes | `backend/app/api/*.py` |
| DB models | `backend/app/db/models/*.py` |
| Business logic | `backend/app/services/*.py` |
| AI prompt templates | `backend/app/services/prompts/*.md` |
| Sandbox base images | `backend/sandbox/*.Dockerfile` |
| UI routes | `frontend/src/routes/*` |
| UI features | `frontend/src/features/<feature>/*` |
| Shared UI | `frontend/src/components/ui/*` |

See [`security.md`](security.md) for the sandbox threat model and [`hint-ladder.md`](hint-ladder.md) for how hints escalate.
