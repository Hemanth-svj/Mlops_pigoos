"""Builds a unified Jupyter/Google Colab notebook containing all Stage 2
backend, database, migration, test, and frontend files in one file.

When opened in VS Code inside pig_farm_portal/, it uses the workspace files directly.
When uploaded standalone to Google Colab, Cell 2 materializes all modular
backend/, database/, frontend/, and tests/ files into /content/pig_farm_portal/.
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SOURCE_FILES = [
    ".env.example",
    ".gitignore",
    "alembic.ini",
    "run_backend.py",
    "backend/__init__.py",
    "backend/requirements.txt",
    "backend/app/__init__.py",
    "backend/app/dependencies.py",
    "backend/app/main.py",
    "backend/app/core/__init__.py",
    "backend/app/core/config.py",
    "backend/app/core/permissions.py",
    "backend/app/core/security.py",
    "backend/app/routers/__init__.py",
    "backend/app/routers/audit.py",
    "backend/app/routers/auth.py",
    "backend/app/routers/biosecurity.py",
    "backend/app/routers/breeding.py",
    "backend/app/routers/breeds.py",
    "backend/app/routers/dashboard.py",
    "backend/app/routers/farrowing.py",
    "backend/app/routers/health.py",
    "backend/app/routers/pigs.py",
    "backend/app/routers/purchases.py",
    "backend/app/routers/reports.py",
    "backend/app/routers/suppliers.py",
    "backend/app/routers/vaccinations.py",
    "backend/app/schemas/__init__.py",
    "backend/app/schemas/auth.py",
    "backend/app/schemas/biosecurity.py",
    "backend/app/schemas/breed.py",
    "backend/app/schemas/breeding.py",
    "backend/app/schemas/common.py",
    "backend/app/schemas/dashboard.py",
    "backend/app/schemas/farrowing.py",
    "backend/app/schemas/health_record.py",
    "backend/app/schemas/pig.py",
    "backend/app/schemas/purchase.py",
    "backend/app/schemas/reports.py",
    "backend/app/schemas/supplier.py",
    "backend/app/schemas/vaccination.py",
    "backend/app/services/__init__.py",
    "backend/app/services/audit_service.py",
    "database/__init__.py",
    "database/base.py",
    "database/init_db.py",
    "database/seed_data.py",
    "database/models/__init__.py",
    "database/models/ai_vision_chat.py",
    "database/models/auth_audit.py",
    "database/models/core.py",
    "database/models/health_biosecurity.py",
    "database/migrations/env.py",
    "database/migrations/script.py.mako",
    "database/migrations/versions/0d292045e11c_initial_stage1_schema.py",
    "database/migrations/versions/ae8e0cdb5e9d_stage5_farrowing_sex_counts_and_audit.py",
    "database/migrations/versions/6c8aa6370d27_stage6_vaccination_and_health_treatment_.py",
    "database/migrations/versions/61fceb395cdc_stage7_suppliers_purchase_payments_and_.py",
    "database/migrations/versions/a5104a3d93ee_stage8_biosecurity_visitors_cleaning_.py",
    "frontend/.env.example",
    "frontend/index.html",
    "frontend/package.json",
    "frontend/postcss.config.js",
    "frontend/tailwind.config.js",
    "frontend/vite.config.js",
    "frontend/src/App.jsx",
    "frontend/src/index.css",
    "frontend/src/main.jsx",
    "frontend/src/api/authService.js",
    "frontend/src/api/biosecurityService.js",
    "frontend/src/api/breedService.js",
    "frontend/src/api/breedingService.js",
    "frontend/src/api/client.js",
    "frontend/src/api/dashboardService.js",
    "frontend/src/api/farrowingService.js",
    "frontend/src/api/healthService.js",
    "frontend/src/api/locationService.js",
    "frontend/src/api/pigService.js",
    "frontend/src/api/purchaseService.js",
    "frontend/src/api/reportsService.js",
    "frontend/src/api/supplierService.js",
    "frontend/src/api/vaccinationService.js",
    "frontend/src/config/navigation.js",
    "frontend/src/context/AuthContext.jsx",
    "frontend/src/utils/formatters.js",
    "frontend/src/components/auth/ProtectedRoute.jsx",
    "frontend/src/components/biosecurity/BiosecurityEventModal.jsx",
    "frontend/src/components/biosecurity/CleaningTaskModal.jsx",
    "frontend/src/components/biosecurity/LocationFormModal.jsx",
    "frontend/src/components/biosecurity/MovementFormModal.jsx",
    "frontend/src/components/biosecurity/QuarantineStartModal.jsx",
    "frontend/src/components/biosecurity/VisitorFormModal.jsx",
    "frontend/src/components/breeds/BreedFormModal.jsx",
    "frontend/src/components/breeding/BreedingFormModal.jsx",
    "frontend/src/components/breeding/BreedingLifecycleModal.jsx",
    "frontend/src/components/common/ChartCard.jsx",
    "frontend/src/components/common/ConfirmDialog.jsx",
    "frontend/src/components/common/DataTable.jsx",
    "frontend/src/components/common/EmptyState.jsx",
    "frontend/src/components/common/ErrorMessage.jsx",
    "frontend/src/components/common/LoadingSpinner.jsx",
    "frontend/src/components/common/Modal.jsx",
    "frontend/src/components/common/StatCard.jsx",
    "frontend/src/components/common/StatusBadge.jsx",
    "frontend/src/components/common/ToastBanner.jsx",
    "frontend/src/components/farrowing/FarrowingFormModal.jsx",
    "frontend/src/components/health/HealthObservationModal.jsx",
    "frontend/src/components/health/QuarantineReleaseModal.jsx",
    "frontend/src/components/health/TreatmentFormModal.jsx",
    "frontend/src/components/layout/AppLayout.jsx",
    "frontend/src/components/layout/NotificationPanel.jsx",
    "frontend/src/components/layout/Sidebar.jsx",
    "frontend/src/components/layout/Topbar.jsx",
    "frontend/src/components/pigs/PigFormModal.jsx",
    "frontend/src/components/purchases/PaymentModal.jsx",
    "frontend/src/components/purchases/PurchaseFormModal.jsx",
    "frontend/src/components/purchases/SupplierFormModal.jsx",
    "frontend/src/components/vaccinations/VaccinationCompleteModal.jsx",
    "frontend/src/components/vaccinations/VaccinationFormModal.jsx",
    "frontend/src/pages/AccessDeniedPage.jsx",
    "frontend/src/pages/BiosecurityManagementPage.jsx",
    "frontend/src/pages/BreedDetailPage.jsx",
    "frontend/src/pages/BreedManagementPage.jsx",
    "frontend/src/pages/BreedingManagementPage.jsx",
    "frontend/src/pages/DashboardPage.jsx",
    "frontend/src/pages/FarrowingDetailPage.jsx",
    "frontend/src/pages/FarrowingManagementPage.jsx",
    "frontend/src/pages/HealthManagementPage.jsx",
    "frontend/src/pages/LoginPage.jsx",
    "frontend/src/pages/ModulePlaceholderPage.jsx",
    "frontend/src/pages/PigDetailPage.jsx",
    "frontend/src/pages/PigManagementPage.jsx",
    "frontend/src/pages/PurchaseManagementPage.jsx",
    "frontend/src/pages/ReportsAnalyticsPage.jsx",
    "frontend/src/pages/VaccinationManagementPage.jsx",
    "tests/backend/test_health_api.py",
    "tests/backend/test_stage2_apis.py",
    "tests/backend/test_stage3_dashboard.py",
    "tests/backend/test_stage4_pig_breed.py",
    "tests/backend/test_stage5_breeding_farrowing.py",
    "tests/backend/test_stage6_vaccination_health.py",
    "tests/backend/test_stage7_purchases.py",
    "tests/backend/test_stage8_biosecurity.py",
    "tests/backend/test_stage9_reports.py",
    "tests/database/test_models_and_constraints.py",
]


def _to_lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def build_notebook() -> dict:
    embedded_map = {
        rel_path: (PROJECT_ROOT / rel_path).read_text(encoding="utf-8")
        for rel_path in SOURCE_FILES
    }
    embedded_json = json.dumps(embedded_map, ensure_ascii=False, indent=2)

    cell_intro = {
        "cell_type": "markdown",
        "metadata": {},
        "source": _to_lines(
            "# Digital Farm Management Portal — Complete Stage 2 Backend + Frontend Shell (VS Code & Google Colab)\n\n"
            "This single notebook file embeds **all Stage 2 modular Backend (`backend/`, `database/`, `tests/`, `run_backend.py`) AND Frontend (`frontend/`) source files**.\n\n"
            "- **In VS Code:** Uses your existing `pig_farm_portal/` workspace files directly.\n"
            "- **In Google Colab:** Automatically materializes the complete modular folder tree in `/content/pig_farm_portal/`, installs Python dependencies, initializes the 18-table SQLite database, launches FastAPI, runs `pytest`, and exposes Swagger `/docs` via Colab's port proxy.\n"
        ),
    }

    cell_install = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _to_lines(
            "# Step 1: Check Python environment and install backend dependencies if missing\n"
            "import importlib.util\n"
            "import subprocess\n"
            "import sys\n\n"
            "print('Python:', sys.version)\n"
            "IN_COLAB = 'google.colab' in sys.modules\n"
            "print('Running in Google Colab:', IN_COLAB)\n\n"
            "required = {\n"
            "    'fastapi': 'fastapi>=0.115.0,<1.0.0',\n"
            "    'uvicorn': 'uvicorn[standard]>=0.32.0,<1.0.0',\n"
            "    'sqlalchemy': 'sqlalchemy>=2.0.36,<2.1.0',\n"
            "    'alembic': 'alembic>=1.14.0,<2.0.0',\n"
            "    'pydantic': 'pydantic>=2.9.0,<3.0.0',\n"
            "    'pydantic_settings': 'pydantic-settings>=2.6.0,<3.0.0',\n"
            "    'dotenv': 'python-dotenv>=1.0.1,<2.0.0',\n"
            "    'jwt': 'PyJWT>=2.9.0,<3.0.0',\n"
            "    'bcrypt': 'bcrypt>=4.2.0,<5.0.0',\n"
            "    'httpx': 'httpx>=0.27.0,<1.0.0',\n"
            "    'pytest': 'pytest>=8.3.0,<9.0.0',\n"
            "}\n"
            "missing = [pkg for mod, pkg in required.items() if importlib.util.find_spec(mod) is None]\n"
            "if missing:\n"
            "    print('Installing missing packages:', missing)\n"
            "    subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', *missing])\n"
            "else:\n"
            "    print('All required backend packages are already installed.')\n"
        ),
    }

    cell_materialize = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _to_lines(
            "# Step 2: Locate existing workspace or materialize ALL backend, database, test, and frontend files\n"
            "import json\n"
            "import os\n"
            "import sys\n"
            "from pathlib import Path\n\n"
            "EMBEDDED_FILES = json.loads(" + repr(embedded_json) + ")\n\n"
            "cwd = Path.cwd().resolve()\n"
            "if (cwd / 'backend' / 'app' / 'main.py').exists() and (cwd / 'frontend' / 'src' / 'App.jsx').exists():\n"
            "    PROJECT_ROOT = cwd\n"
            "    print('Using existing workspace at:', PROJECT_ROOT)\n"
            "elif (cwd / 'pig_farm_portal' / 'backend' / 'app' / 'main.py').exists():\n"
            "    PROJECT_ROOT = (cwd / 'pig_farm_portal').resolve()\n"
            "    print('Using existing pig_farm_portal workspace at:', PROJECT_ROOT)\n"
            "else:\n"
            "    base_dir = Path('/content/pig_farm_portal') if 'google.colab' in sys.modules else (cwd / 'pig_farm_portal')\n"
            "    PROJECT_ROOT = base_dir.resolve()\n"
            "    for rel_path, content in EMBEDDED_FILES.items():\n"
            "        target = PROJECT_ROOT / rel_path\n"
            "        target.parent.mkdir(parents=True, exist_ok=True)\n"
            "        if not target.exists():\n"
            "            target.write_text(content, encoding='utf-8')\n"
            "    print(f'Materialized {len(EMBEDDED_FILES)} backend & frontend files at:', PROJECT_ROOT)\n\n"
            "os.chdir(PROJECT_ROOT)\n"
            "if str(PROJECT_ROOT) not in sys.path:\n"
            "    sys.path.insert(0, str(PROJECT_ROOT))\n"
        ),
    }

    cell_init_db = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _to_lines(
            "# Step 3: Run Alembic migrations (18 tables + alembic_version) and seed reference data\n"
            "from pathlib import Path\n"
            "from alembic import command\n"
            "from alembic.config import Config\n"
            "from database.base import SessionLocal\n"
            "from database.init_db import init_db\n"
            "from database.seed_data import seed_reference_data\n\n"
            "db_path = Path(PROJECT_ROOT) / 'database' / 'farm_portal.db'\n"
            "if not db_path.exists():\n"
            "    alembic_cfg = Config(str(Path(PROJECT_ROOT) / 'alembic.ini'))\n"
            "    command.upgrade(alembic_cfg, 'head')\n"
            "tables = init_db()\n"
            "with SessionLocal() as db:\n"
            "    seed_info = seed_reference_data(db)\n\n"
            "print(f'Verified {len(tables)} tables:', tables)\n"
            "print('Reference seed:', seed_info)\n"
        ),
    }

    cell_start_server = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _to_lines(
            "# Step 4: Start FastAPI backend server cleanly in a background thread\n"
            "import threading\n"
            "import time\n"
            "import urllib.request\n"
            "import uvicorn\n\n"
            "from backend.app.main import app\n\n"
            "PORT = 8000\n"
            "config = uvicorn.Config(app, host='127.0.0.1', port=PORT, log_level='warning')\n"
            "server = uvicorn.Server(config)\n"
            "thread = threading.Thread(target=server.run, daemon=True)\n"
            "thread.start()\n\n"
            "for _ in range(30):\n"
            "    try:\n"
            "        with urllib.request.urlopen(f'http://127.0.0.1:{PORT}/api/v1/health', timeout=2) as resp:\n"
            "            if resp.status == 200:\n"
            "                break\n"
            "    except Exception:\n"
            "        time.sleep(0.25)\n\n"
            "print(f'Backend running on http://127.0.0.1:{PORT}')\n"
            "print(f'Swagger UI: http://127.0.0.1:{PORT}/docs')\n"
            "print(f'ReDoc UI:   http://127.0.0.1:{PORT}/redoc')\n\n"
            "if 'google.colab' in sys.modules:\n"
            "    from google.colab import output\n"
            "    proxy_url = output.eval_js(f'google.colab.kernel.proxyPort({PORT})')\n"
            "    print('Google Colab Swagger URL:', proxy_url.rstrip('/') + '/docs')\n"
            "    output.serve_kernel_port_as_window(PORT, path='/docs')\n"
        ),
    }

    cell_smoke_test = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _to_lines(
            "# Step 5: Verify live endpoints AND run automated pytest suite\n"
            "import json\n"
            "import subprocess\n"
            "import sys\n"
            "import urllib.request\n\n"
            "for endpoint in ['/api/v1/health', '/api/v1/health/database', '/openapi.json']:\n"
            "    with urllib.request.urlopen(f'http://127.0.0.1:{PORT}{endpoint}', timeout=5) as r:\n"
            "        payload = json.loads(r.read().decode('utf-8'))\n"
            "        if endpoint == '/openapi.json':\n"
            "            print(endpoint, '-> HTTP', r.status, '| Endpoints:', len(payload['paths']))\n"
            "        else:\n"
            "            print(endpoint, '-> HTTP', r.status, '|', payload)\n\n"
            "print('\\nRunning Stage 1 & Stage 2 pytest suite...')\n"
            "res = subprocess.run([sys.executable, '-m', 'pytest', '-v'], capture_output=False)\n"
            "assert res.returncode == 0, f'pytest exited with code {res.returncode}'\n"
        ),
    }

    cell_frontend = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _to_lines(
            "# Step 6 (Optional): Build & check React + Vite + Tailwind CSS frontend when Node.js/npm is available\n"
            "import shutil\n"
            "import subprocess\n"
            "from pathlib import Path\n\n"
            "npm_bin = shutil.which('npm') or shutil.which('npm.cmd')\n"
            "if npm_bin:\n"
            "    fe_dir = Path(PROJECT_ROOT) / 'frontend'\n"
            "    print('Found npm at:', npm_bin)\n"
            "    if not (fe_dir / 'node_modules').exists():\n"
            "        subprocess.check_call([npm_bin, 'install'], cwd=fe_dir)\n"
            "    subprocess.check_call([npm_bin, 'run', 'build'], cwd=fe_dir)\n"
            "    print('Frontend production build succeeded. Run `npm run dev` inside frontend/ to launch UI.')\n"
            "else:\n"
            "    print('Node.js/npm not detected in this runtime (expected on standard Colab CPU runtime). Frontend files are saved in:', Path(PROJECT_ROOT) / 'frontend')\n"
        ),
    }

    return {
        "cells": [
            cell_intro,
            cell_install,
            cell_materialize,
            cell_init_db,
            cell_start_server,
            cell_smoke_test,
            cell_frontend,
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": "3.12",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


if __name__ == "__main__":
    nb = build_notebook()
    out_path = PROJECT_ROOT / "Pig_Farm_Portal_Backend_Colab.ipynb"
    out_path.write_text(json.dumps(nb, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Generated unified notebook with {len(SOURCE_FILES)} files: {out_path} ({out_path.stat().st_size} bytes)")
