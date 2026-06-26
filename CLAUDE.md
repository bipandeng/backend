# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

LinguaScene Backend — FastAPI service for the LinguaScene iOS app. Provides:
- Email registration / login + Apple Sign In (JWT-based)
- DeepSeek streaming chat with predefined characters & scenes
- 5-language content queries (characters + scenes)
- English word lookup with Redis caching
- Personal "learned words" (生词本) tracker

Python 3.12 · FastAPI · SQLModel (async SQLAlchemy) · Pydantic Settings · DeepSeek (OpenAI-compatible SDK).

## Common Commands

All commands go through `uv` (project uses uv for dependency management).

```bash
# Install / sync dependencies
uv sync

# Start dev server (hot reload via uvicorn)
uv run dev
# → http://localhost:8000   OpenAPI docs at /docs

# Run all tests
uv run pytest

# Run a single test file
uv run pytest tests/test_health.py

# Run a single test by name
uv run pytest -k "test_health_returns_ok"

# Run with coverage (configured in pyproject.toml)
uv run pytest --cov=app --cov-report=term-missing

# Lint
uv run ruff check .
uv run ruff format .

# Database migrations (production) — versions dir is currently empty
uv run alembic upgrade head

# Seed characters + scenes (6 + 6) with 5-language translations
uv run python scripts/seed_data.py
```

First-time setup: `cp .env.example .env` and edit secrets.

## Architecture

### Layered, per-module structure

Every feature module under `app/modules/<feature>/` follows the same shape:

```
routes.py      ← FastAPI router (HTTP layer, Depends(get_session), Depends(current_user_id))
service.py     ← Business logic (orchestrates repositories, raises AppError subclasses)
repository.py  ← SQLAlchemy queries (AsyncSession injected)
models.py      ← SQLModel ORM tables (table=True)
schemas.py     ← Pydantic request/response models
```

Cross-cutting utilities live in `app/core/`:
- `security.py` — JWT create/decode (access 60 min, refresh 30 days)
- `apple_auth.py` — Apple identity_token verification via JWKS (cached)
- `password.py` — bcrypt hash/verify (raw `bcrypt`, not passlib)
- `datetime_utils.py` — `now()` / `now_naive()` returning **China time (UTC+8)**. All timestamps in DB and APIs use this. Do not use `datetime.utcnow()`.

`app/config.py` is a single Pydantic `Settings` instance loaded from `.env` via `pydantic-settings`. `settings.is_development` gates dev-only behaviors (auto-create tables, SQL echo).

### Module map

| Module | Routes | Purpose |
|---|---|---|
| `user/` | `/api/v1/auth/*` + `/api/v1/me/learned-words` | Email/Apple auth, profile CRUD, learned-words tracker |
| `chat/` | `/api/v1/chat/*` | Conversation CRUD + SSE streaming send |
| `ai/` | (internal) | DeepSeek client (lazy-init) + `AIService` (sync & stream) + `StreamChunk` SSE model |
| `content/` | `/api/v1/characters/*` + `/api/v1/scenes/*` | Pre-seeded characters & scenes (5-language JSON fields) |
| `dictionary/` | `/api/v1/dictionary/lookup/{word}` | Free Dictionary API → Redis cache (7d TTL), public endpoint |
| `stats/` | `/api/v1/me/preferences/*` + `/api/v1/me/stats/*` | User preferences, daily goals, stats aggregation, recommendations |
| `user_content/` | `/api/v1/me/scenes/*` + `/api/v1/me/characters/*` | User-created scenes and characters CRUD |
| `account/` | `/api/v1/me/*` (qrcode, level, reminder, favorites, downloads, delete) | Phase 3: QR code, level calc, reminder settings, favorites, downloads, account deletion |
| `social/` | `/api/v1/me/friends/*` + `/api/v1/users/*` | Phase 4: Friend requests, friendships, user search, public profiles |

### Key conventions

