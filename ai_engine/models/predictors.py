"""Safe cached artifact loader and ML inference service for PigFarm AI Prediction Centre.

Never retrains models at application startup. Never fabricates predictions or fake
performance metrics when required farm training thresholds are not yet met.
"""

from __future__ import annotations

import json
import threading
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ai_engine.preprocessing.breeding_features import (
    HOTPIG_FEATURE_COLUMNS,
    extract_breeding_farrowing_dataset,
)
from ai_engine.training.data_audit import audit_farm_and_public_datasets
from database.models import (
    AIPrediction,
    BreedMaster,
    BreedingRecord,
    FarrowingRecord,
    MLModelRun,
    PigMaster,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ARTIFACTS_DIR = PROJECT_ROOT / "ai_engine" / "artifacts"

_ARTIFACT_LOCK = threading.Lock()
_ARTIFACT_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

ESTIMATE_DISCLAIMER = (
    "Decision-support estimate only — not a biological guarantee or veterinary diagnosis."
)
HOTPIG_DISCLAIMER = (
    "Behavioural shift estimate derived from INRAE HotPig ambient-condition telemetry; "
    "cannot measure core body temperature or replace veterinary assessment."
)


def _load_joblib_cached(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    mtime = path.stat().st_mtime
    key = str(path.resolve())
    with _ARTIFACT_LOCK:
        cached = _ARTIFACT_CACHE.get(key)
        if cached and cached[0] == mtime:
            return cached[1]
        loaded = joblib.load(path)
        _ARTIFACT_CACHE[key] = (mtime, loaded)
        return loaded


def _load_json_safe(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _compute_actual_farrowing_comparison(db: Session) -> dict[str, Any]:
    """Compare 114-day / breed baseline against any actual completed farrowing records in DB."""
    df = extract_breeding_farrowing_dataset(db)
    if df.empty:
        return {"paired_cycles": 0, "baseline_mae_days": None, "baseline_rmse_days": None, "comparisons": []}
    paired = df[df["target_gestation_days"].notna()].copy()
    if paired.empty:
        return {"paired_cycles": 0, "baseline_mae_days": None, "baseline_rmse_days": None, "comparisons": []}

    abs_errs = np.abs(paired["target_gestation_days"] - paired["breed_avg_gestation_days"])
    sq_errs = (paired["target_gestation_days"] - paired["breed_avg_gestation_days"]) ** 2
    items = []
    for _, r in paired.tail(10).iterrows():
        est_date = (
            r["mating_date"] + timedelta(days=int(r["breed_avg_gestation_days"]))
            if r["mating_date"]
            else None
        )
        items.append(
            {
                "breeding_record_id": int(r["breeding_record_id"]),
                "sow_id": int(r["sow_id"]),
                "mating_date": str(r["mating_date"]),
                "baseline_expected_date": str(est_date) if est_date else None,
                "actual_farrowing_date": str(r["actual_farrowing_date"]),
                "actual_gestation_days": int(r["target_gestation_days"]),
                "baseline_error_days": int(r["target_gestation_days"] - r["breed_avg_gestation_days"]),
            }
        )
    return {
        "paired_cycles": int(len(paired)),
        "baseline_mae_days": round(float(abs_errs.mean()), 2),
        "baseline_rmse_days": round(float(np.sqrt(sq_errs.mean())), 2),
        "comparisons": items,
    }


def _extract_single_breeding_row(
    db: Session,
    *,
    sow_id: int,
    boar_id: int | None,
    breed_id: int | None,
    cycle_number: int | None,
    mating_type: str,
    mating_date: date | None,
) -> tuple[pd.DataFrame, PigMaster, PigMaster | None, BreedMaster, dict[str, Any]]:
    sow = db.query(PigMaster).filter(PigMaster.id == sow_id).first()
    if sow is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected sow was not found.")
    if sow.gender != "female":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="sow_id must reference a female pig.")

    boar: PigMaster | None = None
    if boar_id is not None:
        if boar_id == sow_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="boar_id cannot equal sow_id.")
        boar = db.query(PigMaster).filter(PigMaster.id == boar_id).first()
        if boar is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected boar was not found.")
        if boar.gender != "male":
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="boar_id must reference a male pig.")

    resolved_breed_id = breed_id if breed_id is not None else sow.breed_id
    breed = db.query(BreedMaster).filter(BreedMaster.id == resolved_breed_id).first()
    if breed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected breed was not found.")

    ref_date = mating_date or date.today()
    sow_age_days = (
        float((ref_date - sow.date_of_birth).days)
        if (sow.date_of_birth and ref_date >= sow.date_of_birth)
        else np.nan
    )
    boar_age_days = (
        float((ref_date - boar.date_of_birth).days)
        if (boar and boar.date_of_birth and ref_date >= boar.date_of_birth)
        else np.nan
    )

    sow_cycles = (
        db.query(BreedingRecord)
        .filter(BreedingRecord.sow_id == sow.id)
        .order_by(BreedingRecord.cycle_number.asc(), BreedingRecord.id.asc())
        .all()
    )
    sow_outcomes = [
        int(bool(c.conception_success if c.conception_success is not None else c.pregnancy_confirmed))
        for c in sow_cycles
        if (c.conception_success is not None or c.pregnancy_confirmed is not None)
    ]
    sow_farrowings = (
        db.query(FarrowingRecord)
        .filter(FarrowingRecord.sow_id == sow.id)
        .order_by(FarrowingRecord.actual_farrowing_date.asc())
        .all()
    )
    last_farrow = sow_farrowings[-1].actual_farrowing_date if sow_farrowings else None
    days_since_last = float((ref_date - last_farrow).days) if (last_farrow and ref_date >= last_farrow) else np.nan

    boar_outcomes: list[int] = []
    if boar is not None:
        boar_cycles = db.query(BreedingRecord).filter(BreedingRecord.boar_id == boar.id).all()
        boar_outcomes = [
            int(bool(c.conception_success if c.conception_success is not None else c.pregnancy_confirmed))
            for c in boar_cycles
            if (c.conception_success is not None or c.pregnancy_confirmed is not None)
        ]

    eff_cycle = cycle_number if cycle_number is not None else (len(sow_cycles) + 1)
    baseline_gest = int(breed.avg_gestation_days or 114)

    row = {
        "cycle_number": float(eff_cycle),
        "sow_age_days": sow_age_days,
        "sow_weight_kg": float(sow.current_weight_kg) if sow.current_weight_kg else np.nan,
        "boar_age_days": boar_age_days,
        "sow_prior_cycles": float(len(sow_outcomes)),
        "sow_prior_conception_rate": float(np.mean(sow_outcomes)) if sow_outcomes else np.nan,
        "boar_prior_cycles": float(len(boar_outcomes)),
        "boar_prior_conception_rate": float(np.mean(boar_outcomes)) if boar_outcomes else np.nan,
        "days_since_last_farrowing": days_since_last,
        "mating_month": float(ref_date.month),
        "breed_avg_gestation_days": float(baseline_gest),
        "breed_code": breed.breed_code,
        "mating_type": mating_type or "natural",
    }
    history_ctx = {
        "sow_pig_code": sow.pig_code,
        "boar_pig_code": boar.pig_code if boar else None,
        "breed_name": breed.breed_name,
        "breed_code": breed.breed_code,
        "cycle_number": eff_cycle,
        "sow_recorded_cycles": len(sow_cycles),
        "sow_prior_conception_rate": round(float(np.mean(sow_outcomes)), 3) if sow_outcomes else None,
        "sow_prior_mean_total_born": (
            round(float(np.mean([f.total_born for f in sow_farrowings])), 2)
            if sow_farrowings
            else None
        ),
    }
    return pd.DataFrame([row]), sow, boar, breed, history_ctx


