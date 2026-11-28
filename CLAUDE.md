# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Donut-Hole is a Pi-hole sidecar: it pulls domains Pi-hole has seen, classifies them with an LLM, gives a UI to approve/block them, and exports decisions as a hosts-format blocklist Pi-hole consumes at `/gravity` (an unauthenticated public endpoint). Optional vector embeddings (pgvector + Ollama `all-minilm:33m`) learn from past decisions to improve suggestions.

## Stack

- **Backend**: Python 3.11, FastAPI, SQLAlchemy 2 async (asyncpg), Alembic, APScheduler
- **Frontend**: SvelteKit 5 (runes), TypeScript, Ark UI, Vitest + Testing Library, Playwright
- **DB**: PostgreSQL 16 + pgvector (`pgvector/pgvector:pg16` image, extension enabled in `postgres/init.sql`)

## Commands

Full stack: `docker compose up -d` (UI on :5174, API on :8343). DB only for local dev: `docker compose up postgres -d`.

```bash
# Backend
cd backend
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8343
pytest tests/                    # full suite (asyncio_mode=auto, coverage-gated at 55%)
pytest tests/test_domains.py     # single file
pytest tests/test_auth.py -k "login" --no-cov   # single test without coverage overhead
ruff check . && black . && mypy .

# Frontend
cd frontend
npm install
npm run dev          # http://localhost:5173
npm test             # vitest (watch); vitest run for CI-style
npm run check        # svelte-check / lint
npx playwright test  # e2e (spec files in frontend/e2e/)
```

Load env from `.env` (copy `.env.example`); tests use aiosqlite so no Postgres needed for the unit suite.

## Architecture

Two-tier flow: **ingest → classify → decide → export**.

- **Ingestion** (`services/ingestion.py`): pulls query history from Pi-hole via `adapters/pihole.py`, records domains, device queries, and daily stats.
- **Scheduler** (`services/scheduler.py`, APScheduler, started in `main.py` lifespan): periodic Pi-hole ingestion, auto-classification of pending domains, scheduled exports via cron entries in `scheduled_exports`.
- **LLM classification** (`llm/router.py` + `llm/*.py`): `LLMRouter` walks a provider chain from `LLM_PROVIDER_CHAIN` (openai, opencode_zen, ollama, lmstudio, zai, openrouter) and falls back through it. Usage/cost is tracked per request (`models/llm_usage.py`, `services/pricing.py`). Embeddings are generated *during classification* (`services/embedding.py`) — `services/vector.py` only searches them; it never generates.
- **Decisions** (`api/v1/decisions.py`): user approves/blocks domains; auto-decision rules and gates (`auto_decision.py`, `certification_gate.py`, `coverage_gate.py`) apply prior decisions without LLM calls.
- **Export** (`services/export_service.py`): builds the hosts-format blocklist; `services/gravity_service.py` serves it publicly at `/gravity` with caching/freshness checks (`GravityServiceStaleError`).

Key layering: `api/v1/*` (authenticated routers, JWT via `core/auth.py` — single admin user from env vars) → `services/*` (business logic, own DB sessions) → `models/*` + `schemas/*`. Routes needing no auth live in `api/public.py` (gravity feed, health).

Frontend: `src/routes` (pages incl. a `/gravity` route served to Pi-hole, `/dev` fixture routes for component testing), `src/lib/api` (typed client), `src/lib/stores` + `state`, `src/lib/components`. The SvelteKit server proxies `/api/[...path]` and `/gravity` to the backend via `BACKEND_URL`.

## Gotchas

- `docker-compose.yml` backend service has **hardcoded DNS entries** (commented example IPs) meant for the Pi-hole network — this is intentional, users edit them.
- Backend config comes from `app/config.py` pydantic-settings; CORS origins and LLM keys all flow through `.env` → compose `environment`.
- Alembic migrations in `backend/alembic/versions/`; `init_db()` runs at startup but schema changes need a migration.
- `scripts/openspec_prearchive_gate.py` gates spec task archiving (spec-driven workflow used in this repo).
