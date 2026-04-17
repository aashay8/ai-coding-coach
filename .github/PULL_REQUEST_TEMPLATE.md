## Summary
<!-- One paragraph: what this PR does and why. -->

## Changes
<!-- Bullet list of the substantive changes. Skip boilerplate. -->
-

## Tests
<!-- What tests were added/updated? How was this verified? -->
- [ ] Unit tests added/updated for every new function, route, service, or component
- [ ] Regression test added for any bug fix (fails without the fix, passes with it)
- [ ] `make check` passes locally (lint + typecheck + tests)
- [ ] UI exercised in a real browser (if frontend changed)

## Docs updated
<!-- See AGENTS.md §4.4.2 — stale docs mean the PR is not done. Tick every file you touched. -->
- [ ] README.md
- [ ] docs/architecture.md
- [ ] docs/security.md
- [ ] docs/hint-ladder.md
- [ ] docs/setup.md
- [ ] docs/mcp.md
- [ ] AGENTS.md
- [ ] N/A — no user-visible or structural change

## Core-value checklist
<!-- These cannot be violated — see AGENTS.md §1. -->
- [ ] No cloud LLM provider introduced (Ollama only)
- [ ] No paid API introduced
- [ ] User-submitted code still runs ONLY inside the Docker sandbox
- [ ] App is not containerized (Docker is for sandbox + dev services only)
- [ ] Postgres is still the only database

## Screenshots / notes
<!-- Optional. Drag images here for UI changes. -->
