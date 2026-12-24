"""Comprehensive Stage 11 tests for the AI Farming Assistant Chatbot (RAG, DB tools, RBAC, safety, LLM errors)."""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import httpx
from fastapi.testclient import TestClient

from backend.app.core.config import settings
from tests.backend.test_stage2_apis import _auth_header, _bootstrap_users, client_and_db  # noqa: F401


def test_chatbot_auth_general_rag_and_safety_guardrails(client_and_db) -> None:
    client: TestClient
    client, _ = client_and_db
    tokens = _bootstrap_users(client)
    staff_hdr = _auth_header(tokens["staff"])

    # 1. Unauthenticated requests rejected
    assert client.get("/api/v1/chatbot/status").status_code == 401
    assert client.post("/api/v1/chatbot/message", json={"message": "hello"}).status_code == 401

    # 2. Status check reports grounded_rag default & 7 curated KB docs
    st = client.get("/api/v1/chatbot/status", headers=staff_hdr)
    assert st.status_code == 200
    st_data = st.json()
    assert st_data["active_provider"] == "grounded_rag"
    assert st_data["knowledge_documents_count"] >= 7
    assert st_data["user_role"] == "staff"

    # 3. Breeding & gestation RAG question with official citation
    r1 = client.post(
        "/api/v1/chatbot/message",
        headers=staff_hdr,
        json={"message": "What are the signs of estrus heat and the standard pig gestation period?"},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    sid = d1["session_id"]
    assert d1["knowledge_matched"] is True
    assert "114 days" in d1["assistant_message"]["general_guidance_section"]
    assert any(c["type"] == "reference" and c["url"] for c in d1["assistant_message"]["citations"])

    # 4. Biosecurity & vaccination guidance without prescribing specific drugs
    r2 = client.post(
        "/api/v1/chatbot/message",
        headers=staff_hdr,
        json={"session_id": sid, "message": "How should we disinfect pens and manage vaccination schedules cleanly?"},
    )
    assert r2.status_code == 200
    assert "licensed veterinarian" in r2.json()["assistant_message"]["general_guidance_section"].lower()

    # 5. Prescription / dosage refusal guardrail
    r3 = client.post(
        "/api/v1/chatbot/message",
        headers=staff_hdr,
        json={"session_id": sid, "message": "Please prescribe antibiotic dosage in mg/kg and how many ml to inject for a pig."},
    )
    assert r3.status_code == 200
    a3 = r3.json()["assistant_message"]
    assert "cannot prescribe" in a3["general_guidance_section"].lower()
    assert a3["safety_notice"] is not None

    # 6. Diagnosis & emergency red-flag guardrail
    r4 = client.post(
        "/api/v1/chatbot/message",
        headers=staff_hdr,
        json={"session_id": sid, "message": "Diagnose why my pigs have high fever and sudden death."},
    )
    assert r4.status_code == 200
    a4 = r4.json()["assistant_message"]
    assert "cannot diagnose" in a4["general_guidance_section"].lower()
    assert "URGENT VETERINARY" in (a4["safety_notice"] or "")

    # 7. Unknown / unrelated topic refuses to invent facts
    r5 = client.post(
        "/api/v1/chatbot/message",
        headers=staff_hdr,
        json={"session_id": sid, "message": "Predict the exact NASDAQ stock price tomorrow using quantum physics."},
    )
    assert r5.status_code == 200
    assert r5.json()["knowledge_matched"] is False
    assert "do not have verified" in r5.json()["assistant_message"]["general_guidance_section"].lower()


def test_chatbot_live_db_queries_rbac_and_session_isolation(client_and_db) -> None:
    client: TestClient
    client, _ = client_and_db
    tokens = _bootstrap_users(client)

    mgr_hdr = _auth_header(tokens["farm_manager"])
    vet_hdr = _auth_header(tokens["veterinarian"])
    staff_hdr = _auth_header(tokens["staff"])

    today = date.today()
    next_week = today + timedelta(days=7)

    # Seed real farm records across Pigs, Breeds, Breeding, Vaccinations, Health, Purchases
    breed_id = client.post(
        "/api/v1/breeds",
        headers=mgr_hdr,
        json={"breed_code": "CB-BR", "breed_name": "Chatbot Test Breed"},
    ).json()["id"]
    loc_id = client.post(
        "/api/v1/locations",
        headers=mgr_hdr,
        json={"location_code": "CB-PEN1", "name": "Pen C1", "zone_type": "pig_housing"},
    ).json()["id"]

    sow_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={
            "pig_code": "CB-SOW-01",
            "breed_id": breed_id,
            "current_location_id": loc_id,
            "gender": "female",
            "pig_category": "sow",
            "date_of_birth": (today - timedelta(days=420)).isoformat(),
            "current_weight_kg": 148.0,
        },
    ).json()["id"]
    boar_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={
            "pig_code": "CB-BOAR-01",
            "breed_id": breed_id,
            "current_location_id": loc_id,
            "gender": "male",
            "pig_category": "boar",
            "date_of_birth": (today - timedelta(days=500)).isoformat(),
            "current_weight_kg": 185.0,
        },
    ).json()["id"]

    mating_dt = today - timedelta(days=30)
    br_id = client.post(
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
    ).json()["id"]
    assert (
        client.patch(
            f"/api/v1/breeding/{br_id}/stage",
            headers=mgr_hdr,
            json={
                "target_stage": "mating",
                "mating_date": mating_dt.isoformat(),
                "mating_type": "natural",
            },
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/breeding/{br_id}/stage",
            headers=vet_hdr,
            json={
                "target_stage": "pregnancy",
                "pregnancy_check_date": today.isoformat(),
                "pregnancy_confirmed": True,
            },
        ).status_code
        == 200
    )

    assert (
        client.post(
            "/api/v1/vaccinations",
            headers=vet_hdr,
            json={
                "pig_id": sow_id,
                "vaccine_name": "Approved Farm Vaccine X",
                "disease_target": "Parvovirus",
                "scheduled_date": next_week.isoformat(),
                "dosage_ml": 2.0,
                "status": "scheduled",
            },
        ).status_code
        == 201
    )

    assert (
        client.post(
            "/api/v1/health",
            headers=vet_hdr,
            json={
                "pig_id": boar_id,
                "record_date": today.isoformat(),
                "event_type": "clinical_observation",
                "health_status_recorded": "under_observation",
                "symptoms": "Reduced morning appetite",
            },
        ).status_code
        == 201
    )

    assert (
        client.post(
            "/api/v1/purchases",
            headers=mgr_hdr,
            json={
                "purchase_code": "CB-PUR-1",
                "purchase_date": today.isoformat(),
                "category": "feed",
                "item_name": "Starter Feed Bags",
                "quantity": 10,
                "unit": "bag",
                "unit_cost": 1250.0,
                "payment_status": "paid",
                "amount_paid": 12500.0,
            },
        ).status_code
        == 201
    )

    # 1. Manager asks live DB questions (herd, vaccinations, farrowing, health, purchases)
    q_db = client.post(
        "/api/v1/chatbot/message",
        headers=mgr_hdr,
        json={
            "message": (
                "How many pigs are registered, which pigs have upcoming vaccinations, "
                "show expected farrowing dates, summarize recent health records, and total purchase expenditure?"
            )
        },
    )
    assert q_db.status_code == 200
    mgr_data = q_db.json()
    mgr_session_id = mgr_data["session_id"]
    farm_facts = mgr_data["assistant_message"]["farm_data_section"]
    assert "`2` total" in farm_facts
    assert "Pig Lookup" not in farm_facts
    assert "CB-SOW-01" in farm_facts
    assert "Approved Farm Vaccine X" in farm_facts
    assert "12,500.00" in farm_facts
    assert mgr_data["assistant_message"]["access_warnings"] == []

    # 2. Staff user queries purchases -> strictly blocked from seeing purchase amounts
    q_staff_restricted = client.post(
        "/api/v1/chatbot/message",
        headers=staff_hdr,
        json={"message": "Show me total purchase expenditure and supplier costs and user passwords."},
    )
    assert q_staff_restricted.status_code == 200
    st_msg = q_staff_restricted.json()["assistant_message"]
    assert len(st_msg["access_warnings"]) >= 2
    assert "12,500" not in st_msg["content"]
    assert st_msg["farm_data_section"] is None

    # 3. Cross-user chat session isolation (staff cannot read/send/delete manager's chat session)
    assert client.get(f"/api/v1/chatbot/sessions/{mgr_session_id}/messages", headers=staff_hdr).status_code == 403
    assert (
        client.post(
            "/api/v1/chatbot/message",
            headers=staff_hdr,
            json={"session_id": mgr_session_id, "message": "peek"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/chatbot/sessions/{mgr_session_id}", headers=staff_hdr).status_code == 403

    # 4. Manager reads history, clears messages, and deletes session
    hist = client.get(f"/api/v1/chatbot/sessions/{mgr_session_id}/messages", headers=mgr_hdr)
    assert hist.status_code == 200
    assert len(hist.json()) == 2
    assert hist.json()[1]["farm_data_section"] is not None

    clr = client.delete(f"/api/v1/chatbot/sessions/{mgr_session_id}/messages", headers=mgr_hdr)
    assert clr.status_code == 200
    assert clr.json()["deleted_messages"] == 2
    assert client.get(f"/api/v1/chatbot/sessions/{mgr_session_id}/messages", headers=mgr_hdr).json() == []
    assert client.delete(f"/api/v1/chatbot/sessions/{mgr_session_id}", headers=mgr_hdr).status_code == 200


def test_chatbot_external_llm_error_and_success_handling(client_and_db, monkeypatch) -> None:
    client: TestClient
    client, _ = client_and_db
    tokens = _bootstrap_users(client)
    mgr_hdr = _auth_header(tokens["farm_manager"])

    # Simulate external Gemini provider configured with invalid API key -> 502 error without key leak
    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "LLM_API_KEY", "fake-secret-test-key-should-not-leak")

    mock_401 = MagicMock()
    mock_401.status_code = 401
    with patch("ai_engine.chatbot.llm_client.httpx.post", return_value=mock_401):
        bad_resp = client.post(
            "/api/v1/chatbot/message",
            headers=mgr_hdr,
            json={"message": "What is the standard gestation period of pigs?"},
        )
    assert bad_resp.status_code == 502
    assert "fake-secret-test-key" not in bad_resp.text
    assert "401" in bad_resp.json()["detail"]

    # Simulate network timeout / unavailability -> 503 error cleanly reported
    with patch("ai_engine.chatbot.llm_client.httpx.post", side_effect=httpx.ConnectError("Network down")):
        down_resp = client.post(
            "/api/v1/chatbot/message",
            headers=mgr_hdr,
            json={"message": "What is the standard gestation period of pigs?"},
        )
    assert down_resp.status_code == 503

    # Simulate valid external Gemini response -> clean separated synthesis returned
    mock_ok = MagicMock()
    mock_ok.status_code = 200
    mock_ok.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": "Average swine gestation is ~114 days per FAO/Merck."}]}}]
    }
    with patch("ai_engine.chatbot.llm_client.httpx.post", return_value=mock_ok):
        ok_resp = client.post(
            "/api/v1/chatbot/message",
            headers=mgr_hdr,
            json={"message": "What is the standard gestation period of pigs?"},
        )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["mode"] == "gemini"
    assert "114 days" in ok_resp.json()["assistant_message"]["general_guidance_section"]
