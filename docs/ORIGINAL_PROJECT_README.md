# PigFarm AI — Digital Farm Management Portal for Implementing Biosecurity in Pig & Poultry Farm

A complete, integrated, responsive web application for swine farm management, biosecurity enforcement, multi-format operational reporting, AI decision-support predictions, RAG-powered agricultural chatbot assistance, and RGB computer-vision pig detection & behaviour analysis.

---

## 1. Completed Portal Modules (All 14 Navigation Views Active)

1. **Farmer Dashboard (`/dashboard`):** Live database KPIs, population/health/breeding/farrowing/vaccination/expenditure charts, critical/warning alerts, audit trail, AI readiness cards, and quick links to Media Analysis & AI Assistant.
2. **Pig Management (`/pigs`, `/pigs/:pigId`):** Unique Pig IDs, search/filters/sorting/pagination, create/edit/archive/delete workflows, individual timeline profiles, health/vaccination/breeding integration, and weight logs.
3. **Breed Management (`/breeds`, `/breeds/:breedId`):** Configurable breed catalog (`breed_master`), duplicate prevention, breed performance analytics, and lineage inspection.
4. **Breeding Management (`/breeding`):** Complete 6-stage reproductive lifecycle (`Heat -> Mating -> Pregnancy -> Farrowing -> Weaning -> Next Breeding`), pregnancy confirmation checks, and 114-day gestation baseline tracking.
5. **Farrowing Management (`/farrowing`, `/farrowing/:farrowingId`):** Litter records (`total_born`, `born_alive`, `stillborn`, `mummified`, sex split, weaning counts), breeding-record validation, and automatic sow status synchronization.
6. **Vaccination Management (`/vaccinations`):** Scheduled, completed, due-today, and overdue dose tracking with coverage analytics and validation.
7. **Health & Treatment Management (`/health`):** Clear separation of farmer clinical observations (`staff`/`farm_manager`) from veterinary diagnoses and treatments (`veterinarian`/`admin`), plus quarantine workflows.
8. **Purchase Management (`/purchases`):** Supplier registry, purchase entry across 8 categories, livestock purchase-to-pig creation transactions, invoice attachments, partial/multi-payment tracking, and expenditure charts.
9. **Biosecurity Management (`/biosecurity`):** Farm locations/zones, visitor check-in/check-out & PPE logs (with privacy masking for personal phone numbers), biosecurity incident tracking, cleaning/disinfection schedules, active quarantine control, and transactional animal movement logs.
10. **Reports & Analytics (`/reports`):** Cross-module date-preset reporting, dataset ML readiness inspection, and real-data **CSV**, **Excel (`.xlsx`)**, and **PDF** report exports.
11. **AI Prediction Centre (`/ai-predictions`):** Real DB readiness gating for Models A/B/C/D (refusing fabricated metrics when DB records are below threshold), `114-day` biological farrowing estimation + DB comparison, and live `XGBClassifier` behavioural heat-stress inference trained on INRAE HotPig (`Zenodo 17090997`).
12. **Image & Video Analysis (`/vision`):** Mobile RGB photo & non-blocking background video analysis (`DS-UFMG-BEH`), lighting/blur checks, bounding-box/behavior overlay exports, pig counting, centroid tracking, and explicit RGB camera medical disclaimers.
13. **AI Farming Assistant (`/chatbot`):** Authenticated RAG chatbot backed by 7 verified institutional agricultural/veterinary documents + live role-scoped database queries + strict veterinary non-prescription/non-diagnostic safety filters + configurable external LLM support (`gemini`, `openai`, `ollama`, or offline `grounded_rag`).
14. **Settings & Administration (`/settings`):** Admin-only user account creation, RBAC role assignment (`admin`, `farm_manager`, `veterinarian`, `staff`), account activation/deactivation, live database/AI/CV subsystem diagnostics, and audit logs.

---

## 2. Technology Stack

- **Frontend:** React 18, Vite 5 (`@rollup/wasm-node`), Tailwind CSS 3, React Router, Axios, Recharts, Lucide React
- **Backend:** Python `3.12.10`, FastAPI, Uvicorn, Pydantic v2, PyJWT, bcrypt, OpenPyXL, ReportLab
- **Database:** SQLite (`database/farm_portal.db`, PostgreSQL-ready via `DATABASE_URL`) + SQLAlchemy 2.0 + Alembic migrations
- **AI / ML & Computer Vision:** Pandas, NumPy, Scikit-learn (`1.6.1`), XGBoost (`2.1.4`), Joblib, OpenCV (`5.1.0`), ONNX Runtime (`1.32.0`)

---

## 3. Exact Setup & Local Execution Instructions (Windows / VS Code)

### Step 1: Configure `.env`
From `pig_farm_portal/`:
```powershell
Copy-Item .env.example .env
```
Edit `.env` to set a strong `SECRET_KEY` (and optional `LLM_PROVIDER` / `LLM_API_KEY` if connecting Gemini, OpenAI, or Ollama; leave blank to use offline `grounded_rag` mode). Never commit `.env`.

### Step 2: Backend Environment & Database Migrations
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m database.seed_data
```

### Step 3: Frontend Dependencies
```powershell
cd frontend
npm install
cd ..
```

### Step 4: Start the Complete Application Locally
Open two terminals inside `pig_farm_portal/`:

**Terminal 1 — FastAPI Backend (`http://127.0.0.1:8000`):**
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```
- Swagger API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/v1/health` (and `/api/v1/health/database`)

**Terminal 2 — React + Vite Frontend (`http://127.0.0.1:5173`):**
```powershell
cd frontend
npm run dev
```
Open `http://127.0.0.1:5173/` in your browser. On first launch with an empty database, the login screen offers the **Initial Administrator Setup** form to bootstrap your first admin account cleanly (no hardcoded passwords).

---

## 4. Reproducible Verification & Training Commands

```powershell
# Run full automated test suite (Backend, Database, Datasets, Chatbot, ML, CV, E2E)
.\.venv\Scripts\python.exe -m pytest -v

# Re-verify frontend production bundle
cd frontend
npm run build
```

For dataset audit, ML model training, and CV architecture documentation, see `documentation/` and `datasets/README.md`:
- `documentation/system_architecture.md`
- `documentation/chatbot_architecture.md`
- `documentation/ml_models_report.md`
- `documentation/computer_vision_report.md`
- `datasets/reports/dataset_inventory.md`, `dataset_quality_report.md`, `dataset_license_report.md`, `dataset_readiness_report.md`
