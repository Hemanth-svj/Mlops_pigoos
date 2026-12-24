"""Stage 10: Generate real dataset inspection and verification visualizations."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DATASET_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = DATASET_ROOT / "processed"
SPLITS_DIR = DATASET_ROOT / "splits"
REPORTS_DIR = DATASET_ROOT / "reports"

CLASSES_7 = ["walking", "running", "eating", "drinking", "lying awake", "sleeping", "exploring"]
COLORS_BGR = [
    (46, 204, 113),   # walking - green
    (0, 165, 255),    # running - orange
    (255, 191, 0),    # eating - cyan/amber
    (255, 0, 127),    # drinking - magenta
    (200, 200, 50),   # lying awake - teal
    (180, 105, 255),  # sleeping - purple
    (50, 220, 220),   # exploring - yellow
]


def make_ufmg_annotated_grid(summary: dict) -> Path:
    idx_df = pd.read_csv(PROCESSED_DIR / "pig_detection" / "ufmg_keyframes_index.csv")
    # Pick 6 diverse clips across train, validation, test with >= 4 annotated pigs
    samples = []
    for sp in ("train", "validation", "test"):
        sub = idx_df[(idx_df["split"] == sp) & (idx_df["num_annotations"] >= 4)]
        if len(sub) >= 2:
            picks = sub.drop_duplicates(subset=["clip_id"]).head(2)
        else:
            picks = idx_df[idx_df["split"] == sp].head(2)
        samples.extend(picks.to_dict("records"))

    fig, axes = plt.subplots(2, 3, figsize=(16, 10))
    fig.suptitle(
        "UFMG Pig Behavior & Detection Keyframes (Zenodo 24226319) - Ground-Truth BBox & Behavior Overlays",
        fontsize=14,
        fontweight="bold",
    )

    for ax, rec in zip(axes.flat, samples[:6]):
        img_path = DATASET_ROOT / rec["image_rel_path"]
        lbl_path = DATASET_ROOT / rec["label_rel_path"]
        img_bgr = cv2.imread(str(img_path))
        h, w = img_bgr.shape[:2]

        if lbl_path.exists():
            for line in lbl_path.read_text(encoding="utf-8").splitlines():
                parts = line.strip().split()
                if len(parts) == 5:
                    cid = int(parts[0])
                    cx, cy, bw, bh = map(float, parts[1:])
                    x1 = int((cx - bw / 2) * w)
                    y1 = int((cy - bh / 2) * h)
                    x2 = int((cx + bw / 2) * w)
                    y2 = int((cy + bh / 2) * h)
                    color = COLORS_BGR[cid % len(COLORS_BGR)]
                    cv2.rectangle(img_bgr, (x1, y1), (x2, y2), color, 2)
                    label = CLASSES_BGR_NAME(cid)
                    cv2.putText(
                        img_bgr,
                        label,
                        (x1, max(14, y1 - 4)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.45,
                        color,
                        1,
                        cv2.LINE_AA,
                    )

        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        ax.imshow(img_rgb)
        ax.set_title(
            f"[{rec['split'].upper()}] {rec['frame_uid']} (t={rec['timestamp_sec']}s, n={rec['num_annotations']})",
            fontsize=10,
        )
        ax.axis("off")

    plt.tight_layout()
    out_path = REPORTS_DIR / "viz_ufmg_annotated_samples.png"
    fig.savefig(out_path, dpi=140, bbox_inches="tight")
    plt.close(fig)
    return out_path


def CLASSES_BGR_NAME(cid: int) -> str:
    return CLASSES_7[cid] if 0 <= cid < len(CLASSES_7) else f"c{cid}"


def make_hotpig_and_weight_grid() -> Path:
    vid_df = pd.read_csv(PROCESSED_DIR / "health" / "hotpig_excerpt_frames_index.csv")
    wt_df = pd.read_csv(PROCESSED_DIR / "pig_weight" / "pigrgb_weight_manifest.csv")

    vid_picks = [
        vid_df[vid_df["split"] == "train"].iloc[10],
        vid_df[vid_df["split"] == "validation"].iloc[10],
        vid_df[vid_df["split"] == "test"].iloc[10],
    ]
    wt_picks = [
        wt_df[wt_df["weight_kg"] == 73.36].iloc[0],
        wt_df[wt_df["weight_kg"] == 86.7].iloc[0],
        wt_df[wt_df["has_mask"] == True].iloc[0],
    ]

    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    fig.suptitle(
        "HotPig Extracted Video Frames (Top) & PIGRGB-Weight Sample Subset w/ Mask Overlay (Bottom)",
        fontsize=14,
        fontweight="bold",
    )

    for ax, rec in zip(axes[0], vid_picks):
        img = cv2.cvtColor(cv2.imread(str(DATASET_ROOT / rec["image_rel_path"])), cv2.COLOR_BGR2RGB)
        ax.imshow(img)
        ax.set_title(f"HotPig Video [{rec['split']}] f={rec['frame_idx']} ({rec['timestamp_sec']}s)", fontsize=10)
        ax.axis("off")

    for ax, rec in zip(axes[1], wt_picks):
        img_bgr = cv2.imread(str(DATASET_ROOT / rec["image_rel_path"]))
        overlay_note = "RGB Only"
        if rec["has_mask"] and isinstance(rec["mask_rel_path"], str) and rec["mask_rel_path"]:
            msk = cv2.imread(str(DATASET_ROOT / rec["mask_rel_path"]), cv2.IMREAD_GRAYSCALE)
            if msk is not None:
                # Highlight mask edges in green
                edges = cv2.Canny(msk, 50, 150)
                img_bgr[edges > 0] = (0, 255, 0)
                overlay_note = "RGB + Mask Contour"
        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        ax.imshow(img_rgb)
        ax.set_title(
            f"PIGRGB-Weight [{rec['split']}] {rec['weight_kg']} kg ({overlay_note})",
            fontsize=10,
        )
        ax.axis("off")

    plt.tight_layout()
    out_path = REPORTS_DIR / "viz_hotpig_video_and_weight_samples.png"
    fig.savefig(out_path, dpi=140, bbox_inches="tight")
    plt.close(fig)
    return out_path


def make_class_distribution_chart(summary: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))
    fig.suptitle("Observed Behavior & Activity Class Distributions (Raw Annotated Counts)", fontsize=14, fontweight="bold")

    # 1. UFMG 7-class instance distribution
    ufmg_counts = summary["ufmg_24226319"]["behavior_instance_counts"]
    items1 = sorted(ufmg_counts.items(), key=lambda x: x[1], reverse=True)
    labels1 = [k for k, _ in items1]
    vals1 = [v for _, v in items1]
    bars1 = ax1.barh(labels1[::-1], vals1[::-1], color="#1b5e20")
    ax1.set_title("UFMG Video Clips (24226319) — 6,210 Frames", fontsize=11)
    ax1.set_xlabel("Annotated Pig-Frame Instances")
    for b in bars1:
        ax1.text(b.get_width() + 250, b.get_y() + b.get_height() / 2, f"{int(b.get_width()):,}", va="center", fontsize=9)
    ax1.set_xlim(0, max(vals1) * 1.18)

    # 2. HotPig 24-pig tabular state distribution
    hp_counts = summary["hotpig_tabular"]["state_counts"]
    items2 = sorted(hp_counts.items(), key=lambda x: x[1], reverse=True)
    labels2 = [k for k, _ in items2]
    vals2 = [v for _, v in items2]
    bars2 = ax2.barh(labels2[::-1], vals2[::-1], color="#2e7d32")
    ax2.set_title("HotPig 24-Pig Time Series (17090997) — 552,960 Rows", fontsize=11)
    ax2.set_xlabel("1-Minute Samples")
    for b in bars2:
        ax2.text(b.get_width() + 5000, b.get_y() + b.get_height() / 2, f"{int(b.get_width()):,}", va="center", fontsize=9)
    ax2.set_xlim(0, max(vals2) * 1.22)

    plt.tight_layout()
    out_path = REPORTS_DIR / "viz_behavior_class_distribution.png"
    fig.savefig(out_path, dpi=140, bbox_inches="tight")
    plt.close(fig)
    return out_path


def make_storage_chart(summary: dict) -> Path:
    raw = DATASET_ROOT / "raw"
    sizes = {
        "UFMG Pig Behavior & Tracking (24226319)": sum(f.stat().st_size for f in (raw / "pig_behavior" / "ufmg_pig_behavior").rglob("*") if f.is_file()) / (1024 * 1024),
        "HotPig Excerpt Video (17090997)": (raw / "health" / "hotpig_excerpt.mp4").stat().st_size / (1024 * 1024),
        "PIGRGB-Weight Sample (GitHub)": sum(f.stat().st_size for f in (raw / "pig_weight").rglob("*") if f.is_file()) / (1024 * 1024),
        "HotPig Time-Series CSVs (17090997)": sum(f.stat().st_size for f in (raw / "health" / "hotpig_series").rglob("*") if f.is_file()) / (1024 * 1024),
        "HZAU Repo Metadata Only (Gated)": sum(f.stat().st_size for f in (raw / "pig_behavior" / "hzau_pig_behavior").rglob("*") if f.is_file()) / (1024 * 1024),
        "eDIIP Labels Only (20558913)": sum(f.stat().st_size for f in (raw / "pig_detection" / "eDIIP").rglob("*") if f.is_file()) / (1024 * 1024),
        "Processed Datasets (All Modules)": summary["storage_mb"]["processed_total"],
        "Train / Val / Test Splits": summary["storage_mb"]["splits_total"],
    }

    fig, ax = plt.subplots(figsize=(12, 6))
    labels = list(sizes.keys())[::-1]
    vals = [round(sizes[k], 2) for k in labels]
    colors = ["#4caf50" if ("Processed" in k or "Splits" in k) else "#1b5e20" for k in labels]
    bars = ax.barh(labels, vals, color=colors)
    ax.set_title("Stage 10 Verified Dataset & Pipeline Storage Footprint (MB)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Disk Size (MB)")
    for b in bars:
        ax.text(b.get_width() + 2, b.get_y() + b.get_height() / 2, f"{b.get_width():.2f} MB", va="center", fontsize=9)
    ax.set_xlim(0, max(vals) * 1.18)

    plt.tight_layout()
    out_path = REPORTS_DIR / "viz_dataset_storage_summary.png"
    fig.savefig(out_path, dpi=140, bbox_inches="tight")
    plt.close(fig)
    return out_path


def make_quality_and_readiness_chart(summary: dict) -> Path:
    per_pig = pd.read_csv(PROCESSED_DIR / "health" / "hotpig_tabular" / "hotpig_per_pig_summary.csv")
    db_counts = summary["sk_swine_farm_db"]["table_row_counts"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))
    fig.suptitle("Data Quality Audit & SK Swine Farm Breeding/Health DB Readiness", fontsize=14, fontweight="bold")

    # 1. Missing values across HotPig pigs
    ax1.bar(per_pig["pig_id"], per_pig["rows_with_missing_telemetry"], color="#d97706")
    ax1.set_title("HotPig CSV Missing Telemetry Rows per Pig (out of 23,040 rows/pig)", fontsize=11)
    ax1.set_ylabel("Rows with NaN Values")
    ax1.set_ylim(0, 1180)
    ax1.tick_params(axis="x", rotation=60, labelsize=8)
    for i, v in enumerate(per_pig["rows_with_missing_telemetry"]):
        if v > 0:
            offset = 55 if i % 2 == 1 and v > 500 else 18
            ax1.text(i, v + offset, str(v), ha="center", fontsize=7.5, fontweight="bold")

    # 2. SK Swine Farm DB row counts vs minimum thresholds
    tables = ["pig_master", "breeding_records", "farrowing_records", "vaccination_records", "health_treatment_records", "breed_master"]
    vals = [db_counts.get(t, 0) for t in tables]
    ax2.barh(tables[::-1], vals[::-1], color="#1b5e20")
    ax2.axvline(200, color="#dc2626", linestyle="--", label="Min XGBoost threshold (200)")
    ax2.axvline(500, color="#7c3aed", linestyle=":", label="Min LSTM threshold (500)")
    ax2.set_title("SK Swine Farm SQLite DB Actual Rows vs ML Training Thresholds", fontsize=11)
    ax2.set_xlabel("Actual Record Count in farm_portal.db")
    ax2.set_xlim(0, 550)
    ax2.legend(loc="lower right", fontsize=9)
    for i, v in enumerate(vals[::-1]):
        ax2.text(v + 8, i, str(v), va="center", fontsize=9)

    plt.tight_layout()
    out_path = REPORTS_DIR / "viz_data_quality_missing_summary.png"
    fig.savefig(out_path, dpi=140, bbox_inches="tight")
    plt.close(fig)
    return out_path


def main() -> None:
    summary = json.loads((REPORTS_DIR / "inspection_summary.json").read_text(encoding="utf-8"))
    paths = [
        make_ufmg_annotated_grid(summary),
        make_hotpig_and_weight_grid(),
        make_class_distribution_chart(summary),
        make_storage_chart(summary),
        make_quality_and_readiness_chart(summary),
    ]
    for p in paths:
        print(f"Generated: {p.relative_to(DATASET_ROOT)} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