def get_ml_overview(db: Session, *, artifacts_dir: Path | None = None) -> dict[str, Any]:
    art_dir = artifacts_dir or DEFAULT_ARTIFACTS_DIR
    audit = audit_farm_and_public_datasets(db)
    repro_status = _load_json_safe(art_dir / "reproductive_models_status.json")
    hotpig_metrics = _load_json_safe(art_dir / "hotpig_heatstress_metrics.json")

    sows = (
        db.query(PigMaster)
        .filter(PigMaster.gender == "female", PigMaster.is_active == True)  # noqa: E712
        .order_by(PigMaster.pig_code.asc())
        .all()
    )
    boars = (
        db.query(PigMaster)
        .filter(PigMaster.gender == "male", PigMaster.is_active == True)  # noqa: E712
        .order_by(PigMaster.pig_code.asc())
        .all()
    )
    breeds = db.query(BreedMaster).filter(BreedMaster.is_active == True).order_by(BreedMaster.id.asc()).all()  # noqa: E712

    recent_preds = (
        db.query(AIPrediction)
        .order_by(AIPrediction.created_at.desc(), AIPrediction.id.desc())
        .limit(25)
        .all()
    )
    recent_runs = (
        db.query(MLModelRun)
        .order_by(MLModelRun.trained_at.desc(), MLModelRun.id.desc())
        .limit(10)
        .all()
    )

    art_conception = (art_dir / "breeding_success_xgb.joblib").exists()
    art_litter = (art_dir / "litter_size_xgb.joblib").exists()
    art_gest = (art_dir / "farrowing_date_xgb.joblib").exists()
    art_seq = (art_dir / "sequential_breeding_markov.joblib").exists()
    art_hotpig = (art_dir / "hotpig_heatstress_xgb.joblib").exists()

    farm_aud = audit["farm_database"]
    models_catalog = [
        {
            "key": "breeding_success",
            "title": "A. Breeding / Conception Success Prediction",
            "algorithm": "XGBoost Classifier (vs Logistic & Majority Baselines)",
            "status": "trained" if art_conception else "insufficient_data",
            "artifact_loaded": art_conception,
            "available_samples": farm_aud["conception_labeled_records"],
            "required_minimum": farm_aud["thresholds"]["breeding_success_min"],
            "dataset_source": "SK Swine Farm Operational Database" if art_conception else "None yet (awaiting SK Farm breeding outcomes)",
            "metrics": (repro_status or {}).get("models", {}).get("breeding_success", {}).get("metrics"),
            "note": (
                "Ready for live conception-success probability inference."
                if art_conception
                else f"Needs >= {farm_aud['thresholds']['breeding_success_min']} labeled breeding cycles (currently {farm_aud['conception_labeled_records']}). No fake predictions shown."
            ),
        },
        {
            "key": "litter_size",
            "title": "B. Litter Size Estimation",
            "algorithm": "XGBoost Regressor (vs Ridge & Mean Baselines)",
            "status": "trained" if art_litter else "insufficient_data",
            "artifact_loaded": art_litter,
            "available_samples": farm_aud["litter_size_labeled_records"],
            "required_minimum": farm_aud["thresholds"]["litter_size_min"],
            "dataset_source": "SK Swine Farm Operational Database" if art_litter else "None yet (awaiting SK Farm farrowing records)",
            "metrics": (repro_status or {}).get("models", {}).get("litter_size", {}).get("metrics"),
            "note": (
                "Ready for estimated total-born litter size regression."
                if art_litter
                else f"Needs >= {farm_aud['thresholds']['litter_size_min']} completed farrowing records (currently {farm_aud['litter_size_labeled_records']})."
            ),
        },
        {
            "key": "farrowing_date",
            "title": "C. Expected Farrowing Date Estimation",
            "algorithm": "XGBoost Gestation Residual Regressor + 114-Day Biological Baseline",
            "status": "trained" if art_gest else "baseline_formula_only",
            "artifact_loaded": art_gest,
            "available_samples": farm_aud["paired_gestation_records"],
            "required_minimum": farm_aud["thresholds"]["farrowing_date_min"],
            "dataset_source": "SK Swine Farm Paired Cycles" if art_gest else "Swine Biological Gestation Baseline (~114 days / breed benchmark)",
            "metrics": (repro_status or {}).get("models", {}).get("farrowing_date", {}).get("metrics"),
            "note": (
                "ML gestation length refinement active alongside biological 114-day baseline."
                if art_gest
                else f"Paired mating-farrowing cycles: {farm_aud['paired_gestation_records']}/{farm_aud['thresholds']['farrowing_date_min']}. Uses verified ~114-day breed baseline + biological 111-117d range."
            ),
        },
        {
            "key": "sequential_breeding",
            "title": "D. Sequential Breeding Analysis (LSTM Check)",
            "algorithm": "LSTM Feasibility Gate -> Parity Sequence Trend & Markov Alternative",
            "status": "alternative_trained_lstm_deferred" if art_seq else "insufficient_data",
            "artifact_loaded": art_seq,
            "available_samples": farm_aud["sows_with_3plus_cycles"],
            "required_minimum": farm_aud["thresholds"]["lstm_sequence_min"],
            "dataset_source": "SK Swine Farm Multi-Parity History",
            "metrics": (repro_status or {}).get("models", {}).get("sequential_breeding", {}).get("metrics"),
            "note": (
                f"LSTM skipped honestly (<500 multi-cycle sequences; {farm_aud['sows_with_3plus_cycles']} sows with >=3 cycles). Markov transition alternative active."
                if art_seq
                else f"LSTM refused honestly: 0/{farm_aud['thresholds']['lstm_sequence_min']} sequential episodes ({farm_aud['sows_with_3plus_cycles']} sows with >=3 cycles)."
            ),
        },
        {
            "key": "heat_stress_behaviour",
            "title": "E. Heat-Stress Behavioural Shift Risk (Real Public Data)",
            "algorithm": "XGBoost Classifier (vs Random Forest, Logistic Regression & Dummy Baselines)",
            "status": "trained" if art_hotpig else "insufficient_data",
            "artifact_loaded": art_hotpig,
            "available_samples": (hotpig_metrics or {}).get("split_summary", {}).get("train_windows", 0),
            "required_minimum": 1000,
            "dataset_source": (hotpig_metrics or {}).get("dataset_source", "INRAE HotPig Zenodo 17090997"),
            "metrics": (hotpig_metrics or {}).get("test_metrics"),
            "feature_importance": (hotpig_metrics or {}).get("feature_importance"),
            "split_summary": (hotpig_metrics or {}).get("split_summary"),
            "note": (
                "Trained & evaluated on pig-grouped HotPig splits (P1-P16 train, P17-P20 val, P21-P24 unseen test pigs). Observable behavioural shift score only."
                if art_hotpig
                else "Run train_hotpig_welfare.py to train model artifact."
            ),
        },
    ]

    return {
        "data_audit": audit,
        "models": models_catalog,
        "farrowing_baseline_comparison": _compute_actual_farrowing_comparison(db),
        "form_options": {
            "sows": [{"id": s.id, "pig_code": s.pig_code, "name_or_tag": s.name_or_tag, "breed_id": s.breed_id} for s in sows],
            "boars": [{"id": b.id, "pig_code": b.pig_code, "name_or_tag": b.name_or_tag, "breed_id": b.breed_id} for b in boars],
            "breeds": [
                {
                    "id": br.id,
                    "breed_code": br.breed_code,
                    "breed_name": br.breed_name,
                    "avg_gestation_days": br.avg_gestation_days,
                }
                for br in breeds
            ],
        },
        "recent_predictions": [
            {
                "id": p.id,
                "pig_id": p.pig_id,
                "model_family": p.model_family,
                "task_name": p.task_name,
                "model_version": p.model_version,
                "data_source_label": p.data_source_label,
                "input_features": p.input_features,
                "predicted_output": p.predicted_output,
                "confidence_or_interval": p.confidence_or_interval,
                "disclaimer_text": p.disclaimer_text,
                "created_at": p.created_at,
            }
            for p in recent_preds
        ],
        "model_runs": [
            {
                "id": r.id,
                "model_family": r.model_family,
                "task_name": r.task_name,
                "version_tag": r.version_tag,
                "dataset_source": r.dataset_source,
                "train_samples": r.train_samples,
                "val_samples": r.val_samples,
                "metrics": r.metrics,
                "trained_at": r.trained_at,
            }
            for r in recent_runs
        ],
    }


