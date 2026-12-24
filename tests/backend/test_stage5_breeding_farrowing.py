"""Stage 5 backend tests for Breeding summary/search/RBAC, Farrowing sex counts/details, and Dashboard KPIs."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient

from tests.backend.test_stage2_apis import _auth_header, _bootstrap_users, client_and_db  # noqa: F401


def test_stage5_breeding_farrowing_and_rbac_integration(client_and_db) -> None:
    client: TestClient
    client, _ = client_and_db
    tokens = _bootstrap_users(client)
    mgr = _auth_header(tokens["farm_manager"])
    vet = _auth_header(tokens["veterinarian"])
    staff = _auth_header(tokens["staff"])

    # Empty summaries
    b_sum = client.get("/api/v1/breeding/summary", headers=staff)
    assert b_sum.status_code == 200
    assert b_sum.json()["total_breeding_records"] == 0

    f_sum = client.get("/api/v1/farrowing/summary", headers=staff)
    assert f_sum.status_code == 200
    assert f_sum.json()["total_farrowing_records"] == 0
    assert f_sum.json()["avg_litter_size"] is None

    breed_id = client.post(
        "/api/v1/breeds",
        headers=mgr,
        json={"breed_code": "S5-BR", "breed_name": "Stage 5 Breed", "avg_gestation_days": 114},
    ).json()["id"]
    sow_id = client.post(
        "/api/v1/pigs",
        headers=mgr,
        json={"pig_code": "S5-SOW-1", "breed_id": breed_id, "gender": "female", "pig_category": "sow"},
    ).json()["id"]
    boar_id = client.post(
        "/api/v1/pigs",
        headers=mgr,
        json={"pig_code": "S5-BOAR-1", "breed_id": breed_id, "gender": "male", "pig_category": "boar"},
    ).json()["id"]

    # Reject invalid gender selections
    assert (
        client.post(
            "/api/v1/breeding",
            headers=mgr,
            json={"sow_id": boar_id, "boar_id": sow_id},
        ).status_code
        == 422
    )

    # Staff & Vet cannot create breeding records
    assert (
        client.post("/api/v1/breeding", headers=staff, json={"sow_id": sow_id}).status_code
        == 403
    )
    assert (
        client.post("/api/v1/breeding", headers=vet, json={"sow_id": sow_id}).status_code
        == 403
    )

    heat_date = date.today() - timedelta(days=120)
    mating_date = date.today() - timedelta(days=119)
    preg_date = date.today() - timedelta(days=95)
    farrow_date = date.today() - timedelta(days=4)

    br = client.post(
        "/api/v1/breeding",
        headers=mgr,
        json={
            "sow_id": sow_id,
            "boar_id": boar_id,
            "lifecycle_stage": "heat",
            "heat_detected_date": heat_date.isoformat(),
        },
    )
    assert br.status_code == 201
    br_id = br.json()["id"]

    # Duplicate active cycle for same sow rejected (409)
    dup_br = client.post("/api/v1/breeding", headers=mgr, json={"sow_id": sow_id})
    assert dup_br.status_code == 409

    # Vet cannot advance heat -> mating (403)
    assert (
        client.patch(
            f"/api/v1/breeding/{br_id}/stage",
            headers=vet,
            json={"target_stage": "mating", "mating_date": mating_date.isoformat()},
        ).status_code
        == 403
    )

    # Farm manager advances heat -> mating (pregnancy remains None, not auto-pregnant!)
    mated = client.patch(
        f"/api/v1/breeding/{br_id}/stage",
        headers=mgr,
        json={"target_stage": "mating", "mating_date": mating_date.isoformat()},
    )
    assert mated.status_code == 200
    assert mated.json()["pregnancy_confirmed"] is None
    assert mated.json()["expected_farrowing_date"] == (mating_date + timedelta(days=114)).isoformat()

    # Veterinarian records pregnancy confirmation (mating -> pregnancy)
    preg = client.patch(
        f"/api/v1/breeding/{br_id}/stage",
        headers=vet,
        json={
            "target_stage": "pregnancy",
            "pregnancy_check_date": preg_date.isoformat(),
            "pregnancy_confirmed": True,
        },
    )
    assert preg.status_code == 200
    assert preg.json()["lifecycle_stage"] == "pregnancy"
    assert preg.json()["pregnancy_confirmed"] is True

    # Search breeding by pig code
    search_br = client.get("/api/v1/breeding?search=S5-SOW-1", headers=staff)
    assert search_br.status_code == 200
    assert search_br.json()["total"] == 1

    # Farrowing: reject inconsistent male + female > born_alive
    bad_sex = client.post(
        "/api/v1/farrowing",
        headers=mgr,
        json={
            "breeding_record_id": br_id,
            "sow_id": sow_id,
            "actual_farrowing_date": farrow_date.isoformat(),
            "total_born": 10,
            "born_alive": 8,
            "stillborn": 2,
            "male_piglets": 5,
            "female_piglets": 4,
        },
    )
    assert bad_sex.status_code == 422

    # Valid farrowing creation
    good_farrow = client.post(
        "/api/v1/farrowing",
        headers=mgr,
        json={
            "breeding_record_id": br_id,
            "sow_id": sow_id,
            "actual_farrowing_date": farrow_date.isoformat(),
            "total_born": 10,
            "born_alive": 9,
            "stillborn": 1,
            "mummified": 0,
            "male_piglets": 5,
            "female_piglets": 4,
            "notes": "Smooth farrowing",
        },
    )
    assert good_farrow.status_code == 201
    f_id = good_farrow.json()["id"]
    assert good_farrow.json()["male_piglets"] == 5
    assert good_farrow.json()["female_piglets"] == 4

    # Duplicate farrowing for same breeding record rejected (409)
    dup_farrow = client.post(
        "/api/v1/farrowing",
        headers=mgr,
        json={
            "breeding_record_id": br_id,
            "sow_id": sow_id,
            "actual_farrowing_date": farrow_date.isoformat(),
            "total_born": 9,
            "born_alive": 9,
        },
    )
    assert dup_farrow.status_code == 409

    # Farrowing details endpoint
    details = client.get(f"/api/v1/farrowing/{f_id}/details", headers=staff)
    assert details.status_code == 200
    assert details.json()["sow"]["pig_code"] == "S5-SOW-1"
    assert details.json()["breeding_record"]["id"] == br_id
    assert details.json()["recorded_by_name"] == "Farm Manager"

    # Summaries and Dashboard reflect real values
    b_sum_after = client.get("/api/v1/breeding/summary", headers=staff).json()
    assert b_sum_after["total_breeding_records"] == 1
    assert b_sum_after["successful_matings"] == 1

    f_sum_after = client.get("/api/v1/farrowing/summary", headers=staff).json()
    assert f_sum_after["completed_farrowing_records"] == 1
    assert f_sum_after["total_piglets_born"] == 10
    assert f_sum_after["avg_litter_size"] == 10.0

    dash = client.get("/api/v1/dashboard/summary", headers=staff).json()
    assert dash["kpis"]["completed_farrowings"] == 1
    assert dash["kpis"]["total_piglets_born"] == 10
    assert len(dash["charts"]["breeding_activity_by_stage"]) == 1
