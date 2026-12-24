# Phase 4 — Local Docker Containerization & Monitoring Stack

## 1. Architecture Overview

Five services run on an isolated internal bridge network (`pigfarm-net`), with all host bindings restricted to `127.0.0.1` (localhost only — no public exposure, no cloud deployment):

| Service | Container | Image / Build | Local URL | Purpose |
| --- | --- | --- | --- | --- |
| `backend` | `pigfarm-backend` | `./Dockerfile` (`python:3.12-slim`, non-root `appuser`) | `http://127.0.0.1:8000` | FastAPI API, Alembic startup migration, ML/CV/RAG serving, `/metrics` |
| `frontend` | `pigfarm-frontend` | `./frontend/Dockerfile` (`node:20-alpine` → `nginx:1.27-alpine`) | `http://127.0.0.1:8080` | React/Vite SPA + `/api/` reverse proxy |
| `mlflow` | `pigfarm-mlflow` | `ghcr.io/mlflow/mlflow:v2.19.0` | `http://127.0.0.1:5000` | Local MLflow tracking UI (`artifacts/mlflow.db`) |
| `prometheus` | `pigfarm-prometheus` | `prom/prometheus:v2.55.1` | `http://127.0.0.1:9090` | Scrapes `backend:8000/metrics` every 15s (15d retention) |
| `grafana` | `pigfarm-grafana` | `grafana/grafana:11.3.0` | `http://127.0.0.1:3001` | Auto-provisioned Prometheus datasource + 10-panel MLOps dashboard |

---

## 2. Volumes & Data Persistence

- **Named volumes:** `pigfarm_db_data` (SQLite DB), `pigfarm_logs` (JSONL logs), `pigfarm_uploads`, `prometheus_data`, `grafana_data`.
- **Read-only bind mounts (model safety):** `./ai_engine/artifacts`, `./computer_vision/weights`, `./artifacts/model_manifest.json`.
- **MLflow bind mount:** `./artifacts:/mlflow/artifacts` (preserves Phase 2 SQLite DB & logged artifacts directly).

---

## 3. Configuration & Security

1. Copy `.env.example` → `.env` and set strong local values for `SECRET_KEY` and `GRAFANA_ADMIN_PASSWORD` (never commit `.env`).
2. `.dockerignore` excludes `.git`, `.venv`, `.env`, `*.db`, `logs/`, raw/processed/split datasets, and `*.joblib` weights from build contexts.
3. Nginx blocks dotfiles and `*.db`, `*.sqlite`, `*.jsonl`, `*.env`, `*.joblib` requests.

---

## 4. Exact Local Commands

```powershell
# Validate compose configuration
docker compose config

# Build all images & start the stack
docker compose up -d --build

# Check container status & health
docker compose ps

# Follow logs
docker compose logs -f backend

# Health & metrics probes
curl.exe -fsS http://127.0.0.1:8000/api/v1/health
curl.exe -fsS http://127.0.0.1:8000/api/v1/health/database
curl.exe -fsS http://127.0.0.1:8000/metrics

# Stop stack (preserves named volumes)
docker compose down
```

### Dashboards & UIs
- **Web Portal:** `http://127.0.0.1:8080`
- **FastAPI Docs:** `http://127.0.0.1:8000/docs`
- **MLflow UI:** `http://127.0.0.1:5000`
- **Prometheus Targets:** `http://127.0.0.1:9090/targets`
- **Grafana Dashboard:** `http://127.0.0.1:3001` (`PigFarm AI — MLOps Observability Dashboard`)

---

## 5. Status Note (Docker Engine)

Docker Desktop was **not running** during automated Phase 4 execution (`npipe:////./pipe/dockerDesktopLinuxEngine` not found). All configuration files (`Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `.dockerignore`, `docker-compose.yml`, Prometheus config, Grafana provisioning & 10-panel dashboard) are created and validated via `docker compose config`. Start Docker Desktop and run `docker compose up -d --build` to execute and verify live containers.
