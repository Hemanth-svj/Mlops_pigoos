"""Stage 9 Centralized Reports, Analytics, Multi-Format Exports & Dataset Readiness tests."""

from __future__ import annotations

import io
from datetime import date, timedelta

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from tests.backend.test_stage2_apis import _auth_header, _bootstrap_users, client_and_db  # noqa: F401


def test_stage9_reports_filters_exports_readiness_and_rbac(client_and_db) -> None:
    client: TestClient
    client, _ = client_and_db
    tokens = _bootstrap_users(client)

    admin_hdr = _auth_header(tokens["admin"])
    mgr_hdr = _auth_header(tokens["farm_manager"])
    vet_hdr = _auth_header(tokens["veterinarian"])
    staff_hdr = _auth_header(tokens["staff"])

    # 1. Empty database handling
    empty_ov = client.get("/api/v1/reports/overview?preset=all_time", headers=mgr_hdr)
    assert empty_ov.status_code == 200
    assert empty_ov.json()["pig_breed"]["total_pigs"] == 0
    assert empty_ov.json()["breeding_farrowing"]["conception_rate_pct"] is None
    assert empty_ov.json()["breeding_farrowing"]["avg_litter_size"] is None

    # Seed realistic cross-module farm records
    today = date.today()
    yesterday = today - timedelta(days=1)

    breed_id = client.post(
        "/api/v1/breeds",
        headers=mgr_hdr,
        json={"breed_code": "S9-BR", "breed_name": "Stage9 Breed"},
    ).json()["id"]
    loc_id = client.post(
        "/api/v1/locations",
        headers=mgr_hdr,
        json={"location_code": "S9-PEN", "name": "Barn S9", "zone_type": "pig_housing"},
    ).json()["id"]

    sow_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={
            "pig_code": "S9-SOW-1",
            "breed_id": breed_id,
            "current_location_id": loc_id,
            "gender": "female",
            "pig_category": "sow",
            "date_of_birth": (today - timedelta(days=400)).isoformat(),
        },
    ).json()["id"]
    boar_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={
            "pig_code": "S9-BOAR-1",
            "breed_id": breed_id,
            "current_location_id": loc_id,
            "gender": "male",
            "pig_category": "boar",
        },
    ).json()["id"]

    # Breeding + Farrowing
    br_id = client.post(
        "/api/v1/breeding",
        headers=mgr_hdr,
        json={
            "sow_id": sow_id,
            "boar_id": boar_id,
            "lifecycle_stage": "pregnancy",
            "mating_date": (today - timedelta(days=115)).isoformat(),
            "pregnancy_confirmed": True,
        },
    ).json()["id"]
    client.post(
        "/api/v1/farrowing",
        headers=mgr_hdr,
        json={
            "breeding_record_id": br_id,
            "sow_id": sow_id,
            "actual_farrowing_date": yesterday.isoformat(),
            "total_born": 12,
            "born_alive": 11,
            "stillborn": 1,
            "mummified": 0,
        },
    )

    # Vaccination & Health
    client.post(
        "/api/v1/vaccinations",
        headers=vet_hdr,
        json={
            "pig_id": sow_id,
            "vaccine_name": "CSF Booster",
            "administered_date": today.isoformat(),
            "status": "completed",
        },
    )
    client.post(
        "/api/v1/health",
        headers=vet_hdr,
        json={
            "pig_id": boar_id,
            "record_date": today.isoformat(),
            "event_type": "treatment",
            "medication_name": "Vet Med S9",
            "outcome_status": "ongoing",
        },
    )

    # Purchase (partially paid)
    client.post(
        "/api/v1/purchases",
        headers=mgr_hdr,
        json={
            "purchase_date": today.isoformat(),
            "category": "feed",
            "item_name": "Stage9 Ration",
            "quantity": 10,
            "unit": "bags",
            "unit_cost": 1000,
            "payment_status": "partially_paid",
            "initial_amount_paid": 4000,
        },
    )

    # Biosecurity event
    client.post(
        "/api/v1/biosecurity/events",
        headers=mgr_hdr,
        json={
            "location_id": loc_id,
            "event_category": "sanitation",
            "severity": "low",
            "description": "Routine Barn S9 sanitization",
            "resolved": True,
        },
    )

    # 2. Overview calculations match database
    ov = client.get("/api/v1/reports/overview?preset=all_time", headers=mgr_hdr)
    assert ov.status_code == 200
    body = ov.json()
    assert body["pig_breed"]["total_pigs"] == 2
    assert body["pig_breed"]["male_count"] == 1
    assert body["pig_breed"]["female_count"] == 1
    assert body["breeding_farrowing"]["total_breeding_records"] == 1
    assert body["breeding_farrowing"]["conception_rate_pct"] == 100.0
    assert body["breeding_farrowing"]["completed_farrowings"] == 1
    assert body["breeding_farrowing"]["avg_litter_size"] == 12.0
    assert body["vaccination_health"]["completed_vaccinations"] == 1
    assert body["vaccination_health"]["active_treatment_cases"] == 1
    assert body["purchase_financial"]["restricted"] is False
    assert body["purchase_financial"]["total_expenditure"] == 10000.0
    assert body["purchase_financial"]["paid_amount"] == 4000.0
    assert body["purchase_financial"]["pending_amount"] == 6000.0
    assert body["biosecurity_movement"]["total_biosecurity_events"] == 1

    # 3. Date-range presets & module filters
    filt = client.get(
        f"/api/v1/reports/overview?preset=today&gender=female&breed_id={breed_id}",
        headers=mgr_hdr,
    )
    assert filt.status_code == 200
    assert filt.json()["pig_breed"]["total_pigs"] == 1
    assert filt.json()["pig_breed"]["female_count"] == 1

    # 4. RBAC: Staff sees restricted purchase_financial & cannot export purchases or view readiness
    staff_ov = client.get("/api/v1/reports/overview?preset=all_time", headers=staff_hdr).json()
    assert staff_ov["purchase_financial"]["restricted"] is True
    assert staff_ov["purchase_financial"]["total_expenditure"] == 0.0
    assert (
        client.get("/api/v1/reports/export?module=purchases&format=csv", headers=staff_hdr).status_code
        == 403
    )
    assert client.get("/api/v1/reports/dataset-readiness", headers=staff_hdr).status_code == 403

    # 5. CSV, Excel (.xlsx) & PDF exports produce valid non-empty files and archive entries
    csv_res = client.get(
        "/api/v1/reports/export?module=farm_summary&format=csv&preset=current_year",
        headers=admin_hdr,
    )
    assert csv_res.status_code == 200
    assert "Complete Digital Farm Summary Report" in csv_res.text
    assert "Total Registered Pigs" in csv_res.text

    xlsx_res = client.get(
        "/api/v1/reports/export?module=pigs&format=xlsx&preset=all_time",
        headers=mgr_hdr,
    )
    assert xlsx_res.status_code == 200
    wb = load_workbook(io.BytesIO(xlsx_res.content))
    ws = wb.active
    assert ws["A1"].value == "Pig Population Report"
    assert ws.max_row >= 6

    pdf_res = client.get(
        "/api/v1/reports/export?module=farm_summary&format=pdf&preset=last_30_days",
        headers=mgr_hdr,
    )
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")

    arch = client.get("/api/v1/reports/archive", headers=mgr_hdr)
    assert arch.status_code == 200
    assert len(arch.json()) >= 3

    # 6. Dataset readiness assessment honestly reports insufficient local training volume
    ready = client.get("/api/v1/reports/dataset-readiness", headers=vet_hdr)
    assert ready.status_code == 200
    r_body = ready.json()
    assert r_body["overall_training_ready"] is False
    assert len(r_body["domains"]) == 4
