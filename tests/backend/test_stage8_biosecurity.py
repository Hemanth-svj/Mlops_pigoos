"""Stage 8 Biosecurity, Locations, Visitors, Quarantine, Cleaning, Movements & Analytics tests."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient

from database.models import AnimalMovement
from tests.backend.test_stage2_apis import _auth_header, _bootstrap_users, client_and_db  # noqa: F401


def test_stage8_biosecurity_locations_visitors_cleaning_movements_and_rbac(client_and_db) -> None:
    client: TestClient
    client, testing_session = client_and_db
    tokens = _bootstrap_users(client)

    admin_hdr = _auth_header(tokens["admin"])
    mgr_hdr = _auth_header(tokens["farm_manager"])
    vet_hdr = _auth_header(tokens["veterinarian"])
    staff_hdr = _auth_header(tokens["staff"])

    today = date.today()
    yesterday = today - timedelta(days=1)

    # 1. Empty summary check
    empty_sum = client.get("/api/v1/biosecurity/summary", headers=staff_hdr)
    assert empty_sum.status_code == 200
    assert empty_sum.json()["total_events"] == 0
    assert empty_sum.json()["alerts"] == []

    # 2. Farm Location CRUD + duplicate code/name prevention
    loc1 = client.post(
        "/api/v1/locations",
        headers=mgr_hdr,
        json={
            "farm_id": "SK-SWINE-01",
            "location_code": "S8-BARN-A",
            "name": "Grower Barn A",
            "zone_type": "pig_housing",
            "biosecurity_level": "controlled",
            "capacity": 40,
            "status": "active",
        },
    )
    assert loc1.status_code == 201
    loc1_id = loc1.json()["id"]

    loc2 = client.post(
        "/api/v1/locations",
        headers=mgr_hdr,
        json={
            "farm_id": "SK-SWINE-01",
            "location_code": "S8-ISO-1",
            "name": "Isolation Room 1",
            "zone_type": "quarantine",
            "biosecurity_level": "quarantine",
            "capacity": 8,
            "status": "active",
        },
    )
    assert loc2.status_code == 201
    loc2_id = loc2.json()["id"]

    # Duplicate code or name rejected with 409
    assert (
        client.post(
            "/api/v1/locations",
            headers=mgr_hdr,
            json={"location_code": "s8-barn-a", "name": "Other Barn"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/locations",
            headers=mgr_hdr,
            json={"location_code": "S8-NEW", "name": "grower barn a"},
        ).status_code
        == 409
    )

    # Edit location & mark inactive/active
    upd_loc = client.put(
        f"/api/v1/locations/{loc1_id}",
        headers=mgr_hdr,
        json={"capacity": 45, "description": "Updated capacity"},
    )
    assert upd_loc.status_code == 200
    assert upd_loc.json()["capacity"] == 45

    # Seed breed + pig at loc1
    breed_id = client.post(
        "/api/v1/breeds",
        headers=mgr_hdr,
        json={"breed_code": "S8-BR", "breed_name": "Stage8 Breed"},
    ).json()["id"]
    pig_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={
            "pig_code": "S8-PIG-01",
            "breed_id": breed_id,
            "current_location_id": loc1_id,
            "gender": "female",
            "pig_category": "gilt",
        },
    ).json()["id"]

    # 3. Visitor registration, entry/exit validation & contact privacy masking for staff
    now_dt = datetime.now(timezone.utc)
    vis = client.post(
        "/api/v1/biosecurity/visitors",
        headers=staff_hdr,
        json={
            "visitor_name": "Dr. Anita",
            "organization": "State Vet Lab",
            "contact_number": "+91 9876500001",
            "purpose_of_visit": "Routine biosecurity audit",
            "destination_location_id": loc1_id,
            "people_accompanying": 1,
            "biosecurity_declaration": True,
            "protective_equipment_used": "Boot covers & coveralls",
        },
    )
    assert vis.status_code == 201
    vis_id = vis.json()["id"]
    assert vis.json()["is_currently_present"] is True
    assert vis.json()["contact_number"] == "Restricted"  # staff masked

    # Manager sees full contact number & present visitor
    vis_mgr = client.get("/api/v1/biosecurity/visitors?present_only=true", headers=mgr_hdr).json()
    assert vis_mgr["total"] == 1
    assert vis_mgr["items"][0]["contact_number"] == "+91 9876500001"

    # Invalid exit time before entry rejected with 422
    bad_exit = client.patch(
        f"/api/v1/biosecurity/visitors/{vis_id}/exit",
        headers=staff_hdr,
        json={"exit_time": (now_dt - timedelta(hours=2)).isoformat()},
    )
    assert bad_exit.status_code == 422

    # Valid exit
    ok_exit = client.patch(
        f"/api/v1/biosecurity/visitors/{vis_id}/exit",
        headers=staff_hdr,
        json={"exit_time": (now_dt + timedelta(minutes=30)).isoformat()},
    )
    assert ok_exit.status_code == 200
    assert ok_exit.json()["is_currently_present"] is False

    # Double exit rejected with 409
    assert (
        client.patch(
            f"/api/v1/biosecurity/visitors/{vis_id}/exit",
            headers=staff_hdr,
            json={},
        ).status_code
        == 409
    )

    # 4. Biosecurity Incident Creation & Resolution
    inc = client.post(
        "/api/v1/biosecurity/events",
        headers=staff_hdr,
        json={
            "location_id": loc1_id,
            "pig_id": pig_id,
            "event_category": "hygiene_violation",
            "severity": "high",
            "compliance_passed": False,
            "description": "Footbath disinfectant depleted at Barn A entry",
            "assigned_to": "Farm Manager",
        },
    )
    assert inc.status_code == 201
    inc_id = inc.json()["id"]
    assert inc.json()["resolution_status"] == "open"

    # Resolve incident (manager/vet/admin)
    res_inc = client.patch(
        f"/api/v1/biosecurity/events/{inc_id}/resolve",
        headers=mgr_hdr,
        json={"resolution_status": "resolved", "corrective_action": "Refilled Virkon footbath"},
    )
    assert res_inc.status_code == 200
    assert res_inc.json()["resolved"] is True
    assert res_inc.json()["resolution_status"] == "resolved"

    # 5. Cleaning & Disinfection Tasks + Overdue Detection
    cln_overdue = client.post(
        "/api/v1/biosecurity/cleaning-tasks",
        headers=staff_hdr,
        json={
            "location_id": loc1_id,
            "cleaning_activity": "Pressure wash farrowing aisle",
            "scheduled_date": yesterday.isoformat(),
            "status": "pending",
        },
    )
    assert cln_overdue.status_code == 201
    assert cln_overdue.json()["effective_status"] == "overdue"
    cln_id = cln_overdue.json()["id"]

    # Filter overdue tasks
    ov_list = client.get("/api/v1/biosecurity/cleaning-tasks?status=overdue", headers=staff_hdr).json()
    assert ov_list["total"] == 1

    # Complete task -> updates location.last_sanitized_at
    comp_cln = client.patch(
        f"/api/v1/biosecurity/cleaning-tasks/{cln_id}/complete",
        headers=mgr_hdr,
        json={"completion_date": today.isoformat(), "disinfectant_name": "Virkon-S"},
    )
    assert comp_cln.status_code == 200
    assert comp_cln.json()["effective_status"] == "completed"

    # 6. Animal Movement (Transactional pig location update + rollback on error)
    # Same source & destination rejected
    same_mov = client.post(
        "/api/v1/biosecurity/movements",
        headers=mgr_hdr,
        json={"pig_id": pig_id, "destination_location_id": loc1_id, "reason": "No-op"},
    )
    assert same_mov.status_code == 422

    # Valid movement loc1 -> loc2
    ok_mov = client.post(
        "/api/v1/biosecurity/movements",
        headers=mgr_hdr,
        json={
            "pig_id": pig_id,
            "destination_location_id": loc2_id,
            "reason": "Pre-quarantine isolation transfer",
        },
    )
    assert ok_mov.status_code == 201
    assert ok_mov.json()["source_location_id"] == loc1_id
    assert ok_mov.json()["destination_location_id"] == loc2_id
    assert client.get(f"/api/v1/pigs/{pig_id}", headers=mgr_hdr).json()["current_location_id"] == loc2_id

    # Duplicate movement_code triggers rollback cleanly
    dup_mov = client.post(
        "/api/v1/biosecurity/movements",
        headers=mgr_hdr,
        json={
            "movement_code": ok_mov.json()["movement_code"],
            "pig_id": pig_id,
            "destination_location_id": loc1_id,
            "reason": "Should rollback",
        },
    )
    assert dup_mov.status_code == 409
    with testing_session() as db:
        assert db.query(AnimalMovement).count() == 1

    # 7. Quarantine Workflow & RBAC Release
    q_start = client.post(
        "/api/v1/biosecurity/quarantine",
        headers=vet_hdr,
        json={
            "pig_id": pig_id,
            "location_id": loc2_id,
            "reason": "Observation after transport",
            "observations": "Mild fatigue",
        },
    )
    assert q_start.status_code == 201
    assert client.get(f"/api/v1/pigs/{pig_id}", headers=vet_hdr).json()["health_status"] == "quarantined"

    # Conflicting active quarantine rejected with 409
    assert (
        client.post(
            "/api/v1/biosecurity/quarantine",
            headers=vet_hdr,
            json={"pig_id": pig_id, "reason": "Duplicate quarantine"},
        ).status_code
        == 409
    )

    # Summary & Alerts reflect active quarantine
    bio_sum = client.get("/api/v1/biosecurity/summary", headers=mgr_hdr).json()
    assert bio_sum["active_quarantine_cases"] == 1
    assert any(a["category"] == "quarantine" for a in bio_sum["alerts"])

    # Staff & Farm Manager cannot release quarantine (Admin/Vet only)
    assert (
        client.patch(
            f"/api/v1/health/quarantine/{pig_id}/release",
            headers=staff_hdr,
            json={"release_date": today.isoformat(), "new_health_status": "healthy"},
        ).status_code
        == 403
    )

    # Veterinarian releases quarantine
    rel = client.patch(
        f"/api/v1/health/quarantine/{pig_id}/release",
        headers=vet_hdr,
        json={"release_date": today.isoformat(), "new_health_status": "healthy"},
    )
    assert rel.status_code == 200
    q_over = client.get("/api/v1/biosecurity/quarantine", headers=vet_hdr).json()
    assert len(q_over["active_cases"]) == 0
    assert len(q_over["history_cases"]) == 1

    # 8. Analytics & CSV Export
    ana = client.get("/api/v1/biosecurity/analytics", headers=admin_hdr)
    assert ana.status_code == 200
    assert len(ana.json()["incidents_by_category"]) >= 1
    assert len(ana.json()["visitor_activity"]) == 1
    assert len(ana.json()["movement_history"]) == 1

    assert client.get("/api/v1/biosecurity/export.csv", headers=staff_hdr).status_code == 403
    csv_res = client.get("/api/v1/biosecurity/export.csv", headers=mgr_hdr)
    assert csv_res.status_code == 200
    assert "hygiene_violation" in csv_res.text
