# Phase 3 — Observability, Structured Inference Logging & Prometheus Metrics

## 1. Architecture Overview

Phase 3 adds production-grade local observability around the existing PigFarm AI FastAPI backend without altering existing API URLs, response schemas, or trained model weights:

- `mlops/monitoring/inference_logger.py` — Failure-safe, privacy-safe rotating JSON Lines logger (`logs/inference_events.jsonl`, 5 MiB × 5 backups).
- `mlops/monitoring/resource_monitor.py` — Safe `psutil`-based CPU% and RSS memory MB reader (fails gracefully if unavailable).
- `mlops/monitoring/prometheus_metrics.py` — Dedicated `CollectorRegistry` exposing 11 low-cardinality Prometheus metrics at `GET /metrics`.
- `mlops/monitoring/model_health.py` — Integrates directly with the Phase 2 SHA-256 registry (`artifacts/model_manifest.json`) to verify existence, checksum, and loadability before updating availability gauges.
- `backend/app/main.py` — HTTP observability middleware (`X-Request-ID`, route templates, latency, status counters, in-progress gauge), startup model health refresh, and `GET /metrics`.
- `backend/app/routers/predictions.py` & `backend/app/routers/vision.py` — Per-inference latency/outcome recording, SHA-256 gate checks, safe `503`/`500` error handling (no stack trace or secret leakage), and structured JSONL events.

---

## 2. Structured JSONL Inference Logging

- **Log file (gitignored):** `logs/inference_events.jsonl`
- **Rotation:** `RotatingFileHandler(maxBytes=5*1024*1024, backupCount=5)`
- **Privacy & Safety:** Strips/redacts sensitive keys (`password`, `token`, `jwt`, `secret`, `api_key`, `authorization`, `cookie`, `phone`, `email`, raw image bytes). Never crashes inference if logging fails.
- **Fields recorded per genuine event:**
  `timestamp`, `request_id`, `endpoint`, `model_name`, `model_version`, `model_status`, `inference_latency_ms`, `http_status_code`, `success`, `error_type`, `cpu_percent`, `memory_mb`.

---

## 3. Prometheus Metrics (`GET /metrics`)

All labels are low-cardinality (`method`, `route` template, `status_code`/`status_class`, `model_name`, `model_version`, `outcome`, `error_type`). High-cardinality values (request IDs, user IDs, filenames) are never used as labels.

| Metric Name | Type | Description |
| --- | --- | --- |
| `pigfarm_http_requests_total` | Counter | Total HTTP requests by method, route template, status code |
| `pigfarm_http_requests_success_total` | Counter | Total HTTP requests with status `< 400` |
| `pigfarm_http_requests_failed_total` | Counter | Total HTTP requests with status `>= 400` |
| `pigfarm_http_request_duration_seconds` | Histogram | HTTP request latency by method and route template |
| `pigfarm_http_requests_in_progress` | Gauge | Active in-flight HTTP requests |
| `pigfarm_model_inference_requests_total` | Counter | Inference requests by model name, version, outcome |
| `pigfarm_model_inference_duration_seconds` | Histogram | Inference latency by model name and version |
| `pigfarm_model_availability` | Gauge | `1` = verified SHA-256 & loadable; `0` = unavailable/invalid |
| `pigfarm_model_inference_errors_total` | Counter | Inference errors by model name, version, error type |
| `pigfarm_process_cpu_percent` | Gauge | Backend process CPU usage (%) |
| `pigfarm_process_memory_rss_mb` | Gauge | Backend process RSS memory (MB) |

---

## 4. Model Availability & Serving Hardening

- **Verified active models (`1.0`):** `hotpig_heat_stress` (`hotpig-xgb-v1`), `pig_detector_xgb` (`pig-det-xgb-v1`), `pig_behavior_xgb` (`pig-beh-xgb-v1`).
- **Gated farm-data models (`0.0`, `model_unavailable`):** `breeding_success_xgb`, `litter_size_xgb`, `farrowing_date_xgb`, `sequential_breeding_lstm`.
- Missing artifacts or SHA-256 mismatches return HTTP `503` cleanly without fabricating predictions or exposing tracebacks.

---

## 5. Local Verification Commands

```powershell
# Start backend locally
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

# Check health & Prometheus metrics
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod http://127.0.0.1:8000/metrics

# Run full pytest suite
.\.venv\Scripts\python.exe -m pytest -v
```
