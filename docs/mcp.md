# MCP servers for CodeCoach development

[Model Context Protocol](https://modelcontextprotocol.io/) servers expose tools and
data to coding agents (Claude Code, Cursor, Windsurf, Cline, etc.). Everything below
is **free, local, and privacy-respecting** — consistent with CodeCoach's core values.

> Nothing on this list is required to build CodeCoach. They make the agent faster and
> more accurate when they are connected. Pick as many as you find useful.

## Recommended

### Postgres MCP
- **Package options:** `@modelcontextprotocol/server-postgres` (official, read-only by default) or `crystaldba/postgres-mcp` (richer, still local).
- **Why:** Let the agent inspect schema, sample rows, and validate migrations without
  leaving the tool. Huge win while building the data model.
- **Config:** point at the dev Postgres instance from `docker-compose.yml`.
- **Scope:** read-only in dev; never grant write.

### Filesystem MCP
- **Package:** `@modelcontextprotocol/server-filesystem`.
- **Why:** Scoped read/write for agents without native file tools.
- **Skip for:** Claude Code (already has Read/Edit/Write).

### Git MCP
- **Package options:** `@modelcontextprotocol/server-git`, `cyanheads/git-mcp-server`.
- **Why:** `git log`, `git blame`, `git diff` from the agent once the repo has history.
- **Scope:** read-only.

### Docker MCP
- **Package option:** `ckreiling/mcp-server-docker` (or equivalent community server).
- **Why:** Inspect containers, images, and logs while debugging the sandbox runner.
- **Scope:** **read-only**. Do NOT allow the agent to spawn or remove containers —
  that is the sandbox runner's job, and we want a human in the loop while iterating on
  it.

### Fetch MCP
- **Package:** `@modelcontextprotocol/server-fetch`.
- **Why:** One-URL-at-a-time fetch for pulling doc pages on demand. Lower surprise
  than a generic web-search server.

### Context7 MCP
- **Package:** `@upstash/context7-mcp`.
- **Why:** Version-pinned, up-to-date docs for the stack we use (FastAPI, SQLAlchemy
  2.0, React, Vite, TanStack Query, Tailwind, shadcn/ui). Dramatically reduces the
  "hallucinated API" problem.
- **Cost:** free tier is sufficient.

### Playwright MCP
- **Package:** `@playwright/mcp` / `microsoft/playwright-mcp`.
- **Why:** Drive a real browser to smoke-test the editor + hint panel. Essential for
  the "did this feature actually work in a browser?" check.
- **Stage:** start using it once M5 (frontend shell) lands.

### Ollama MCP *(optional)*
- **Package option:** `rawveg/ollama-mcp` or an equivalent community server.
- **Why:** List local models, check whether the model CodeCoach expects is actually
  pulled, warm the model up before a benchmark run.
- **Alternative:** a small amount of direct HTTP to `http://localhost:11434` works just
  as well.

## Explicitly avoided

- Any MCP server that requires a **paid** API key.
- Any MCP server that **proxies a cloud LLM** (OpenAI, Anthropic, Gemini, Grok, …).
- Any MCP server that **ships repo contents to a third party** for indexing.

These would violate `AGENTS.md` §1.

## Config snippets

Exact JSON/TOML snippets depend on which agent you use (Claude Code, Cursor, etc.), so
they aren't committed here. When you wire one up, keep the credentials in your
agent-level config (e.g. `~/.claude/mcp.json`) — never in this repo.
