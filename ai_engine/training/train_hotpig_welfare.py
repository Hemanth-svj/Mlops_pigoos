"""Train & evaluate XGBoost Heat-Stress Behavioural Shift Model on verified DS-HOTPIG-TS.

Uses strict pig-grouped splits created in Stage 10:
- Train: P1-P16
- Validation: P17-P20
- Test: P21-P24
Zero pig leakage across splits; missing telemetry rows excluded (never fabricated).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from ai_engine.preprocessing.breeding_features import (
    HOTPIG_FEATURE_COLUMNS,
    extract_hotpig_window_dataset,
)
from database.models import MLModelRun
from database.base import SessionLocal

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SPLITS_DIR = PROJECT_ROOT / "datasets" / "splits"
ARTIFACTS_DIR = PROJECT_ROOT / "ai_engine" / "artifacts"


def _eval_binary(y_true: np.ndarray, y_pred: np.ndarray, y_prob: np.ndarray | None) -> dict[str, Any]:
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist()
    auc = round(float(roc_auc_score(y_true, y_prob)), 4) if y_prob is not None and len(np.unique(y_true)) > 1 else None
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": auc,
        "confusion_matrix": cm,
    }


def train_hotpig_welfare_model(
    *,
    artifacts_dir: Path | None = None,
    persist_db_run: bool = True,
    seed: int = 42,
) -> dict[str, Any]:
    out_dir = artifacts_dir or ARTIFACTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    train_csv = SPLITS_DIR / "train" / "hotpig_tabular" / "hotpig_train.csv"
    val_csv = SPLITS_DIR / "validation" / "hotpig_tabular" / "hotpig_validation.csv"
    test_csv = SPLITS_DIR / "test" / "hotpig_tabular" / "hotpig_test.csv"

    tr_df = extract_hotpig_window_dataset(train_csv)
    va_df = extract_hotpig_window_dataset(val_csv)
    te_df = extract_hotpig_window_dataset(test_csv)

    X_tr, y_tr = tr_df[HOTPIG_FEATURE_COLUMNS], tr_df["target_heat_stress"].to_numpy()
    X_va, y_va = va_df[HOTPIG_FEATURE_COLUMNS], va_df["target_heat_stress"].to_numpy()
    X_te, y_te = te_df[HOTPIG_FEATURE_COLUMNS], te_df["target_heat_stress"].to_numpy()

    n_pos = max(1, int((y_tr == 1).sum()))
    n_neg = max(1, int((y_tr == 0).sum()))
    scale_pos = float(n_neg / n_pos)

    # 1. Dummy baseline
    dummy = DummyClassifier(strategy="most_frequent").fit(X_tr, y_tr)

    # 2. Logistic Regression baseline
    lr_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=seed)),
        ]
    ).fit(X_tr, y_tr)

    # 3. Random Forest baseline
    rf_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("clf", RandomForestClassifier(n_estimators=150, max_depth=8, class_weight="balanced", random_state=seed, n_jobs=-1)),
        ]
    ).fit(X_tr, y_tr)

    # 4. Primary XGBClassifier model (early stopping on separate validation pigs P17-P20)
    imputer = SimpleImputer(strategy="median")
    X_tr_imp = imputer.fit_transform(X_tr)
    X_va_imp = imputer.transform(X_va)
    X_te_imp = imputer.transform(X_te)

    xgb_clf = XGBClassifier(
        n_estimators=220,
        max_depth=4,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        scale_pos_weight=scale_pos,
        eval_metric="logloss",
        early_stopping_rounds=20,
        random_state=seed,
    )
    xgb_clf.fit(X_tr_imp, y_tr, eval_set=[(X_va_imp, y_va)], verbose=False)

    feature_importance = sorted(
        [
            {"feature": col, "importance": round(float(imp), 4)}
            for col, imp in zip(HOTPIG_FEATURE_COLUMNS, xgb_clf.feature_importances_)
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )

    test_metrics = {
        "xgboost": _eval_binary(y_te, xgb_clf.predict(X_te_imp), xgb_clf.predict_proba(X_te_imp)[:, 1]),
        "random_forest": _eval_binary(y_te, rf_pipe.predict(X_te), rf_pipe.predict_proba(X_te)[:, 1]),
        "logistic_regression": _eval_binary(y_te, lr_pipe.predict(X_te), lr_pipe.predict_proba(X_te)[:, 1]),
        "dummy_majority": _eval_binary(y_te, dummy.predict(X_te), None),
    }

    val_metrics = {
        "xgboost": _eval_binary(y_va, xgb_clf.predict(X_va_imp), xgb_clf.predict_proba(X_va_imp)[:, 1]),
    }

    artifact_path = out_dir / "hotpig_heatstress_xgb.joblib"
    trained_at = datetime.now(timezone.utc).isoformat()
    payload = {
        "model_family": "xgboost",
        "task_name": "heat_stress_behaviour_risk",
        "version_tag": "hotpig-xgb-v1",
        "dataset_source": "INRAE HotPig Zenodo 17090997 (CC-BY-4.0)",
        "trained_at_utc": trained_at,
        "feature_columns": HOTPIG_FEATURE_COLUMNS,
        "imputer": imputer,
        "model": xgb_clf,
        "feature_importance": feature_importance,
        "val_metrics": val_metrics,
        "test_metrics": test_metrics,
        "split_summary": {
            "train_windows": int(len(tr_df)),
            "val_windows": int(len(va_df)),
            "test_windows": int(len(te_df)),
            "train_pigs": sorted(tr_df["pig_id"].unique().tolist(), key=lambda x: int(x[1:])),
            "val_pigs": sorted(va_df["pig_id"].unique().tolist(), key=lambda x: int(x[1:])),
            "test_pigs": sorted(te_df["pig_id"].unique().tolist(), key=lambda x: int(x[1:])),
            "train_class_balance": {"HS_1": int((y_tr == 1).sum()), "TN_0": int((y_tr == 0).sum())},
        },
    }
    joblib.dump(payload, artifact_path)

    metrics_doc = {k: v for k, v in payload.items() if k not in ("imputer", "model")}
    metrics_doc["artifact_path"] = str(artifact_path)
    metrics_json_path = out_dir / "hotpig_heatstress_metrics.json"
    metrics_json_path.write_text(json.dumps(metrics_doc, indent=2), encoding="utf-8")

    if persist_db_run:
        with SessionLocal() as db:
            db.query(MLModelRun).filter(
                MLModelRun.task_name == "heat_stress_behaviour_risk", MLModelRun.is_active == True  # noqa: E712
            ).update({"is_active": False})
            db.add(
                MLModelRun(
                    model_family="xgboost",
                    task_name="heat_stress_behaviour_risk",
                    version_tag="hotpig-xgb-v1",
                    dataset_source="hotpig_zenodo_17090997",
                    train_samples=len(tr_df),
                    val_samples=len(va_df),
                    metrics=test_metrics,
                    artifact_path=str(artifact_path),
                    is_active=True,
                )
            )
            db.commit()

    return metrics_doc


def main() -> None:
    metrics_doc = train_hotpig_welfare_model()
    print(json.dumps(metrics_doc, indent=2))


if __name__ == "__main__":
    main()
