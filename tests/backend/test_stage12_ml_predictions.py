"""Stage 13 ML training, evaluation, artifact persistence, API validation, and RBAC tests."""

from __future__ import annotations

import random
from datetime import date, timedelta

from fastapi.testclient import TestClient

from ai_engine.models.predictors import (
    analyze_sequential_breeding,
    predict_breeding_success,
    predict_farrowing_date,
    predict_litter_size,
)
from ai_engine.training.train_breeding_models import train_reproductive_suite
from database.models import BreedMaster, BreedingRecord, FarrowingRecord, PigMaster
from tests.backend.test_stage2_apis import _auth_header, _bootstrap_users, client_and_db  # noqa: F401


def test_ml_apis_honest_empty_gate_hotpig_inference_and_rbac(client_and_db, tmp_path) -> None:
    client: TestClient
    client, db_factory = client_and_db
    tokens = _bootstrap_users(client)

    mgr_hdr = _auth_header(tokens["farm_manager"])
    vet_hdr = _auth_header(tokens["veterinarian"])
    staff_hdr = _auth_header(tokens["staff"])

    # 1. Auth & RBAC enforcement
    assert client.get("/api/v1/predictions/overview").status_code == 401
    assert client.get("/api/v1/predictions/overview", headers=staff_hdr).status_code == 403
    assert (
        client.post(
            "/api/v1/predictions/heat-stress-risk",
            headers=staff_hdr,
            json={
                "mean_feed_g_per_min": 1.0,
                "mean_standing_pct": 10.0,
                "mean_seating_pct": 5.0,
                "mean_lying_pct": 80.0,
                "mean_eating_pct": 2.0,
                "mean_drinking_pct": 10.0,
                "mean_cuddling_pct": 0.5,
                "mean_curious_pct": 1.0,
                "idle_rate": 0.75,
                "active_rate": 0.15,
                "is_day_share": 1.0,
            },
        ).status_code
        == 403
    )

    # 2. Invalid input rejection (mean_lying_pct > 100)
    bad_hp = client.post(
        "/api/v1/predictions/heat-stress-risk",
        headers=vet_hdr,
        json={
            "mean_feed_g_per_min": 1.0,
            "mean_standing_pct": 10.0,
            "mean_seating_pct": 5.0,
            "mean_lying_pct": 150.0,
            "mean_eating_pct": 2.0,
            "mean_drinking_pct": 10.0,
            "mean_cuddling_pct": 0.5,
            "mean_curious_pct": 1.0,
            "idle_rate": 0.75,
            "active_rate": 0.15,
            "is_day_share": 1.0,
        },
    )
    assert bad_hp.status_code == 422

    # 3. Live HotPig XGBoost inference using pre-saved artifact (no startup retraining)
    ov = client.get("/api/v1/predictions/overview", headers=mgr_hdr)
    assert ov.status_code == 200
    ov_data = ov.json()
    hp_card = next(m for m in ov_data["models"] if m["key"] == "heat_stress_behaviour")
    assert hp_card["status"] == "trained"
    assert hp_card["metrics"]["xgboost"]["accuracy"] > 0.70

    hp_pred = client.post(
        "/api/v1/predictions/heat-stress-risk",
        headers=vet_hdr,
        json={
            "mean_feed_g_per_min": 0.7,
            "mean_standing_pct": 7.0,
            "mean_seating_pct": 5.0,
            "mean_lying_pct": 84.0,
            "mean_eating_pct": 2.0,
            "mean_drinking_pct": 14.5,
            "mean_cuddling_pct": 0.2,
            "mean_curious_pct": 1.0,
            "idle_rate": 0.78,
            "active_rate": 0.10,
            "is_day_share": 1.0,
        },
    )
    assert hp_pred.status_code == 200
    hp_json = hp_pred.json()
    assert hp_json["status"] == "predicted"
    assert 0.0 <= hp_json["heat_stress_shift_probability"] <= 1.0
    assert "cannot measure core body temperature" in hp_json["disclaimer"].lower()

    # 4. Seed one sow & breed to test honest unavailable predictions + 114d farrowing baseline
    breed_id = client.post(
        "/api/v1/breeds",
        headers=mgr_hdr,
        json={"breed_code": "ML-BR", "breed_name": "ML Test Breed", "avg_gestation_days": 114},
    ).json()["id"]
    sow_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={"pig_code": "ML-SOW-1", "breed_id": breed_id, "gender": "female", "pig_category": "sow"},
    ).json()["id"]

    # Check isolated training audit refuses to fabricate on insufficient DB
    with db_factory() as db:
        empty_art = tmp_path / "empty_arts"
        rep = train_reproductive_suite(db, artifacts_dir=empty_art, persist_db_runs=False)
        assert rep["models"]["breeding_success"]["status"] == "insufficient_data"
        assert rep["models"]["litter_size"]["status"] == "insufficient_data"
        assert rep["models"]["farrowing_date"]["status"] == "baseline_formula_only"
        assert rep["models"]["sequential_breeding"]["lstm_feasible"] is False
        assert not (empty_art / "breeding_success_xgb.joblib").exists()

        # Verify predictors return honest model_unavailable (no fake probability or litter count)
        no_conc = predict_breeding_success(
            db,
            sow_id=sow_id,
            boar_id=None,
            breed_id=breed_id,
            cycle_number=1,
            mating_type="natural",
            mating_date=date.today(),
            user_id=None,
            artifacts_dir=empty_art,
        )
        assert no_conc["status"] == "model_unavailable"
        assert no_conc["conception_probability"] is None

        no_lit = predict_litter_size(
            db,
            sow_id=sow_id,
            boar_id=None,
            breed_id=breed_id,
            cycle_number=1,
            mating_type="natural",
            mating_date=date.today(),
            user_id=None,
            artifacts_dir=empty_art,
        )
        assert no_lit["status"] == "model_unavailable"
        assert no_lit["estimated_total_born"] is None

    # 5. Live Farrowing Date biological baseline endpoint & history logging
    mating_dt = date(2026, 6, 1)
    fd_resp = client.post(
        "/api/v1/predictions/farrowing-date",
        headers=mgr_hdr,
        json={"mating_date": mating_dt.isoformat(), "breed_id": breed_id, "sow_id": sow_id},
    )
    assert fd_resp.status_code == 200
    fd_data = fd_resp.json()
    assert fd_data["status"] == "baseline_formula_only"
    assert fd_data["baseline_expected_date"] == (mating_dt + timedelta(days=114)).isoformat()

    hist_resp = client.get("/api/v1/predictions/history", headers=mgr_hdr)
    assert hist_resp.status_code == 200
    assert len(hist_resp.json()) >= 2


