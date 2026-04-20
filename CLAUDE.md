# Claude Code instructions

All coding conventions, constraints, and collaboration rules for this repo live in
[`AGENTS.md`](AGENTS.md). **Read it before any change.**

Highlights worth repeating up front — these are non-negotiable:

- **Local-only LLMs.** Ollama at `http://localhost:11434`. No cloud inference, ever.
- **No paid APIs.** Free, local dependencies only.
- **User-submitted code runs only inside a non-root, network-less, resource-capped
  Docker container** — never on the host.
- The app runs locally via the Conda env `coding_coach` + Poetry. Docker is for the
  user-code sandbox (and optional dev Postgres/Redis) only.
- Postgres is the only database.
- DO NOT READ and WRITE files specified by .claudeignore 

If a task appears to require violating any of the above, stop and ask.

For everything else — directory layout, style, testing, git hygiene, security rules for
the sandbox and Ollama — defer to [`AGENTS.md`](AGENTS.md). Do not duplicate those rules
here; keep this file a thin pointer so they can't drift.
