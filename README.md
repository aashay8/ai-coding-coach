# CodeCoach

A privacy-first, budget-friendly coding tutor for **interview-style practice**.
Write code in the browser, get AI-powered hints from a **local Ollama model**,
and run your solution inside an **isolated Docker sandbox** — never on the host.

**Core values (non-negotiable):**
- 100% local — no cloud LLMs. Only Ollama at `http://localhost:11434`.
- No paid APIs anywhere.
- User code executes only inside short-lived, resource-capped, network-disabled Docker containers.
- Runs locally via Conda env `coding_coach` + Poetry.

---

## Status

M0–M5 are **implemented and runnable locally**.

- **Auth** — local email+password, JWT bearer, auto-logout on 401.
- **Problem library** — 6 seeded problems with markdown descriptions and hidden test cases.
- **Editor** — LeetCode-style split pane, Monaco editor, filter by difficulty/tag.
- **Sandboxed Run** — `POST /api/v1/problems/{slug}/run` in a non-root, network-less, capped Docker container.
- **Hint service (M3)** — 6-level hint ladder against a local Ollama model, aggressiveness knob, Redis cache.
- **M6 next** — hint panel UI, aggressiveness picker, session journal.

---

## Local setup

Full walkthrough: [`docs/setup.md`](docs/setup.md).

**Prerequisites:** Miniconda, Poetry, Docker Desktop (running), Ollama with a coding model pulled, Node.js 20+.

```bash
./scripts/setup.sh        # conda env + poetry install + pre-commit hooks
make up && make migrate   # start Postgres + Redis; apply migrations
python scripts/seed_problems.py
cd frontend && npm install && cd ..
make dev                  # backend :8000, frontend :5173
```

Build the sandbox image once before first Run:
```bash
make sandbox-image
```

**PM2 option** — an [`ecosystem.config.cjs`](ecosystem.config.cjs) is included if you prefer a process manager over two terminals.

**Common Make targets**

| Target | What it does |
|---|---|
| `make up` / `make down` | Start / stop dev Postgres + Redis |
| `make migrate` | `alembic upgrade head` |
| `make lint` / `make format` | Ruff lint / auto-fix + format |
| `make typecheck` | `mypy` on `backend/app` |
| `make test` / `make test-cov` | Pytest (+ coverage) |
| `make check` | `lint` + `typecheck` + `test` |
| `make dev` | Run backend + frontend with reload |
| `make sandbox-image` | Build the Docker image for user-code execution |

---

## Roadmap

1. **M0 — Scaffolding** ✅
2. **M1 — Backend skeleton** ✅
3. **M2 — Auth + problems** ✅
4. **M3 — Ollama hint service** ✅ (backend)
5. **M4 — Sandbox runner** ✅
6. **M5 — Frontend shell** ✅
7. **M6 — Coach UX** ⏳ — hint panel, aggressiveness slider, session journal
8. **M7 — Spaced revisit + polish** ⏳

---

## Docs

- [`docs/architecture.md`](docs/architecture.md) — component diagram, request flows, data model
- [`docs/security.md`](docs/security.md) — sandbox threat model and hardening checklist
- [`docs/api.md`](docs/api.md) — API reference; live Swagger at `http://localhost:8000/docs`
- [`docs/hint-ladder.md`](docs/hint-ladder.md) — hint ladder levels and aggressiveness spec
- [`docs/setup.md`](docs/setup.md) — detailed local setup walkthrough
- [`AGENTS.md`](AGENTS.md) — coding-agent rules (Cursor, Windsurf, Claude Code, Aider, …)
