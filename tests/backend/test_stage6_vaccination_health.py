"""Stage 6 Vaccination Management and Health/Treatment/Quarantine integration tests."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient

from tests.backend.test_stage2_apis import _auth_header, _bootstrap_users, client_and_db  # noqa: F401


def test_stage6_vaccination_health_treatment_quarantine_and_rbac(client_and_db) -> None:
    client: TestClient
    client, _ = client_and_db
    tokens = _bootstrap_users(client)

    admin_hdr = _auth_header(tokens["admin"])
    mgr_hdr = _auth_header(tokens["farm_manager"])
    vet_hdr = _auth_header(tokens["veterinarian"])
    staff_hdr = _auth_header(tokens["staff"])

    # Empty state checks
    empty_v_sum = client.get("/api/v1/vaccinations/summary", headers=staff_hdr)
    assert empty_v_sum.status_code == 200
    assert empty_v_sum.json()["total_records"] == 0
    assert empty_v_sum.json()["vaccination_coverage_pct"] is None

    empty_h_sum = client.get("/api/v1/health/summary", headers=staff_hdr)
    assert empty_h_sum.status_code == 200
    assert empty_h_sum.json()["total_health_records"] == 0

    # Seed breed, location, and two pigs
    breed_id = client.post(
        "/api/v1/breeds",
        headers=mgr_hdr,
        json={"breed_code": "S6-BR", "breed_name": "Stage6 Breed"},
    ).json()["id"]
    loc_id = client.post(
        "/api/v1/locations",
        headers=mgr_hdr,
        json={"location_code": "S6-ISO", "name": "Isolation Pen", "zone_type": "quarantine"},
    ).json()["id"]

    pig1_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={
            "pig_code": "S6-PIG-01",
            "name_or_tag": "Ruby",
            "breed_id": breed_id,
            "gender": "female",
            "pig_category": "sow",
        },
    ).json()["id"]
    pig2_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={
            "pig_code": "S6-PIG-02",
            "name_or_tag": "Max",
            "breed_id": breed_id,
            "gender": "male",
            "pig_category": "boar",
        },
    ).json()["id"]

    today = date.today()
    yesterday = today - timedelta(days=1)
    in_3_days = today + timedelta(days=3)
    in_30_days = today + timedelta(days=30)

    # 1. Validation: reject invalid dosage <= 0 and next_due_date < administered_date
    bad_dosage = client.post(
        "/api/v1/vaccinations",
        headers=vet_hdr,
        json={
            "pig_id": pig1_id,
            "vaccine_name": "Protocol Vaccine A",
            "dosage_ml": -1.5,
            "scheduled_date": today.isoformat(),
            "status": "scheduled",
        },
    )
    assert bad_dosage.status_code == 422

    bad_dates = client.post(
        "/api/v1/vaccinations",
        headers=vet_hdr,
        json={
            "pig_id": pig1_id,
            "vaccine_name": "Protocol Vaccine A",
            "administered_date": today.isoformat(),
            "next_due_date": yesterday.isoformat(),
            "status": "completed",
        },
    )
    assert bad_dates.status_code == 422

    # 2. Create Overdue, Due Today, Upcoming, and Completed vaccinations
    v_overdue = client.post(
        "/api/v1/vaccinations",
        headers=vet_hdr,
        json={
            "pig_id": pig1_id,
            "vaccine_name": "CSF Dose 1",
            "vaccine_type": "Live Attenuated",
            "administration_method": "Intramuscular (IM)",
            "dosage_ml": 2.0,
            "scheduled_date": yesterday.isoformat(),
            "status": "scheduled",
        },
    )
    assert v_overdue.status_code == 201
    assert v_overdue.json()["effective_status"] == "overdue"

    v_today = client.post(
        "/api/v1/vaccinations",
        headers=mgr_hdr,
        json={
            "pig_id": pig1_id,
            "vaccine_name": "FMD Dose 1",
            "dosage_ml": 2.0,
            "scheduled_date": today.isoformat(),
            "status": "scheduled",
        },
    )
    assert v_today.status_code == 201
    assert v_today.json()["effective_status"] == "due_today"

    v_upcoming = client.post(
        "/api/v1/vaccinations",
        headers=staff_hdr,
        json={
            "pig_id": pig2_id,
            "vaccine_name": "Erysipelas Booster",
            "scheduled_date": in_3_days.isoformat(),
            "status": "scheduled",
        },
    )
    assert v_upcoming.status_code == 201
    assert v_upcoming.json()["effective_status"] == "upcoming"

    v_done = client.post(
        "/api/v1/vaccinations",
        headers=vet_hdr,
        json={
            "pig_id": pig2_id,
            "vaccine_name": "Parvovirus Vaccine",
            "dosage_ml": 2.0,
            "batch_number": "PV-2026-09",
            "administered_date": yesterday.isoformat(),
            "next_due_date": in_30_days.isoformat(),
            "status": "completed",
        },
    )
    assert v_done.status_code == 201
    assert v_done.json()["effective_status"] == "completed"

    # Reminders & Summary reflect exact dates
    rem = client.get("/api/v1/vaccinations/reminders?window_days=14", headers=staff_hdr)
    assert rem.status_code == 200
    rem_body = rem.json()
    assert len(rem_body["overdue"]) == 1
    assert len(rem_body["due_today"]) == 1
    assert len(rem_body["upcoming"]) == 1

    v_sum = client.get("/api/v1/vaccinations/summary", headers=staff_hdr).json()
    assert v_sum["total_records"] == 4
    assert v_sum["completed_count"] == 1
    assert v_sum["due_today_count"] == 1
    assert v_sum["overdue_count"] == 1
    assert v_sum["upcoming_count"] == 1
    assert v_sum["vaccinated_active_pigs"] == 1
    assert v_sum["vaccination_coverage_pct"] == 50.0

    # Filter & search vaccinations + complete due-today dose
    due_filter = client.get(
        "/api/v1/vaccinations?reminder_filter=due_today&search=FMD", headers=staff_hdr
    )
    assert due_filter.status_code == 200
    assert due_filter.json()["total"] == 1

    # Staff cannot edit past vaccination record (PUT), Vet/Admin/Manager can
    assert (
        client.put(
            f"/api/v1/vaccinations/{v_today.json()['id']}",
            headers=staff_hdr,
            json={"notes": "Staff should be forbidden"},
        ).status_code
        == 403
    )
    edit_vacc = client.put(
        f"/api/v1/vaccinations/{v_today.json()['id']}",
        headers=vet_hdr,
        json={"batch_number": "FMD-BATCH-11"},
    )
    assert edit_vacc.status_code == 200
    assert edit_vacc.json()["batch_number"] == "FMD-BATCH-11"

    comp_res = client.patch(
        f"/api/v1/vaccinations/{v_today.json()['id']}/complete",
        headers=staff_hdr,
        json={"administered_date": today.isoformat(), "next_due_date": in_30_days.isoformat()},
    )
    assert comp_res.status_code == 200
    assert comp_res.json()["effective_status"] == "completed"

    # 3. Health Observations & RBAC separation
    # Staff cannot enter veterinary diagnosis or quarantine
    staff_diag = client.post(
        "/api/v1/health",
        headers=staff_hdr,
        json={
            "pig_id": pig1_id,
            "record_date": today.isoformat(),
            "event_type": "clinical_observation",
            "diagnosis": "Unauthorized Dx",
        },
    )
    assert staff_diag.status_code == 403

    # Farm Manager cannot prescribe medications or enter diagnosis
    mgr_rx = client.post(
        "/api/v1/health",
        headers=mgr_hdr,
        json={
            "pig_id": pig1_id,
            "record_date": today.isoformat(),
            "event_type": "treatment",
            "medication_name": "Unauthorized Med",
        },
    )
    assert mgr_rx.status_code == 403

    # Staff logs clinical observation with suspected condition (farmer observation)
    obs_res = client.post(
        "/api/v1/health",
        headers=staff_hdr,
        json={
            "pig_id": pig1_id,
            "record_date": yesterday.isoformat(),
            "event_type": "clinical_observation",
            "symptoms": "Reduced feed intake and coughing",
            "suspected_condition": "Possible respiratory irritation",
            "severity": "moderate",
            "health_status_recorded": "sick",
            "body_temperature_c": 39.8,
        },
    )
    assert obs_res.status_code == 201
    obs_id = obs_res.json()["id"]

    # Pig status updated to sick
    pig1_after_obs = client.get(f"/api/v1/pigs/{pig1_id}", headers=staff_hdr).json()
    assert pig1_after_obs["health_status"] == "sick"

    # 4. Linked Treatment Record validation & creation (Veterinarian)
    # Reject treatment linked to mismatched pig
    mismatch_tx = client.post(
        "/api/v1/health",
        headers=vet_hdr,
        json={
            "pig_id": pig2_id,
            "related_health_record_id": obs_id,
            "record_date": today.isoformat(),
            "event_type": "treatment",
            "medication_name": "Vet Antibiotic A",
        },
    )
    assert mismatch_tx.status_code == 422

    # Reject treatment_end_date < record_date
    bad_tx_dates = client.post(
        "/api/v1/health",
        headers=vet_hdr,
        json={
            "pig_id": pig1_id,
            "related_health_record_id": obs_id,
            "record_date": today.isoformat(),
            "treatment_end_date": yesterday.isoformat(),
            "event_type": "treatment",
            "medication_name": "Vet Antibiotic A",
        },
    )
    assert bad_tx_dates.status_code == 422

    # Valid veterinary treatment linked to observation
    tx_res = client.post(
        "/api/v1/health",
        headers=vet_hdr,
        json={
            "pig_id": pig1_id,
            "related_health_record_id": obs_id,
            "record_date": yesterday.isoformat(),
            "treatment_end_date": today.isoformat(),
            "event_type": "treatment",
            "diagnosis": "Swine bacterial respiratory infection",
            "medication_name": "Vet Prescribed Oxytet",
            "dosage": "1 mL per 10 kg IM",
            "withdrawal_days": 14,
            "outcome_status": "ongoing",
            "veterinarian_name": "Dr. Rao",
            "administered_by": "Dr. Rao",
        },
    )
    assert tx_res.status_code == 201
    tx_id = tx_res.json()["id"]
    assert tx_res.json()["related_health_record_id"] == obs_id

    # Pig status moved to under_treatment
    assert (
        client.get(f"/api/v1/pigs/{pig1_id}", headers=staff_hdr).json()["health_status"]
        == "under_treatment"
    )

    # 5. Quarantine placement & manual release on Pig 2
    q_res = client.post(
        "/api/v1/health",
        headers=vet_hdr,
        json={
            "pig_id": pig2_id,
            "location_id": loc_id,
            "record_date": yesterday.isoformat(),
            "event_type": "quarantine",
            "symptoms": "Fever observed on arrival",
            "quarantine_applied": True,
            "quarantine_reason": "New arrival isolation protocol",
            "outcome_status": "isolated",
            "veterinarian_name": "Dr. Rao",
        },
    )
    assert q_res.status_code == 201

    q_list = client.get("/api/v1/health/quarantined", headers=staff_hdr).json()
    assert len(q_list) == 1
    assert q_list[0]["pig_code"] == "S6-PIG-02"

    # Dashboard reflects sick/under_treatment/quarantined + vaccination counts
    dash = client.get("/api/v1/dashboard/summary", headers=admin_hdr).json()
    assert dash["kpis"]["under_treatment_pigs"] == 1
    assert dash["kpis"]["quarantined_pigs"] == 1
    assert dash["kpis"]["overdue_vaccinations_count"] == 1
    assert len(dash["charts"]["vaccination_completion_trends"]) >= 1
    assert len(dash["recent_health_records"]) >= 3

    # Staff cannot release quarantine
    assert (
        client.patch(
            f"/api/v1/health/quarantine/{pig2_id}/release",
            headers=staff_hdr,
            json={"release_date": today.isoformat(), "new_health_status": "healthy"},
        ).status_code
        == 403
    )

    # Veterinarian manually releases quarantine
    rel_res = client.patch(
        f"/api/v1/health/quarantine/{pig2_id}/release",
        headers=vet_hdr,
        json={
            "release_date": today.isoformat(),
            "new_health_status": "healthy",
            "notes": "Cleared after clinical check",
        },
    )
    assert rel_res.status_code == 200
    assert client.get("/api/v1/health/quarantined", headers=staff_hdr).json() == []
    assert (
        client.get(f"/api/v1/pigs/{pig2_id}", headers=staff_hdr).json()["health_status"]
        == "healthy"
    )

    # Update treatment to recovered -> preserves history, updates Pig 1 to healthy
    upd_tx = client.put(
        f"/api/v1/health/{tx_id}",
        headers=vet_hdr,
        json={"outcome_status": "recovered"},
    )
    assert upd_tx.status_code == 200
    assert (
        client.get(f"/api/v1/pigs/{pig1_id}", headers=staff_hdr).json()["health_status"]
        == "healthy"
    )

    # Search health records & verify Pig 1 profile history
    h_search = client.get("/api/v1/health/records?search=Oxytet", headers=staff_hdr)
    assert h_search.status_code == 200
    assert h_search.json()["total"] == 1

    hist = client.get(f"/api/v1/pigs/{pig1_id}/history", headers=staff_hdr).json()
    assert len(hist["vaccination_records"]) == 2
    assert len(hist["health_treatment_records"]) == 2
    assert any(r["diagnosis"] == "Swine bacterial respiratory infection" for r in hist["health_treatment_records"])

    # Audit log verified for quarantine release & health status changes
    audits = client.get("/api/v1/audit-logs?entity_type=pig_master&page_size=25", headers=admin_hdr)
    assert audits.status_code == 200
    assert any(a["action"] == "release_quarantine" for a in audits.json()["items"])
    assert any(a["action"] == "health_status_change" for a in audits.json()["items"])
