"""Phase 2 training, SHA-256 model registration, and local MLflow logging.

Reuses the existing unmodified training pipelines:
  1. ai_engine.training.train_hotpig_welfare.train_hotpig_welfare_model
  2. computer_vision.training.train_detector.train_detector_pipeline
  3. computer_vision.training.train_behavior.train_behavior_pipeline

Logs each genuinely trained run to local MLflow (sqlite:///artifacts/mlflow.db),
registers artifacts with SHA-256 checksums in artifacts/model_manifest.json,
and records SK Swine Farm DB-dependent models honestly as model_unavailable.
"""

from __future__ import annotations

import json
import platform
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost

from ai_engine.training.data_audit import audit_farm_and_public_datasets
from ai_engine.training.train_hotpig_welfare import train_hotpig_welfare_model
from computer_vision.training.train_behavior import train_behavior_pipeline
from computer_vision.training.train_detector import train_detector_pipeline
from database.base import SessionLocal
from mlops.registry.model_registry import (
    DEFAULT_MANIFEST_PATH,
    register_gated_model,
    register_model,
    verify_all_models,
)
from mlops.tracking.mlflow_logger import (
    EXPERIMENTS,
    log_model_run,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET_MANIFEST = PROJECT_ROOT / "datasets" / "reports" / "phase2_dataset_manifest.json"
PHASE2_RESULTS_JSON = PROJECT_ROOT / "artifacts" / "phase2_run_summary.json"


def _dep_versions() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scikit-learn": sklearn.__version__,
        "xgboost": xgboost.__version__,
        "joblib": joblib.__version__,
    }


def _register_gated_farm_models() -> dict[str, Any]:
    with SessionLocal() as db:
        audit = audit_farm_and_public_datasets(db)["farm_database"]
    thresholds = audit["thresholds"]

    register_gated_model(
        model_key="breeding_success_xgb",
        model_name="Breeding / Conception Success Classifier",
        algorithm="XGBClassifier",
        required_threshold=f">= {thresholds['breeding_success_min']} labeled breeding cycles",
        current_count=int(audit["conception_labeled_records"]),
        reason="Insufficient genuine SK Swine Farm breeding outcome records; zero synthetic records fabricated.",
    )
    register_gated_model(
        model_key="litter_size_xgb",
        model_name="Litter Size Regressor",
        algorithm="XGBRegressor",
        required_threshold=f">= {thresholds['litter_size_min']} completed farrowing records",
        current_count=int(audit["litter_size_labeled_records"]),
        reason="Insufficient genuine SK Swine Farm farrowing records; zero synthetic records fabricated.",
    )
    register_gated_model(
        model_key="farrowing_date_xgb",
        model_name="Farrowing Date Gestation Residual Regressor",
        algorithm="XGBRegressor + 114d Biological Baseline",
        required_threshold=f">= {thresholds['farrowing_date_min']} paired mating-farrowing cycles",
        current_count=int(audit["paired_gestation_records"]),
        reason="ML residual regressor gated; biological 114-day baseline remains active.",
    )
    register_gated_model(
        model_key="sequential_breeding_lstm",
        model_name="Sequential Breeding LSTM",
        algorithm="LSTM",
        required_threshold=f">= {thresholds['lstm_sequence_min']} sequential cycles (>= 80 sows with >= 3 parities)",
        current_count=int(audit["sows_with_3plus_cycles"]),
        reason="Insufficient genuine multi-parity sow sequence history; LSTM honestly deferred.",
    )
    return audit


