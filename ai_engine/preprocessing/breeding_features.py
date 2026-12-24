"""Feature extraction & leakage-free preprocessing pipelines for swine reproductive & HotPig telemetry ML."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy.orm import Session

from database.models import BreedMaster, BreedingRecord, FarrowingRecord, PigMaster

BREEDING_NUMERIC_FEATURES = [
    "cycle_number",
    "sow_age_days",
    "sow_weight_kg",
    "boar_age_days",
    "sow_prior_cycles",
    "sow_prior_conception_rate",
    "boar_prior_cycles",
    "boar_prior_conception_rate",
    "days_since_last_farrowing",
    "mating_month",
    "breed_avg_gestation_days",
]

BREEDING_CATEGORICAL_FEATURES = [
    "breed_code",
    "mating_type",
]

HOTPIG_FEATURE_COLUMNS = [
    "mean_feed_g_per_min",
    "mean_standing_pct",
    "mean_seating_pct",
    "mean_lying_pct",
    "mean_eating_pct",
    "mean_drinking_pct",
    "mean_cuddling_pct",
    "mean_curious_pct",
    "idle_rate",
    "active_rate",
    "is_day_share",
]


def build_breeding_preprocessor() -> ColumnTransformer:
    """Create unfitted sklearn ColumnTransformer for tabular breeding/farrowing features."""
    num_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    cat_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="unknown")),
            ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", num_pipe, BREEDING_NUMERIC_FEATURES),
            ("cat", cat_pipe, BREEDING_CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def extract_breeding_farrowing_dataset(db: Session) -> pd.DataFrame:
    """Extract deduplicated, leakage-free historical breeding + farrowing dataframe from SQLAlchemy DB.

    Historical sow/boar success rates and days_since_last_farrowing are computed strictly
    using cycles that occurred BEFORE each row's chronological order to avoid target leakage.
    """
    records = (
        db.query(BreedingRecord)
        .order_by(BreedingRecord.mating_date.asc().nullslast(), BreedingRecord.id.asc())
        .all()
    )
    if not records:
        return pd.DataFrame()

    pigs = {p.id: p for p in db.query(PigMaster).all()}
    breeds = {b.id: b for b in db.query(BreedMaster).all()}
    farrowings = {f.breeding_record_id: f for f in db.query(FarrowingRecord).all()}

    sow_hist_outcomes: dict[int, list[int]] = {}
    sow_hist_litters: dict[int, list[int]] = {}
    sow_last_farrow_date: dict[int, date] = {}
    boar_hist_outcomes: dict[int, list[int]] = {}

    seen_sow_cycle: set[tuple[int, int]] = set()
    rows: list[dict[str, Any]] = []

    for rec in records:
        key = (rec.sow_id, rec.cycle_number)
        if key in seen_sow_cycle:
            continue
        seen_sow_cycle.add(key)

        sow = pigs.get(rec.sow_id)
        boar = pigs.get(rec.boar_id) if rec.boar_id else None
        breed = breeds.get(rec.breed_id)
        farr = farrowings.get(rec.id)

        ref_date: date | None = rec.mating_date or rec.heat_detected_date
        sow_age_days = (
            float((ref_date - sow.date_of_birth).days)
            if (sow and sow.date_of_birth and ref_date and ref_date >= sow.date_of_birth)
            else np.nan
        )
        boar_age_days = (
            float((ref_date - boar.date_of_birth).days)
            if (boar and boar.date_of_birth and ref_date and ref_date >= boar.date_of_birth)
            else np.nan
        )

        # Past-only aggregates for zero target leakage
        prior_sow = sow_hist_outcomes.get(rec.sow_id, [])
        sow_prior_cycles = len(prior_sow)
        sow_prior_rate = float(np.mean(prior_sow)) if prior_sow else np.nan

        prior_boar = boar_hist_outcomes.get(rec.boar_id, []) if rec.boar_id else []
        boar_prior_cycles = len(prior_boar)
        boar_prior_rate = float(np.mean(prior_boar)) if prior_boar else np.nan

        last_fd = sow_last_farrow_date.get(rec.sow_id)
        days_since_last = (
            float((ref_date - last_fd).days)
            if (last_fd and ref_date and ref_date >= last_fd)
            else np.nan
        )

        outcome: int | None = None
        if rec.conception_success is not None:
            outcome = int(bool(rec.conception_success))
        elif rec.pregnancy_confirmed is not None:
            outcome = int(bool(rec.pregnancy_confirmed))
        elif farr is not None:
            outcome = 1

        actual_gestation_days: float = np.nan
        if farr is not None and rec.mating_date is not None and farr.actual_farrowing_date is not None:
            gd = (farr.actual_farrowing_date - rec.mating_date).days
            if 95 <= gd <= 130:
                actual_gestation_days = float(gd)

        baseline_gest = int(breed.avg_gestation_days) if (breed and breed.avg_gestation_days) else 114
        rows.append(
            {
                "breeding_record_id": rec.id,
                "sow_id": rec.sow_id,
                "boar_id": rec.boar_id,
                "breed_code": breed.breed_code if breed else "unknown",
                "mating_type": rec.mating_type or "unknown",
                "cycle_number": float(rec.cycle_number),
                "sow_age_days": sow_age_days,
                "sow_weight_kg": float(sow.current_weight_kg) if (sow and sow.current_weight_kg) else np.nan,
                "boar_age_days": boar_age_days,
                "sow_prior_cycles": float(sow_prior_cycles),
                "sow_prior_conception_rate": sow_prior_rate,
                "sow_prior_mean_litter": (
                    float(np.mean(sow_hist_litters[rec.sow_id]))
                    if sow_hist_litters.get(rec.sow_id)
                    else np.nan
                ),
                "boar_prior_cycles": float(boar_prior_cycles),
                "boar_prior_conception_rate": boar_prior_rate,
                "days_since_last_farrowing": days_since_last,
                "mating_month": float(ref_date.month) if ref_date else np.nan,
                "breed_avg_gestation_days": float(baseline_gest),
                "mating_date": rec.mating_date,
                "actual_farrowing_date": farr.actual_farrowing_date if farr else None,
                "target_conception_success": outcome,
                "target_total_born": float(farr.total_born) if (farr and farr.total_born is not None) else np.nan,
                "target_gestation_days": actual_gestation_days,
            }
        )

        # Update histories AFTER extracting current row
        if outcome is not None:
            sow_hist_outcomes.setdefault(rec.sow_id, []).append(outcome)
            if rec.boar_id:
                boar_hist_outcomes.setdefault(rec.boar_id, []).append(outcome)
        if farr is not None:
            if farr.total_born is not None:
                sow_hist_litters.setdefault(rec.sow_id, []).append(int(farr.total_born))
            if farr.actual_farrowing_date is not None:
                sow_last_farrow_date[rec.sow_id] = farr.actual_farrowing_date

    return pd.DataFrame(rows)


def extract_hotpig_window_dataset(csv_path: Path, min_minutes_per_window: int = 20) -> pd.DataFrame:
    """Aggregate clean 1-min HotPig telemetry into 30-min pig-specific behavioral windows.

    Excludes flagged missing-telemetry rows and transition states ('TU', 'TD') so labels strictly
    compare Thermo-Neutral ('TN'=0) vs Heat-Stress ('HS'=1) behavioral distributions.
    """
    df = pd.read_csv(csv_path)
    df = df[df["conditions"].isin(["TN", "HS"]) & (~df["has_missing_telemetry"].astype(bool))].copy()
    if df.empty:
        return pd.DataFrame()

    df["ts"] = pd.to_datetime(df["timestamp"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
    if df["ts"].isna().mean() > 0.5:
        df["ts"] = pd.to_datetime(df["timestamp"], dayfirst=True, errors="coerce")
    df = df.dropna(subset=["ts"])
    df["window_start"] = df["ts"].dt.floor("30min")
    df["is_day_num"] = (df["period"].astype(str).str.lower() == "day").astype(float)

    # Raw frame counts per minute sum to 150 for (unknown, standing, seating, lying, eating)
    grouped = (
        df.groupby(["pig_id", "window_start", "conditions"], as_index=False)
        .agg(
            n_minutes=("feed", "count"),
            mean_feed_g_per_min=("feed", "mean"),
            mean_standing_pct=("standing", lambda s: float(np.mean(s)) / 1.5),
            mean_seating_pct=("seating", lambda s: float(np.mean(s)) / 1.5),
            mean_lying_pct=("lying", lambda s: float(np.mean(s)) / 1.5),
            mean_eating_pct=("eating", lambda s: float(np.mean(s)) / 1.5),
            mean_drinking_pct=("drinking", lambda s: float(np.mean(s)) / 1.5),
            mean_cuddling_pct=("cuddling", lambda s: float(np.mean(s)) / 1.5),
            mean_curious_pct=("curious", lambda s: float(np.mean(s)) / 1.5),
            idle_rate=("idle", "mean"),
            active_rate=("state", lambda s: float((s == "active").mean())),
            is_day_share=("is_day_num", "mean"),
        )
    )
    grouped = grouped[grouped["n_minutes"] >= min_minutes_per_window].copy()
    grouped["target_heat_stress"] = (grouped["conditions"] == "HS").astype(int)
    return grouped.reset_index(drop=True)
