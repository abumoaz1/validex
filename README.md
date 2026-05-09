# 🔍 Automated API Contract Validator

> **An AI-powered backend engine that reads your API documentation and automatically generates, runs, and reports executable Python test scripts — validating that your API behaves exactly as documented.**

---

## 📖 Table of Contents

- [What Is This?](#what-is-this)
- [How It Works](#how-it-works)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Architecture Overview](#architecture-overview)
- [What's Built](#whats-built)
- [What's Left](#whats-left)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [Running the Scripts](#running-the-scripts)
- [Database Schema](#database-schema)

---

## What Is This?

The **Automated API Contract Validator** is an AI-driven testing engine. You feed it your API documentation (Markdown or OpenAPI/YAML), and it:

1. **Parses** the docs into semantic chunks per endpoint
2. **Embeds** each chunk using a local sentence-transformer model (`all-MiniLM-L6-v2`)
3. **Stores** the embeddings in a PostgreSQL + pgvector database for vector similarity search
4. **Retrieves** the most relevant API documentation when a test query comes in (RAG — Retrieval-Augmented Generation)
5. **Builds** a structured prompt combining the retrieved docs with the test request
6. **Sends** the prompt to Google Gemini to generate a complete, executable Python test script
7. **Runs** the generated test script inside a Docker sandbox and captures the output
8. **Reports** PASSED / FAILED results per test case

This solves a real problem: developers write API docs, but those docs often drift from the actual implementation. This tool **continuously validates the contract** between the spec and the live service.

---

## How It Works

```
API Docs (Markdown / OpenAPI YAML)
          │
          ▼
  ┌─────────────────┐
  │  Ingest Pipeline │  → chunk_markdown() → generate_embeddings() → insert into pgvector
  └─────────────────┘
          │
          ▼
  PostgreSQL + pgvector
  (api_chunks table with HNSW index)
          │
          ▼
  ┌─────────────────────────────┐
  │  Vector Search (RAG)         │  ← user sends a test query
  │  search_chunks(query, top_k) │  → cosine similarity search
  └─────────────────────────────┘
          │
          ▼
  ┌─────────────────────────────┐
  │  Prompt Builder              │  → assembles system prompt + docs context + query
  │  build_prompt(query, chunks) │  → token-budget-aware (max 2800 tokens)
  └─────────────────────────────┘
          │
          ▼
  ┌─────────────────────────────┐
  │  LLM (Google Gemini API)    │  → generates executable Python test script
  └─────────────────────────────┘
          │
          ▼
  ┌─────────────────────────────┐
  │  Docker Sandbox Runner       │  → runs the script safely in isolation
  │  (via Docker SDK for Python) │  → captures stdout/stderr, exit code, duration
  └─────────────────────────────┘
          │
          ▼
  ┌─────────────────────────────┐
  │  Task Queue (Taskiq + Redis) │  → async job tracking (PENDING → RUNNING → DONE)
  └─────────────────────────────┘
          │
          ▼
  ┌─────────────────────────────┐
  │  FastAPI REST API            │  → POST /validate, GET /tasks/{id}
  └─────────────────────────────┘
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Web Framework** | FastAPI + Uvicorn |
| **Database** | PostgreSQL 17 + pgvector (HNSW index) |
| **Async DB Driver** | asyncpg |
| **Vector Embeddings** | `sentence-transformers` — `all-MiniLM-L6-v2` (local, free, 384-dim) |
| **Token Counting** | tiktoken (`cl100k_base` encoding) |
| **LLM** | Google Gemini API (`google-generativeai`) |
| **Task Queue** | Taskiq + Taskiq-Redis |
| **Cache / Broker** | Redis 7 |
| **Sandbox Runner** | Docker SDK for Python |
| **HTTP Client** | httpx |
| **Config** | pydantic-settings + `.env` |
| **Containerization** | Docker Compose |

---

## Project Structure

```
Automated API Contract Validator/
│
├── app/                          # Core application package
│   ├── __init__.py
│   ├── config.py                 # Pydantic settings (reads .env)
│   │
│   ├── api/                      # FastAPI route handlers (🚧 TODO)
│   │   └── __init__.py
│   │
│   ├── db/                       # Database layer
│   │   ├── __init__.py
│   │   ├── database.py           # asyncpg connection pool + pgvector setup
│   │   └── vector_search.py      # Cosine similarity search via pgvector
│   │
│   └── workers/                  # Business logic workers
│       ├── __init__.py
│       └── prompt_builder.py     # Token-aware prompt assembly for Gemini
│
├── db/
│   └── init.sql                  # PostgreSQL schema (api_chunks + task_runs tables)
│
├── scripts/                      # Developer utility and test scripts
│   ├── ingest.py                 # Full ingestion pipeline (parse → embed → store)
│   ├── test_db_connection.py     # Verify pgvector DB connection
│   ├── test_redis_connection.py  # Verify Redis connection
│   ├── test_prompt_builder.py    # End-to-end: search + build prompt preview
│   └── test_vector_search.py     # Verify semantic vector similarity search
│
├── sample_docs/
│   ├── api_docs.md               # Sample Markdown API documentation
│   └── stripe.yaml               # Full Stripe OpenAPI spec (3.7 MB)
│
├── docker-compose.yml            # PostgreSQL (pgvector) + Redis services
├── requirements.txt              # Python dependencies
├── .env                          # Local environment variables (git-ignored)
├── .gitignore
└── README.md
```

---

## Architecture Overview

### Ingestion Pipeline (`scripts/ingest.py`)

Parses Markdown API docs into per-endpoint chunks using regex header detection (`## GET /endpoint`). Each chunk carries:
- `endpoint` — the route path (e.g. `/users/{id}`)
- `method` — HTTP verb (GET, POST, etc.)
- `chunk_text` — full documentation text for that endpoint
- `metadata` — extracted HTTP status codes as a JSONB array
- `embedding` — 384-dimensional float vector from `all-MiniLM-L6-v2`

### Vector Search (`app/db/vector_search.py`)

Uses pgvector's HNSW index with **cosine distance** (`<=>` operator). Converts the incoming query string to an embedding and returns the top-K most semantically similar API endpoint docs, optionally filtered by HTTP method.

### Prompt Builder (`app/workers/prompt_builder.py`)

Assembles the final LLM prompt respecting a **2800-token budget**. Includes:
1. A system prompt instructing Gemini to act as an API test engineer
2. Retrieved documentation chunks (as many as fit in the token budget)
3. The test request query
4. An instruction to output raw Python only (no markdown, no backticks)

### Database Schema (`db/init.sql`)

Two tables:
- **`api_chunks`** — stores endpoint documentation + embeddings with an HNSW cosine index and a GIN index on metadata JSONB
- **`task_runs`** — tracks async validation job status (PENDING → RUNNING → DONE/FAILED), stores exit code, duration, and timestamps

---

## What's Built

| Component | Status | Notes |
|---|---|---|
| PostgreSQL + pgvector setup | ✅ Done | Docker Compose, HNSW index, GIN metadata index |
| Redis service | ✅ Done | Docker Compose, append-only persistence |
| Pydantic settings / config | ✅ Done | `.env` + `app/config.py` |
| asyncpg connection pool | ✅ Done | With pgvector registration, min/max pool size |
| Markdown ingestion pipeline | ✅ Done | Regex chunking, batch embeddings, upsert |
| Local embedding model | ✅ Done | `all-MiniLM-L6-v2` via sentence-transformers |
| pgvector similarity search | ✅ Done | Cosine distance, optional method filter, top-K |
| Token-aware prompt builder | ✅ Done | 2800-token budget, system prompt, docs + query assembly |
| DB schema (`api_chunks`) | ✅ Done | With HNSW + GIN indexes |
| DB schema (`task_runs`) | ✅ Done | Job tracking table |
| Developer test scripts | ✅ Done | DB, Redis, vector search, prompt builder |
| Sample API docs (Markdown) | ✅ Done | 6 endpoints: users, auth, products, checkout |
| Sample OpenAPI spec (Stripe) | ✅ Done | Full Stripe YAML (3.7 MB) ready for ingestion |

---

## What's Left

| Component | Priority | Notes |
|---|---|---|
| **Gemini API caller worker** | 🔴 High | `app/workers/llm_caller.py` — send prompt → receive generated test script |
| **Docker sandbox runner** | 🔴 High | `app/workers/runner.py` — run the script via Docker SDK, capture output & exit code |
| **FastAPI route: `POST /validate`** | 🔴 High | Accept `{query, method_filter?}` → enqueue task → return `task_id` |
| **FastAPI route: `GET /tasks/{id}`** | 🔴 High | Poll task status and results from `task_runs` |
| **Taskiq worker setup** | 🔴 High | Wire Taskiq + Redis broker for async job execution |
| **FastAPI app entry point** | 🔴 High | `app/main.py` — startup/shutdown lifecycle, register routes |
| **OpenAPI YAML ingestion support** | 🟡 Medium | Extend `ingest.py` to parse `.yaml`/`.json` OpenAPI specs (Stripe YAML is already in `sample_docs/`) |
| **Task results storage** | 🟡 Medium | Store generated script + stdout/stderr + PASSED/FAILED in `task_runs` |
| **Script output result column** | 🟡 Medium | Add `output TEXT` column to `task_runs` for test script stdout |
| **Error handling & retries** | 🟡 Medium | Handle LLM failures, Docker timeout, DB errors gracefully |
| **API authentication** | 🟠 Low | Bearer token or API key for the FastAPI endpoints |
| **Frontend / UI** | 🟠 Low | Not planned yet — currently a pure backend/API engine |
| **Dockerfile for the app** | 🟠 Low | For containerizing the FastAPI app itself (not just infra) |
| **Test suite (pytest)** | 🟠 Low | Automated unit + integration tests |

---

## Getting Started

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (for PostgreSQL + Redis)
- Python 3.11+
- A Google Gemini API key

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd "Automated API Contract Validator"
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy and edit the `.env` file:

```bash
# .env
POSTGRES_USER=validator
POSTGRES_PASSWORD=validatorpass
POSTGRES_DB=apivalidator
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

REDIS_URL=redis://localhost:6379

GEMINI_API_KEY=your_gemini_api_key_here

APP_ENV=development
```

### 5. Start Infrastructure

```bash
docker-compose up -d
```

This spins up:
- **PostgreSQL 17 + pgvector** on port `5432` (auto-runs `db/init.sql` to create tables and indexes)
- **Redis 7** on port `6379`

### 6. Verify Connections

```bash
# Test database
python -m scripts.test_db_connection

# Test Redis
python -m scripts.test_redis_connection
```

### 7. Ingest API Documentation

```bash
python -m scripts.ingest
```

This parses `sample_docs/api_docs.md`, generates embeddings, and loads them into pgvector.

### 8. Test Vector Search

```bash
python -m scripts.test_vector_search
```

### 9. Test Prompt Builder (End-to-End RAG)

```bash
python -m scripts.test_prompt_builder
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `POSTGRES_USER` | `validator` | PostgreSQL username |
| `POSTGRES_PASSWORD` | `validatorpass` | PostgreSQL password |
| `POSTGRES_DB` | `apivalidator` | PostgreSQL database name |
| `POSTGRES_HOST` | `localhost` | PostgreSQL host |
| `POSTGRES_PORT` | `5432` | PostgreSQL port |
| `REDIS_URL` | `redis://localhost:6379` | Redis connection URL |
| `GEMINI_API_KEY` | *(required)* | Google Gemini API key |
| `APP_ENV` | `development` | Environment (`development` / `production`) |

---

## Database Schema

### `api_chunks`
Stores parsed and embedded API documentation chunks.

| Column | Type | Description |
|---|---|---|
| `id` | BIGSERIAL | Primary key |
| `endpoint` | TEXT | Route path, e.g. `/users/{id}` |
| `method` | TEXT | HTTP verb, e.g. `GET`, `POST` |
| `chunk_text` | TEXT | Full documentation text for this endpoint |
| `embedding` | vector(384) | 384-dim embedding from `all-MiniLM-L6-v2` |
| `metadata` | JSONB | Extracted info, e.g. `{"status_codes": ["200", "404"]}` |
| `created_at` | TIMESTAMPTZ | Insert timestamp |

**Indexes:**
- `HNSW` on `embedding` using cosine distance — fast approximate nearest-neighbour search
- `GIN` on `metadata` — fast JSONB filtering

### `task_runs`
Tracks the lifecycle of async validation jobs.

| Column | Type | Description |
|---|---|---|
| `id` | BIGSERIAL | Primary key |
| `task_id` | TEXT | Unique job identifier (UUID) |
| `query` | TEXT | The original test request |
| `status` | TEXT | `PENDING` → `RUNNING` → `DONE` / `FAILED` |
| `exit_code` | INT | Exit code from the Docker sandbox runner |
| `duration_ms` | INT | Execution time in milliseconds |
| `created_at` | TIMESTAMPTZ | Job creation timestamp |
| `updated_at` | TIMESTAMPTZ | Last status update timestamp |

---

## Running the Scripts

All scripts must be run as **modules** from the project root (so Python resolves the `app.*` package imports correctly):

```bash
# From the project root directory:
python -m scripts.ingest
python -m scripts.test_db_connection
python -m scripts.test_redis_connection
python -m scripts.test_vector_search
python -m scripts.test_prompt_builder
```

---

## Roadmap

```
Phase 1 — Infrastructure & Data Layer       ✅ COMPLETE
Phase 2 — RAG Pipeline (Search + Prompt)    ✅ COMPLETE
Phase 3 — LLM Caller + Script Runner        🚧 IN PROGRESS
Phase 4 — FastAPI + Taskiq Async API        ⏳ TODO
Phase 5 — OpenAPI YAML Ingestion            ⏳ TODO
Phase 6 — Error Handling + Production       ⏳ TODO
```
