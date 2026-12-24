# System Architecture, Database Schema, API & Final Delivery Reference

## 1. End-to-End Architecture

```text
+-------------------------------------------------------------------+
| React 18 + Vite 5 + Tailwind CSS + Recharts SPA (:5173)           |
|  - AuthContext + ProtectedRoute + Topbar Global Search            |
|  - 14 Modules: Dashboard, Pigs, Breeds, Breeding, Farrowing,      |
|    Vaccinations, Health, Purchases, Biosecurity, Reports,           |
|    AI Predictions, Image/Video CV, AI Chatbot, Admin Settings     |
+---------------------------------+---------------------------------+
                                  | Axios + JWT Bearer (/api/v1/*)
                                  v
+-------------------------------------------------------------------+
| FastAPI Application (backend/app/main.py, :8000)                  |
|  - RBAC Dependencies: admin, farm_manager, veterinarian, staff    |
|  - CRUD & Analytics Routers + Streaming CSV/XLSX/PDF Exports      |
|  - BackgroundTasks non-blocking Video CV Queue                    |
+--------+-------------------------+-----------------------+--------+
         |                         |                       |
         v                         v                       v
+-----------------+     +--------------------+    +-----------------+
| SQLite / SQLA   |     | AI Engine          |    | Computer Vision |
| 23 Relational   |     | - RAG Chatbot      |    | - CV Detector   |
| Tables + Alembic|     | - HotPig XGBoost   |    | - 7-Class Video |
| (PG-ready URL)  |     | - Reproductive ML  |    |   Behaviour     |
+-----------------+     +--------------------+    +-----------------+
```

---

## 2. Database Schema & Migrations (`database/`, `alembic/`)

- **Migration Status:** Alembic head revision `a5104a3d93ee` (`alembic check` confirmed clean synchronization with zero pending schema changes).
- **Tables (`23` operational/supporting + `alembic_version`):**
  1. `users`, `audit_logs`
  2. `breed_master`, `farm_locations`, `pig_master`, `pig_weight_logs`
  3. `breeding_records`, `farrowing_records`
  4. `vaccination_records`, `health_treatment_records`
  5. `suppliers`, `purchase_records`, `purchase_payments`
  6. `biosecurity_events`, `cleaning_tasks`, `visitor_logs`, `animal_movements`
  7. `reports_archive`
  8. `ai_predictions`, `ml_model_runs`
  9. `vision_analyses`
  10. `chat_sessions`, `chat_messages`

---

## 3. REST API Surface (`/api/v1`)

| Prefix | Router File | Key Capabilities |
| --- | --- | --- |
| `/system` | `routers/health.py` | Service health & DB connectivity/table diagnostics |
| `/auth` | `routers/auth.py` | Bootstrap status, restricted registration, login JWT, `/me`, logout revocation, admin user/role/status management |
| `/pigs` | `routers/pigs.py` | CRUD, age/breed/gender/health/location filtering, pagination, weight logs, full pig history |
| `/breeds` | `routers/breeds.py` | Configurable catalog CRUD, reference-safe deletion, live breed performance |
| `/breeding` | `routers/breeding.py` | Lifecycle management, stage transitions, 114-day estimated farrowing dates |
| `/farrowing` | `routers/farrowing.py` | Litter count validation, sow/breeding linking, weaning tracking |
| `/vaccinations` | `routers/vaccinations.py` | Schedules, completion updates, due-today/upcoming/overdue reminder summaries |
| `/health` | `routers/health.py` | Observation vs veterinary diagnosis/treatment RBAC, quarantine management |
| `/suppliers`, `/purchases` | `routers/suppliers.py`, `purchases.py` | Suppliers, server-calculated totals, livestock-to-pig creation, invoice uploads, multi-payment balances |
| `/locations`, `/biosecurity` | `routers/biosecurity.py` | Farm zones, visitor entry/exit, cleaning tasks, incidents, quarantine, transactional movements |
| `/dashboard`, `/reports` | `routers/dashboard.py`, `reports.py` | Live KPIs, date presets, CSV/XLSX/PDF exports, dataset ML readiness |
| `/chatbot` | `routers/chatbot.py` | RAG Q&A, RBAC DB tools, non-diagnostic guardrails, session CRUD |
| `/predictions` | `routers/predictions.py` | Readiness audit, reproductive forecast gates, 114d gestation check, HotPig XGBoost inference |
| `/vision` | `routers/vision.py` | Authenticated image/video uploads, async video processing, annotated JPEG/MP4 serving |
| `/audit-logs` | `routers/audit.py` | Paginated security and operational audit trail (`admin` / `farm_manager`) |

---

## 4. Security Controls Implemented

- Passwords hashed with `bcrypt`; JWT Bearer tokens signed with env `SECRET_KEY` and revocation support on logout.
- Strict backend RBAC across all endpoints (`admin`, `farm_manager`, `veterinarian`, `staff`).
- Server-side upload extension + size validation (`MAX_IMAGE_SIZE_MB`, `MAX_VIDEO_SIZE_MB`).
- `.env` and `datasets/{raw,processed,splits}` and runtime SQLite DB/uploads excluded in `.gitignore`.

---

## 5. Known Limitations & Future Enhancements

1. **Production SK Farm Data Accumulation:** Reproductive XGBoost/LSTM training awaits `>= 200` historical breeding cycles and `>= 150` farrowing records in `farm_portal.db`.
2. **External LLM Key Optionality:** Without `LLM_PROVIDER`/`LLM_API_KEY` in `.env`, the chatbot runs offline in grounded TF-IDF RAG mode rather than external generative paraphrasing.
3. **Host WDAC & GPU YOLOv8 Upgrade:** Local PyTorch C++ DLLs are blocked by Windows WDAC on this machine; running `computer_vision/training/train_yolov8_ufmg.py` on Colab/Linux exports `pig_detector_yolov8.onnx` for drop-in ONNX inference upgrade.
4. **Calibrated Visual Weight:** Disabled until full `PIGRGB-Weight` (`archive.org/details/pigrgb-weight`) or farm scale-paired overhead photos are trained.
