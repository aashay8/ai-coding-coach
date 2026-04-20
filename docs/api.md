# HTTP API

CodeCoach's backend is a FastAPI app. All learner-facing endpoints live under
`/api/v1/*`; `/health` stays at the root for ops probes.

The authoritative machine-readable contract is [`openapi.json`](openapi.json),
generated from the live app by:

```bash
poetry run python scripts/export_openapi.py
```

Run the backend (`make dev`) and open:

- Swagger UI — <http://localhost:8000/docs>
- ReDoc — <http://localhost:8000/redoc>
- Raw spec — <http://localhost:8000/openapi.json>

## Versioning

All application routes mount under `/api/v1/`. The prefix exists so that:

- A future `/api/v2` can coexist while clients migrate, and
- SPA routes (e.g. `/problems/:slug`) never collide with backend paths served
  by the same dev-server proxy.

The frontend never calls a backend URL directly — it goes through
`frontend/src/api.ts`, which is the single transport-layer abstraction. If the
backend were swapped for GraphQL or split behind a BFF, `api.ts` is the only
frontend file that would have to change.

## Auth

- Scheme: OAuth2 password grant → JWT HS256 bearer token.
- Login endpoint: `POST /api/v1/auth/token` (form-encoded `username` + `password`).
- Auth header: `Authorization: Bearer <token>` on every non-`/auth/*`, non-`/health` call.
- 401 from an authed call triggers auto-logout + redirect to `/login` in the frontend.

There is no refresh token, no SSO, no OAuth provider. Tokens are self-issued and
self-verified by this backend only.

## Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/health` | — | Reachability of Postgres, Redis, Ollama. Always 200. |
| POST | `/api/v1/auth/register` | — | Create a local account. |
| POST | `/api/v1/auth/token` | — | OAuth2 password grant → JWT. |
| GET | `/api/v1/auth/me` | ✓ | Echo the current user. Used by the SPA at startup to validate a stored token. |
| GET | `/api/v1/problems` | ✓ | List problems (slug, title, difficulty, tags). Hidden `test_cases` never leave the server. |
| GET | `/api/v1/problems/{slug}` | ✓ | Problem detail including markdown `description` and `starter_code` per language. |
| POST | `/api/v1/problems` | admin | Create a problem. Used by the seed script; the learner UI never calls it. |
| POST | `/api/v1/problems/{slug}/run` | ✓ | Run user code against the problem's hidden tests inside the Docker sandbox. Stateless — no `RunResult` row. |
| POST | `/api/v1/sessions` | ✓ | Start a learner session against a problem, with an `aggressiveness` setting. |
| POST | `/api/v1/sessions/{id}/hint` | ✓ | Get the next hint on the ladder. `advance=true` bumps the level before generating. |

## Request / response shapes

### `POST /api/v1/sessions`

```json
{
  "problem_slug": "two-sum",
  "aggressiveness": "balanced"
}
```

```json
{
  "id": 17,
  "problem_id": 1,
  "aggressiveness": "balanced",
  "current_level": 1,
  "created_at": "2026-04-21T15:22:30Z",
  "updated_at": "2026-04-21T15:22:30Z"
}
```

`aggressiveness` ∈ `subtle` | `balanced` | `explicit`. The starting ladder level is
derived from it per [`hint-ladder.md`](hint-ladder.md).

### `POST /api/v1/sessions/{id}/hint`

```json
{
  "code": "def two_sum(nums, target):\n    pass\n",
  "advance": false
}
```

```json
{
  "session_id": 17,
  "level": 1,
  "content": "- Consider what data structure lets you check containment in O(1).",
  "cached": false
}
```

- `code` ≤ 20 000 chars. The server normalizes it (strip comments + collapse
  whitespace) for the cache key, so cosmetic edits still hit the cache.
- `cached` is `true` when the response came from Redis; `false` when Ollama was
  called. 24h TTL in dev.
- `level` in the response is the post-clamp, post-advance value actually used.

### `POST /api/v1/problems/{slug}/run`

```json
{
  "language": "python",
  "code": "def two_sum(nums, target):\n    ..."
}
```

Returns per-test results. See [`architecture.md`](architecture.md#request-flow-run-my-code)
for the full pipeline; the shape is captured in `openapi.json` under
`RunResponse`.

## Error model

- `400` — malformed request (Pydantic validation).
- `401` — missing / invalid / expired bearer. The frontend clears its token and
  redirects to `/login`.
- `403` — authenticated but lacks admin (only `POST /api/v1/problems`).
- `404` — unknown slug, unknown session, or **cross-user session access**
  (deliberate — see `backend/app/api/sessions.py`, we don't disclose whose IDs
  are valid).
- `409` — duplicate registration.
- `503` — Ollama is unreachable or the model isn't pulled. `POST /sessions/{id}/hint`
  only.

## Keeping this doc in sync

- `openapi.json` is committed and regenerated from `scripts/export_openapi.py`.
  Re-run it whenever you add or change a route.
- This markdown file is hand-maintained; it's the short human-readable map.
  Keep it thin — details that change frequently (schemas, example payloads
  beyond a representative one) should live in Swagger, not here.
