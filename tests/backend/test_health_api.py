"""Stage 1 FastAPI backend and database health endpoint tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app


def test_root_endpoint() -> None:
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        payload = response.json()
        assert payload["health_endpoint"] == "/api/v1/health"
        assert payload["database_health_endpoint"] == "/api/v1/health/database"


def test_backend_health_endpoint() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "ok"
        assert payload["api_prefix"] == "/api/v1"


def test_database_health_endpoint() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/health/database")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "ok"
        assert payload["database_connected"] is True
        assert payload["dialect"] == "sqlite"
        assert payload["table_count"] == 23
        assert payload["migrations_table_present"] is True
        assert "pig_master" in payload["tables"]
        assert "breed_master" in payload["tables"]
        assert "biosecurity_events" in payload["tables"]
        assert "suppliers" in payload["tables"]
        assert "purchase_payments" in payload["tables"]
        assert "visitor_logs" in payload["tables"]
        assert "cleaning_tasks" in payload["tables"]
        assert "animal_movements" in payload["tables"]
