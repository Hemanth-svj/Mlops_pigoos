"""Stage 4 backend tests for Pig age/sort filters, Breed summary, and Dashboard KPIs."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient

from tests.backend.test_stage2_apis import _auth_header, _bootstrap_users, client_and_db  # noqa: F401


def test_pig_age_filters_sorting_and_breed_summary(client_and_db) -> None:
    client: TestClient
    client, _ = client_and_db
    tokens = _bootstrap_users(client)
    mgr = _auth_header(tokens["farm_manager"])

    b1 = client.post(
        "/api/v1/breeds",
        headers=mgr,
        json={"breed_code": "S4-B1", "breed_name": "Stage4 Breed 1"},
    ).json()["id"]
    b2 = client.post(
        "/api/v1/breeds",
        headers=mgr,
        json={"breed_code": "S4-B2", "breed_name": "Stage4 Breed 2", "is_active": False},
    ).json()["id"]

    # Piglet (~2 months old) and Sow (~14 months old)
    piglet = client.post(
        "/api/v1/pigs",
        headers=mgr,
        json={
            "pig_code": "S4-P01",
            "breed_id": b1,
            "gender": "male",
            "pig_category": "piglet",
            "date_of_birth": (date.today() - timedelta(days=60)).isoformat(),
            "current_weight_kg": 18.5,
            "health_status": "healthy",
        },
    )
    assert piglet.status_code == 201

    sow = client.post(
        "/api/v1/pigs",
        headers=mgr,
        json={
            "pig_code": "S4-P02",
            "breed_id": b1,
            "gender": "female",
            "pig_category": "sow",
            "date_of_birth": (date.today() - timedelta(days=430)).isoformat(),
            "current_weight_kg": 160.0,
            "health_status": "under_observation",
        },
    )
    assert sow.status_code == 201

    # Age filter: min_age_months=12 -> only S4-P02
    older = client.get("/api/v1/pigs?min_age_months=12", headers=mgr)
    assert older.status_code == 200
    assert older.json()["total"] == 1
    assert older.json()["items"][0]["pig_code"] == "S4-P02"

    # Sort by current_weight_kg asc -> S4-P01 first
    sorted_res = client.get("/api/v1/pigs?sort_by=current_weight_kg&sort_order=asc", headers=mgr)
    assert sorted_res.status_code == 200
    assert sorted_res.json()["items"][0]["pig_code"] == "S4-P01"

    # Breed summary endpoint returns gender & health distribution
    summary = client.get(f"/api/v1/breeds/{b1}/summary", headers=mgr)
    assert summary.status_code == 200
    sdata = summary.json()
    assert sdata["total_pigs"] == 2
    assert sdata["male_count"] == 1
    assert sdata["female_count"] == 1
    assert sdata["health_status_distribution"] == {"healthy": 1, "under_observation": 1}

    # Dashboard KPIs include male_pigs, female_pigs, active_breeds
    dash = client.get("/api/v1/dashboard/summary", headers=mgr)
    assert dash.status_code == 200
    kpis = dash.json()["kpis"]
    assert kpis["total_pigs"] == 2
    assert kpis["male_pigs"] == 1
    assert kpis["female_pigs"] == 1
    assert kpis["active_breeds"] == 1  # b2 has is_active=False
    assert b2 > 0
