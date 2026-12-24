"""Stage 3 Dashboard summary endpoint and bootstrap status tests."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient

from tests.backend.test_stage2_apis import _auth_header, _bootstrap_users, client_and_db  # noqa: F401


def test_bootstrap_status_and_empty_dashboard_summary(client_and_db) -> None:
    client: TestClient
    client, _ = client_and_db

    # Empty DB reports has_users = False
    status_before = client.get("/api/v1/auth/bootstrap-status")
    assert status_before.status_code == 200
    assert status_before.json() == {"has_users": False}

    # Unauthenticated dashboard access is rejected
    assert client.get("/api/v1/dashboard/summary").status_code == 401

    tokens = _bootstrap_users(client)
    status_after = client.get("/api/v1/auth/bootstrap-status")
    assert status_after.status_code == 200
    assert status_after.json() == {"has_users": True}

    # Empty farm DB returns 0 KPIs and empty chart lists (never fake values)
    res = client.get("/api/v1/dashboard/summary", headers=_auth_header(tokens["staff"]))
    assert res.status_code == 200
    data = res.json()
    assert data["kpis"]["total_pigs"] == 0
    assert data["kpis"]["healthy_pigs"] == 0
    assert data["kpis"]["biosecurity_alerts"] == 0
    assert data["charts"]["population_by_breed"] == []
    assert data["charts"]["monthly_farrowing_trends"] == []
    assert data["alerts"] == []
    assert len(data["recent_activities"]) >= 1  # login/register audit events


def test_dashboard_summary_reflects_live_records(client_and_db) -> None:
    client, _ = client_and_db
    tokens = _bootstrap_users(client)
    mgr = _auth_header(tokens["farm_manager"])
    vet = _auth_header(tokens["veterinarian"])

    breed_id = client.post(
        "/api/v1/breeds", headers=mgr, json={"breed_code": "D-BR", "breed_name": "Dash Breed"}
    ).json()["id"]
    sow_id = client.post(
        "/api/v1/pigs",
        headers=mgr,
        json={"pig_code": "D-SOW-1", "breed_id": breed_id, "gender": "female", "health_status": "healthy"},
    ).json()["id"]
    sick_id = client.post(
        "/api/v1/pigs",
        headers=mgr,
        json={"pig_code": "D-PIG-2", "breed_id": breed_id, "gender": "male", "health_status": "sick"},
    ).json()["id"]

    # Overdue vaccination + upcoming farrowing + unresolved biosecurity
    client.post(
        "/api/v1/vaccinations",
        headers=vet,
        json={
            "pig_id": sow_id,
            "vaccine_name": "CSF",
            "scheduled_date": (date.today() - timedelta(days=2)).isoformat(),
            "status": "scheduled",
        },
    )
    client.post(
        "/api/v1/breeding",
        headers=mgr,
        json={
            "sow_id": sow_id,
            "lifecycle_stage": "pregnancy",
            "mating_date": (date.today() - timedelta(days=108)).isoformat(),
            "pregnancy_confirmed": True,
            "expected_farrowing_date": (date.today() + timedelta(days=6)).isoformat(),
        },
    )
    client.post(
        "/api/v1/biosecurity/events",
        headers=mgr,
        json={
            "pig_id": sick_id,
            "event_category": "breach_incident",
            "severity": "high",
            "compliance_passed": False,
            "description": "Gate sanitation log missed",
        },
    )
    client.post(
        "/api/v1/purchases",
        headers=mgr,
        json={
            "purchase_date": date.today().isoformat(),
            "category": "feed",
            "item_name": "Sow Ration",
            "quantity": 50,
            "unit": "kg",
            "unit_cost": 30,
        },
    )

    summary = client.get("/api/v1/dashboard/summary", headers=mgr)
    assert summary.status_code == 200
    body = summary.json()
    assert body["kpis"]["total_pigs"] == 2
    assert body["kpis"]["healthy_pigs"] == 1
    assert body["kpis"]["sick_pigs"] == 1
    assert body["kpis"]["pregnant_sows"] == 1
    assert body["kpis"]["upcoming_farrowing"] == 1
    assert body["kpis"]["vaccinations_due"] == 1
    assert body["kpis"]["biosecurity_alerts"] == 1
    assert len(body["charts"]["population_by_breed"]) == 1
    assert len(body["charts"]["purchase_expenditure"]) == 1
    assert any(a["level"] == "critical" for a in body["alerts"])