**Authentication** — every protected route uses the `current_user_id` dependency defined locally in the module's `routes.py`:
```python
async def current_user_id(authorization: Annotated[str | None, Header()] = None) -> UUID:
    # extracts Bearer token → decode_token → returns UUID
```
Each module defines its own copy of this dependency rather than sharing it from `core/`. Refresh tokens are stored as SHA-256 hashes in `refresh_tokens` table (never plaintext).

**Errors** — raise `AppError` subclasses (`AuthError`, `ForbiddenError`, `NotFoundError`, `RateLimitError`, `ConflictError`) from `app/exceptions.py`. These render as `{"code", "message", "details"}` JSON bodies. Never raise bare `HTTPException` in business code.

**Database session** — `async_session_factory()` is the single source. Routes inject via `Depends(get_session)`. **One critical exception**: the `/api/v1/chat/send` SSE endpoint opens its own session inside the `event_generator` (see `app/modules/chat/routes.py`), because the Depends-provided session is closed when `StreamingResponse` returns, but the generator is still iterating — that mismatch causes "no active connection" errors on commit. Follow this pattern when adding other streaming endpoints.

**SQLite (dev) quirks** — `app/database.py` enables WAL mode, `busy_timeout=30000`, and `synchronous=NORMAL` via SQLAlchemy event listener. The async URL is rewritten to `sqlite+aiosqlite://`. For tests, `conftest.py` provides an in-memory engine per test (via `db_session` fixture). The app's `engine` instance is process-global and shared across tests, which is why tests use isolated engines instead.

**DeepSeek client** — both sync (`DeepSeekClient`) and async (`AsyncOpenAI`) clients are **lazy-initialized** in `app/modules/ai/`. Module import doesn't require an API key; first call creates the client. Streaming responses are parsed by `_parse_json_response` which strips markdown fences before JSON-loading.

**SSE protocol** — `StreamChunk.to_sse_bytes()` emits `event: chunk\ndata: {...}\n\n` for content, `event: done\n...` for completion. iOS client reads `event` field to dispatch.

**Soft delete** — users use `del_flag=0/1` + `deleted_at`. `UserRepository.get_by_email` excludes soft-deleted; `get_by_email_including_deleted` is used by registration to recover deleted accounts. Registering with an email belonging to a soft-deleted user restores the account (resets password, clears `deleted_at`).

**Time** — never use `datetime.utcnow()` or `datetime.now()`. Always `now_naive()` from `app.core.datetime_utils` for DB columns (no tzinfo) and `now()` for tz-aware values. Server timezone doesn't matter — the helper always returns UTC+8.

**Seed data** — `data/characters.json` + `data/scenes.json` contain the canonical content. `scripts/seed_data.py` UPSERTs by primary key. The script's `_coerce_dict` converts string IDs to `UUID` for FK columns while leaving JSON-stringified lists/dicts alone for `sa_type=JSON` columns.

### Migrations

`migrations/versions/` is currently empty. Development creates tables automatically via `create_db_and_tables()` in the FastAPI lifespan (only when `settings.is_development`). Production is expected to use Alembic, but no migration history exists yet — the first migration needs to be generated with `alembic revision --autogenerate -m "initial"` once tables stabilize.

### Testing

- `tests/conftest.py` defines `setup_test_db` (session-scoped, autouse — sets `DATABASE_URL` to a temp file), `db_session` (in-memory engine per test), and `client` (FastAPI `TestClient`).
- `pytest-asyncio` is in `auto` mode — async tests need no decorator but `pytest.mark.asyncio` is fine.
- `app/` coverage is enforced to ≥0% (the `addopts` `--cov-fail-under=0` in `pyproject.toml` is a placeholder — bump it when coverage is meaningful).
- `app/main.app` is imported lazily inside fixtures so engine initialization happens after env setup.

## Environment Variables

See `.env.example`. Required for full functionality:
- `DEEPSEEK_API_KEY` — for chat
- `REDIS_URL` — for dictionary cache (app falls back gracefully if Redis is down)
- `JWT_SECRET_KEY` — must be a random 32+ byte string in production
- `APPLE_BUNDLE_ID` — defaults to `com.lingua.scene`

Optional: `SENTRY_DSN` (logging error reporting is wired through `sentry-sdk[fastapi]`).