def test_reproductive_xgb_training_evaluation_and_saved_artifact_loading(client_and_db, tmp_path) -> None:
    """Verify full training, sow-grouped evaluation metrics, baseline comparisons, and saved inference
    on an isolated test DB populated above training thresholds (>=200 breeding, >=150 farrowing, >=100 gestation)."""
    _client, db_factory = client_and_db
    rng = random.Random(42)

    with db_factory() as db:
        br1 = BreedMaster(breed_code="T-LW", breed_name="Test Large White", avg_gestation_days=114)
        br2 = BreedMaster(breed_code="T-DU", breed_name="Test Duroc", avg_gestation_days=115)
        db.add_all([br1, br2])
        db.flush()

        boar = PigMaster(
            pig_code="TB-BOAR-1",
            breed_id=br1.id,
            gender="male",
            pig_category="boar",
            date_of_birth=date(2022, 1, 15),
            current_weight_kg=210.0,
        )
        db.add(boar)
        db.flush()

        sows: list[PigMaster] = []
        for idx in range(1, 61):
            b_obj = br1 if idx % 2 == 0 else br2
            sow = PigMaster(
                pig_code=f"TB-SOW-{idx:03d}",
                breed_id=b_obj.id,
                gender="female",
                pig_category="sow",
                date_of_birth=date(2022, 3, 1) + timedelta(days=idx * 5),
                current_weight_kg=135.0 + (idx % 30),
                parity_count=4,
            )
            sows.append(sow)
            db.add(sow)
        db.flush()

        base_date = date(2023, 1, 10)
        for s_idx, sow in enumerate(sows):
            for cyc in range(1, 5):  # 60 * 4 = 240 breeding records (< 500 LSTM gate)
                mdate = base_date + timedelta(days=(s_idx * 3) + (cyc - 1) * 155)
                conceived = not ((s_idx + cyc) % 4 == 0)  # ~75% conception rate
                mtype = "artificial_insemination" if cyc % 2 == 0 else "natural"
                brec = BreedingRecord(
                    sow_id=sow.id,
                    boar_id=boar.id,
                    breed_id=sow.breed_id,
                    cycle_number=cyc,
                    lifecycle_stage="weaning" if conceived else "next_breeding",
                    heat_detected_date=mdate - timedelta(days=1),
                    mating_date=mdate,
                    mating_type=mtype,
                    pregnancy_check_date=mdate + timedelta(days=28),
                    pregnancy_confirmed=conceived,
                    expected_farrowing_date=mdate + timedelta(days=114),
                    conception_success=conceived,
                )
                db.add(brec)
                db.flush()

                if conceived:  # ~180 farrowing & paired gestation records (>=150 and >=100)
                    gest_days = (114 if sow.breed_id == br1.id else 115) + rng.choice([-1, 0, 0, 1])
                    total_b = 9 + (cyc % 3) + (1 if sow.breed_id == br1.id else 0) + rng.choice([0, 1])
                    alive_b = max(1, total_b - rng.choice([0, 0, 1]))
                    db.add(
                        FarrowingRecord(
                            breeding_record_id=brec.id,
                            sow_id=sow.id,
                            actual_farrowing_date=mdate + timedelta(days=gest_days),
                            total_born=total_b,
                            born_alive=alive_b,
                            stillborn=total_b - alive_b,
                            mummified=0,
                            post_farrowing_sow_condition="healthy",
                        )
                    )
        db.commit()

        art_dir = tmp_path / "trained_repro"
        rep = train_reproductive_suite(
            db,
            artifacts_dir=art_dir,
            dataset_source_label="pytest_isolated_farm_history",
            persist_db_runs=True,
        )

        # Verify Models A, B, C trained cleanly and D deferred LSTM honestly
        m_a = rep["models"]["breeding_success"]
        m_b = rep["models"]["litter_size"]
        m_c = rep["models"]["farrowing_date"]
        m_d = rep["models"]["sequential_breeding"]

        assert m_a["status"] == "trained"
        assert (art_dir / "breeding_success_xgb.joblib").exists()
        assert "accuracy" in m_a["metrics"]["xgboost"]
        assert "confusion_matrix" in m_a["metrics"]["xgboost"]
        assert "baseline_logistic" in m_a["metrics"]

        assert m_b["status"] == "trained"
        assert (art_dir / "litter_size_xgb.joblib").exists()
        assert "mae" in m_b["metrics"]["xgboost"]
        assert "rmse" in m_b["metrics"]["xgboost"]
        assert "r2" in m_b["metrics"]["xgboost"]
        assert "baseline_ridge" in m_b["metrics"]

        assert m_c["status"] == "trained"
        assert (art_dir / "farrowing_date_xgb.joblib").exists()
        assert "baseline_breed_114d" in m_c["metrics"]

        assert m_d["lstm_feasible"] is False
        assert m_d["status"] == "alternative_trained_lstm_deferred"
        assert (art_dir / "sequential_breeding_markov.joblib").exists()

        # Verify saved artifacts load and predict cleanly without retraining
        test_sow_id = sows[0].id
        p_conc = predict_breeding_success(
            db,
            sow_id=test_sow_id,
            boar_id=boar.id,
            breed_id=sows[0].breed_id,
            cycle_number=5,
            mating_type="natural",
            mating_date=date(2026, 6, 1),
            user_id=None,
            artifacts_dir=art_dir,
        )
        assert p_conc["status"] == "predicted"
        assert 0.0 <= p_conc["conception_probability"] <= 1.0

        p_lit = predict_litter_size(
            db,
            sow_id=test_sow_id,
            boar_id=boar.id,
            breed_id=sows[0].breed_id,
            cycle_number=5,
            mating_type="natural",
            mating_date=date(2026, 6, 1),
            user_id=None,
            artifacts_dir=art_dir,
        )
        assert p_lit["status"] == "predicted"
        assert 1.0 <= p_lit["estimated_total_born"] <= 25.0

        p_far = predict_farrowing_date(
            db,
            mating_date=date(2026, 6, 1),
            breed_id=sows[0].breed_id,
            sow_id=test_sow_id,
            breeding_record_id=None,
            cycle_number=5,
            mating_type="natural",
            user_id=None,
            artifacts_dir=art_dir,
        )
        assert p_far["status"] == "predicted"
        assert p_far["ml_expected_date"] is not None
        assert p_far["historical_actual_comparison"]["paired_cycles"] >= 100

        p_seq = analyze_sequential_breeding(
            db,
            sow_id=test_sow_id,
            user_id=None,
            artifacts_dir=art_dir,
        )
        assert p_seq["lstm_feasible"] is False
        assert p_seq["status"] == "alternative_active_lstm_deferred"
        assert len(p_seq["timeline"]) == 4
        assert 0.0 <= p_seq["alternative_next_cycle_probability"] <= 1.0
