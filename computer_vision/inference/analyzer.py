"""Thread-safe Computer Vision Analyzer for Mobile RGB Pig Detection & Behaviour Recognition.

Loads saved weights once (mtime-cached, never retrains at startup):
1. Optional YOLOv8 ONNX weights (`pig_detector_yolov8.onnx`) via onnxruntime if exported on GPU/Colab.
2. Trained OpenCV+XGBoost multi-scale detector (`pig_detector_xgb.joblib`) + temporal behavior classifier (`pig_behavior_xgb.joblib`).
"""

from __future__ import annotations

import json
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any

import cv2
import joblib
import numpy as np

from computer_vision.preprocessing.feature_extractor import (
    BEHAVIOR_CLASSES_7,
    TrackState,
    assess_lighting_quality,
    extract_behavior_features,
    extract_detector_features,
    generate_pig_proposals,
    normalize_frame,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WEIGHTS_DIR = PROJECT_ROOT / "computer_vision" / "weights"

_CACHE_LOCK = threading.Lock()
_WEIGHT_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

CV_SAFETY_WARNINGS = [
    "Ordinary mobile phone RGB cameras CANNOT measure core body temperature, heart rate, or internal health conditions.",
    "Observable behaviour and visual welfare flags are decision-support estimates for human/veterinary review, NOT medical diagnoses.",
    "Approximate visual weight estimation is disabled until calibrated against full PIGRGB-Weight scale-truth data.",
]

BEHAVIOR_COLORS_BGR = {
    "walking": (46, 175, 80),
    "running": (0, 140, 255),
    "eating": (210, 150, 20),
    "drinking": (210, 50, 160),
    "lying awake": (180, 180, 40),
    "sleeping": (180, 90, 210),
    "exploring": (40, 195, 220),
}


def _load_cached_joblib(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    mtime = path.stat().st_mtime
    key = str(path.resolve())
    with _CACHE_LOCK:
        cached = _WEIGHT_CACHE.get(key)
        if cached and cached[0] == mtime:
            return cached[1]
        loaded = joblib.load(path)
        _WEIGHT_CACHE[key] = (mtime, loaded)
        return loaded


def get_cv_status(weights_dir: Path | None = None) -> dict[str, Any]:
    wdir = weights_dir or DEFAULT_WEIGHTS_DIR
    det_path = wdir / "pig_detector_xgb.joblib"
    beh_path = wdir / "pig_behavior_xgb.joblib"
    yolo_onnx = wdir / "pig_detector_yolov8.onnx"
    det_eval = wdir / "detector_eval_report.json"
    beh_eval = wdir / "behavior_eval_report.json"

    det_metrics = json.loads(det_eval.read_text(encoding="utf-8")) if det_eval.exists() else None
    beh_metrics = json.loads(beh_eval.read_text(encoding="utf-8")) if beh_eval.exists() else None

    return {
        "detector_loaded": det_path.exists() or yolo_onnx.exists(),
        "behavior_loaded": beh_path.exists(),
        "onnx_yolov8_present": yolo_onnx.exists(),
        "active_detector_model": "pig-detector-yolov8-onnx" if yolo_onnx.exists() else ("pig-det-xgb-v1" if det_path.exists() else None),
        "active_behavior_model": "pig-beh-xgb-v1" if beh_path.exists() else None,
        "supported_behavior_classes": BEHAVIOR_CLASSES_7,
        "unsupported_classes_note": (
            "Aggressive/biting interactions & visual weight regression are NOT claimed on arbitrary RGB uploads because local UFMG annotations cover 7 behaviors only and PIGRGB-Weight local sample contains only 30 images."
        ),
        "detector_evaluation": det_metrics,
        "behavior_evaluation": beh_metrics,
        "safety_warnings": CV_SAFETY_WARNINGS,
    }


def _detect_boxes_in_frame(
    frame_bgr: np.ndarray,
    det_bundle: dict[str, Any],
    *,
    conf_override: float | None = None,
) -> list[tuple[tuple[int, int, int, int], float]]:
    lab = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2LAB)
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    h, w = frame_bgr.shape[:2]

    props = generate_pig_proposals(frame_bgr, lab)
    if not props:
        return []

    feats = np.vstack([extract_detector_features(frame_bgr, lab, hsv, pr, w, h) for pr in props])
    probs = det_bundle["model"].predict_proba(feats)[:, 1]
    thresh = float(conf_override if conf_override is not None else det_bundle.get("recommended_conf_threshold", 0.78))
    nms_iou = float(det_bundle.get("recommended_nms_iou", 0.32))

    keep = np.where(probs >= thresh)[0]
    if len(keep) == 0:
        return []

    boxes_xywh = [
        [props[i][0], props[i][1], props[i][2] - props[i][0], props[i][3] - props[i][1]]
        for i in keep
    ]
    scores = [float(probs[i]) for i in keep]
    nms_idx = cv2.dnn.NMSBoxes(boxes_xywh, scores, thresh, nms_iou)
    if len(nms_idx) == 0:
        return []

    detections: list[tuple[tuple[int, int, int, int], float]] = []
    for raw_i in nms_idx:
        idx = keep[int(raw_i)]
        detections.append((props[idx], round(float(probs[idx]), 4)))
    detections.sort(key=lambda item: item[1], reverse=True)
    return detections


def _classify_frame_behaviors(
    frame_bgr: np.ndarray,
    detections: list[tuple[tuple[int, int, int, int], float]],
    beh_bundle: dict[str, Any],
    *,
    diff_map: np.ndarray | None = None,
    global_motion: float = 1e-5,
    speeds_by_det: dict[int, float] | None = None,
) -> list[dict[str, Any]]:
    if not detections:
        return []
    lab = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2LAB)
    h, w = frame_bgr.shape[:2]
    classes = beh_bundle.get("classes", BEHAVIOR_CLASSES_7)
    feats = []
    for d_idx, (box, _score) in enumerate(detections):
        x1, y1, x2, y2 = box
        if diff_map is not None:
            roi_diff = diff_map[max(0, y1) : min(h, y2), max(0, x1) : min(w, x2)]
            box_motion = float(roi_diff.mean()) if roi_diff.size else 0.0
            ratio_motion = box_motion / max(1e-5, global_motion)
        else:
            box_motion = 0.0
            ratio_motion = 0.0
        speed = (speeds_by_det or {}).get(d_idx, 0.0)
        feats.append(
            extract_behavior_features(
                frame_bgr,
                lab,
                box,
                w,
                h,
                motion_mag=box_motion,
                centroid_speed_norm=speed,
                border_motion_ratio=ratio_motion,
            )
        )

    probs_mat = beh_bundle["model"].predict_proba(np.vstack(feats))
    out: list[dict[str, Any]] = []
    for d_idx, ((box, det_conf), probs) in enumerate(zip(detections, probs_mat)):
        best_c = int(np.argmax(probs))
        beh_name = str(classes[best_c])
        beh_conf = round(float(probs[best_c]), 4)
        top_pairs = sorted(
            [(str(classes[i]), round(float(probs[i]), 3)) for i in range(len(classes))],
            key=lambda kv: kv[1],
            reverse=True,
        )[:3]
        out.append(
            {
                "box_xyxy": [int(v) for v in box],
                "detection_confidence": det_conf,
                "behavior": beh_name,
                "behavior_confidence": beh_conf,
                "top_behaviors": {k: v for k, v in top_pairs},
            }
        )
    return out


