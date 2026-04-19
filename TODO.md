# M1 — Backend skeleton: handoff

## What's committed (clean, green)

| Commit | What |
|---|---|
| `f643f3b` | `asyncpg ^0.29.0 → ^0.30.0`; add `redis.*` to mypy `ignore_missing_imports` |
| `567d292` | `backend/app/core/config.py` + `logging.py` |
| `e2b9276` | `backend/app/db/base.py` + `session.py`; fix pre-commit mypy deps (fastapi/httpx/redis) |

---

## What's written but NOT committed

All files below are in the working tree (`git status` shows them as staged `A` or untracked `??`).

### Files that are ready to commit as-is
- `backend/app/main.py` — FastAPI app factory, CORS, lifespan, includes health router
- `backend/alembic/env.py` — async migration env (`asyncio.run` + `run_sync`)
- `backend/alembic/script.py.mako` — standard Alembic revision template
- `backend/alembic/versions/.gitkeep` — keeps the dir in git
- `alembic.ini` (repo root) — `script_location = backend/alembic`, `prepend_sys_path = backend`
- `backend/tests/conftest.py` — module-scoped `PostgresContainer` + `RedisContainer` fixtures, three `AsyncClient` variants
- `backend/tests/test_health.py` — three passing tests (all_up, db_down, ollama_down)
- `docs/setup.md` — added note that `make migrate` works (no migrations yet, just verifies connectivity)
- `README.md` — M0+M1 marked ✅, M2 marked as next

### ⚠️ `backend/app/api/health.py` — has a bug, fix before committing

**Bug:** `_ping_redis` uses **sync** `redis.Redis` and `redis.from_url`, then calls `await client.ping()` and `await client.aclose()`. Awaiting sync methods raises `TypeError` at runtime and confuses mypy.

**Root cause:** user edited from `redis.asyncio.from_url` → `redis.from_url` while trying to resolve a mypy version conflict (see below).

**Fix options (choose one):**

**Option A (recommended) — switch back to `redis.asyncio` + update pre-commit mypy rev**

```python
# in _ping_redis:
import redis.asyncio as aioredis

client = aioredis.from_url(redis_url, socket_connect_timeout=2)  # type: ignore
try:
    await client.ping()  # type: ignore
...
    await client.aclose()
```

And in `.pre-commit-config.yaml`, update the mypy rev from `v1.11.2` to whatever the latest available `mirrors-mypy` tag is (check https://github.com/pre-commit/mirrors-mypy/tags). The installed local mypy is **1.20.1**; the pre-commit hook is still pinned to **1.11.2**, causing behavior differences in how redis async stubs are checked.

**Option B — avoid the redis client entirely, use TCP check**

```python
async def _ping_redis(redis_url: str) -> str:
    from urllib.parse import urlparse
    parsed = urlparse(redis_url)
    host = parsed.hostname or "localhost"
    port = parsed.port or 6379
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=2.0
        )
        writer.close()
        await writer.wait_closed()
    except Exception:
        logger.debug("Redis ping failed", exc_info=True)
        return "unavailable"
    else:
        return "ok"
```
No redis import, no stubs, no mypy conflict. Tradeoff: only checks TCP reachability, not Redis protocol health.

---

## Mypy version mismatch (context for the next session)

| Env | mypy version | `redis.asyncio.from_url` | `await client.ping()` |
|---|---|---|---|
| `poetry run mypy` (local) | **1.20.1** | untyped → needs `# type: ignore[no-untyped-call]` | no error |
| pre-commit hook | **1.11.2** | typed → ignore is **unused** → `[unused-ignore]` error | `Awaitable[bool]\|bool` → `[misc]` error |

They are mutually exclusive. The conflict goes away if the pre-commit rev is updated to a version ≥ the local install (1.20.1), OR if the redis client is replaced with a raw TCP check (Option B above).

---

## Commits still needed (after fixing health.py)

```
feat(api): add FastAPI app factory and GET /health endpoint
chore(alembic): add async Alembic plumbing (no migrations yet)
test(health): add /health tests with testcontainers Postgres + Redis
docs: update README roadmap and setup.md for M1 completion
```

---

## Verification checklist before closing M1

```bash
conda activate coding_coach
make check          # ruff + mypy + pytest — must be all green
make migrate        # must print "Will assume transactional DDL" with no error
curl http://localhost:8000/health   # after make dev — {"status":"ok",...}
```

---

## M2 starting point

Once M1 is committed:
- `User` model in `backend/app/db/models/user.py` (inherits `Base`)
- First real Alembic revision: `make revision m="add users table"`
- JWT auth endpoints: `POST /auth/register`, `POST /auth/token`
- `Problem` model + CRUD + seed script
