# Production Deployment & Operations Guide

This guide details deployment configurations, environment variables, database migration validation, backup & restore procedures, and disaster recovery strategies.

---

## 1. Docker Compose Production Configuration

The multi-modal assistant is orchestrated via `docker-compose.yml` defining the following production services:
- **FastAPI backend (`backend`):** Port 8000.
- **Next.js frontend (`frontend`):** Port 3000.
- **PostgreSQL Database (`db`):** Port 5432 with persistent volume storage.
- **Redis Cache & Session Broker (`redis`):** Port 6379 with AOF persistent state caching.

### Deploying the Stack
To start the services in detached background mode:
```bash
docker compose up -d --build
```

---

## 2. Production Environment Variables (`.env`)

```env
# Backend Environment
PROJECT_NAME="Multi-Modal AI Assistant"
API_V1_STR="/api/v1"
VERSION="0.1.0"
DEBUG=False

# PostgreSQL Connection Credentials
POSTGRES_USER=postgres_prod
POSTGRES_PASSWORD=SuperSecurePassword123!
POSTGRES_DB=multimodal_assistant_prod
DATABASE_URL=postgresql://postgres_prod:SuperSecurePassword123!@db:5432/multimodal_assistant_prod

# Redis Configuration
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=SecureRedisPassword123!

# JWT Token Credentials (Phase 2 Auth)
SECRET_KEY=9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# Vector Database FAISS Store
FAISS_INDEX_PATH="./vector_db/faiss_index"

# Upload Settings
MAX_IMAGE_SIZE_BYTES=5242880 # 5 MB
```

---

## 3. Database Migration Procedures

Before launching backend services, autovalidate and upgrade tables:
```bash
docker compose exec backend alembic upgrade head
```

---

## 4. Backups and Restore Runbook

### PostgreSQL Database Backups
Create a daily cron job to dump SQL tables:
```bash
docker compose exec db pg_dump -U postgres_prod multimodal_assistant_prod > ./backups/postgres_backup_$(date +%F).sql
```

### PostgreSQL Database Restore
Restore state from SQL dump:
```bash
docker compose exec -T db psql -U postgres_prod -d multimodal_assistant_prod < ./backups/postgres_backup_YYYY-MM-DD.sql
```

### FAISS Index and Cache Persistence
- **FAISS vector store:** Backup folder `./vector_db/` recursively.
- **Redis persistently cached values:** Copy `/data/appendonly.aof` or `/data/dump.rdb` from the Redis container volume mount to backup storage.

---

## 5. Disaster Recovery Strategies (DRP)

1. **Recovery Time Objective (RTO):** Under 5 minutes.
2. **Recovery Point Objective (RPO):** Under 1 hour.
3. **Failover Action Plan:**
   - Detect degraded health check at `/health`.
   - Spin down unstable containers and start pre-built backup containers.
   - Sync Postgres and FAISS backups.
