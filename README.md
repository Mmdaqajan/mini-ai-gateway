# Mini AI Gateway

A small, OpenAI-compatible API gateway MVP built with FastAPI, SQLAlchemy, PostgreSQL, React, and Docker Compose.

## What it does

The gateway accepts `POST /v1/chat/completions`, authenticates a gateway API key, looks up the public model in PostgreSQL, forwards the request to its configured OpenAI-compatible provider, returns the provider response, and records the request and provider-reported token usage.

### Request flow

1. The dashboard creates an API key using Python's secure random generator. The raw key is returned once; only its SHA-256 hash and a short display prefix are persisted.
2. The gateway hashes the consumer's bearer token and looks up an active key.
3. The public model name is resolved from the `models` table to a provider and upstream model name.
4. The backend sends the chat request to that provider using server-side credentials from environment variables.
5. The OpenAI-compatible response is returned and a usage row is saved. Token counts are left unknown if the provider does not report them; the gateway never estimates them.

Provider credentials are never sent to or included in frontend responses. Provider errors are returned as OpenAI-style error objects and logged with elapsed time. Streaming is not implemented; `stream: true` returns HTTP 501 rather than silently making a non-streaming request.

## Run with Docker Compose

Prerequisites: Docker Desktop (or Docker Engine with the Compose plugin).

1. Copy the example environment file and add valid upstream provider API keys:

   ```powershell
   Copy-Item .env.example .env
   ```

   Set `PROVIDER_A_API_KEY` and `PROVIDER_B_API_KEY` in `.env`. The examples use OpenRouter and Google's OpenAI-compatible Gemini endpoint. The public model names are aliases: by default, `gpt-mini` maps to `openrouter/free`, and `claude-fast` maps to Google's `gemini-2.5-flash`. Change the corresponding `PROVIDER_*_PUBLIC_MODEL`, `PROVIDER_*_MODEL`, and provider URL/key variables to suit your accounts.

2. Build and start the database, backend, and dashboard:

   ```powershell
   docker compose up -d --build
   ```

3. Open:
   - Dashboard: <http://localhost:3000>
   - API documentation: <http://localhost:8000/docs>
   - Health check: <http://localhost:8000/health>

The database health check gates backend startup, and the frontend waits for the backend health check. Without provider credentials, the dashboard and API-key management still work, but chat requests return a provider configuration error.

Useful commands:

```powershell
docker compose ps
docker compose logs -f backend
docker compose down
```

`docker compose down` retains the PostgreSQL volume. To permanently delete the local database and all its data, use `docker compose down -v`.

## Try the API

Create a key in the dashboard and copy it immediately; the complete key is not available again. Then send a request (replace the placeholder with your key):

```powershell
curl.exe http://localhost:8000/v1/chat/completions `
  -H "Authorization: Bearer sk-cr-YOUR_KEY" `
  -H "Content-Type: application/json" `
  -d '{ "model": "gpt-mini", "messages": [{ "role": "user", "content": "Explain what an AI gateway does." }] }'
```

The endpoint accepts `model`, `messages`, `temperature`, and `stream` (`false`). It returns HTTP 401 for a missing, invalid, or deactivated key; HTTP 404 for an unknown/inactive model; and HTTP 502 for an upstream provider failure. Gateway errors use an OpenAI-style `{"error": {...}}` body.

## Run checks

Backend tests use an in-memory SQLite database and mock provider calls; they do not need live API keys or a running PostgreSQL instance.

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest
```

Frontend lint and production-build checks:

```powershell
cd frontend
npm ci
npm run lint
npm run build
```

## Local development without the frontend container

Start PostgreSQL with `docker compose up -d db`. From `backend`, create/activate a virtual environment, install `requirements-dev.txt`, and run `uvicorn app.main:app --reload`. From `frontend`, run `npm ci` and `npm run dev`; Vite proxies `/api` requests to `http://localhost:8000`. The development dashboard is at <http://localhost:5173>.

## Project structure

| File or directory | Responsibility |
| --- | --- |
| `docker-compose.yml` | Starts PostgreSQL, FastAPI, and the Nginx-served React app; includes service health checks and the persistent DB volume. |
| `.env.example` | Documents local database and provider settings. Copy it to `.env`; do not commit real credentials. |
| `backend/app/main.py` | Creates the FastAPI app, initializes tables/seeds models at startup, configures CORS, routes, health check, and OpenAI-style HTTP errors. |
| `backend/app/config.py` | Loads application, database, provider, and timeout settings from environment variables. |
| `backend/app/database.py` | Creates the SQLAlchemy engine/session and request-scoped database dependency. |
| `backend/app/models.py` | Defines `ApiKey`, `AIModel`, and `UsageLog` PostgreSQL/SQLAlchemy tables. |
| `backend/app/schemas.py` | Defines API request and response data models. |
| `backend/app/security.py` | Generates random gateway keys and computes SHA-256 hashes. |
| `backend/app/seed.py` | Inserts configured public-model-to-provider mappings if they are not already in the database. |
| `backend/app/provider.py` | Sends non-streaming requests to configured OpenAI-compatible providers, extracts reported token counts, and normalizes upstream failures. |
| `backend/app/routers.py` | Implements key management, model listing, chat completions, usage history, and dashboard statistics. |
| `backend/tests/test_gateway.py` | Tests key hashing/one-time display, authentication, model errors, deactivation, streaming rejection, and provider success/failure logging. |
| `backend/requirements.txt` / `backend/requirements-dev.txt` | Runtime packages / runtime plus pytest. |
| `backend/Dockerfile` | Builds the Python API container. |
| `frontend/src/App.jsx` | Dashboard navigation, data fetching, key creation/copy/deactivation, model list, and usage views. |
| `frontend/src/App.css` / `frontend/src/index.css` | Dashboard components and global responsive styles. |
| `frontend/src/main.jsx` | React application entry point. |
| `frontend/vite.config.js` | Vite configuration and local `/api` proxy. |
| `frontend/Dockerfile` / `frontend/nginx.conf` | Builds static frontend assets and serves them with an `/api` reverse proxy to FastAPI. |

## Architecture and trade-offs

- Provider configuration and credentials are server-side environment settings. Public model mappings are rows in the database; the seed settings provide initial rows on a fresh database.
- Provider calls are separated from routing and use `httpx.AsyncClient`. Adding a compatible provider requires a provider configuration and a mapping in the database; provider-specific request/response formats may need an adapter.
- The dashboard is intentionally a small single-workspace MVP. It does **not** implement user login or authorization; anyone who can reach the dashboard can manage its keys and view usage. Do not expose it publicly without adding authentication/authorization.
- Compose defaults (including the PostgreSQL password) are for local development. Set strong secrets before using it outside a trusted local environment.
- SQLAlchemy `create_all` bootstraps the MVP schema. There is no migration framework yet; use migrations before making schema changes to a persistent deployment.

## Assessment progress

- **Completed:** API-key lifecycle and hash-only persistence; database-backed model resolution; two configurable provider mappings; non-streaming OpenAI-compatible chat endpoint; provider-reported usage logging; dashboard pages; Docker Compose; focused backend tests and setup documentation.
- **Known limitation:** Live calls to either provider require valid provider credentials and an account/model enabled at that provider. Streaming, dashboard login, database migrations, and user-level data isolation are not included in this MVP.
