# Phase 5 — GitHub Actions CI & Native Local Demo (No Docker Desktop / WSL2 Required)

## 1. Overview

This repository supports **two complementary execution paths** without requiring Docker Desktop or WSL2 on Windows and without any public cloud deployment:

1. **Automated Browser-Based CI (`.github/workflows/ci.yml` on `ubuntu-latest`):**
   - **Lint & Secret Check:** Ruff lint on `mlops/` (plus advisory check on `backend/app/`) and `python -m mlops.scripts.verify_secrets`.
   - **Self-Contained Tests:** Runs Alembic migrations + all API, Auth/RBAC, CRUD, DB, RAG chatbot, and MLOps unit tests that do not require gitignored Zenodo datasets or `.joblib` weights, uploading `ci-pytest-results.xml`.
   - **Docker & Monitoring Validation:** Runs `docker compose config --quiet`, validates Prometheus YAML & Grafana 10-panel dashboard JSON, builds **both** `Dockerfile` (backend) and `frontend/Dockerfile` (Node 20 → Nginx), and smoke-tests the live backend container (`/api/v1/health`, `/api/v1/health/database`, `/metrics`).
2. **Native Local Demo (Windows PowerShell + `.venv`):**
   - Runs **FastAPI** (`http://127.0.0.1:8000`) and **MLflow UI** (`http://127.0.0.1:5000`) directly on localhost using your existing Phase 1–3 environment and genuinely trained models.

---

## 2. CI vs. Local-Data Tests

All existing tests remain unmodified. Because Zenodo datasets (`HotPig`, `UFMG`, `PIGRGB-Weight`) and trained `.joblib` weights are gitignored:

- **Executed in GitHub Actions CI:** Core backend APIs (`test_health_api.py`, `test_stage2`–`stage9`, `test_stage11_chatbot.py`), DB constraints (`test_models_and_constraints.py`), reproductive XGBoost training test, dataset manifest validation, and isolated Phase 2/3 MLOps unit tests (registry, SHA-256 mismatch, missing artifact, MLflow temp DB, JSONL logging, redaction, rotation, Prometheus metrics).
- **Executed Locally (after Phase 2 setup):** `test_stage10_datasets.py` (HotPig/UFMG integrity & splits; `PIGRGB-Weight` remains intentionally excluded), `test_stage12_ml_predictions.py::test_ml_apis_honest_empty_gate_hotpig_inference_and_rbac`, `test_stage14_vision.py`, `test_stage15_e2e_portal.py`, and the 3 production-artifact checks in `tests/mlops/`.

---

## 3. Native Local Demo Commands (No Docker / No WSL2)

Open **two** PowerShell terminals in `C:\Users\Hemanth N\OneDrive\Desktop\MLOPs_pigoo\Mlops_pigoos`:

### Terminal 1 — FastAPI Backend + Prometheus `/metrics`
```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```
- **Health:** `http://127.0.0.1:8000/api/v1/health`
- **Database Health:** `http://127.0.0.1:8000/api/v1/health/database`
- **Interactive Swagger UI:** `http://127.0.0.1:8000/docs`
- **Prometheus Metrics:** `http://127.0.0.1:8000/metrics`

### Terminal 2 — Local MLflow Tracking UI
```powershell
.\.venv\Scripts\mlflow.exe ui --backend-store-uri sqlite:///artifacts/mlflow.db --host 127.0.0.1 --port 5000
```
- **MLflow UI:** `http://127.0.0.1:5000` (displays all 3 Phase 2 experiments: `pigfarm-hotpig-heat-stress`, `pigfarm-cv-pig-detector`, `pigfarm-cv-pig-behavior`)

### Verify Secret Hygiene Locally
```powershell
.\.venv\Scripts\python.exe -m mlops.scripts.verify_secrets
```

---

## 4. Frontend Local Status

- `node` and `npm` are **not installed** on this Windows PC, and `frontend/node_modules` / `frontend/dist` do not exist locally.
- The frontend **is** built and verified inside GitHub Actions CI via `frontend/Dockerfile` (`node:20-alpine` → `nginx:1.27-alpine`).
- If you later install Node.js 20 LTS locally, run the frontend with:
```powershell
cd frontend
npm ci
npm run dev
```
Then open `http://127.0.0.1:5173`.
