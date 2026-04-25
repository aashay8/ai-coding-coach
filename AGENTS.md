# AGENTS.md — Rules for AI coding agents working on CodeCoach

This file is the **single source of truth** for coding conventions, constraints, and
collaboration rules in this repo. It is written in the [AGENTS.md](https://agents.md/)
style and is intended to be read by *any* modern coding agent — Cursor, Windsurf,
Claude Code, Aider, Cline, Codex-style CLIs, JetBrains AI, GitHub Copilot Workspace,
etc. If your tool has a dedicated rules file (`.cursorrules`, `.windsurfrules`, `.clinerules`, …),
it should **defer to this document**. Claude Code uses [`CLAUDE.md`](CLAUDE.md) as its
primary guide — it is a superset of this file with a knowledge graph and environment quirks.

---

## 1. Project non-negotiables

These rules are absolute. **Do not** propose exceptions, workarounds, or "just for
development" carve-outs.

1. **Local-only LLMs.** All AI inference goes through **Ollama at `http://localhost:11434`**.
   - Do not import, suggest, stub, or leave TODOs referencing OpenAI, Anthropic,
     Google/Gemini, Grok/xAI, Mistral API, Cohere, Groq, Together, Replicate, Fireworks,
     Perplexity, or any other hosted inference provider.
   - Do not add an "LLM provider abstraction" whose purpose is future cloud support.
2. **No paid APIs.** Every dependency, service, and MCP server must have a free local
   option that we actually use.
3. **User code is untrusted.** Anything a learner submits is executed **only** inside a
   Docker container that:
   - runs a non-root user,
   - has **no network** (`--network none`),
   - has a read-only root filesystem with a small writable `/tmp`,
   - has CPU, memory, PID, and wall-clock limits,
   - is removed after the run (`--rm`) and never reused across users.
   Host execution (`subprocess`, `exec`, `eval`, `compile`, `importlib`, etc.) of
   user-submitted strings is a **security bug**, not a shortcut.
4. **Local app runtime.** The backend and frontend run on the host via the Conda env
   `coding_coach`. Do not containerize the app itself without explicit user request.
   Docker Compose is allowed only for Postgres + Redis in development.
5. **Postgres is the only database.** Do not introduce SQLite, MongoDB, DuckDB, or
   anything else — not even for tests (use a disposable Postgres schema instead).

If a task seems to require violating one of these rules, **stop and ask the user**.

---

## 2. Tech stack (authoritative)

| Layer | Choice | Version floor |
|---|---|---|
| Backend lang | Python | 3.11 |
| Web framework | FastAPI | latest stable |
| ORM | SQLAlchemy **2.0 style** (async) | 2.0 |
| DB driver | asyncpg | latest |
| Migrations | Alembic | latest |
| Validation | Pydantic | v2 |
| Auth | Simple JWT (HS256) | — |
| Cache | Redis | 7+ |
| LLM | Ollama (HTTP) | — |
| Sandbox | `docker` Python SDK | latest |
| Env mgmt | Conda env `coding_coach` + Poetry inside it | — |
| Frontend | React + Vite + TypeScript | React 18+, Vite 5+ |
| Data fetching | TanStack Query | v5 |
| Forms | React Hook Form + Zod | latest |
| Styling | Tailwind CSS | v3+ |
| Component lib | shadcn/ui (pending confirmation) | — |
| Code editor | Monaco | latest |

Do not swap any of these without explicit user approval.

---

## 3. Repository conventions

### 3.1 Directory layout
Match the layout in [`README.md`](README.md#repository-layout). If a new concept doesn't
fit, ask before inventing a new top-level directory.

### 3.2 Python
- Use **async** end-to-end (`async def` routes, `AsyncSession`, `httpx.AsyncClient`).
- One responsibility per module; prefer small files over a few giant ones.
- Type-hint **every** function signature and public attribute. `from __future__ import annotations` at the top of each file.
- Use Pydantic v2 models for every request/response payload — no bare dicts across the boundary.
- Config via `pydantic-settings` and a single `Settings` object loaded from env + `.env`.
- Logging via the stdlib `logging` module configured once in `app/core/logging.py`; never `print()`.
- Raise typed exceptions; map to HTTP responses in a single FastAPI exception handler.
- Tests: `pytest`, `pytest-asyncio`, `httpx.AsyncClient`. Use a disposable Postgres schema
  per test session, not SQLite, not mocks for the DB.

### 3.3 TypeScript / React
- Strict TS (`"strict": true`). No `any` unless annotated with a justification comment.
- Functional components + hooks only. No class components.
- Data fetching goes through **TanStack Query** — never raw `useEffect(fetch)`.
- Validate every network boundary with **Zod** schemas; infer TS types from them.
- Route-level code-splitting via Vite's dynamic imports.
- Styling: Tailwind utility classes. Co-locate component-specific styles; no CSS modules
  unless unavoidable.
- State: prefer URL + TanStack Query cache. Reach for Zustand only if a genuine global
  client state need appears — ask first.

### 3.4 Commits & branches
- Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`, `perf:`).
- One logical change per commit. Do not bundle unrelated refactors with a bug fix.
- Branch naming: `feat/<slug>`, `fix/<slug>`, `chore/<slug>`.

### 3.5 Formatting & linting
- Python: `ruff` (lint + format) and `mypy` strict on `app/`.
- TS: `eslint` + `prettier`. Run both before declaring work done.

---

## 4. How agents should work

### 4.1 Before changing code
1. Confirm the task does not violate §1 non-negotiables.
2. Use the knowledge graph in [`CLAUDE.md`](CLAUDE.md) to identify which files to read for the task area.
3. Read existing code around the change site. Match local patterns before inventing new ones.

### 4.2 While changing code
- **Implementation first, polish last.** Ship the runnable end-to-end path
  before investing in Tailwind/shadcn migrations of pages that already work,
  lint cleanup, or extensive test scaffolding. Only do the minimum of each
  that's needed for the feature to *run* — the user will call out when to
  circle back for cleanup. This overrides §4.4 tests/docs when those would
  block visible progress on a new feature; add them in a follow-up commit
  on the same branch.
- **Prefer editing existing files** over creating new ones.
- **Don't create documentation files, planning docs, or summary markdowns** unless the
  user asked. Conversation-level notes belong in the PR description, not the repo.
- **Don't add speculative features**, abstractions, or config flags "in case we need
  them later." YAGNI is strictly enforced.
- **Don't add comments that describe what the code does** — only comments that explain
  *why* a non-obvious decision was made (e.g. a workaround, a subtle invariant).
- **Don't add error handling for impossible cases.** Validate at boundaries (HTTP in,
  Ollama out, Docker out); trust internal code.
- **Don't introduce backwards-compat shims** for code that has never shipped.

### 4.3 After changing code
- Run the relevant test suite(s) and linters. If you can't (sandbox missing, etc.), say
  so explicitly; do **not** claim success.
- If you touched UI, exercise the feature in a real browser (Playwright MCP is fine).
  Type-checks alone are not verification of UX.
- Keep the end-of-turn summary to 1–2 sentences: what changed, what's next.

### 4.4 Definition of done

A change is not finished until **both** of the following are true. No exceptions, no
"I'll add tests/docs in a follow-up."

#### 4.4.1 Tests

Every change ships with unit tests that prove it works and guard against regressions.

- **New code** — every new function, class, FastAPI route, service, React component,
  or hook gets unit tests covering:
  - the happy path,
  - at least one error / edge case,
  - any security-relevant branch (validator denies, sandbox limit hit, auth fails,
    Ollama timeout, Redis miss).
- **Bug fixes** — add a regression test that **fails without the fix** and passes with
  it. Do not merge a fix without this test.
- **Refactors** — existing tests must still pass; add tests for any newly exposed
  behavior.
- **Backend** — `pytest` + `pytest-asyncio` + `httpx.AsyncClient` against the FastAPI
  app. Use a disposable Postgres schema per test session (no SQLite, no mocked DB).
- **Frontend** — Vitest + Testing Library for components and hooks; Playwright for
  UI-level smoke tests of anything the user will see.
- **Sandbox runner** — tests MUST assert that resource limits, `--network none`,
  non-root user, and timeouts are actually applied, and that malicious sample inputs
  cannot escape `/work`/`/tmp`. These are the assertions that matter most.
- **All tests must pass locally** before you call the change done. If CI is wired up,
  they must pass there too. "It compiles" / "types check" is not a substitute for
  tests.

#### 4.4.2 Documentation

Every change keeps the repo's docs in sync so a future session has the full picture.

- When behavior, endpoints, data models, config, layout, or workflow change, update
  every doc the change affects **in the same commit/PR as the code**:
  - [`README.md`](README.md) — public overview, stack, repo layout, setup commands, roadmap
  - [`docs/architecture.md`](docs/architecture.md) — components, data model, request flows
  - [`docs/security.md`](docs/security.md) — sandbox, trust boundaries, hardening checklist
  - [`docs/hint-ladder.md`](docs/hint-ladder.md) — ladder levels, aggressiveness, prompt & cache rules
  - [`docs/setup.md`](docs/setup.md) — prerequisites and install/run steps
  - [`docs/mcp.md`](docs/mcp.md) — MCP server recommendations
  - `AGENTS.md` (this file) — conventions, constraints, and workflow
  - OpenAPI descriptions / route docstrings for any new or changed endpoint
- **Goal:** a brand-new session with **any** AI coding tool — Claude Code, Cursor,
  Windsurf, Aider, Cline, Codex-style CLIs, JetBrains AI, Copilot Workspace, etc. —
  can read only the repo (no conversation history) and continue the work correctly.
- Update the roadmap in [`README.md`](README.md) when a milestone is finished or
  re-scoped.
- If a section is now wrong, **edit it** — don't append a "NOTE (2026-05-…)" footnote.
  Stale docs are worse than missing docs.
- Do NOT create new ad-hoc docs (`CHANGES.md`, `PLAN.md`, `NOTES.md`, summary
  markdowns, migration diaries). If the information belongs in the repo, fold it into
  one of the docs above; otherwise it belongs in the PR description.

A change where the code works but the docs or tests are stale is **not done**.

### 4.5 Risky or irreversible actions
Always confirm with the user before:
- deleting files/branches, `git reset --hard`, force-push,
- `DROP TABLE` / destructive migrations,
- removing or downgrading dependencies,
- changing CI config,
- running anything that touches `~/.ssh`, `~/.aws`, or similar host secrets.

Never skip git hooks (`--no-verify`) or signing unless explicitly asked.

---

## 5. Security-specific rules for the sandbox & Ollama

1. The **validator** (`backend/app/services/validator.py`) is defense in depth, not the
   primary boundary — the **container is**. A validator bug must not become an RCE.
2. Never pass unsanitized user text as shell arguments. Use `docker` SDK kwargs, never
   `shell=True`.
3. Never `docker run` with `--privileged`, `--cap-add`, `--pid=host`, `--network host`,
   or a volume that includes anything outside a dedicated per-run temp dir.
4. Ollama prompts are user-influenced content. Treat responses as **untrusted text**:
   never `eval`, never inject into SQL/shell, and render them as text in the UI (no
   `dangerouslySetInnerHTML`).
5. Rate-limit Ollama requests per user; cache hint responses in Redis keyed by
   `(problem_id, code_hash, aggressiveness, hint_level)` to avoid re-inference.

---

## 6. When in doubt

- Ask the user before doing anything that:
  - touches §1 non-negotiables,
  - spends real money,
  - is hard to reverse,
  - requires a new top-level dependency or service.
- A short clarifying question now beats a large rewrite later.

---

## 7. Glossary

- **Hint ladder** — the progression `nudge → concept → pseudocode → targeted code → full explanation`. See [`docs/hint-ladder.md`](docs/hint-ladder.md).
- **Aggressiveness** — a user-chosen bias that controls how quickly the ladder escalates.
- **Sandbox runner** — the service that spins up an ephemeral Docker container to run
  user code. See [`docs/security.md`](docs/security.md).
