# Orbit Docs AI API

A small AI document assistant backend built with **FastAPI**. This project extends the supplied Orbit starter project and demonstrates the main backend topics from Module 8: API design, database integration, JWT authentication, role-based access, rate limiting, provider timeouts/retries, safe uploads, background jobs, idempotency, consistent errors and automated tests.

The default provider is an offline mock, so the project runs without a paid AI account or API key. It retrieves relevant passages from the Orbit sample documents and returns a short answer grounded in those passages.

## 1. Features

- **FastAPI + Swagger UI:** interactive API docs at `/docs` and OpenAPI JSON at `/openapi.json`.
- **Database:** SQLAlchemy ORM with SQLite by default. Tables store questions, uploaded document metadata and background jobs.
- **Authentication:** exchange a development API key for a signed, expiring JWT at `POST /v1/auth/token`. Requests can use either `X-API-Key` or `Authorization: Bearer <token>`.
- **Authorization:** `reader`, `editor` and `admin` roles are checked on protected routes.
- **Rate limiting:** sliding-window limit per caller; returns HTTP 429 when exceeded.
- **Provider resilience:** model calls run in a worker thread with a timeout and bounded retries. Provider errors do not expose internal exception details.
- **Document upload:** only `.md` and `.txt` files are accepted; size, emptiness and UTF-8 are checked. The server generates a random stored filename rather than trusting the supplied path.
- **Background jobs:** report generation returns HTTP 202 and can be checked using `GET /v1/jobs/{job_id}`.
- **Idempotency:** repeating a report request with the same `Idempotency-Key` for the same caller returns the existing job instead of starting a duplicate.
- **Error handling:** errors use a consistent JSON structure and include a request ID. Unexpected details stay in server logs.
- **Health checks:** `/health` checks process liveness; `/ready` checks database readiness.
- **Tests:** Pytest + FastAPI TestClient; tests use a fresh in-memory SQLite database and mock providers.

## 2. Requirements

- Python 3.10 or newer (Python 3.12 recommended)
- pip

## 3. Installation (Windows PowerShell)

Open PowerShell in the project folder and run:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation, use this command for the current terminal only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

Linux/macOS activation:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## 4. Run the API

```bash
uvicorn aiapi.main:app --reload
```

Open these URLs:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Liveness: http://127.0.0.1:8000/health
- Readiness: http://127.0.0.1:8000/ready

The SQLite database is created automatically at `data/app.db` on first start.

The `screenshots/` images are offline previews rendered from the running app's actual `/openapi.json` schema. The hosted Swagger UI assets could not be captured in this build environment, so open `/docs` after starting the project to capture the live interactive Swagger UI for your final submission if your instructor requires an exact browser screenshot.

## 5. Demo accounts

These are intentionally simple **local-demo credentials** so the project can be evaluated without registering an external identity provider. They are not suitable for deployment. Replace them in `.env` before sharing a deployed instance.

| Account | API key | Role |
|---|---|---|
| demo-reader | `demo-key-123` | reader |
| demo-editor | `demo-key-456` | editor |
| demo-admin | `demo-key-789` | admin |

In Swagger UI, click **Authorize** and enter the `X-API-Key` value when prompted. Alternatively, call `POST /v1/auth/token` with the `X-API-Key` header and use the returned JWT as a Bearer token.

## 6. Main API routes

All routes except `/health`, `/ready` and `/docs` require authentication where indicated.

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/health` | Public | Liveness |
| GET | `/ready` | Public | Database readiness |
| POST | `/v1/auth/token` | API key | Exchange key for JWT |
| GET | `/v1/me` | Any role | Show current caller and role |
| POST | `/v1/questions` | Any role | Ask a question about documents |
| GET | `/v1/questions` | Any role | Read caller's question history (admin sees all) |
| GET | `/v1/questions/{question_id}` | Any role | Read one question |
| DELETE | `/v1/questions/{question_id}` | Admin | Delete a question |
| POST | `/v1/ask/stream` | Any role | Stream a completed answer as SSE events |
| POST | `/v1/documents` | Editor, admin | Upload a Markdown or text document |
| GET | `/v1/documents` | Any role | List uploaded document metadata |
| POST | `/v1/reports` | Editor, admin | Queue a report (HTTP 202) |
| GET | `/v1/jobs/{job_id}` | Any role | Check report status/result |
| POST | `/v1/admin/cleanup` | Admin | Delete completed/failed jobs |

### Example: get a JWT

```bash
curl -X POST http://127.0.0.1:8000/v1/auth/token \
  -H "X-API-Key: demo-key-456"
