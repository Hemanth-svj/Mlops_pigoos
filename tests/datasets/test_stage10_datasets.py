"""Stage 10 automated verification tests for datasets, preprocessing, splits, manifests, and reports."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import cv2
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASETS_DIR = PROJECT_ROOT / "datasets"
REPORTS_DIR = DATASETS_DIR / "reports"
SPLITS_DIR = DATASETS_DIR / "splits"
PROCESSED_DIR = DATASETS_DIR / "processed"
RAW_DIR = DATASETS_DIR / "raw"
SOURCES_DIR = DATASETS_DIR / "sources"


def test_dataset_directory_structure_exists() -> None:
    expected = [
        DATASETS_DIR / "README.md",
        DATASETS_DIR / "dataset_manifest.csv",
        SOURCES_DIR / "pig_detection",
        SOURCES_DIR / "pig_behavior",
        SOURCES_DIR / "pig_tracking",
        SOURCES_DIR / "pig_weight",
        SOURCES_DIR / "breeding",
        SOURCES_DIR / "health",
        RAW_DIR / "pig_behavior",
        RAW_DIR / "pig_detection",
        RAW_DIR / "pig_weight",
        RAW_DIR / "health",
        PROCESSED_DIR / "pig_behavior",
        PROCESSED_DIR / "pig_detection",
        PROCESSED_DIR / "pig_tracking",
        PROCESSED_DIR / "pig_weight",
        PROCESSED_DIR / "health",
        PROCESSED_DIR / "breeding",
        SPLITS_DIR / "train",
        SPLITS_DIR / "validation",
        SPLITS_DIR / "test",
        REPORTS_DIR / "dataset_inventory.md",
        REPORTS_DIR / "dataset_quality_report.md",
        REPORTS_DIR / "dataset_license_report.md",
        REPORTS_DIR / "dataset_readiness_report.md",
        REPORTS_DIR / "inspection_summary.json",
    ]
    for path in expected:
        assert path.exists(), f"Missing Stage 10 path: {path}"


def test_dataset_manifest_is_valid_and_complete() -> None:
    manifest_path = DATASETS_DIR / "dataset_manifest.csv"
    df = pd.read_csv(manifest_path)
    required_cols = {
        "dataset_id",
        "dataset_name",
        "module_area",
        "source_platform",
        "official_url",
        "license",
        "access_status",
        "local_path",
        "item_count",
        "size_mb",
        "suitability",
    }
    assert required_cols.issubset(set(df.columns))
    assert len(df) >= 8
    assert df["dataset_id"].is_unique
    assert (df["access_status"] == "downloaded").any()


def test_ufmg_sha256_integrity_and_no_split_leakage() -> None:
    summary = json.loads((REPORTS_DIR / "inspection_summary.json").read_text(encoding="utf-8"))
    ufmg = summary["ufmg_24226319"]
    assert ufmg["total_clips"] == 414
    assert ufmg["missing_clips"] == 0
    assert ufmg["unreadable_clips"] == 0
    assert ufmg["sha256_mismatches"] == 0
    assert ufmg["size_mismatches"] == 0

    clips_df = pd.read_csv(PROCESSED_DIR / "pig_behavior" / "ufmg_clip_splits.csv")
    train_sessions = set(clips_df[clips_df["split"] == "train"]["session_id"])
    val_sessions = set(clips_df[clips_df["split"] == "validation"]["session_id"])
    test_sessions = set(clips_df[clips_df["split"] == "test"]["session_id"])
    assert train_sessions.isdisjoint(val_sessions)
    assert train_sessions.isdisjoint(test_sessions)
    assert val_sessions.isdisjoint(test_sessions)


def test_ufmg_keyframes_annotations_and_image_correspondence() -> None:
    idx_df = pd.read_csv(PROCESSED_DIR / "pig_detection" / "ufmg_keyframes_index.csv")
    assert len(idx_df) == 1242  # 414 clips * 3 keyframes

    # Verify split image <-> label matching and normalized YOLO coordinates
    for _, row in idx_df.sample(n=30, random_state=42).iterrows():
        img_p = DATASETS_DIR / row["image_rel_path"]
        lbl_p = DATASETS_DIR / row["label_rel_path"]
        assert img_p.exists() and lbl_p.exists()
        img = cv2.imread(str(img_p))
        assert img is not None and img.shape == (480, 640, 3)
        for line in lbl_p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            parts = line.split()
            assert len(parts) == 5
            cid = int(parts[0])
            cx, cy, bw, bh = map(float, parts[1:])
            assert 0 <= cid <= 6
            assert 0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0
            assert 0.0 < bw <= 1.0 and 0.0 < bh <= 1.0


def test_hotpig_tabular_and_video_splits_have_no_leakage() -> None:
    vid_df = pd.read_csv(PROCESSED_DIR / "health" / "hotpig_excerpt_frames_index.csv")
    assert len(vid_df) == 360
    sample_img = cv2.imread(str(DATASETS_DIR / vid_df.iloc[0]["image_rel_path"]))
    assert sample_img is not None

    train_pigs = set(pd.read_csv(SPLITS_DIR / "train" / "hotpig_tabular" / "hotpig_train.csv", usecols=["pig_id"])["pig_id"].unique())
    val_pigs = set(pd.read_csv(SPLITS_DIR / "validation" / "hotpig_tabular" / "hotpig_validation.csv", usecols=["pig_id"])["pig_id"].unique())
    test_pigs = set(pd.read_csv(SPLITS_DIR / "test" / "hotpig_tabular" / "hotpig_test.csv", usecols=["pig_id"])["pig_id"].unique())
    assert train_pigs.isdisjoint(val_pigs)
    assert train_pigs.isdisjoint(test_pigs)
    assert val_pigs.isdisjoint(test_pigs)
    assert len(train_pigs | val_pigs | test_pigs) == 24


def test_pigrgb_weight_processed_and_split_by_weight_group() -> None:
    wt_df = pd.read_csv(PROCESSED_DIR / "pig_weight" / "pigrgb_weight_manifest.csv")
    assert len(wt_df) == 30
    assert int(wt_df["has_mask"].sum()) == 10
    assert set(wt_df["split"].unique()) == {"train", "validation", "test"}
    # No weight bucket spans multiple splits
    assert wt_df.groupby("weight_kg")["split"].nunique().max() == 1


def test_sk_farm_readiness_non_pii_and_visualizations_exist() -> None:
    readiness = json.loads((PROCESSED_DIR / "breeding" / "sk_farm_readiness.json").read_text(encoding="utf-8"))
    assert readiness["pii_exported"] is False
    assert readiness["database_found"] is True
    assert "breeding_records" in readiness["table_row_counts"]

    expected_charts = [
        REPORTS_DIR / "viz_ufmg_annotated_samples.png",
        REPORTS_DIR / "viz_hotpig_video_and_weight_samples.png",
        REPORTS_DIR / "viz_behavior_class_distribution.png",
        REPORTS_DIR / "viz_dataset_storage_summary.png",
        REPORTS_DIR / "viz_data_quality_missing_summary.png",
    ]
    for c in expected_charts:
        assert c.exists() and c.stat().st_size > 10_000, f"Missing or tiny visualization: {c}"
