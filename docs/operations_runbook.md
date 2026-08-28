# Operations Runbook & System Documentation

This runbook acts as the primary reference guide for developer onboarding, system architecture, database schemas, API reference, and performance monitoring.

---

## 1. Database Schema Specifications

| Table | Primary Key | Foreign Keys | Key Column Elements | Description |
|---|---|---|---|---|
| `users` | `id` (Uuid) | None | `email`, `username`, `role` | Phase 2 Auth users registry. |
| `conversations` | `id` (Uuid) | `user_id` (users) | `title`, `summary`, `system_prompt` | Chat conversation context. |
| `messages` | `id` (Uuid) | `conversation_id` | `role`, `content`, `token_count` | Short-term context memory. |
| `image_uploads` | `id` (Uuid) | `user_id` | `mime_type`, `file_size`, `checksum_sha256` | Phase 3 uploaded file assets. |
| `image_analyses` | `id` (Uuid) | `upload_id` | `ocr_text`, `detected_objects_json`, `quality_score` | Phase 4 structured vision. |
| `reasoning_sessions`| `id` (Uuid) | `user_id` | `query`, `response_claims`, `confidence` | Phase 7 Multi-Step reasoning. |
| `ambiguity_sessions`| `id` (Uuid) | `user_id` | `status`, `confidence`, `resolved` | Phase 8 Ambiguity checks. |
| `validation_sessions`| `id` (Uuid) | `user_id` | `status`, `overall_confidence`, `result_json` | Phase 9 claims validation. |
| `execution_sessions` | `id` (Uuid) | `user_id` | `decision`, `pipeline_steps_json`, `execution_time_ms`| Phase 10 workflow traces. |

---

## 2. Developer Onboarding Guide

### Prerequisites
- Python 3.12+
- Node.js 20+
- SQLite or PostgreSQL

### Local Backend Setup
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Local Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

---

## 3. Observability & Monitoring Metrics

- **Structured Logging:** All backend logs are parsed as JSON via loguru. Logs include `trace_id` correlation IDs.
- **Health Checks:** `/health` is evaluated to monitor Postgres and Redis connections.
- **Latency Monitoring:** Expose metrics from `execution_metrics` database records:
  - `total_duration_ms`: Total execution latency.
  - `db_latency_ms`: Combined database execution latency.
  - `model_latency_ms`: Combined ML model reasoning latency.
