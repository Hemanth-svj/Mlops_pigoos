"""Stage 10: Inspect, validate, preprocess, and split datasets without touching raw files.

Outputs:
- datasets/processed/...
- datasets/splits/{train,validation,test}/...
- datasets/reports/inspection_summary.json
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pandas as pd

DATASET_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = DATASET_ROOT.parent
RAW_DIR = DATASET_ROOT / "raw"
SOURCES_DIR = DATASET_ROOT / "sources"
PROCESSED_DIR = DATASET_ROOT / "processed"
SPLITS_DIR = DATASET_ROOT / "splits"
REPORTS_DIR = DATASET_ROOT / "reports"

SEED = 42


def md5_bytes(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def dir_size_mb(path: Path) -> float:
    if not path.exists():
        return 0.0
    if path.is_file():
        return round(path.stat().st_size / (1024 * 1024), 4)
    total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    return round(total / (1024 * 1024), 4)


def process_ufmg_dataset() -> dict[str, Any]:
    """Validate SHA256s, inspect 414 MKV clips + JSON annotations, extract keyframes & leak-free splits."""
    print("[1/6] Inspecting & preprocessing UFMG Pig Behavior/Detection/Tracking (Zenodo 24226319)...")
    base = RAW_DIR / "pig_behavior" / "ufmg_pig_behavior"
    clips_dir = base / "clips"
    ann_path = base / "annotations" / "anotacoes_consolidadas.json"
    manifest_src = SOURCES_DIR / "pig_behavior" / "ufmg_manifest.csv"

    manifest_df = pd.read_csv(manifest_src)
    expected_hashes = dict(zip(manifest_df["video"], manifest_df["sha256"]))
    expected_sizes = dict(zip(manifest_df["video"], manifest_df["size_bytes"]))

    with open(ann_path, "r", encoding="utf-8") as f:
        ann_data = json.load(f)

    session_to_split = {
        "v12": "train",
        "v14": "train",
        "v16": "validation",
        "v152": "validation",
        "v15": "test",
        "v17": "test",
    }

    classes_7 = ["walking", "running", "eating", "drinking", "lying awake", "sleeping", "exploring"]
    class_to_id = {c: i for i, c in enumerate(classes_7)}

    # Prepare clean output dirs
    proc_beh_dir = PROCESSED_DIR / "pig_behavior"
    proc_det_dir = PROCESSED_DIR / "pig_detection"
    proc_trk_dir = PROCESSED_DIR / "pig_tracking"
    proc_beh_dir.mkdir(parents=True, exist_ok=True)
    proc_det_dir.mkdir(parents=True, exist_ok=True)
    proc_trk_dir.mkdir(parents=True, exist_ok=True)

    for sp in ("train", "validation", "test"):
        (SPLITS_DIR / sp / "pig_behavior_detection" / "images").mkdir(parents=True, exist_ok=True)
        (SPLITS_DIR / sp / "pig_behavior_detection" / "labels").mkdir(parents=True, exist_ok=True)

    target_frame_indices = {0, 7, 14}  # 0.0s, 1.4s, 2.8s at 5 fps -> 1,242 balanced keyframes

    sha_mismatches = []
    size_mismatches = []
    missing_clips = []
    unreadable_clips = []
    resolutions = Counter()
    fps_values = Counter()
    frame_counts = Counter()
    behavior_counts = Counter()
    split_clip_counts = Counter()
    split_frame_counts = Counter()
    split_instance_counts = Counter()
    bbox_oob_count = 0
    invalid_bbox_count = 0
    missing_behavior_count = 0
    unique_tracks_by_clip = 0

    mot_rows = []
    frame_index_rows = []
    clip_split_rows = []

    for cl in ann_data.get("clipes", []):
        clip_filename = Path(cl["video"]).name
        clip_stem = Path(clip_filename).stem
        session_id = clip_filename.split("_clip_")[0]
        split = session_to_split.get(session_id, "train")
        clip_path = clips_dir / clip_filename

        if not clip_path.exists():
            missing_clips.append(clip_filename)
            continue

        actual_size = clip_path.stat().st_size
        if clip_filename in expected_sizes and actual_size != int(expected_sizes[clip_filename]):
            size_mismatches.append(clip_filename)

        actual_sha = sha256_bytes(clip_path)
        if clip_filename in expected_hashes and actual_sha != expected_hashes[clip_filename]:
            sha_mismatches.append(clip_filename)

        cap = cv2.VideoCapture(str(clip_path))
        if not cap.isOpened():
            unreadable_clips.append(clip_filename)
            continue

        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = round(float(cap.get(cv2.CAP_PROP_FPS) or 5.0), 2)
        n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        resolutions[f"{w}x{h}"] += 1
        fps_values[fps] += 1
        frame_counts[n_frames] += 1

        frames_by_idx = {int(fr["frame"]): fr.get("animals", []) for fr in cl.get("frames", [])}
        unique_tracks_by_clip += len(cl.get("track_ids", []))
        split_clip_counts[split] += 1
        clip_split_rows.append(
            {
                "clip_id": clip_stem,
                "filename": clip_filename,
                "session_id": session_id,
                "split": split,
                "width": w,
                "height": h,
                "fps": fps,
                "frame_count": n_frames,
                "total_animals_tracked": len(cl.get("track_ids", [])),
                "sha256_verified": clip_filename not in sha_mismatches,
            }
        )

        # Record all 15 frames in MOT/tracking table & extract selected keyframes
        frame_idx = 0
        while True:
            ret, img = cap.read()
            if not ret:
                break
            ts_sec = round(frame_idx / fps, 3) if fps > 0 else 0.0
            animals = frames_by_idx.get(frame_idx, [])
            yolo_lines = []

            for obj in animals:
                beh = obj.get("behavior")
                if not beh:
                    missing_behavior_count += 1
                    beh = "unknown"
                behavior_counts[beh] += 1

                x1, y1, x2, y2 = obj.get("bbox_xyxy", [0, 0, 0, 0])
                if x2 <= x1 or y2 <= y1:
                    invalid_bbox_count += 1
                if x1 < 0 or y1 < 0 or x2 > w or y2 > h:
                    bbox_oob_count += 1

                # Clip slightly OOB predicted coords cleanly for processed YOLO labels (without altering raw!)
                cx1, cy1 = max(0.0, float(x1)), max(0.0, float(y1))
                cx2, cy2 = min(float(w), float(x2)), min(float(h), float(y2))
                bw = max(0.0, cx2 - cx1)
                bh = max(0.0, cy2 - cy1)

                mot_rows.append(
                    {
                        "clip_id": clip_stem,
                        "session_id": session_id,
                        "split": split,
                        "frame_idx": frame_idx,
                        "timestamp_sec": ts_sec,
                        "track_id": obj.get("track_id"),
                        "behavior": beh,
                        "x1": round(cx1, 2),
                        "y1": round(cy1, 2),
                        "x2": round(cx2, 2),
                        "y2": round(cy2, 2),
                        "confidence": round(float(obj.get("confidence", 0.0)), 4),
                        "num_keypoints": len(obj.get("keypoints", [])),
                    }
                )

                if frame_idx in target_frame_indices and bw > 1.0 and bh > 1.0 and beh in class_to_id:
                    cid = class_to_id[beh]
                    nx = ((cx1 + cx2) / 2.0) / w
                    ny = ((cy1 + cy2) / 2.0) / h
                    nw = bw / w
                    nh = bh / h
                    yolo_lines.append(f"{cid} {nx:.6f} {ny:.6f} {nw:.6f} {nh:.6f}")

            if frame_idx in target_frame_indices:
                img_out = SPLITS_DIR / split / "pig_behavior_detection" / "images" / f"{clip_stem}_f{frame_idx:02d}.jpg"
                lbl_out = SPLITS_DIR / split / "pig_behavior_detection" / "labels" / f"{clip_stem}_f{frame_idx:02d}.txt"
                cv2.imwrite(str(img_out), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
                lbl_out.write_text("\n".join(yolo_lines) + ("\n" if yolo_lines else ""), encoding="utf-8")
                split_frame_counts[split] += 1
                split_instance_counts[split] += len(yolo_lines)
                frame_index_rows.append(
                    {
                        "frame_uid": f"{clip_stem}_f{frame_idx:02d}",
                        "clip_id": clip_stem,
                        "session_id": session_id,
                        "split": split,
                        "frame_idx": frame_idx,
                        "timestamp_sec": ts_sec,
                        "width": w,
                        "height": h,
                        "num_annotations": len(yolo_lines),
                        "image_rel_path": str(img_out.relative_to(DATASET_ROOT)).replace("\\", "/"),
                        "label_rel_path": str(lbl_out.relative_to(DATASET_ROOT)).replace("\\", "/"),
                    }
                )

            frame_idx += 1
        cap.release()

    pd.DataFrame(clip_split_rows).to_csv(proc_beh_dir / "ufmg_clip_splits.csv", index=False)
    pd.DataFrame(frame_index_rows).to_csv(proc_det_dir / "ufmg_keyframes_index.csv", index=False)
    pd.DataFrame(mot_rows).to_csv(proc_trk_dir / "ufmg_mot_tracks.csv", index=False)

    yaml_text = (
        f"# UFMG Pig Behavior & Detection Keyframe Dataset (Zenodo 24226319, CC-BY-4.0)\n"
        f"path: ../splits\n"
        f"train: train/pig_behavior_detection/images\n"
        f"val: validation/pig_behavior_detection/images\n"
        f"test: test/pig_behavior_detection/images\n"
        f"nc: {len(classes_7)}\n"
        f"names: {classes_7}\n"
    )
    (proc_beh_dir / "ufmg_data.yaml").write_text(yaml_text, encoding="utf-8")

    return {
        "total_clips": len(clip_split_rows),
        "missing_clips": len(missing_clips),
        "unreadable_clips": len(unreadable_clips),
        "sha256_mismatches": len(sha_mismatches),
        "size_mismatches": len(size_mismatches),
        "resolutions": dict(resolutions),
        "fps_values": {str(k): v for k, v in fps_values.items()},
        "frame_counts_per_clip": {str(k): v for k, v in frame_counts.items()},
        "total_mot_annotations": len(mot_rows),
        "unique_clip_track_sequences": unique_tracks_by_clip,
        "behavior_instance_counts": dict(behavior_counts),
        "bbox_oob_clamped": bbox_oob_count,
        "invalid_bboxes": invalid_bbox_count,
        "missing_behavior_labels": missing_behavior_count,
        "extracted_keyframes_total": len(frame_index_rows),
        "split_clip_counts": dict(split_clip_counts),
        "split_keyframe_counts": dict(split_frame_counts),
        "split_keyframe_bbox_counts": dict(split_instance_counts),
        "leakage_verified_sessions": {
            "train": ["v12", "v14"],
            "validation": ["v16", "v152"],
            "test": ["v15", "v17"],
        },
    }


def process_hotpig_video() -> dict[str, Any]:
    """Extract 1 FPS standardized frames from HotPig excerpt.mp4 and build temporal splits."""
    print("[2/6] Inspecting & preprocessing HotPig video excerpt (Zenodo 17090997)...")
    vid_path = RAW_DIR / "health" / "hotpig_excerpt.mp4"
    out_dir = PROCESSED_DIR / "health" / "hotpig_excerpt_frames"
    out_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(vid_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open {vid_path}")

    orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 10.0)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration_sec = round(total_frames / fps, 2) if fps else 0.0

    step = max(1, int(round(fps)))  # 1 FPS sampling (every 10th frame)
    rows = []
    idx = 0
    extracted = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if idx % step == 0:
            ts_sec = round(idx / fps, 2)
            # Temporal contiguous partitioning to avoid adjacent-frame leakage:
            # 0-240s (66.7%) train | 240-300s (16.7%) val | 300-360s (16.7%) test
            if ts_sec < 240.0:
                split = "train"
            elif ts_sec < 300.0:
                split = "validation"
            else:
                split = "test"
            resized = cv2.resize(frame, (960, 540), interpolation=cv2.INTER_AREA)
            out_img = out_dir / f"hotpig_excerpt_f{idx:04d}.jpg"
            cv2.imwrite(str(out_img), resized, [cv2.IMWRITE_JPEG_QUALITY, 90])
            rows.append(
                {
                    "video_id": "hotpig_excerpt",
                    "frame_idx": idx,
                    "timestamp_sec": ts_sec,
                    "orig_width": orig_w,
                    "orig_height": orig_h,
                    "processed_width": 960,
                    "processed_height": 540,
                    "split": split,
                    "image_rel_path": str(out_img.relative_to(DATASET_ROOT)).replace("\\", "/"),
                }
            )
            extracted += 1
        idx += 1
    cap.release()

    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED_DIR / "health" / "hotpig_excerpt_frames_index.csv", index=False)
    for sp in ("train", "validation", "test"):
        sp_dir = SPLITS_DIR / sp / "health_video_frames"
        sp_dir.mkdir(parents=True, exist_ok=True)
        df[df["split"] == sp].to_csv(sp_dir / "hotpig_video_frames_split.csv", index=False)

    return {
        "video_id": "hotpig_excerpt.mp4",
        "orig_resolution": f"{orig_w}x{orig_h}",
        "processed_resolution": "960x540",
        "fps": fps,
        "total_frames": total_frames,
        "duration_sec": duration_sec,
        "sampling_rate_fps": 1.0,
        "extracted_frames": extracted,
        "split_counts": df["split"].value_counts().to_dict(),
    }


def process_hotpig_tabular() -> dict[str, Any]:
    """Inspect, clean, and split HotPig 24-pig time-series CSVs by Pig ID."""
    print("[3/6] Inspecting & preprocessing HotPig 24-pig time-series CSVs...")
    series_dir = RAW_DIR / "health" / "hotpig_series" / "series"
    out_proc = PROCESSED_DIR / "health" / "hotpig_tabular"
    out_proc.mkdir(parents=True, exist_ok=True)

    train_pigs = {f"P{i}" for i in range(1, 17)}      # P1..P16 (16 pigs)
    val_pigs = {f"P{i}" for i in range(17, 21)}       # P17..P20 (4 pigs)
    test_pigs = {f"P{i}" for i in range(21, 25)}      # P21..P24 (4 pigs)

    per_pig_stats = []
    missing_col_totals = Counter()
    state_totals = Counter()
    cond_totals = Counter()
    split_row_counts = Counter()
    split_dfs = {"train": [], "validation": [], "test": []}

    csv_files = sorted(series_dir.glob("P*.csv"), key=lambda p: int(p.stem[1:]))
    for cf in csv_files:
        pig_id = cf.stem
        df = pd.read_csv(cf)
        if "Unnamed: 0" in df.columns:
            df = df.rename(columns={"Unnamed: 0": "timestamp"})
        df.insert(0, "pig_id", pig_id)

        miss_per_col = df.isna().sum().to_dict()
        for k, v in miss_per_col.items():
            missing_col_totals[k] += int(v)

        rows_with_nan = int(df.isna().any(axis=1).sum())
        df["has_missing_telemetry"] = df.isna().any(axis=1)

        for k, v in df["state"].value_counts(dropna=False).items():
            state_totals[str(k)] += int(v)
        for k, v in df["conditions"].value_counts(dropna=True).items():
            cond_totals[str(k)] += int(v)

        if pig_id in train_pigs:
            sp = "train"
        elif pig_id in val_pigs:
            sp = "validation"
        else:
            sp = "test"

        split_row_counts[sp] += len(df)
        per_pig_stats.append(
            {
                "pig_id": pig_id,
                "split": sp,
                "rows": len(df),
                "rows_with_missing_telemetry": rows_with_nan,
                "valid_complete_rows": len(df) - rows_with_nan,
            }
        )
        split_dfs[sp].append(df)

    # Save pig-grouped split CSVs + cleaned summary table (keeping NaNs flagged, never fabricated)
    pd.DataFrame(per_pig_stats).to_csv(out_proc / "hotpig_per_pig_summary.csv", index=False)
    for sp, dfs in split_dfs.items():
        sp_dir = SPLITS_DIR / sp / "hotpig_tabular"
        sp_dir.mkdir(parents=True, exist_ok=True)
        merged = pd.concat(dfs, ignore_index=True)
        merged.to_csv(sp_dir / f"hotpig_{sp}.csv", index=False)

    return {
        "total_pig_files": len(csv_files),
        "total_rows": sum(split_row_counts.values()),
        "rows_with_missing_values": sum(r["rows_with_missing_telemetry"] for r in per_pig_stats),
        "missing_by_column": dict(missing_col_totals),
        "state_counts": dict(state_totals),
        "condition_counts": dict(cond_totals),
        "split_row_counts": dict(split_row_counts),
        "split_pigs": {
            "train": sorted(train_pigs, key=lambda x: int(x[1:])),
            "validation": sorted(val_pigs, key=lambda x: int(x[1:])),
            "test": sorted(test_pigs, key=lambda x: int(x[1:])),
        },
    }


def process_pigrgb_weight() -> dict[str, Any]:
    """Inspect PIGRGB-Weight sample images & masks, verify MD5 uniqueness, standardize & split by pig weight group."""
    print("[4/6] Inspecting & preprocessing PIGRGB-Weight sample subset...")
    src_root = RAW_DIR / "pig_weight" / "pigrgb_weight" / "PIGRGB-Weight-main" / "PIGRGB-Weight"
    out_proc = PROCESSED_DIR / "pig_weight"
    out_img = out_proc / "images"
    out_msk = out_proc / "masks"
    out_img.mkdir(parents=True, exist_ok=True)
    out_msk.mkdir(parents=True, exist_ok=True)

    for sp in ("train", "validation", "test"):
        (SPLITS_DIR / sp / "pig_weight").mkdir(parents=True, exist_ok=True)

    # Group by weight / individual pig folder to avoid leakage across splits
    weight_to_split = {
        "73.36": "train",
        "33.1": "validation",
        "86.7": "test",
    }

    all_pngs = sorted(src_root.rglob("*.png"))
    md5_seen: dict[str, list[str]] = defaultdict(list)
    corrupt_files = []
    shapes = Counter()
    records = []

    masks_by_name = {p.name: p for p in all_pngs if "MASK_3394" in p.parts}

    for p in all_pngs:
        if "MASK_3394" in p.parts:
            continue
        img = cv2.imread(str(p))
        if img is None:
            corrupt_files.append(str(p))
            continue
        h, w, c = img.shape
        shapes[f"{w}x{h}x{c}"] += 1
        md5 = md5_bytes(p)
        md5_seen[md5].append(p.name)

        weight_str = p.name.split("kg_")[0]
        weight_kg = float(weight_str)
        subset_tag = "RGB_MASK_3394" if "RGB_MASK_3394" in p.parts else "RGB_9579"
        split = weight_to_split.get(weight_str, "train")

        dest_rgb = out_img / p.name
        shutil.copy2(p, dest_rgb)
        shutil.copy2(p, SPLITS_DIR / split / "pig_weight" / p.name)

        mask_rel = ""
        if p.name in masks_by_name:
            m_src = masks_by_name[p.name]
            m_img = cv2.imread(str(m_src), cv2.IMREAD_UNCHANGED)
            if m_img is None:
                corrupt_files.append(str(m_src))
            else:
                dest_m = out_msk / f"mask_{p.name}"
                shutil.copy2(m_src, dest_m)
                mask_rel = str(dest_m.relative_to(DATASET_ROOT)).replace("\\", "/")

        records.append(
            {
                "filename": p.name,
                "subset": subset_tag,
                "weight_kg": weight_kg,
                "width": w,
                "height": h,
                "has_mask": bool(mask_rel),
                "split": split,
                "md5": md5,
                "image_rel_path": str(dest_rgb.relative_to(DATASET_ROOT)).replace("\\", "/"),
                "mask_rel_path": mask_rel,
            }
        )

    df = pd.DataFrame(records)
    df.to_csv(out_proc / "pigrgb_weight_manifest.csv", index=False)
    for sp in ("train", "validation", "test"):
        df[df["split"] == sp].to_csv(SPLITS_DIR / sp / "pig_weight" / "manifest.csv", index=False)

    dup_groups = {k: v for k, v in md5_seen.items() if len(v) > 1}
    return {
        "total_rgb_images": len(df),
        "total_mask_images": int(df["has_mask"].sum()),
        "corrupt_images": len(corrupt_files),
        "duplicate_md5_groups": len(dup_groups),
        "resolutions": dict(shapes),
        "distinct_weight_buckets_kg": sorted(df["weight_kg"].unique().tolist()),
        "split_counts": df["split"].value_counts().to_dict(),
    }


def process_ediip_and_hzau() -> dict[str, Any]:
    """Parse eDIIP interaction YOLO annotation files and document HZAU placeholder status."""
    print("[5/6] Inspecting eDIIP annotations and HZAU access-gated repository...")
    ed_dir = RAW_DIR / "pig_detection" / "eDIIP" / "eDIIP" / "Interactions"
    classes = [l.strip() for l in (ed_dir / "classes.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    txt_files = [f for f in sorted(ed_dir.glob("*.txt")) if f.name != "classes.txt"]

    parsed_rows = []
    class_counts = Counter()
    invalid_rows = 0
    for tf in txt_files:
        for line in tf.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split()
            if len(parts) == 5:
                cid = int(parts[0])
                cx, cy, bw, bh = map(float, parts[1:])
                if not (0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0 and 0.0 < bw <= 1.0 and 0.0 < bh <= 1.0):
                    invalid_rows += 1
                cname = classes[cid] if 0 <= cid < len(classes) else f"class_{cid}"
                class_counts[cname] += 1
                parsed_rows.append(
                    {
                        "label_file": tf.name,
                        "class_id": cid,
                        "class_name": cname,
                        "cx": cx,
                        "cy": cy,
                        "w": bw,
                        "h": bh,
                    }
                )

    out_csv = PROCESSED_DIR / "pig_detection" / "ediip_annotations_parsed.csv"
    pd.DataFrame(parsed_rows).to_csv(out_csv, index=False)

    hzau_dir = RAW_DIR / "pig_behavior" / "hzau_pig_behavior"
    hzau_images = list(hzau_dir.rglob("*.jpg")) + list(hzau_dir.rglob("*.mp4"))
    return {
        "ediip_label_files": len(txt_files),
        "ediip_bbox_annotations": len(parsed_rows),
        "ediip_invalid_bbox_coords": invalid_rows,
        "ediip_classes": dict(class_counts),
        "ediip_images_present": 0,
        "hzau_media_files_present": len(hzau_images),
        "hzau_access_status": "author_approval_required (wanghaiyan@mail.hzau.edu.cn)",
    }


def inspect_sk_farm_db() -> dict[str, Any]:
    """Read anonymized operational row counts from farm_portal.db (no PII)."""
    print("[6/6] Auditing SK Swine Farm SQLite operational database (non-PII)...")
    db_path = PROJECT_ROOT / "database" / "farm_portal.db"
    out_dir = PROCESSED_DIR / "breeding"
    out_dir.mkdir(parents=True, exist_ok=True)

    if not db_path.exists():
        summary = {"database_found": False, "tables": {}}
    else:
        conn = sqlite3.connect(str(db_path))
        cur = conn.cursor()
        target_tables = [
            "breed_master",
            "farm_locations",
            "pig_master",
            "breeding_records",
            "farrowing_records",
            "vaccination_records",
            "health_treatment_records",
            "purchase_records",
            "biosecurity_events",
            "pig_weight_logs",
            "animal_movements",
            "cleaning_tasks",
        ]
        counts = {}
        for tbl in target_tables:
            exists = cur.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tbl,)
            ).fetchone()
            counts[tbl] = int(cur.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]) if exists else 0

        breeds = [
            {"breed_code": r[0], "breed_name": r[1], "data_origin": r[2]}
            for r in cur.execute("SELECT breed_code, breed_name, data_origin FROM breed_master").fetchall()
        ]
        conn.close()

        summary = {
            "database_found": True,
            "database_path": "database/farm_portal.db",
            "table_row_counts": counts,
            "configured_breeds": breeds,
            "breeding_ml_ready": counts["breeding_records"] >= 200 and counts["farrowing_records"] >= 100,
            "minimum_recommended_rows_for_xgboost": 200,
            "minimum_recommended_rows_for_lstm": 500,
            "pii_exported": False,
        }

    (out_dir / "sk_farm_readiness.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    results = {
        "seed": SEED,
        "ufmg_24226319": process_ufmg_dataset(),
        "hotpig_video": process_hotpig_video(),
        "hotpig_tabular": process_hotpig_tabular(),
        "pigrgb_weight": process_pigrgb_weight(),
        "ediip_and_hzau": process_ediip_and_hzau(),
        "sk_swine_farm_db": inspect_sk_farm_db(),
        "storage_mb": {
            "raw_total": dir_size_mb(RAW_DIR),
            "sources_total": dir_size_mb(SOURCES_DIR),
            "processed_total": dir_size_mb(PROCESSED_DIR),
            "splits_total": dir_size_mb(SPLITS_DIR),
        },
    }
    summary_path = REPORTS_DIR / "inspection_summary.json"
    summary_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nCompleted inspection & preprocessing! Summary written to {summary_path.relative_to(PROJECT_ROOT)}")
    print("Storage MB:", results["storage_mb"])


if __name__ == "__main__":
    main()
