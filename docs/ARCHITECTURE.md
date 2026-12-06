# Architecture

## M01 stack and boundaries

- **Web:** React + TypeScript + Vite, Tailwind CSS 4, React Router, Lucide React.
- **API:** Python 3.13 + FastAPI + Pydantic Settings + Uvicorn.
- **Persistence direction:** SQLite + SQLAlchemy + Alembic; operational models are deferred to M02.
- **AI direction:** Groq SDK, configurable through backend environment settings. No key is required at startup.
- **Audio direction:** browser MediaRecorder and protected local storage, deferred to M03.
- **Local-only:** Vite binds to `127.0.0.1:5173`, API to `127.0.0.1:8000`, and Vite proxies `/api`.

Keep database and provider access behind backend services so PostgreSQL or another AI provider can be adopted later. M01 implements only `GET /api/health`, which reports name, version, status, and environment; it never returns credentials.

## Model availability checked 2026-12-06

Groq's official [supported models page](https://console.groq.com/docs/models) lists `whisper-large-v3-turbo` for speech-to-text and `openai/gpt-oss-120b` as a production chat model. Groq's [deprecation page](https://console.groq.com/docs/deprecations) lists `llama-3.3-70b-versatile` as deprecated for developer/free-tier access effective August 16, 2026. Therefore this foundation uses `openai/gpt-oss-120b` as the configurable chat default and keeps `whisper-large-v3-turbo` for STT. Verify account access, pricing, and model availability again before M03; model IDs remain configurable.

## Security and demo boundary

No production authentication exists. M02 must add server-side demo-role and record ownership checks before protected records are introduced. Keep providers and secrets on the backend; never prefix secrets with `VITE_`. Ignore local `.env`, SQLite files and sidecars, audio, and private materials.
