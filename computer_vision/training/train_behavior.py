"""Train & evaluate Temporal + Spatial Pig Behaviour Recognizer on DS-UFMG-BEH video clips.

Uses strict session-grouped video splits (no clip or frame from v15/v17 ever leaks into train/val):
- Train: v12, v14 (315 MKV clips)
- Validation: v16, v152 (51 MKV clips)
- Test (Unseen Video Sessions): v15, v17 (48 MKV clips)
"""

from __future__ import annotations

import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from computer_vision.preprocessing.feature_extractor import (
    BEHAVIOR_CLASSES_7,
    extract_behavior_features,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASETS_DIR = PROJECT_ROOT / "datasets"
CLIPS_DIR = DATASETS_DIR / "raw" / "pig_behavior" / "ufmg_pig_behavior" / "clips"
MOT_CSV = DATASETS_DIR / "processed" / "pig_tracking" / "ufmg_mot_tracks.csv"
WEIGHTS_DIR = PROJECT_ROOT / "computer_vision" / "weights"

CLASS_TO_IDX = {c: i for i, c in enumerate(BEHAVIOR_CLASSES_7)}


def _extract_clip_sequence_features(
    clip_ids: list[str],
    mot_df: pd.DataFrame,
    *,
    frame_stride: int = 1,
    max_per_class_per_clip: int | None = None,
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Read raw MKV video clips sequentially to extract optical flow + spatial posture features."""
    X_rows: list[np.ndarray] = []
    y_rows: list[int] = []
    clip_refs: list[str] = []

    mot_grouped = {cid: cdf for cid, cdf in mot_df.groupby("clip_id")}

    for cid in clip_ids:
        mkv_path = CLIPS_DIR / f"{cid}.mkv"
        cdf = mot_grouped.get(cid)
        if not mkv_path.exists() or cdf is None or cdf.empty:
            continue

        cap = cv2.VideoCapture(str(mkv_path))
        if not cap.isOpened():
            continue

        frames_by_idx = {int(fidx): grp for fidx, grp in cdf.groupby("frame_idx")}
        prev_gray: np.ndarray | None = None
        prev_centroids: dict[int, tuple[float, float]] = {}
        class_quota: Counter[str] = Counter()

        fidx = 0
        while True:
            ret, img_bgr = cap.read()
            if not ret:
                break
            h, w = img_bgr.shape[:2]
            gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

            # Frame-to-frame motion map (abs diff + Gaussian smooth; 10x faster than Farneback and effective at 5fps)
            if prev_gray is not None:
                diff = cv2.absdiff(gray, prev_gray).astype(np.float32) / 255.0
                global_motion = float(diff.mean()) + 1e-5
            else:
                diff = np.zeros_like(gray, dtype=np.float32)
                global_motion = 1e-5

            rows_f = frames_by_idx.get(fidx)
            if rows_f is not None and (fidx % frame_stride == 0):
                lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB)
                for _, r in rows_f.iterrows():
                    beh = str(r["behavior"])
                    if beh not in CLASS_TO_IDX:
                        continue
                    x1, y1, x2, y2 = int(r["x1"]), int(r["y1"]), int(r["x2"]), int(r["y2"])
                    if x2 <= x1 + 4 or y2 <= y1 + 4:
                        continue

                    tid = int(r["track_id"]) if pd.notna(r["track_id"]) else -1
                    cx = (x1 + x2) / 2.0
                    cy = (y1 + y2) / 2.0
                    if tid in prev_centroids:
                        px, py = prev_centroids[tid]
                        dist_norm = float(np.hypot(cx - px, cy - py)) / float(max(w, h))
                    else:
                        dist_norm = 0.0
                    prev_centroids[tid] = (cx, cy)

                    if max_per_class_per_clip and class_quota[beh] >= max_per_class_per_clip:
                        continue

                    roi_diff = diff[max(0, y1) : min(h, y2), max(0, x1) : min(w, x2)]
                    box_motion = float(roi_diff.mean()) if roi_diff.size else 0.0
                    ratio_motion = box_motion / global_motion

                    feat = extract_behavior_features(
                        img_bgr,
                        lab,
                        (x1, y1, x2, y2),
                        w,
                        h,
                        motion_mag=box_motion,
                        centroid_speed_norm=dist_norm,
                        border_motion_ratio=ratio_motion,
                    )
                    X_rows.append(feat)
                    y_rows.append(CLASS_TO_IDX[beh])
                    clip_refs.append(cid)
                    class_quota[beh] += 1

            prev_gray = gray
            fidx += 1
        cap.release()

    return np.vstack(X_rows), np.array(y_rows, dtype=np.int32), clip_refs


def _eval_multiclass(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    labels = list(range(len(BEHAVIOR_CLASSES_7)))
    cm = confusion_matrix(y_true, y_pred, labels=labels).tolist()
    rep = classification_report(
        y_true, y_pred, labels=labels, target_names=BEHAVIOR_CLASSES_7, output_dict=True, zero_division=0
    )
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_precision": round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "macro_recall": round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4),
        "per_class_f1": {c: round(float(rep[c]["f1-score"]), 4) for c in BEHAVIOR_CLASSES_7},
        "per_class_support": {c: int(rep[c]["support"]) for c in BEHAVIOR_CLASSES_7},
        "confusion_matrix": cm,
        "samples": int(len(y_true)),
    }


def train_behavior_pipeline(seed: int = 42) -> dict[str, Any]:
    t0 = time.time()
    WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
    mot_df = pd.read_csv(MOT_CSV)

    train_clips = sorted(mot_df[mot_df["split"] == "train"]["clip_id"].unique().tolist())
    val_clips = sorted(mot_df[mot_df["split"] == "validation"]["clip_id"].unique().tolist())
    test_clips = sorted(mot_df[mot_df["split"] == "test"]["clip_id"].unique().tolist())

    print(f"[Behavior 1/3] Extracting temporal+spatial features: train={len(train_clips)}, val={len(val_clips)}, test={len(test_clips)} clips...")
    X_tr, y_tr, _ = _extract_clip_sequence_features(train_clips, mot_df, frame_stride=2)
    X_va, y_va, _ = _extract_clip_sequence_features(val_clips, mot_df, frame_stride=2)
    X_te, y_te, te_clips = _extract_clip_sequence_features(test_clips, mot_df, frame_stride=1)

    print(f"   Matrices built: X_tr={X_tr.shape}, X_va={X_va.shape}, X_te={X_te.shape}", flush=True)

    # Inverse-frequency class weights to handle ~5:1 class imbalance (drinking/running vs eating)
    counts = np.bincount(y_tr, minlength=len(BEHAVIOR_CLASSES_7)).astype(np.float32)
    cw = counts.sum() / (len(BEHAVIOR_CLASSES_7) * np.maximum(1.0, counts))
    sample_weights = cw[y_tr]

    dummy = DummyClassifier(strategy="most_frequent").fit(X_tr, y_tr)
    # Fit Logistic Regression baseline cleanly on capped stratified subset for speed
    rng_lr = np.random.default_rng(seed)
    lr_idx = rng_lr.choice(len(X_tr), size=min(8000, len(X_tr)), replace=False)
    lr_pipe = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=200, class_weight="balanced", random_state=seed)),
        ]
    ).fit(X_tr[lr_idx], y_tr[lr_idx])

    print("[Behavior 2/3] Training XGBoost 7-class temporal behavior classifier...", flush=True)
    xgb = XGBClassifier(
        n_estimators=220,
        max_depth=6,
        learning_rate=0.07,
        subsample=0.85,
        colsample_bytree=0.85,
        objective="multi:softprob",
        num_class=len(BEHAVIOR_CLASSES_7),
        eval_metric="mlogloss",
        early_stopping_rounds=20,
        random_state=seed,
        n_jobs=-1,
    )
    xgb.fit(X_tr, y_tr, sample_weight=sample_weights, eval_set=[(X_va, y_va)], verbose=False)

    print("[Behavior 3/3] Evaluating on ALL 48 unseen test clips (v15, v17)...")
    test_eval = {
        "xgboost": _eval_multiclass(y_te, xgb.predict(X_te)),
        "logistic_regression": _eval_multiclass(y_te, lr_pipe.predict(X_te)),
        "dummy_majority": _eval_multiclass(y_te, dummy.predict(X_te)),
    }

    artifact = {
        "model_family": "xgboost_temporal_behavior",
        "version_tag": "pig-beh-xgb-v1",
        "dataset_source": "UFMG Zenodo 24226319 (CC-BY-4.0)",
        "classes": BEHAVIOR_CLASSES_7,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": xgb,
        "split_summary": {
            "train_clips": len(train_clips),
            "val_clips": len(val_clips),
            "test_clips": len(test_clips),
            "train_instances": int(len(X_tr)),
            "val_instances": int(len(X_va)),
            "test_instances": int(len(X_te)),
        },
        "test_metrics": test_eval,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    art_path = WEIGHTS_DIR / "pig_behavior_xgb.joblib"
    joblib.dump(artifact, art_path)

    report = {k: v for k, v in artifact.items() if k != "model"}
    report["artifact_path"] = str(art_path)
    (WEIGHTS_DIR / "behavior_eval_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Behavior Recognition (Unseen v15/v17 Test Clips):", json.dumps(test_eval["xgboost"], indent=2))
    return report


if __name__ == "__main__":
    train_behavior_pipeline()
