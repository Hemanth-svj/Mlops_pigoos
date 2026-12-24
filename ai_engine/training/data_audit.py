"""Honest Dataset & Farm Database Readiness Audit for Stage 13 Machine Learning."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from ai_engine.preprocessing.breeding_features import (
    BREEDING_NUMERIC_FEATURES,
    extract_breeding_farrowing_dataset,
)
from database.models import BreedMaster, FarrowingRecord, PigMaster

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASETS_DIR = PROJECT_ROOT / "datasets"


def audit_farm_and_public_datasets(db: Session) -> dict[str, Any]:
    """Inspect farm database records and prepared public datasets without fabricating data."""
    df = extract_breeding_farrowing_dataset(db)

    n_pigs = db.query(PigMaster).count()
    n_breeds = db.query(BreedMaster).count()
    n_farrow = db.query(FarrowingRecord).count()

    if df.empty:
        conception_labeled = 0
        conception_balance: dict[str, int] = {}
        litter_labeled = 0
        gestation_labeled = 0
        sows_with_3plus_cycles = 0
        sows_with_2plus_cycles = 0
        missing_feature_rates: dict[str, float] = {f: 100.0 for f in BREEDING_NUMERIC_FEATURES}
    else:
        conc_series = df["target_conception_success"].dropna().astype(int)
        conception_labeled = int(len(conc_series))
        conception_balance = {
            "success_1": int((conc_series == 1).sum()),
            "failure_0": int((conc_series == 0).sum()),
        }
        litter_labeled = int(df["target_total_born"].notna().sum())
        gestation_labeled = int(df["target_gestation_days"].notna().sum())
        per_sow_counts = df.groupby("sow_id").size()
        sows_with_3plus_cycles = int((per_sow_counts >= 3).sum())
        sows_with_2plus_cycles = int((per_sow_counts >= 2).sum())
        missing_feature_rates = {
            col: round(float(df[col].isna().mean() * 100.0), 2)
            for col in BREEDING_NUMERIC_FEATURES
            if col in df.columns
        }

    # Check HotPig public tabular readiness
    hotpig_train = DATASETS_DIR / "splits" / "train" / "hotpig_tabular" / "hotpig_train.csv"
    hotpig_val = DATASETS_DIR / "splits" / "validation" / "hotpig_tabular" / "hotpig_validation.csv"
    hotpig_test = DATASETS_DIR / "splits" / "test" / "hotpig_tabular" / "hotpig_test.csv"
    hotpig_ready = hotpig_train.exists() and hotpig_val.exists() and hotpig_test.exists()

    sk_readiness_path = DATASETS_DIR / "processed" / "breeding" / "sk_farm_readiness.json"
    sk_snapshot = (
        json.loads(sk_readiness_path.read_text(encoding="utf-8"))
        if sk_readiness_path.exists()
        else {}
    )

    return {
        "farm_database": {
            "registered_pigs": int(n_pigs),
            "configured_breeds": int(n_breeds),
            "total_breeding_records": int(len(df)),
            "total_farrowing_records": int(n_farrow),
            "conception_labeled_records": conception_labeled,
            "conception_class_balance": conception_balance,
            "litter_size_labeled_records": litter_labeled,
            "paired_gestation_records": gestation_labeled,
            "sows_with_2plus_cycles": sows_with_2plus_cycles,
            "sows_with_3plus_cycles": sows_with_3plus_cycles,
            "missing_feature_pct": missing_feature_rates,
            "thresholds": {
                "breeding_success_min": 200,
                "litter_size_min": 150,
                "farrowing_date_min": 100,
                "lstm_sequence_min": 500,
                "lstm_min_sows_3plus_cycles": 80,
            },
            "limitations": [
                "No unrestricted public commercial sow conception/farrowing tabular dataset exists locally.",
                (
                    f"Farm DB has {conception_labeled} labeled breeding cycles (min 200 required), "
                    f"{litter_labeled} litter records (min 150), and {sows_with_3plus_cycles} sows with >=3 sequential cycles (min 80 sows / 500 sequences for LSTM)."
                    if conception_labeled < 200
                    else "Minimum breeding sample threshold satisfied."
                ),
            ],
        },
        "public_tabular_datasets": {
            "hotpig_heat_stress_series": {
                "ready": hotpig_ready,
                "train_pigs": "P1-P16 (368,640 raw rows)",
                "validation_pigs": "P17-P20 (92,160 raw rows)",
                "test_pigs": "P21-P24 (92,160 raw rows)",
                "missing_telemetry_rows": 2142,
                "limitation": "Captures ambient TN/HS behavioural shifts (non-reproductive; not rectal temperature).",
            },
            "sk_stage10_snapshot": sk_snapshot,
        },
    }
