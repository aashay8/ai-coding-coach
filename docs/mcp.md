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

### LeetCode MCP
- **Package:** `@jinzcdev/leetcode-mcp-server` (community; Node).
- **Why:** Our seed problems use LeetCode slugs (`two-sum`, `valid-parentheses`, …).
  Fetching canonical problem text, examples, constraints, and tags directly from the
  LeetCode GraphQL API beats scraping or hand-copying.
- **Scope:** read-only; no credentials required for public problems.
- **Caveat:** hidden official test cases are not exposed — only the examples on the
  problem page. That is fine for our seed: use the examples as test cases and add a
  few by hand.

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

## What's wired up in this repo

The repo ships with a project-scope **[`.mcp.json`](../.mcp.json)** containing the
servers that work out of the box via `npx` and require no paid account or
global system changes:

| Server | Purpose | First-run prep |
|---|---|---|
| `context7` | `@upstash/context7-mcp` — version-pinned library docs | none |
| `playwright` | `@playwright/mcp` — drive a real browser for UI smoke-tests | `npx playwright install` once |
| `postgres` | `@modelcontextprotocol/server-postgres` — read-only SQL introspection | `make up` (Postgres must be running) |
| `leetcode` | `@jinzcdev/leetcode-mcp-server` — fetch canonical LeetCode problem text, examples, constraints, tags | none |

Claude Code will prompt to approve each server the first time it sees `.mcp.json`.
Review and accept.

### Not included out of the box

| Server | Why it's not in `.mcp.json` | Add it yourself by |
|---|---|---|
| Filesystem | Claude Code already has native Read/Edit/Write tools. | n/a |
| Git MCP | Python server — needs `uv` installed (`brew install uv`). | `brew install uv`, then add `{ "command": "uvx", "args": ["mcp-server-git"] }` |
| Fetch MCP | Same — needs `uv`. | `uv`, then `{ "command": "uvx", "args": ["mcp-server-fetch"] }` |
| Docker MCP | No clearly-canonical community server; easy to install a bad one. | Pick one deliberately, e.g. `ckreiling/mcp-server-docker`, and add it read-only. |
| Ollama MCP | Direct HTTP to `:11434` works; the community servers aren't materially better yet. | Optional; add if you need a "list / warm models" tool. |

### Local overrides

`.mcp.json` is committed, so **do not put credentials in it**. For personal tweaks
(e.g. pointing Postgres at a different port, or adding servers that need secrets),
use Claude Code's user-scope config (`~/.claude.json`) instead. User-scope config
always wins over project-scope, so it's a safe override.

If you change the DB user/password in `.env` / `docker-compose.yml`, update the
connection string in `.mcp.json` to match — or switch to user-scope for that one
server.