```

### Example: ask a question

```bash
curl -X POST http://127.0.0.1:8000/v1/questions \
  -H "X-API-Key: demo-key-123" \
  -H "Content-Type: application/json" \
  -d '{"text":"What is the remote work policy?","top_k":3}'
```

### Example: idempotent report request

```bash
curl -X POST http://127.0.0.1:8000/v1/reports \
  -H "X-API-Key: demo-key-456" \
  -H "Idempotency-Key: report-leave-001" \
  -H "Content-Type: application/json" \
  -d '{"topic":"Leave policy summary"}'
```

The same caller can repeat that request with the same key and receives the original job ID.

## 7. Run automated tests

Run from the project root:

```bash
python -m pytest -v
```

Tests do not need a running server, an external database, or a model API key. They create an isolated app and temporary folders for each test. The test suite covers successful and failed authentication, role checks, JWT expiry, history privacy, uploads, body-size limits, jobs, idempotency, provider timeout/failure, rate limiting and health endpoints.

A test run summary is saved in `TEST_RESULTS.txt`. A snapshot of the generated OpenAPI schema is included as `openapi.json`.

## 8. Configuration

Settings are loaded from environment variables or `.env`. Never commit `.env` or paste credentials into source control. `.env.example` contains placeholders and local demo values only.

Useful settings include `JWT_SECRET`, `JWT_MINUTES`, `RATE_LIMIT_PER_MINUTE`, `MAX_UPLOAD_BYTES`, `MAX_BODY_BYTES`, `PROVIDER_TIMEOUT_SECONDS` and `PROVIDER_RETRIES`.

The Azure provider is optional. To use it, install the optional `openai` package, set `LLM_PROVIDER=azure`, and configure the endpoint, API key and deployment in your local `.env`. The default local mock provider is recommended for evaluation because it works offline and is free.

## 9. Project structure

```text
starter/
├── aiapi/
│   ├── routers/          # auth, questions, documents, jobs and health routes
│   ├── config.py         # environment-based settings
│   ├── db.py             # database engine and session dependency
│   ├── errors.py         # consistent API error responses
│   ├── models.py         # SQLAlchemy database models
│   ├── providers.py      # mock and optional Azure model adapters
│   ├── repo.py           # database operations
│   ├── retrieval.py      # simple keyword document retrieval
│   ├── security.py       # API keys, JWT, roles and rate limiting
│   └── services.py       # business logic and background task work
├── data/docs/            # sample Orbit Labs policy documents
├── data/uploads/         # uploaded files (ignored by Git)
├── tests/                # Pytest automated tests
├── .env.example
├── requirements.txt
└── README.md
```

## 10. Notes and limitations

This is a **production-style learning project**, not a claim that a single-process demo is ready for internet-facing production. The in-memory rate limiter is per process; a multi-worker deployment should use Redis or another shared limiter. FastAPI `BackgroundTasks` is suitable for this assignment demo, but critical jobs in a production system should use a durable queue such as Celery/RQ with persistent workers. Database schema changes should use Alembic migrations. Production deployments should also use HTTPS, managed secrets, stronger account provisioning, monitoring, backups and a reverse proxy that enforces request-size limits.

The local mock provider and keyword retrieval are deliberately lightweight. They demonstrate the provider interface, retrieval flow and safe failure handling without requiring paid inference. They are not a replacement for a full semantic RAG pipeline.

## 11. Submission checklist

- [x] Complete source code
- [x] Automated Pytest cases
- [x] Test run summary (`TEST_RESULTS.txt`)
- [x] Installation and execution instructions
- [x] OpenAPI documentation preview screenshots in `screenshots/` (actual interactive Swagger UI is served at `/docs`)
- [ ] Push this folder to your own GitHub account and add the repository URL to your submission form

No virtual environment, local database, API key or `.env` file is included.


## Module 9 — MLOps & LLMOps

See [README_MODULE9.md](README_MODULE9.md) for the versioned AI service, MLflow experiments, golden-set evaluation, release gate, monitoring/drift simulation, CI workflow and rollback walkthrough.