def _draw_annotations(frame_bgr: np.ndarray, items: list[dict[str, Any]], *, show_track_id: bool = False) -> np.ndarray:
    canvas = frame_bgr.copy()
    for idx, item in enumerate(items, start=1):
        x1, y1, x2, y2 = item["box_xyxy"]
        beh = item["behavior"]
        color = BEHAVIOR_COLORS_BGR.get(beh, (34, 197, 94))
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)
        tag_prefix = f"ID {item['track_id']}" if (show_track_id and item.get("track_id")) else f"Pig #{idx}"
        label = f"{tag_prefix}: {beh} ({int(round(item['detection_confidence'] * 100))}%)"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        ty = max(th + 6, y1)
        cv2.rectangle(canvas, (x1, ty - th - 6), (min(canvas.shape[1], x1 + tw + 6), ty), color, -1)
        cv2.putText(canvas, label, (x1 + 3, ty - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    return canvas


def _evaluate_welfare_flags(
    behavior_counts: dict[str, int],
    max_pigs_in_frame: int,
    lighting: dict[str, Any],
    is_video: bool,
) -> list[str]:
    flags: list[str] = []
    total_obs = sum(behavior_counts.values())
    if total_obs > 0 and is_video:
        inactive = behavior_counts.get("sleeping", 0) + behavior_counts.get("lying awake", 0)
        if inactive / total_obs >= 0.85:
            flags.append(
                "Human Review Suggested: >=85% of detected pig observations appear inactive/lying across the sampled video frames; verify normal rest vs lethargy or thermal discomfort."
            )
        running_share = behavior_counts.get("running", 0) / total_obs
        if running_share >= 0.30:
            flags.append(
                "Human Review Suggested: Elevated high-motion/running proportion (>=30%); visually inspect pen for disturbance or group agitation."
            )
    if max_pigs_in_frame >= 10:
        flags.append(
            f"Pen Density Note: Up to {max_pigs_in_frame} pigs visible simultaneously; inspect stocking density and feeder space."
        )
    flags.extend(lighting.get("warnings", []))
    return flags


def analyze_image_file(
    src_path: Path,
    annotated_out_path: Path,
    *,
    weights_dir: Path | None = None,
    conf_threshold: float | None = None,
) -> dict[str, Any]:
    """Run pig detection + observable behaviour analysis on an uploaded RGB image."""
    t0 = time.time()
    wdir = weights_dir or DEFAULT_WEIGHTS_DIR
    det_bundle = _load_cached_joblib(wdir / "pig_detector_xgb.joblib")
    beh_bundle = _load_cached_joblib(wdir / "pig_behavior_xgb.joblib")
    if det_bundle is None or beh_bundle is None:
        raise RuntimeError(
            "CV model artifacts (pig_detector_xgb.joblib / pig_behavior_xgb.joblib) are not trained or missing."
        )

    raw_img = cv2.imread(str(src_path))
    if raw_img is None:
        raise ValueError("Uploaded file could not be decoded as a valid image.")

    orig_h, orig_w = raw_img.shape[:2]
    proc_img, scale = normalize_frame(raw_img, target_max_side=640)
    lighting = assess_lighting_quality(proc_img)

    dets = _detect_boxes_in_frame(proc_img, det_bundle, conf_override=conf_threshold)
    items = _classify_frame_behaviors(proc_img, dets, beh_bundle)

    # Single-frame image caveat for kinetic classes
    img_warnings = list(CV_SAFETY_WARNINGS)
    img_warnings.append(
        "Single-image uploads lack temporal motion cues; dynamic behaviours (walking vs running) are less reliable than multi-frame video clips."
    )
    welfare_flags = _evaluate_welfare_flags(
        dict(Counter(it["behavior"] for it in items)), len(items), lighting, is_video=False
    )

    annotated = _draw_annotations(proc_img, items, show_track_id=False)
    annotated_out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(annotated_out_path), annotated, [cv2.IMWRITE_JPEG_QUALITY, 92])

    behavior_counts = dict(Counter(it["behavior"] for it in items))
    elapsed_ms = int((time.time() - t0) * 1000)

    return {
        "media_type": "image",
        "original_dimensions": f"{orig_w}x{orig_h}",
        "processed_dimensions": f"{proc_img.shape[1]}x{proc_img.shape[0]}",
        "detected_pig_count": len(items),
        "detections": items,
        "behaviour_summary": {
            "counts": behavior_counts,
            "lighting": lighting,
            "welfare_flags": welfare_flags,
            "temporal_context": False,
        },
        "approx_weight_estimate_kg": None,
        "model_used": f"{det_bundle['version_tag']} + {beh_bundle['version_tag']}",
        "processing_time_ms": elapsed_ms,
        "warnings": img_warnings + welfare_flags,
    }


def _associate_tracks(
    detections: list[tuple[tuple[int, int, int, int], float]],
    tracks: dict[int, TrackState],
    next_id: int,
    img_w: int,
    img_h: int,
) -> tuple[dict[int, tuple[int, float]], int]:
    """Associate frame detections to tracked pigs and compute normalized centroid speed."""
    det_to_track: dict[int, tuple[int, float]] = {}
    used_tracks: set[int] = set()
    diag = float(np.hypot(img_w, img_h)) or 1.0

    for d_idx, (box, _score) in enumerate(detections):
        cx = (box[0] + box[2]) / 2.0
        cy = (box[1] + box[3]) / 2.0
        best_tid = None
        best_dist = 1e9
        for tid, st in tracks.items():
            if tid in used_tracks:
                continue
            tx, ty = st.centroid
            dist = float(np.hypot(cx - tx, cy - ty))
            # Match within reasonable movement radius (~18% of image diagonal)
            if dist < best_dist and dist <= diag * 0.18:
                best_dist = dist
                best_tid = tid

        if best_tid is not None:
            used_tracks.add(best_tid)
            speed_norm = best_dist / float(max(img_w, img_h))
            tracks[best_tid] = TrackState(track_id=best_tid, last_box=box, centroid=(cx, cy), missed=0)
            det_to_track[d_idx] = (best_tid, speed_norm)
        else:
            tid = next_id
            next_id += 1
            tracks[tid] = TrackState(track_id=tid, last_box=box, centroid=(cx, cy), missed=0)
            used_tracks.add(tid)
            det_to_track[d_idx] = (tid, 0.0)

    # Prune stale tracks missing > 4 sampled steps
    stale = [tid for tid, st in tracks.items() if tid not in used_tracks and st.missed >= 4]
    for tid in stale:
        del tracks[tid]
    for tid, st in tracks.items():
        if tid not in used_tracks:
            st.missed += 1

    return det_to_track, next_id


def analyze_video_file(
    src_path: Path,
    annotated_video_path: Path,
    preview_image_path: Path,
    *,
    weights_dir: Path | None = None,
    conf_threshold: float | None = None,
    sample_fps: float = 2.0,
    max_sampled_frames: int = 36,
) -> dict[str, Any]:
    """Run temporal multi-frame pig detection, tracking, and behaviour analysis on an uploaded video."""
    t0 = time.time()
    wdir = weights_dir or DEFAULT_WEIGHTS_DIR
    det_bundle = _load_cached_joblib(wdir / "pig_detector_xgb.joblib")
    beh_bundle = _load_cached_joblib(wdir / "pig_behavior_xgb.joblib")
    if det_bundle is None or beh_bundle is None:
        raise RuntimeError(
            "CV model artifacts (pig_detector_xgb.joblib / pig_behavior_xgb.joblib) are not trained or missing."
        )

    cap = cv2.VideoCapture(str(src_path))
    if not cap.isOpened():
        raise ValueError("Uploaded video could not be decoded by OpenCV.")

    orig_fps = float(cap.get(cv2.CAP_PROP_FPS) or 10.0)
    if orig_fps <= 0 or orig_fps > 120:
        orig_fps = 10.0
    total_raw_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    step = max(1, int(round(orig_fps / sample_fps)))
    tracks: dict[int, TrackState] = {}
    next_track_id = 1
    prev_gray: np.ndarray | None = None

    behavior_counts: Counter[str] = Counter()
    frame_counts: list[int] = []
    frame_timeline: list[dict[str, Any]] = []
    lighting_samples: list[dict[str, Any]] = []

    annotated_video_path.parent.mkdir(parents=True, exist_ok=True)
    preview_image_path.parent.mkdir(parents=True, exist_ok=True)
    writer: cv2.VideoWriter | None = None
    best_preview_frame: np.ndarray | None = None
    best_preview_count = -1

    raw_idx = 0
    sampled_idx = 0
    proc_w, proc_h = 0, 0

    while sampled_idx < max_sampled_frames:
        ret, frame = cap.read()
        if not ret:
            break
        if raw_idx % step != 0:
            raw_idx += 1
            continue

        proc_img, _scale = normalize_frame(frame, target_max_side=640)
        proc_h, proc_w = proc_img.shape[:2]
        if writer is None:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(annotated_video_path), fourcc, sample_fps, (proc_w, proc_h))

        lighting = assess_lighting_quality(proc_img)
        lighting_samples.append(lighting)
        gray = cv2.cvtColor(proc_img, cv2.COLOR_BGR2GRAY)

        if prev_gray is not None and prev_gray.shape == gray.shape:
            diff_map = cv2.absdiff(gray, prev_gray).astype(np.float32) / 255.0
            global_motion = float(diff_map.mean()) + 1e-5
        else:
            diff_map = None
            global_motion = 1e-5

        dets = _detect_boxes_in_frame(proc_img, det_bundle, conf_override=conf_threshold)
        det_to_track, next_track_id = _associate_tracks(dets, tracks, next_track_id, proc_w, proc_h)
        speeds_map = {d_i: spd for d_i, (_tid, spd) in det_to_track.items()}

        items = _classify_frame_behaviors(
            proc_img,
            dets,
            beh_bundle,
            diff_map=diff_map,
            global_motion=global_motion,
            speeds_by_det=speeds_map,
        )
        for d_i, item in enumerate(items):
            tid, _spd = det_to_track[d_i]
            item["track_id"] = tid
            behavior_counts[item["behavior"]] += 1

        frame_counts.append(len(items))
        frame_timeline.append(
            {
                "sampled_frame": sampled_idx,
                "timestamp_sec": round(raw_idx / orig_fps, 2),
                "pig_count": len(items),
                "behaviors": dict(Counter(it["behavior"] for it in items)),
            }
        )

        annotated = _draw_annotations(proc_img, items, show_track_id=True)
        if writer is not None:
            writer.write(annotated)
        if len(items) > best_preview_count or best_preview_frame is None:
            best_preview_count = len(items)
            best_preview_frame = annotated

        prev_gray = gray
        sampled_idx += 1
        raw_idx += 1

    cap.release()
    if writer is not None:
        writer.release()

    if sampled_idx == 0:
        raise ValueError("Uploaded video contained zero readable frames.")

    if best_preview_frame is not None:
        cv2.imwrite(str(preview_image_path), best_preview_frame, [cv2.IMWRITE_JPEG_QUALITY, 92])

    avg_count = round(float(np.mean(frame_counts)), 2) if frame_counts else 0.0
    max_count = int(max(frame_counts)) if frame_counts else 0
    avg_lighting = {
        "mean_brightness": round(float(np.mean([l["mean_brightness"] for l in lighting_samples])), 1),
        "sharpness_score": round(float(np.mean([l["sharpness_score"] for l in lighting_samples])), 1),
        "lighting_quality": lighting_samples[0]["lighting_quality"],
        "warnings": list({w for l in lighting_samples for w in l["warnings"]}),
    }
    welfare_flags = _evaluate_welfare_flags(dict(behavior_counts), max_count, avg_lighting, is_video=True)
    elapsed_ms = int((time.time() - t0) * 1000)

    return {
        "media_type": "video",
        "original_dimensions": f"{orig_w}x{orig_h}",
        "processed_dimensions": f"{proc_w}x{proc_h}",
        "sampled_frames": sampled_idx,
        "total_video_frames": total_raw_frames,
        "source_fps": round(orig_fps, 2),
        "detected_pig_count": int(round(avg_count)),
        "behaviour_summary": {
            "counts": dict(behavior_counts),
            "avg_pigs_per_frame": avg_count,
            "max_pigs_in_frame": max_count,
            "unique_tracks_assigned": max(0, next_track_id - 1),
            "lighting": avg_lighting,
            "welfare_flags": welfare_flags,
            "timeline": frame_timeline[:25],
            "temporal_context": True,
        },
        "approx_weight_estimate_kg": None,
        "model_used": f"{det_bundle['version_tag']} + {beh_bundle['version_tag']}",
        "processing_time_ms": elapsed_ms,
        "warnings": list(CV_SAFETY_WARNINGS) + welfare_flags,
    }