def predict_breeding_success(
    db: Session,
    *,
    sow_id: int,
    boar_id: int | None,
    breed_id: int | None,
    cycle_number: int | None,
    mating_type: str,
    mating_date: date | None,
    user_id: int | None,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    art_dir = artifacts_dir or DEFAULT_ARTIFACTS_DIR
    X_row, sow, boar, breed, hist_ctx = _extract_single_breeding_row(
        db,
        sow_id=sow_id,
        boar_id=boar_id,
        breed_id=breed_id,
        cycle_number=cycle_number,
        mating_type=mating_type,
        mating_date=mating_date,
    )
    bundle = _load_joblib_cached(art_dir / "breeding_success_xgb.joblib")
    audit = audit_farm_and_public_datasets(db)["farm_database"]

    if bundle is None:
        return {
            "status": "model_unavailable",
            "model_used": None,
            "predicted_conception_success": None,
            "conception_probability": None,
            "confidence_band": None,
            "context": hist_ctx,
            "relevant_factors": [
                f"Sow past recorded conception rate: {hist_ctx['sow_prior_conception_rate'] if hist_ctx['sow_prior_conception_rate'] is not None else 'No history yet'}",
                f"Proposed mating type: {mating_type} (cycle #{hist_ctx['cycle_number']})",
            ],
            "limitation": (
                f"XGBoost Breeding Success classifier is NOT trained because the farm database only has "
                f"{audit['conception_labeled_records']}/200 labeled breeding outcomes. No fake probability returned."
            ),
            "disclaimer": ESTIMATE_DISCLAIMER,
        }

    pipe = bundle["pipeline"]
    prob = float(pipe.predict_proba(X_row[bundle["feature_columns"]])[0][1])
    pred = bool(prob >= 0.5)
    band = "High" if prob >= 0.72 else ("Moderate" if prob >= 0.48 else "Low")

    output = {
        "status": "predicted",
        "model_used": "XGBClassifier (xgb-conception-v1)",
        "predicted_conception_success": pred,
        "conception_probability": round(prob, 4),
        "confidence_band": band,
        "context": hist_ctx,
        "relevant_factors": [
            f"Breed: {breed.breed_code} ({breed.breed_name})",
            f"Cycle #{hist_ctx['cycle_number']} ({mating_type} service)",
            f"Sow weight: {sow.current_weight_kg or 'unrecorded'} kg",
            f"Prior sow conception rate: {hist_ctx['sow_prior_conception_rate'] if hist_ctx['sow_prior_conception_rate'] is not None else 'first cycle'}",
        ],
        "limitation": "Trained on internal historical farm records; biological conception remains affected by estrus timing, boar fertility, and nutrition.",
        "disclaimer": ESTIMATE_DISCLAIMER,
    }
    db.add(
        AIPrediction(
            pig_id=sow.id,
            requested_by_user_id=user_id,
            model_family="xgboost",
            task_name="conception_success",
            model_version="xgb-conception-v1",
            data_source_label=bundle.get("dataset_source", "sk_swine_farm_operational_db"),
            input_features={**hist_ctx, "mating_type": mating_type},
            predicted_output={"predicted_conception_success": pred, "conception_probability": round(prob, 4)},
            confidence_or_interval={"confidence_band": band, "test_metrics": bundle.get("metrics", {}).get("xgboost")},
            disclaimer_text=ESTIMATE_DISCLAIMER,
        )
    )
    db.commit()
    return output


def predict_litter_size(
    db: Session,
    *,
    sow_id: int,
    boar_id: int | None,
    breed_id: int | None,
    cycle_number: int | None,
    mating_type: str,
    mating_date: date | None,
    user_id: int | None,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    art_dir = artifacts_dir or DEFAULT_ARTIFACTS_DIR
    X_row, sow, _boar, breed, hist_ctx = _extract_single_breeding_row(
        db,
        sow_id=sow_id,
        boar_id=boar_id,
        breed_id=breed_id,
        cycle_number=cycle_number,
        mating_type=mating_type,
        mating_date=mating_date,
    )
    bundle = _load_joblib_cached(art_dir / "litter_size_xgb.joblib")
    audit = audit_farm_and_public_datasets(db)["farm_database"]

    if bundle is None:
        return {
            "status": "model_unavailable",
            "model_used": None,
            "estimated_total_born": None,
            "prediction_interval": None,
            "context": hist_ctx,
            "relevant_factors": [
                f"Sow prior average total born: {hist_ctx['sow_prior_mean_total_born'] if hist_ctx['sow_prior_mean_total_born'] is not None else 'No completed farrowings'}",
                f"Configured breed benchmark litter size: {breed.avg_litter_size if breed.avg_litter_size is not None else 'Not set'}",
            ],
            "limitation": (
                f"XGBoost Litter-Size regressor is NOT trained because the database contains "
                f"{audit['litter_size_labeled_records']}/150 completed farrowing records. No fabricated litter estimate returned."
            ),
            "disclaimer": ESTIMATE_DISCLAIMER,
        }

    pipe = bundle["pipeline"]
    raw_est = float(pipe.predict(X_row[bundle["feature_columns"]])[0])
    est_clamped = round(max(1.0, min(25.0, raw_est)), 2)
    rmse = float((bundle.get("metrics", {}).get("xgboost") or {}).get("rmse") or 1.5)
    low_b = round(max(1.0, est_clamped - rmse), 1)
    high_b = round(min(25.0, est_clamped + rmse), 1)

    output = {
        "status": "predicted",
        "model_used": "XGBRegressor (xgb-litter-v1)",
        "estimated_total_born": est_clamped,
        "prediction_interval": {"low": low_b, "high": high_b, "rmse_margin": round(rmse, 2)},
        "context": hist_ctx,
        "relevant_factors": [
            f"Breed: {breed.breed_code} ({breed.breed_name})",
            f"Parity / Cycle #{hist_ctx['cycle_number']}",
            f"Sow weight: {sow.current_weight_kg or 'unrecorded'} kg",
            f"Historical sow mean litter: {hist_ctx['sow_prior_mean_total_born'] or 'N/A'}",
        ],
        "limitation": "Estimated total born only; actual born alive depends on farrowing supervision, sow condition, and health.",
        "disclaimer": ESTIMATE_DISCLAIMER,
    }
    db.add(
        AIPrediction(
            pig_id=sow.id,
            requested_by_user_id=user_id,
            model_family="xgboost",
            task_name="litter_size",
            model_version="xgb-litter-v1",
            data_source_label=bundle.get("dataset_source", "sk_swine_farm_operational_db"),
            input_features={**hist_ctx, "mating_type": mating_type},
            predicted_output={"estimated_total_born": est_clamped},
            confidence_or_interval={"low": low_b, "high": high_b},
            disclaimer_text=ESTIMATE_DISCLAIMER,
        )
    )
    db.commit()
    return output


def predict_farrowing_date(
    db: Session,
    *,
    mating_date: date,
    breed_id: int | None,
    sow_id: int | None,
    breeding_record_id: int | None,
    cycle_number: int | None,
    mating_type: str,
    user_id: int | None,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    art_dir = artifacts_dir or DEFAULT_ARTIFACTS_DIR

    resolved_sow_id = sow_id
    resolved_breed_id = breed_id
    resolved_mating_type = mating_type
    resolved_cycle = cycle_number

    if breeding_record_id is not None:
        brec = db.query(BreedingRecord).filter(BreedingRecord.id == breeding_record_id).first()
        if brec is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Breeding record not found.")
        resolved_sow_id = resolved_sow_id or brec.sow_id
        resolved_breed_id = resolved_breed_id or brec.breed_id
        resolved_mating_type = brec.mating_type or resolved_mating_type
        resolved_cycle = resolved_cycle or brec.cycle_number

    if resolved_sow_id is not None:
        X_row, sow, _boar, breed, hist_ctx = _extract_single_breeding_row(
            db,
            sow_id=resolved_sow_id,
            boar_id=None,
            breed_id=resolved_breed_id,
            cycle_number=resolved_cycle,
            mating_type=resolved_mating_type,
            mating_date=mating_date,
        )
    else:
        if resolved_breed_id is None:
            breed = db.query(BreedMaster).order_by(BreedMaster.id.asc()).first()
        else:
            breed = db.query(BreedMaster).filter(BreedMaster.id == resolved_breed_id).first()
        if breed is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Breed not found.")
        sow = None
        hist_ctx = {
            "sow_pig_code": None,
            "breed_name": breed.breed_name,
            "breed_code": breed.breed_code,
            "cycle_number": resolved_cycle or 1,
        }
        X_row = pd.DataFrame(
            [
                {
                    "cycle_number": float(resolved_cycle or 1),
                    "sow_age_days": np.nan,
                    "sow_weight_kg": np.nan,
                    "boar_age_days": np.nan,
                    "sow_prior_cycles": 0.0,
                    "sow_prior_conception_rate": np.nan,
                    "boar_prior_cycles": 0.0,
                    "boar_prior_conception_rate": np.nan,
                    "days_since_last_farrowing": np.nan,
                    "mating_month": float(mating_date.month),
                    "breed_avg_gestation_days": float(breed.avg_gestation_days or 114),
                    "breed_code": breed.breed_code,
                    "mating_type": resolved_mating_type,
                }
            ]
        )

    baseline_days = int(breed.avg_gestation_days or 114)
    baseline_date = mating_date + timedelta(days=baseline_days)
    earliest_window = mating_date + timedelta(days=111)
    latest_window = mating_date + timedelta(days=117)
    actual_comparison = _compute_actual_farrowing_comparison(db)

    bundle = _load_joblib_cached(art_dir / "farrowing_date_xgb.joblib")
    if bundle is not None:
        ml_days = float(bundle["pipeline"].predict(X_row[bundle["feature_columns"]])[0])
        ml_days_rounded = int(round(max(108.0, min(122.0, ml_days))))
        ml_expected_date = mating_date + timedelta(days=ml_days_rounded)
        status_label = "predicted"
        model_used = "XGBRegressor Gestation Model (xgb-gestation-v1)"
        limitation = "Regression estimate refined from farm history; biological variation of +/-3 days around term remains normal."
    else:
        ml_days_rounded = None
        ml_expected_date = None
        status_label = "baseline_formula_only"
        model_used = f"Biological Gestation Baseline ({baseline_days} days)"
        limitation = (
            f"ML gestation regressor unavailable ({actual_comparison['paired_cycles']}/100 paired mating-farrowing cycles in DB). "
            f"Using verified biological breed baseline ({baseline_days} days, normal window 111-117 days)."
        )

    chosen_date = ml_expected_date or baseline_date
    chosen_days = ml_days_rounded or baseline_days

    db.add(
        AIPrediction(
            pig_id=sow.id if sow else None,
            breeding_record_id=breeding_record_id,
            requested_by_user_id=user_id,
            model_family="xgboost" if bundle else "time_baseline",
            task_name="farrowing_date_estimation",
            model_version="xgb-gestation-v1" if bundle else "gestation-baseline-114d",
            data_source_label=bundle.get("dataset_source", "sk_swine_farm_operational_db") if bundle else "biological_gestation_baseline",
            input_features={"mating_date": str(mating_date), **hist_ctx},
            predicted_output={
                "expected_farrowing_date": str(chosen_date),
                "estimated_gestation_days": chosen_days,
                "baseline_date": str(baseline_date),
            },
            confidence_or_interval={"biological_window_start": str(earliest_window), "biological_window_end": str(latest_window)},
            disclaimer_text=ESTIMATE_DISCLAIMER,
        )
    )
    db.commit()

    return {
        "status": status_label,
        "model_used": model_used,
        "mating_date": str(mating_date),
        "baseline_gestation_days": baseline_days,
        "baseline_expected_date": str(baseline_date),
        "ml_estimated_gestation_days": ml_days_rounded,
        "ml_expected_date": str(ml_expected_date) if ml_expected_date else None,
        "biological_window_start": str(earliest_window),
        "biological_window_end": str(latest_window),
        "historical_actual_comparison": actual_comparison,
        "context": hist_ctx,
        "limitation": limitation,
        "disclaimer": ESTIMATE_DISCLAIMER,
    }


def analyze_sequential_breeding(
    db: Session,
    *,
    sow_id: int,
    user_id: int | None,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    art_dir = artifacts_dir or DEFAULT_ARTIFACTS_DIR
    sow = db.query(PigMaster).filter(PigMaster.id == sow_id).first()
    if sow is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected sow was not found.")
    if sow.gender != "female":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="sow_id must reference a female pig.")

    cycles = (
        db.query(BreedingRecord)
        .filter(BreedingRecord.sow_id == sow.id)
        .order_by(BreedingRecord.cycle_number.asc(), BreedingRecord.id.asc())
        .all()
    )
    farrowings = {f.breeding_record_id: f for f in db.query(FarrowingRecord).filter(FarrowingRecord.sow_id == sow.id).all()}

    timeline = []
    outcomes = []
    litters = []
    for c in cycles:
        f = farrowings.get(c.id)
        conc = c.conception_success if c.conception_success is not None else c.pregnancy_confirmed
        if conc is not None:
            outcomes.append(int(bool(conc)))
        if f is not None and f.total_born is not None:
            litters.append(int(f.total_born))
        timeline.append(
            {
                "cycle_number": c.cycle_number,
                "mating_date": str(c.mating_date) if c.mating_date else None,
                "lifecycle_stage": c.lifecycle_stage,
                "conception_success": conc,
                "total_born": f.total_born if f else None,
                "born_alive": f.born_alive if f else None,
            }
        )

    audit = audit_farm_and_public_datasets(db)["farm_database"]
    bundle = _load_joblib_cached(art_dir / "sequential_breeding_markov.joblib")
    next_cycle_prob = None
    if bundle is not None and cycles:
        last_farrow = max((f.actual_farrowing_date for f in farrowings.values() if f.actual_farrowing_date), default=None)
        days_since = float((date.today() - last_farrow).days) if last_farrow else np.nan
        X_seq = pd.DataFrame(
            [
                {
                    "cycle_number": float(len(cycles) + 1),
                    "sow_prior_cycles": float(len(outcomes)),
                    "sow_prior_conception_rate": float(np.mean(outcomes)) if outcomes else np.nan,
                    "days_since_last_farrowing": days_since,
                }
            ]
        )
        next_cycle_prob = round(float(bundle["pipeline"].predict_proba(X_seq[bundle["feature_columns"]])[0][1]), 4)

    status_label = "alternative_active_lstm_deferred" if bundle is not None else "lstm_insufficient_data"
    return {
        "status": status_label,
        "lstm_feasible": False,
        "sow_id": sow.id,
        "sow_pig_code": sow.pig_code,
        "total_sow_cycles": len(cycles),
        "historical_conception_rate": round(float(np.mean(outcomes)), 3) if outcomes else None,
        "historical_mean_litter_size": round(float(np.mean(litters)), 2) if litters else None,
        "alternative_next_cycle_probability": next_cycle_prob,
        "timeline": timeline,
        "lstm_limitation_reason": (
            f"LSTM sequential neural network training is refused cleanly because the database contains "
            f"{audit['total_breeding_records']}/500 sequential records and {audit['sows_with_3plus_cycles']}/80 sows with >=3 parities. "
            "Showing factual parity history" + (" + Markov logistic transition estimate." if bundle is not None else ".")
        ),
        "disclaimer": ESTIMATE_DISCLAIMER,
    }


def predict_hotpig_heat_stress(
    db: Session,
    *,
    features: dict[str, float],
    pig_id: int | None,
    user_id: int | None,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    art_dir = artifacts_dir or DEFAULT_ARTIFACTS_DIR
    bundle = _load_joblib_cached(art_dir / "hotpig_heatstress_xgb.joblib")
    if bundle is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="HotPig Heat-Stress XGBoost model artifact is not trained yet. Run ai_engine/training/train_hotpig_welfare.py.",
        )

    pig = None
    if pig_id is not None:
        pig = db.query(PigMaster).filter(PigMaster.id == pig_id).first()
        if pig is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected pig was not found.")

    row_df = pd.DataFrame([{col: float(features[col]) for col in HOTPIG_FEATURE_COLUMNS}])
    X_imp = bundle["imputer"].transform(row_df)
    prob = float(bundle["model"].predict_proba(X_imp)[0][1])

    if prob >= 0.68:
        risk_band = "High Behavioural Shift"
    elif prob >= 0.42:
        risk_band = "Moderate Behavioural Shift"
    else:
        risk_band = "Thermo-Neutral Pattern"

    result = {
        "status": "predicted",
        "model_used": f"XGBClassifier ({bundle.get('version_tag', 'hotpig-xgb-v1')})",
        "dataset_source": bundle.get("dataset_source"),
        "heat_stress_shift_probability": round(prob, 4),
        "predicted_condition": "HS_behavioural_shift" if prob >= 0.5 else "TN_normal_pattern",
        "risk_band": risk_band,
        "top_model_features": bundle.get("feature_importance", [])[:5],
        "test_metrics_summary": (bundle.get("test_metrics") or {}).get("xgboost"),
        "disclaimer": HOTPIG_DISCLAIMER,
    }

    db.add(
        AIPrediction(
            pig_id=pig.id if pig else None,
            requested_by_user_id=user_id,
            model_family="xgboost",
            task_name="heat_stress_behaviour_risk",
            model_version=bundle.get("version_tag", "hotpig-xgb-v1"),
            data_source_label="hotpig_zenodo_17090997",
            input_features=features,
            predicted_output={
                "heat_stress_shift_probability": round(prob, 4),
                "predicted_condition": result["predicted_condition"],
                "risk_band": risk_band,
            },
            confidence_or_interval=result["test_metrics_summary"],
            disclaimer_text=HOTPIG_DISCLAIMER,
        )
    )
    db.commit()
    return result
