"""Comprehensive Stage 2 backend API, RBAC, validation, and audit tests.

Runs against an isolated temporary SQLite database via dependency override
so the development database (database/farm_portal.db) is never modified.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

import database.models  # noqa: F401
from backend.app.core.security import create_access_token
from backend.app.dependencies import get_db
from backend.app.main import app
from database.base import Base


@pytest.fixture()
def client_and_db(tmp_path):
    db_file = tmp_path / "test_stage2.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def _override_get_db():
        session: Session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield client, TestingSession
    app.dependency_overrides.clear()
    engine.dispose()


def _bootstrap_users(client: TestClient) -> dict[str, str]:
    """Bootstrap initial admin and create manager, vet, and staff tokens."""
    # First user must be admin when users table is empty
    res = client.post(
        "/api/v1/auth/register",
        json={
            "username": "admin_user",
            "email": "admin@farm.test",
            "full_name": "Portal Admin",
            "password": "AdminPassword123!",
            "role": "admin",
        },
    )
    assert res.status_code == 201, res.text

    login_admin = client.post(
        "/api/v1/auth/login",
        json={"username": "admin_user", "password": "AdminPassword123!"},
    )
    assert login_admin.status_code == 200
    admin_token = login_admin.json()["access_token"]

    tokens = {"admin": admin_token}
    role_specs = [
        ("farm_manager", "mgr_user", "mgr@farm.test", "Farm Manager", "MgrPassword123!"),
        ("veterinarian", "vet_user", "vet@farm.test", "Farm Vet", "VetPassword123!"),
        ("staff", "staff_user", "staff@farm.test", "Farm Staff", "StaffPassword123!"),
    ]
    for role, uname, email, fname, pwd in role_specs:
        r = client.post(
            "/api/v1/auth/register",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "username": uname,
                "email": email,
                "full_name": fname,
                "password": pwd,
                "role": role,
            },
        )
        assert r.status_code == 201, r.text
        l = client.post("/api/v1/auth/login", json={"username": uname, "password": pwd})
        assert l.status_code == 200
        tokens[role] = l.json()["access_token"]

    return tokens


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_swagger_and_redoc_available(client_and_db) -> None:
    client, _ = client_and_db
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    paths = openapi.json()["paths"]
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/pigs" in paths
    assert "/api/v1/biosecurity/events" in paths


def test_auth_registration_login_jwt_logout_and_activation(client_and_db) -> None:
    client, _ = client_and_db

    # Initial bootstrap rejects non-admin first account
    bad_first = client.post(
        "/api/v1/auth/register",
        json={
            "username": "first_staff",
            "email": "s@farm.test",
            "full_name": "First Staff",
            "password": "Password123!",
            "role": "staff",
        },
    )
    assert bad_first.status_code == 400

    tokens = _bootstrap_users(client)

    # Unauthenticated registration after bootstrap must fail (401)
    unauth_reg = client.post(
        "/api/v1/auth/register",
        json={
            "username": "rogue_admin",
            "email": "rogue@farm.test",
            "full_name": "Rogue",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert unauth_reg.status_code == 401

    # Non-admin registration must fail (403)
    staff_reg = client.post(
        "/api/v1/auth/register",
        headers=_auth_header(tokens["staff"]),
        json={
            "username": "rogue_admin2",
            "email": "rogue2@farm.test",
            "full_name": "Rogue 2",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert staff_reg.status_code == 403

    # Invalid password returns 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin_user", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # OAuth2 form login also works (Swagger Authorize)
    form_login = client.post(
        "/api/v1/auth/login",
        data={"username": "vet_user", "password": "VetPassword123!"},
    )
    assert form_login.status_code == 200

    # /auth/me validates JWT
    me = client.get("/api/v1/auth/me", headers=_auth_header(tokens["staff"]))
    assert me.status_code == 200
    assert me.json()["username"] == "staff_user"
    staff_id = me.json()["id"]

    # Invalid JWT rejected
    assert client.get("/api/v1/auth/me", headers=_auth_header("invalid.jwt.token")).status_code == 401

    # Expired JWT rejected
    expired_token, _, _ = create_access_token(
        subject="staff_user", user_id=staff_id, role="staff", expires_minutes=-5
    )
    assert client.get("/api/v1/auth/me", headers=_auth_header(expired_token)).status_code == 401

    # Logout revokes token
    logout_res = client.post("/api/v1/auth/logout", headers=_auth_header(tokens["staff"]))
    assert logout_res.status_code == 200
    assert client.get("/api/v1/auth/me", headers=_auth_header(tokens["staff"])).status_code == 401

    # Admin deactivates staff user -> login fails with 403
    deact = client.patch(
        f"/api/v1/auth/users/{staff_id}/status",
        headers=_auth_header(tokens["admin"]),
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False
    blocked_login = client.post(
        "/api/v1/auth/login",
        json={"username": "staff_user", "password": "StaffPassword123!"},
    )
    assert blocked_login.status_code == 403


def test_rbac_permissions_enforced_across_roles(client_and_db) -> None:
    client, _ = client_and_db
    tokens = _bootstrap_users(client)

    # Staff & Vet cannot create breeds (only admin / farm_manager)
    breed_payload = {"breed_code": "BR-RBAC", "breed_name": "RBAC Test Breed"}
    assert (
        client.post("/api/v1/breeds", headers=_auth_header(tokens["staff"]), json=breed_payload).status_code
        == 403
    )
    assert (
        client.post("/api/v1/breeds", headers=_auth_header(tokens["veterinarian"]), json=breed_payload).status_code
        == 403
    )
    ok_breed = client.post(
        "/api/v1/breeds", headers=_auth_header(tokens["farm_manager"]), json=breed_payload
    )
    assert ok_breed.status_code == 201
    breed_id = ok_breed.json()["id"]

    # Vet cannot create purchases; farm_manager can
    pur_payload = {
        "purchase_date": date.today().isoformat(),
        "category": "feed",
        "item_name": "Grower Mash",
        "quantity": 100,
        "unit": "kg",
        "unit_cost": 25.0,
    }
    assert (
        client.post("/api/v1/purchases", headers=_auth_header(tokens["veterinarian"]), json=pur_payload).status_code
        == 403
    )
    assert (
        client.post("/api/v1/purchases", headers=_auth_header(tokens["farm_manager"]), json=pur_payload).status_code
        == 201
    )

    # Farm manager creates pig; staff cannot create pig
    pig_payload = {"pig_code": "RBAC-PIG-1", "breed_id": breed_id, "gender": "female"}
    assert (
        client.post("/api/v1/pigs", headers=_auth_header(tokens["staff"]), json=pig_payload).status_code
        == 403
    )
    pig_res = client.post(
        "/api/v1/pigs", headers=_auth_header(tokens["farm_manager"]), json=pig_payload
    )
    assert pig_res.status_code == 201
    pig_id = pig_res.json()["id"]

    # Staff can log daily clinical observation, but CANNOT log medication treatment
    obs_res = client.post(
        "/api/v1/health",
        headers=_auth_header(tokens["staff"]),
        json={
            "pig_id": pig_id,
            "record_date": date.today().isoformat(),
            "event_type": "clinical_observation",
            "symptoms": "Mild lethargy observed",
        },
    )
    assert obs_res.status_code == 201

    staff_med = client.post(
        "/api/v1/health",
        headers=_auth_header(tokens["staff"]),
        json={
            "pig_id": pig_id,
            "record_date": date.today().isoformat(),
            "event_type": "treatment",
            "medication_name": "Antibiotic X",
        },
    )
    assert staff_med.status_code == 403

    # Veterinarian CAN log medical treatment
    vet_med = client.post(
        "/api/v1/health",
        headers=_auth_header(tokens["veterinarian"]),
        json={
            "pig_id": pig_id,
            "record_date": date.today().isoformat(),
            "event_type": "treatment",
            "medication_name": "Vet Treatment",
            "withdrawal_days": 7,
        },
    )
    assert vet_med.status_code == 201


def test_pig_breed_crud_duplicate_prevention_and_history(client_and_db) -> None:
    client, _ = client_and_db
    tokens = _bootstrap_users(client)
    mgr_hdr = _auth_header(tokens["farm_manager"])

    # Create breed + location
    b = client.post("/api/v1/breeds", headers=mgr_hdr, json={"breed_code": "BR-01", "breed_name": "Breed 01"})
    assert b.status_code == 201
    breed_id = b.json()["id"]
    assert (
        client.post("/api/v1/breeds", headers=mgr_hdr, json={"breed_code": "BR-01", "breed_name": "Dup"}).status_code
        == 409
    )

    loc = client.post(
        "/api/v1/locations",
        headers=mgr_hdr,
        json={"location_code": "PEN-01", "name": "Nursery Pen 1", "zone_type": "nursery"},
    )
    assert loc.status_code == 201
    loc_id = loc.json()["id"]

    # Create pig + duplicate Pig ID prevention
    sow_res = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={
            "pig_code": "SK-SOW-100",
            "breed_id": breed_id,
            "current_location_id": loc_id,
            "gender": "female",
            "pig_category": "sow",
            "date_of_birth": (date.today() - timedelta(days=400)).isoformat(),
            "current_weight_kg": 150.5,
        },
    )
    assert sow_res.status_code == 201
    sow_id = sow_res.json()["id"]

    dup_pig = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={"pig_code": "SK-SOW-100", "breed_id": breed_id, "gender": "female"},
    )
    assert dup_pig.status_code == 409

    # Breed delete prevented when referenced by pigs
    assert client.delete(f"/api/v1/breeds/{breed_id}", headers=mgr_hdr).status_code == 409

    # Weight log + search + history
    w_res = client.post(
        f"/api/v1/pigs/{sow_id}/weights",
        headers=mgr_hdr,
        json={"measured_date": date.today().isoformat(), "weight_kg": 154.0},
    )
    assert w_res.status_code == 201

    search_res = client.get(f"/api/v1/pigs?search=SK-SOW-100&location_id={loc_id}", headers=mgr_hdr)
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1
    assert search_res.json()["items"][0]["current_weight_kg"] == 154.0

    hist = client.get(f"/api/v1/pigs/{sow_id}/history", headers=mgr_hdr)
    assert hist.status_code == 200
    assert len(hist.json()["weight_logs"]) == 2


def test_breeding_lifecycle_farrowing_and_breed_performance(client_and_db) -> None:
    client, _ = client_and_db
    tokens = _bootstrap_users(client)
    mgr_hdr = _auth_header(tokens["farm_manager"])

    breed_id = client.post(
        "/api/v1/breeds",
        headers=mgr_hdr,
        json={"breed_code": "BR-LIFE", "breed_name": "Lifecycle Breed", "avg_gestation_days": 114},
    ).json()["id"]

    sow_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={"pig_code": "SOW-L1", "breed_id": breed_id, "gender": "female", "pig_category": "sow"},
    ).json()["id"]
    boar_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={"pig_code": "BOAR-L1", "breed_id": breed_id, "gender": "male", "pig_category": "boar"},
    ).json()["id"]

    heat_date = date.today() - timedelta(days=125)
    mating_date = date.today() - timedelta(days=124)
    preg_date = date.today() - timedelta(days=100)
    farrow_date = date.today() - timedelta(days=10)
    wean_date = date.today() - timedelta(days=1)

    # Impossible date order rejected
    bad_dates = client.post(
        "/api/v1/breeding",
        headers=mgr_hdr,
        json={
            "sow_id": sow_id,
            "boar_id": boar_id,
            "heat_detected_date": heat_date.isoformat(),
            "mating_date": (heat_date - timedelta(days=2)).isoformat(),
        },
    )
    assert bad_dates.status_code == 422

    # Start at heat
    br = client.post(
        "/api/v1/breeding",
        headers=mgr_hdr,
        json={"sow_id": sow_id, "boar_id": boar_id, "heat_detected_date": heat_date.isoformat()},
    )
    assert br.status_code == 201
    br_id = br.json()["id"]

    # Skipping heat -> pregnancy rejected
    skip = client.patch(
        f"/api/v1/breeding/{br_id}/stage",
        headers=mgr_hdr,
        json={"target_stage": "pregnancy", "mating_date": mating_date.isoformat()},
    )
    assert skip.status_code == 422

    # Valid heat -> mating (auto-computes expected_farrowing_date = mating_date + 114 days)
    mating = client.patch(
        f"/api/v1/breeding/{br_id}/stage",
        headers=mgr_hdr,
        json={"target_stage": "mating", "mating_date": mating_date.isoformat(), "mating_type": "natural"},
    )
    assert mating.status_code == 200
    expected_farrow = (mating_date + timedelta(days=114)).isoformat()
    assert mating.json()["expected_farrowing_date"] == expected_farrow

    # Valid mating -> pregnancy
    preg = client.patch(
        f"/api/v1/breeding/{br_id}/stage",
        headers=mgr_hdr,
        json={
            "target_stage": "pregnancy",
            "pregnancy_check_date": preg_date.isoformat(),
            "pregnancy_confirmed": True,
        },
    )
    assert preg.status_code == 200

    # Backwards pregnancy -> heat rejected
    backwards = client.patch(
        f"/api/v1/breeding/{br_id}/stage",
        headers=mgr_hdr,
        json={"target_stage": "heat"},
    )
    assert backwards.status_code == 422

    # Farrowing count validation: born_alive + stillborn + mummified > total_born rejected
    bad_farrow = client.post(
        "/api/v1/farrowing",
        headers=mgr_hdr,
        json={
            "breeding_record_id": br_id,
            "sow_id": sow_id,
            "actual_farrowing_date": farrow_date.isoformat(),
            "total_born": 8,
            "born_alive": 7,
            "stillborn": 2,
            "mummified": 0,
        },
    )
    assert bad_farrow.status_code == 422

    # Valid farrowing creation updates sow parity_count & breeding stage
    good_farrow = client.post(
        "/api/v1/farrowing",
        headers=mgr_hdr,
        json={
            "breeding_record_id": br_id,
            "sow_id": sow_id,
            "actual_farrowing_date": farrow_date.isoformat(),
            "total_born": 10,
            "born_alive": 9,
            "stillborn": 1,
            "mummified": 0,
            "avg_birth_weight_kg": 1.35,
            "weaning_date": wean_date.isoformat(),
            "weaned_count": 9,
            "post_farrowing_sow_condition": "Good",
        },
    )
    assert good_farrow.status_code == 201

    sow_after = client.get(f"/api/v1/pigs/{sow_id}", headers=mgr_hdr).json()
    assert sow_after["parity_count"] == 1
    assert sow_after["reproductive_status"] == "weaned"

    # Complete lifecycle to next_breeding
    next_br = client.patch(
        f"/api/v1/breeding/{br_id}/stage",
        headers=mgr_hdr,
        json={
            "target_stage": "next_breeding",
            "next_recommended_breeding_date": (wean_date + timedelta(days=5)).isoformat(),
        },
    )
    assert next_br.status_code == 200
    assert next_br.json()["lifecycle_stage"] == "next_breeding"

    # Breed performance reflects live farrowing data
    perf = client.get("/api/v1/breeds/performance", headers=mgr_hdr)
    assert perf.status_code == 200
    row = perf.json()[0]
    assert row["total_farrowings"] == 1
    assert row["avg_total_born"] == 10.0
    assert row["conception_rate_pct"] == 100.0

    # Hard-deleting sow with linked history is blocked (409); ?archive=true succeeds
    assert client.delete(f"/api/v1/pigs/{sow_id}", headers=mgr_hdr).status_code == 409
    assert client.delete(f"/api/v1/pigs/{sow_id}?archive=true", headers=mgr_hdr).status_code == 200


def test_vaccination_health_purchase_biosecurity_and_audit(client_and_db) -> None:
    client, _ = client_and_db
    tokens = _bootstrap_users(client)
    admin_hdr = _auth_header(tokens["admin"])
    mgr_hdr = _auth_header(tokens["farm_manager"])
    vet_hdr = _auth_header(tokens["veterinarian"])

    breed_id = client.post(
        "/api/v1/breeds", headers=mgr_hdr, json={"breed_code": "BR-OPS", "breed_name": "Ops Breed"}
    ).json()["id"]
    loc_id = client.post(
        "/api/v1/locations",
        headers=mgr_hdr,
        json={"location_code": "QUAR-01", "name": "Quarantine Zone", "zone_type": "quarantine"},
    ).json()["id"]
    pig_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={"pig_code": "OPS-PIG-1", "breed_id": breed_id, "gender": "female"},
    ).json()["id"]

    # Vaccination creation + completion with user-entered interval_days
    vacc = client.post(
        "/api/v1/vaccinations",
        headers=vet_hdr,
        json={
            "pig_id": pig_id,
            "location_id": loc_id,
            "vaccine_name": "FMD Booster",
            "disease_target": "Foot and Mouth",
            "dosage_ml": 2.0,
            "scheduled_date": date.today().isoformat(),
            "status": "scheduled",
        },
    )
    assert vacc.status_code == 201
    vacc_id = vacc.json()["id"]

    done_date = date.today()
    comp = client.patch(
        f"/api/v1/vaccinations/{vacc_id}/complete",
        headers=vet_hdr,
        json={
            "administered_date": done_date.isoformat(),
            "interval_days": 180,
            "batch_number": "BATCH-99",
        },
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"
    assert comp.json()["next_due_date"] == (done_date + timedelta(days=180)).isoformat()

    # Health record with quarantine_applied=True updates pig health_status + logs biosecurity event
    health_res = client.post(
        "/api/v1/health",
        headers=vet_hdr,
        json={
            "pig_id": pig_id,
            "location_id": loc_id,
            "record_date": date.today().isoformat(),
            "event_type": "quarantine",
            "symptoms": "Fever observed manually",
            "body_temperature_c": 40.5,
            "quarantine_applied": True,
            "veterinarian_name": "Dr. Rao",
        },
    )
    assert health_res.status_code == 201
    assert client.get(f"/api/v1/pigs/{pig_id}", headers=vet_hdr).json()["health_status"] == "quarantined"

    # GET /api/v1/health with auth lists health records; unauthenticated without params stays Stage 1 health
    assert client.get("/api/v1/health").json()["status"] == "ok"
    auth_health_list = client.get("/api/v1/health", headers=vet_hdr)
    assert auth_health_list.status_code == 200
    assert auth_health_list.json()["total"] == 1

    # Purchase total_cost calculation and validation
    bad_pur = client.post(
        "/api/v1/purchases",
        headers=mgr_hdr,
        json={
            "purchase_date": date.today().isoformat(),
            "category": "medicine",
            "item_name": "Disinfectant",
            "quantity": 10,
            "unit": "liters",
            "unit_cost": 150.0,
            "total_cost": 999.0,
        },
    )
    assert bad_pur.status_code == 422

    pur = client.post(
        "/api/v1/purchases",
        headers=mgr_hdr,
        json={
            "purchase_date": date.today().isoformat(),
            "category": "biosecurity_supply",
            "item_name": "Virkon Disinfectant",
            "quantity": 12.5,
            "unit": "kg",
            "unit_cost": 200.0,
        },
    )
    assert pur.status_code == 201
    assert pur.json()["total_cost"] == 2500.0

    summary = client.get("/api/v1/purchases/summary", headers=mgr_hdr)
    assert summary.status_code == 200
    assert summary.json()["total_spend"] == 2500.0

    # Biosecurity event creation (disinfection + movement) and resolution
    bio = client.post(
        "/api/v1/biosecurity/events",
        headers=mgr_hdr,
        json={
            "location_id": loc_id,
            "pig_id": pig_id,
            "event_category": "disinfection",
            "severity": "medium",
            "compliance_passed": False,
            "description": "Footbath solution required replacement",
        },
    )
    assert bio.status_code == 201
    bio_id = bio.json()["id"]

    resolved = client.patch(
        f"/api/v1/biosecurity/events/{bio_id}/resolve",
        headers=mgr_hdr,
        json={"corrective_action": "Replaced footbath disinfectant"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["resolved"] is True

    # Audit logs recorded and contain zero sensitive password/token values
    audits = client.get("/api/v1/audit-logs?page_size=50", headers=admin_hdr)
    assert audits.status_code == 200
    audit_items = audits.json()["items"]
    assert len(audit_items) >= 8
    raw_audit_text = str(audit_items).lower()
    assert "adminpassword123" not in raw_audit_text
    assert "hashed_password" not in raw_audit_text
