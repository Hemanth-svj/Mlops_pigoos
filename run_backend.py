"""Single-command backend launcher for VS Code, terminal, or local development.

Automatically adds pig_farm_portal/ to sys.path, initializes SQLite tables and
reference data idempotently, and starts the FastAPI Uvicorn server.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
os.chdir(PROJECT_ROOT)

import uvicorn  # noqa: E402

from database.base import SessionLocal  # noqa: E402
from database.init_db import init_db  # noqa: E402
from database.seed_data import seed_reference_data  # noqa: E402


def main() -> None:
    tables = init_db()
    with SessionLocal() as db:
        seed_result = seed_reference_data(db)

    print(f"Database ready ({len(tables)} tables). Reference seed: {seed_result}")
    print("Swagger UI: http://127.0.0.1:8000/docs")
    print("ReDoc UI:   http://127.0.0.1:8000/redoc")

    uvicorn.run(
        "backend.app.main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("UVICORN_RELOAD", "true").lower() == "true",
    )


if __name__ == "__main__":
    main()