def main() -> None:
    deps = _dep_versions()
    dataset_manifest_ref = (
        str(DATASET_MANIFEST.relative_to(PROJECT_ROOT)).replace("\\", "/")
        if DATASET_MANIFEST.exists()
        else None
    )
    summary: dict[str, Any] = {"dependencies": deps, "runs": {}}

    # 1. HotPig Heat-Stress XGBoost
    print("\n=== [1/3] Training HotPig Heat-Stress XGBoost ===")
    hotpig_report = train_hotpig_welfare_model(persist_db_run=True, seed=42)
    hotpig_artifact = PROJECT_ROOT / "ai_engine" / "artifacts" / "hotpig_heatstress_xgb.joblib"
    hotpig_metrics_file = PROJECT_ROOT / "ai_engine" / "artifacts" / "hotpig_heatstress_metrics.json"
    hotpig_params = {
        "seed": 42,
        "n_estimators": 220,
        "max_depth": 4,
        "learning_rate": 0.06,
        "subsample": 0.85,
        "colsample_bytree": 0.85,
        "eval_metric": "logloss",
        "early_stopping_rounds": 20,
        "split_strategy": "pig_grouped_P1-16_P17-20_P21-24",
    }
    hotpig_run_id = log_model_run(
        experiment_name=EXPERIMENTS["hotpig_heat_stress"],
        run_name="hotpig-xgb-v1",
        model_version="hotpig-xgb-v1",
        algorithm="XGBClassifier",
        dataset_source="INRAE HotPig Zenodo 17090997 (CC-BY-4.0)",
        params={**hotpig_params, **deps},
        metrics={
            "val": hotpig_report["val_metrics"]["xgboost"],
            "test": hotpig_report["test_metrics"]["xgboost"],
            "baseline_rf_test": hotpig_report["test_metrics"]["random_forest"],
            "baseline_lr_test": hotpig_report["test_metrics"]["logistic_regression"],
            "baseline_dummy_test": hotpig_report["test_metrics"]["dummy_majority"],
        },
        artifact_paths=[hotpig_artifact, hotpig_metrics_file],
        dataset_manifest_path=DATASET_MANIFEST if DATASET_MANIFEST.exists() else None,
    )
    register_model(
        model_key="hotpig_heat_stress",
        model_name="HotPig Heat-Stress Behavioural Shift Classifier",
        version="hotpig-xgb-v1",
        algorithm="XGBClassifier",
        dataset_source="INRAE HotPig Zenodo 17090997 (CC-BY-4.0)",
        artifact_path=hotpig_artifact,
        metrics=hotpig_report["test_metrics"]["xgboost"],
        trained_at_utc=hotpig_report["trained_at_utc"],
        parameters=hotpig_params,
        dependency_versions=deps,
        mlflow_run_id=hotpig_run_id,
        dataset_manifest_ref=dataset_manifest_ref,
    )
    summary["runs"]["hotpig_heat_stress"] = {
        "mlflow_run_id": hotpig_run_id,
        "experiment": EXPERIMENTS["hotpig_heat_stress"],
        "version": "hotpig-xgb-v1",
        "test_metrics": hotpig_report["test_metrics"]["xgboost"],
    }
    print(f"HotPig MLflow run_id: {hotpig_run_id}")

    # 2. UFMG Pig Object Detector (OpenCV + Hard-Negative-Mined XGBoost)
    print("\n=== [2/3] Training UFMG Pig Detector (XGBoost) ===")
    det_report = train_detector_pipeline(seed=42)
    det_artifact = PROJECT_ROOT / "computer_vision" / "weights" / "pig_detector_xgb.joblib"
    det_metrics_file = PROJECT_ROOT / "computer_vision" / "weights" / "detector_eval_report.json"
    det_params = {
        "seed": 42,
        "algorithm": "OpenCV proposals + Hard-Negative-Mined XGBClassifier",
        "recommended_conf_threshold": det_report.get("recommended_conf_threshold"),
        "recommended_nms_iou": det_report.get("recommended_nms_iou"),
        "split_strategy": "session_grouped_v12_v14_train_v16_v152_val_v15_v17_test",
    }
    det_run_id = log_model_run(
        experiment_name=EXPERIMENTS["pig_detector_xgb"],
        run_name="pig-det-xgb-v1",
        model_version=det_report.get("version_tag", "pig-det-xgb-v1"),
        algorithm="XGBClassifier (Hard-Negative-Mined HOG/Color Detector)",
        dataset_source="UFMG Zenodo 24226319 (CC-BY-4.0)",
        params={**det_params, **deps},
        metrics={
            "val_088": det_report.get("validation_threshold_sweep", {}).get("0.88", {}),
            "test_iou_050": det_report.get("test_metrics_iou_050", {}),
            "test_iou_040": det_report.get("test_metrics_iou_040", {}),
        },
        artifact_paths=[det_artifact, det_metrics_file],
        dataset_manifest_path=DATASET_MANIFEST if DATASET_MANIFEST.exists() else None,
    )
    register_model(
        model_key="pig_detector_xgb",
        model_name="UFMG Pig Object Detector",
        version=det_report.get("version_tag", "pig-det-xgb-v1"),
        algorithm="XGBClassifier (OpenCV Proposals + Hard-Negative Mining)",
        dataset_source="UFMG Zenodo 24226319 (CC-BY-4.0)",
        artifact_path=det_artifact,
        metrics={
            "test_iou_050": det_report.get("test_metrics_iou_050", {}),
            "test_iou_040": det_report.get("test_metrics_iou_040", {}),
        },
        trained_at_utc=det_report.get("trained_at_utc"),
        parameters=det_params,
        dependency_versions=deps,
        mlflow_run_id=det_run_id,
        dataset_manifest_ref=dataset_manifest_ref,
    )
    summary["runs"]["pig_detector_xgb"] = {
        "mlflow_run_id": det_run_id,
        "experiment": EXPERIMENTS["pig_detector_xgb"],
        "version": det_report.get("version_tag", "pig-det-xgb-v1"),
        "test_metrics_iou_050": det_report.get("test_metrics_iou_050", {}),
        "test_metrics_iou_040": det_report.get("test_metrics_iou_040", {}),
    }
    print(f"Detector MLflow run_id: {det_run_id}")

    # 3. UFMG 7-Class Pig Behaviour Recognizer (XGBoost)
    print("\n=== [3/3] Training UFMG 7-Class Behaviour Recognizer (XGBoost) ===")
    beh_report = train_behavior_pipeline(seed=42)
    beh_artifact = PROJECT_ROOT / "computer_vision" / "weights" / "pig_behavior_xgb.joblib"
    beh_metrics_file = PROJECT_ROOT / "computer_vision" / "weights" / "behavior_eval_report.json"
    beh_params = {
        "seed": 42,
        "n_estimators": 220,
        "max_depth": 6,
        "learning_rate": 0.07,
        "objective": "multi:softprob",
        "num_class": 7,
        "split_strategy": "session_grouped_v12_v14_train_v16_v152_val_v15_v17_test",
    }
    beh_run_id = log_model_run(
        experiment_name=EXPERIMENTS["pig_behavior_xgb"],
        run_name="pig-beh-xgb-v1",
        model_version=beh_report.get("version_tag", "pig-beh-xgb-v1"),
        algorithm="XGBClassifier (Temporal + Spatial 7-Class)",
        dataset_source="UFMG Zenodo 24226319 (CC-BY-4.0)",
        params={**beh_params, **deps},
        metrics={
            "test": {
                k: v
                for k, v in beh_report["test_metrics"]["xgboost"].items()
                if isinstance(v, (int, float))
            },
            "baseline_lr_test": {
                k: v
                for k, v in beh_report["test_metrics"]["logistic_regression"].items()
                if isinstance(v, (int, float))
            },
            "baseline_dummy_test": {
                k: v
                for k, v in beh_report["test_metrics"]["dummy_majority"].items()
                if isinstance(v, (int, float))
            },
        },
        artifact_paths=[beh_artifact, beh_metrics_file],
        dataset_manifest_path=DATASET_MANIFEST if DATASET_MANIFEST.exists() else None,
    )
    register_model(
        model_key="pig_behavior_xgb",
        model_name="UFMG 7-Class Pig Behaviour Recognizer",
        version=beh_report.get("version_tag", "pig-beh-xgb-v1"),
        algorithm="XGBClassifier (Temporal + Spatial)",
        dataset_source="UFMG Zenodo 24226319 (CC-BY-4.0)",
        artifact_path=beh_artifact,
        metrics=beh_report["test_metrics"]["xgboost"],
        trained_at_utc=beh_report.get("trained_at_utc"),
        parameters=beh_params,
        dependency_versions=deps,
        mlflow_run_id=beh_run_id,
        dataset_manifest_ref=dataset_manifest_ref,
    )
    summary["runs"]["pig_behavior_xgb"] = {
        "mlflow_run_id": beh_run_id,
        "experiment": EXPERIMENTS["pig_behavior_xgb"],
        "version": beh_report.get("version_tag", "pig-beh-xgb-v1"),
        "test_metrics": beh_report["test_metrics"]["xgboost"],
    }
    print(f"Behaviour MLflow run_id: {beh_run_id}")

    # 4. Record gated farm-data models honestly
    audit = _register_gated_farm_models()
    summary["gated_farm_audit"] = audit

    # 5. Verify all registered checksums
    checks = verify_all_models(manifest_path=DEFAULT_MANIFEST_PATH, base_dir=PROJECT_ROOT)
    summary["checksum_verification"] = checks

    PHASE2_RESULTS_JSON.parent.mkdir(parents=True, exist_ok=True)
    PHASE2_RESULTS_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\n=== Phase 2 Complete ===")
    print("Manifest:", DEFAULT_MANIFEST_PATH)
    print("Verified models:", len(checks))
    for c in checks:
        print(f"  - {c['model_key']} ({c['version']}) SHA-256={c['sha256'][:16]}... verified={c['verified']}")


if __name__ == "__main__":
    main()
