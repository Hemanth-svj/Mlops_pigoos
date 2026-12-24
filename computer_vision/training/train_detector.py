"""Train & evaluate Multi-Scale Pig Object Detector with Hard-Negative Mining on DS-UFMG-BEH."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import joblib
import numpy as np
import pandas as pd
from xgboost import XGBClassifier

from computer_vision.preprocessing.feature_extractor import (
    compute_iou_array,
    extract_detector_features,
    generate_pig_proposals,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASETS_DIR = PROJECT_ROOT / "datasets"
WEIGHTS_DIR = PROJECT_ROOT / "computer_vision" / "weights"


def _load_yolo_boxes(label_path: Path, w: int, h: int) -> np.ndarray:
    if not label_path.exists():
        return np.zeros((0, 4), dtype=np.float32)
    boxes = []
    for line in label_path.read_text(encoding="utf-8").splitlines():
        parts = line.strip().split()
        if len(parts) == 5:
            _cid, cx, cy, bw, bh = map(float, parts)
            boxes.append(
                [
                    max(0.0, (cx - bw / 2.0) * w),
                    max(0.0, (cy - bh / 2.0) * h),
                    min(float(w), (cx + bw / 2.0) * w),
                    min(float(h), (cy + bh / 2.0) * h),
                ]
            )
    return np.array(boxes, dtype=np.float32) if boxes else np.zeros((0, 4), dtype=np.float32)


def _voc_ap(rec: np.ndarray, prec: np.ndarray) -> float:
    """Compute Average Precision (area under interpolated precision-recall curve)."""
    mrec = np.concatenate(([0.0], rec, [1.0]))
    mpre = np.concatenate(([0.0], prec, [0.0]))
    for i in range(mpre.size - 1, 0, -1):
        mpre[i - 1] = np.maximum(mpre[i - 1], mpre[i])
    idx = np.where(mrec[1:] != mrec[:-1])[0]
    return float(np.sum((mrec[idx + 1] - mrec[idx]) * mpre[idx + 1]))


def evaluate_detector_split(
    model: XGBClassifier,
    df_split: pd.DataFrame,
    *,
    conf_thresh: float,
    nms_iou: float = 0.32,
    eval_iou: float = 0.50,
    max_frames: int | None = None,
) -> dict[str, Any]:
    """Evaluate detector predictions on held-out frames (Precision, Recall, F1, AP@0.5, Count MAE)."""
    sub = df_split.head(max_frames) if max_frames else df_split
    all_detections: list[tuple[float, int]] = []  # (score, is_tp)
    total_gt = 0
    tp_total = 0
    fp_total = 0
    count_abs_errors: list[int] = []

    for _, row in sub.iterrows():
        img = cv2.imread(str(DATASETS_DIR / row["image_rel_path"]))
        if img is None:
            continue
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        h, w = img.shape[:2]
        gt = _load_yolo_boxes(DATASETS_DIR / row["label_rel_path"], w, h)
        total_gt += len(gt)

        props = generate_pig_proposals(img, lab)
        if not props:
            count_abs_errors.append(len(gt))
            continue

        feats = np.vstack([extract_detector_features(img, lab, hsv, pr, w, h) for pr in props])
        probs = model.predict_proba(feats)[:, 1]
        keep = np.where(probs >= conf_thresh)[0]
        if len(keep) == 0:
            count_abs_errors.append(len(gt))
            continue

        boxes_xywh = [
            [props[i][0], props[i][1], props[i][2] - props[i][0], props[i][3] - props[i][1]]
            for i in keep
        ]
        scores = [float(probs[i]) for i in keep]
        nms_idx = cv2.dnn.NMSBoxes(boxes_xywh, scores, conf_thresh, nms_iou)
        selected = [keep[int(i)] for i in nms_idx] if len(nms_idx) else []
        selected.sort(key=lambda idx: float(probs[idx]), reverse=True)

        count_abs_errors.append(abs(len(selected) - len(gt)))
        matched = set()
        for idx in selected:
            pr = props[idx]
            sc = float(probs[idx])
            ious = compute_iou_array(pr, gt)
            best_j = int(np.argmax(ious)) if len(ious) else -1
            if best_j >= 0 and ious[best_j] >= eval_iou and best_j not in matched:
                matched.add(best_j)
                tp_total += 1
                all_detections.append((sc, 1))
            else:
                fp_total += 1
                all_detections.append((sc, 0))

    all_detections.sort(key=lambda x: x[0], reverse=True)
    if all_detections and total_gt > 0:
        tp_arr = np.cumsum([d[1] for d in all_detections]).astype(np.float32)
        fp_arr = np.cumsum([1 - d[1] for d in all_detections]).astype(np.float32)
        rec_curve = tp_arr / float(total_gt)
        prec_curve = tp_arr / np.maximum(1.0, tp_arr + fp_arr)
        ap_50 = _voc_ap(rec_curve, prec_curve)
    else:
        ap_50 = 0.0

    fn_total = max(0, total_gt - tp_total)
    precision = tp_total / max(1, tp_total + fp_total)
    recall = tp_total / max(1, total_gt)
    f1 = (2 * precision * recall) / max(1e-6, precision + recall)
    return {
        "frames_evaluated": int(len(sub)),
        "total_gt_pigs": int(total_gt),
        "tp": int(tp_total),
        "fp": int(fp_total),
        "fn": int(fn_total),
        "precision": round(float(precision), 4),
        "recall": round(float(recall), 4),
        "f1": round(float(f1), 4),
        "mAP_50": round(float(ap_50), 4),
        "count_mae": round(float(np.mean(count_abs_errors)) if count_abs_errors else 0.0, 3),
    }


def train_detector_pipeline(seed: int = 42) -> dict[str, Any]:
    t_start = time.time()
    WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    idx_df = pd.read_csv(DATASETS_DIR / "processed" / "pig_detection" / "ufmg_keyframes_index.csv")
    train_df = idx_df[idx_df["split"] == "train"].copy()
    val_df = idx_df[idx_df["split"] == "validation"].copy()
    test_df = idx_df[idx_df["split"] == "test"].copy()

    # Sample diverse frames across train sessions v12 & v14 (260 frames -> ~3,400 positive pig boxes)
    train_sample = train_df.sample(n=min(260, len(train_df)), random_state=seed)

    X_list: list[np.ndarray] = []
    y_list: list[int] = []
    train_images_cache: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, list[tuple[int, int, int, int]]]] = []

    print("[Detector 1/3] Extracting positive & negative training ROIs from v12/v14...")
    for _, row in train_sample.iterrows():
        img = cv2.imread(str(DATASETS_DIR / row["image_rel_path"]))
        if img is None:
            continue
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        h, w = img.shape[:2]
        gt = _load_yolo_boxes(DATASETS_DIR / row["label_rel_path"], w, h)
        if len(gt) == 0:
            continue

        for b in gt:
            bx = (int(b[0]), int(b[1]), int(b[2]), int(b[3]))
            X_list.append(extract_detector_features(img, lab, hsv, bx, w, h))
            y_list.append(1)

        # Include overlapping positive jitter proposals + background negatives (incl. partial overlaps 0.05..0.32)
        props = generate_pig_proposals(img, lab)
        train_images_cache.append((img, lab, hsv, gt, props))

        neg_easy = 0
        neg_partial = 0
        rng.shuffle(props)
        for pr in props:
            ious = compute_iou_array(pr, gt)
            mx = float(ious.max()) if len(ious) else 0.0
            if mx >= 0.62:
                X_list.append(extract_detector_features(img, lab, hsv, pr, w, h))
                y_list.append(1)
            elif 0.12 <= mx <= 0.34 and neg_partial < len(gt) * 2:
                X_list.append(extract_detector_features(img, lab, hsv, pr, w, h))
                y_list.append(0)
                neg_partial += 1
            elif mx < 0.12 and neg_easy < len(gt) * 2:
                X_list.append(extract_detector_features(img, lab, hsv, pr, w, h))
                y_list.append(0)
                neg_easy += 1

    # Add PIGRGB-Weight training samples (different pen/camera distance angle!) if available
    wt_train_csv = DATASETS_DIR / "splits" / "train" / "pig_weight" / "manifest.csv"
    if wt_train_csv.exists():
        wt_df = pd.read_csv(wt_train_csv)
        for _, wrow in wt_df.iterrows():
            img = cv2.imread(str(DATASETS_DIR / wrow["image_rel_path"]))
            if img is None:
                continue
            lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            h, w = img.shape[:2]
            # Find central foreground pig contour heuristically for weak train box only if strong blob
            L = lab[:, :, 0]
            _, th = cv2.threshold(cv2.GaussianBlur(L, (5, 5), 0), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            num, _, stats, _ = cv2.connectedComponentsWithStats(th)
            best_box = None
            best_area = 0
            for ci in range(1, num):
                x, y, bw, bh, area = stats[ci]
                if area > best_area and 80 <= bw <= w * 0.8 and 60 <= bh <= h * 0.8:
                    best_area = area
                    best_box = (int(x), int(y), int(x + bw), int(y + bh))
            if best_box:
                X_list.append(extract_detector_features(img, lab, hsv, best_box, w, h))
                y_list.append(1)

    X1 = np.vstack(X_list)
    y1 = np.array(y_list, dtype=np.int32)
    print(f"   Round-1 samples: {X1.shape}, pos={int(y1.sum())}, neg={int((y1 == 0).sum())}")

    stage1_clf = XGBClassifier(
        n_estimators=180,
        max_depth=5,
        learning_rate=0.08,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=seed,
        n_jobs=-1,
    )
    stage1_clf.fit(X1, y1)

    # Hard-Negative Mining on training frames (never touching val/test!)
    print("[Detector 2/3] Hard-negative mining across training scenes...")
    hard_negs: list[np.ndarray] = []
    for img, lab, hsv, gt, props in train_images_cache[:180]:
        h, w = img.shape[:2]
        if not props:
            continue
        feats = np.vstack([extract_detector_features(img, lab, hsv, pr, w, h) for pr in props])
        probs = stage1_clf.predict_proba(feats)[:, 1]
        for idx in np.where(probs >= 0.55)[0]:
            ious = compute_iou_array(props[idx], gt)
            mx = float(ious.max()) if len(ious) else 0.0
            if mx < 0.28:
                hard_negs.append(feats[idx])

    if hard_negs:
        hard_X = np.vstack(hard_negs)
        hard_y = np.zeros(len(hard_X), dtype=np.int32)
        X2 = np.vstack([X1, hard_X])
        y2 = np.concatenate([y1, hard_y])
    else:
        X2, y2 = X1, y1
    print(f"   Added {len(hard_negs)} hard negatives -> total training matrix {X2.shape}")

    final_clf = XGBClassifier(
        n_estimators=240,
        max_depth=5,
        learning_rate=0.07,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=seed,
        n_jobs=-1,
    )
    final_clf.fit(X2, y2)

    # Tune confidence threshold on held-out validation session (v16/v152) in a single feature pass
    print("[Detector 3/3] Tuning threshold on validation (v16/v152) & evaluating unseen test (v15/v17)...", flush=True)
    val_sample = val_df.sample(n=min(51, len(val_df)), random_state=seed)
    val_cached = []
    for _, row in val_sample.iterrows():
        img = cv2.imread(str(DATASETS_DIR / row["image_rel_path"]))
        if img is None:
            continue
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        h, w = img.shape[:2]
        gt = _load_yolo_boxes(DATASETS_DIR / row["label_rel_path"], w, h)
        props = generate_pig_proposals(img, lab)
        if not props:
            continue
        feats = np.vstack([extract_detector_features(img, lab, hsv, pr, w, h) for pr in props])
        probs = final_clf.predict_proba(feats)[:, 1]
        val_cached.append((props, probs, gt))

    best_thresh = 0.78
    best_f1 = -1.0
    val_sweep = {}
    for th in (0.65, 0.75, 0.82, 0.88):
        tp_v, fp_v, fn_v = 0, 0, 0
        for props, probs, gt in val_cached:
            keep = np.where(probs >= th)[0]
            boxes_xywh = [[props[i][0], props[i][1], props[i][2] - props[i][0], props[i][3] - props[i][1]] for i in keep]
            scores = [float(probs[i]) for i in keep]
            nms_idx = cv2.dnn.NMSBoxes(boxes_xywh, scores, th, 0.32) if len(keep) else []
            sel = [keep[int(i)] for i in nms_idx] if len(nms_idx) else []
            matched = set()
            for idx in sel:
                ious = compute_iou_array(props[idx], gt)
                bj = int(np.argmax(ious)) if len(ious) else -1
                if bj >= 0 and ious[bj] >= 0.50 and bj not in matched:
                    matched.add(bj)
                    tp_v += 1
                else:
                    fp_v += 1
            fn_v += max(0, len(gt) - len(matched))
        p_v = tp_v / max(1, tp_v + fp_v)
        r_v = tp_v / max(1, tp_v + fn_v)
        f1_v = (2 * p_v * r_v) / max(1e-6, p_v + r_v)
        val_sweep[str(th)] = {"precision": round(p_v, 4), "recall": round(r_v, 4), "f1": round(f1_v, 4)}
        if f1_v > best_f1:
            best_f1 = f1_v
            best_thresh = th
    print(f"   Selected validation threshold={best_thresh} (val F1={best_f1:.4f})", flush=True)

    # Final unseen test evaluation across ALL 144 test frames (sessions v15 + v17)
    test_metrics_50 = evaluate_detector_split(
        final_clf, test_df, conf_thresh=best_thresh, nms_iou=0.32, eval_iou=0.50
    )
    test_metrics_40 = evaluate_detector_split(
        final_clf, test_df, conf_thresh=best_thresh, nms_iou=0.32, eval_iou=0.40
    )

    artifact = {
        "model_family": "xgboost_cv_detector",
        "version_tag": "pig-det-xgb-v1",
        "dataset_source": "UFMG Zenodo 24226319 (CC-BY-4.0)",
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "recommended_conf_threshold": best_thresh,
        "recommended_nms_iou": 0.32,
        "model": final_clf,
        "validation_threshold_sweep": val_sweep,
        "test_metrics_iou_050": test_metrics_50,
        "test_metrics_iou_040": test_metrics_40,
        "elapsed_sec": round(time.time() - t_start, 2),
    }
    art_path = WEIGHTS_DIR / "pig_detector_xgb.joblib"
    joblib.dump(artifact, art_path)

    report = {k: v for k, v in artifact.items() if k != "model"}
    report["artifact_path"] = str(art_path)
    (WEIGHTS_DIR / "detector_eval_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Detector Evaluation (Unseen v15/v17 Test IoU@0.50):", json.dumps(test_metrics_50, indent=2))
    print("Detector Evaluation (Unseen v15/v17 Test IoU@0.40):", json.dumps(test_metrics_40, indent=2))
    return report


if __name__ == "__main__":
    train_detector_pipeline()
