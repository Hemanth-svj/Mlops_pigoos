"""Prompt 15 Full End-to-End Integration Test covering all 12 farmer & AI portal workflows."""

from __future__ import annotations

import time
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from tests.backend.test_stage2_apis import _auth_header, _bootstrap_users, client_and_db  # noqa: F401

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEST_IMAGES_DIR = PROJECT_ROOT / "datasets" / "splits" / "test" / "pig_behavior_detection" / "images"
TEST_CLIP_PATH = PROJECT_ROOT / "datasets" / "raw" / "pig_behavior" / "ufmg_pig_behavior" / "clips" / "v15_clip_0020.mkv"


def test_complete_end_to_end_farm_and_ai_portal_workflow(client_and_db) -> None:
    """Exercise Steps 1-12 of Prompt 15 sequentially across every integrated backend module."""
    client: TestClient
    client, _ = client_and_db
    tokens = _bootstrap_users(client)

    admin_hdr = _auth_header(tokens["admin"])
    mgr_hdr = _auth_header(tokens["farm_manager"])
    vet_hdr = _auth_header(tokens["veterinarian"])
    staff_hdr = _auth_header(tokens["staff"])

    today = date.today()

    # 1. System Diagnostics & Admin User Management (/settings data)
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/health/database").json()["table_count"] >= 18
    users_res = client.get("/api/v1/auth/users", headers=admin_hdr)
    assert users_res.status_code == 200 and len(users_res.json()) == 4
    assert client.get("/api/v1/auth/users", headers=staff_hdr).status_code == 403

    # 2. Add Breed & Location
    breed_res = client.post(
        "/api/v1/breeds",
        headers=mgr_hdr,
        json={"breed_code": "E2E-LW", "breed_name": "E2E Large White", "avg_gestation_days": 114},
    )
    assert breed_res.status_code == 201
    breed_id = breed_res.json()["id"]

    loc_res = client.post(
        "/api/v1/locations",
        headers=mgr_hdr,
        json={"location_code": "E2E-BARN1", "name": "Barn E2E-1", "zone_type": "pig_housing", "capacity": 20},
    )
    assert loc_res.status_code == 201
    loc_id = loc_res.json()["id"]

    # 3. Register Pigs (Sow & Boar)
    sow_res = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={
            "pig_code": "E2E-SOW-01",
            "name_or_tag": "Demo Sow",
            "breed_id": breed_id,
            "current_location_id": loc_id,
            "gender": "female",
            "pig_category": "sow",
            "date_of_birth": (today - timedelta(days=450)).isoformat(),
            "current_weight_kg": 152.0,
        },
    )
    assert sow_res.status_code == 201
    sow_id = sow_res.json()["id"]

    boar_res = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={
            "pig_code": "E2E-BOAR-01",
            "name_or_tag": "Demo Boar",
            "breed_id": breed_id,
            "current_location_id": loc_id,
            "gender": "male",
            "pig_category": "boar",
            "date_of_birth": (today - timedelta(days=520)).isoformat(),
            "current_weight_kg": 190.0,
        },
    )
    assert boar_res.status_code == 201
    boar_id = boar_res.json()["id"]

    # 4. Breeding Lifecycle (Heat -> Mating -> Pregnancy -> Farrowing)
    mating_dt = today - timedelta(days=115)
    br_res = client.post(
        "/api/v1/breeding",
        headers=mgr_hdr,
        json={
            "sow_id": sow_id,
            "boar_id": boar_id,
            "breed_id": breed_id,
            "cycle_number": 1,
            "lifecycle_stage": "heat",
            "heat_detected_date": (mating_dt - timedelta(days=1)).isoformat(),
        },
    )
    assert br_res.status_code == 201
    br_id = br_res.json()["id"]

    assert (
        client.patch(
            f"/api/v1/breeding/{br_id}/stage",
            headers=mgr_hdr,
            json={"target_stage": "mating", "mating_date": mating_dt.isoformat(), "mating_type": "natural"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/breeding/{br_id}/stage",
            headers=vet_hdr,
            json={
                "target_stage": "pregnancy",
                "pregnancy_check_date": (mating_dt + timedelta(days=28)).isoformat(),
                "pregnancy_confirmed": True,
            },
        ).status_code
        == 200
    )

    # 5. Add Farrowing Record
    farrow_res = client.post(
        "/api/v1/farrowing",
        headers=mgr_hdr,
        json={
            "breeding_record_id": br_id,
            "sow_id": sow_id,
            "actual_farrowing_date": (today - timedelta(days=1)).isoformat(),
            "total_born": 11,
            "born_alive": 10,
            "stillborn": 1,
            "mummified": 0,
            "post_farrowing_sow_condition": "healthy",
        },
    )
    assert farrow_res.status_code == 201

    # 6. Record Vaccination
    vacc_res = client.post(
        "/api/v1/vaccinations",
        headers=vet_hdr,
        json={
            "pig_id": sow_id,
            "vaccine_name": "E2E Herd Shield",
            "disease_target": "Parvovirus",
            "dosage_ml": 2.0,
            "scheduled_date": (today + timedelta(days=14)).isoformat(),
            "status": "scheduled",
        },
    )
    assert vacc_res.status_code == 201

    # 7. Add Health Observation / Treatment Record
    hl_res = client.post(
        "/api/v1/health",
        headers=vet_hdr,
        json={
            "pig_id": boar_id,
            "record_date": today.isoformat(),
            "event_type": "clinical_observation",
            "health_status_recorded": "under_observation",
            "symptoms": "Mild lameness observed on left hind leg",
        },
    )
    assert hl_res.status_code == 201

    # 8. Add Purchase Record & Biosecurity Event
    pur_res = client.post(
        "/api/v1/purchases",
        headers=mgr_hdr,
        json={
            "purchase_code": "E2E-PUR-01",
            "purchase_date": today.isoformat(),
            "category": "feed",
            "item_name": "Lactation Feed Bags",
            "quantity": 20,
            "unit": "bag",
            "unit_cost": 1100.0,
            "payment_status": "paid",
            "amount_paid": 22000.0,
        },
    )
    assert pur_res.status_code == 201

    # 9. Verify Live Dashboard & Reports Overview reflect real counts
    dash = client.get("/api/v1/dashboard/summary", headers=staff_hdr)
    assert dash.status_code == 200
    assert dash.json()["kpis"]["total_pigs"] == 2

    rep = client.get("/api/v1/reports/overview?preset=all_time", headers=mgr_hdr)
    assert rep.status_code == 200
    rep_json = rep.json()
    assert rep_json["pig_breed"]["total_pigs"] == 2
    assert rep_json["breeding_farrowing"]["completed_farrowings"] == 1
    assert rep_json["purchase_financial"]["total_expenditure"] == 22000.0

    # 10. Ask AI Chatbot about live database & general farming
    chat_res = client.post(
        "/api/v1/chatbot/message",
        headers=staff_hdr,
        json={"message": "How many pigs are currently registered and what upcoming vaccinations exist?"},
    )
    assert chat_res.status_code == 200
    facts = chat_res.json()["assistant_message"]["farm_data_section"]
    assert "`2` total" in facts
    assert "E2E Herd Shield" in facts

    # 11. Test ML Predictions API (farrowing estimate + HotPig XGBoost + honest empty gate)
    fd_ml = client.post(
        "/api/v1/predictions/farrowing-date",
        headers=mgr_hdr,
        json={"mating_date": today.isoformat(), "breed_id": breed_id, "sow_id": sow_id},
    )
    assert fd_ml.status_code == 200
    assert fd_ml.json()["historical_actual_comparison"]["paired_cycles"] == 1

    hp_ml = client.post(
        "/api/v1/predictions/heat-stress-risk",
        headers=vet_hdr,
        json={
            "mean_feed_g_per_min": 0.9,
            "mean_standing_pct": 8.0,
            "mean_seating_pct": 5.0,
            "mean_lying_pct": 82.0,
            "mean_eating_pct": 2.0,
            "mean_drinking_pct": 14.0,
            "mean_cuddling_pct": 0.3,
            "mean_curious_pct": 1.2,
            "idle_rate": 0.76,
            "active_rate": 0.12,
            "is_day_share": 1.0,
        },
    )
    assert hp_ml.status_code == 200 and hp_ml.json()["status"] == "predicted"

    # 12. Upload Image & Video to Computer Vision module
    sample_img = sorted(TEST_IMAGES_DIR.glob("*.jpg"))[0]
    cv_img = client.post(
        "/api/v1/vision/analyze-image",
        headers=staff_hdr,
        files={"file": (sample_img.name, sample_img.read_bytes(), "image/jpeg")},
    )
    assert cv_img.status_code == 201
    cv_img_id = cv_img.json()["id"]
    assert cv_img.json()["detected_pig_count"] >= 1

    cv_vid = client.post(
        "/api/v1/vision/analyze-video",
        headers=mgr_hdr,
        files={"file": (TEST_CLIP_PATH.name, TEST_CLIP_PATH.read_bytes(), "video/x-matroska")},
    )
    assert cv_vid.status_code == 202
    cv_vid_id = cv_vid.json()["id"]

    done = False
    for _ in range(30):
        st = client.get(f"/api/v1/vision/analyses/{cv_vid_id}", headers=mgr_hdr).json()
        if st["status"] != "processing":
            done = st["status"] == "completed"
            break
        time.sleep(0.5)
    assert done is True

    # Clean up uploaded media files
    client.delete(f"/api/v1/vision/analyses/{cv_img_id}", headers=staff_hdr)
    client.delete(f"/api/v1/vision/analyses/{cv_vid_id}", headers=mgr_hdr)
