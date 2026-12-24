# Stage 10 — Dataset Research, Verification, and Preparation

This directory organizes all external research datasets, provenance documentation, cleaned intermediate tables/frames, leak-free `train` / `validation` / `test` splits, audit reports, and reproducible preparation scripts for **PigFarm AI – Smart Farm Management Portal**.

> **Important Scope Notice (Stage 10 Only):** No AI/ML or deep learning models have been trained in this stage, and no synthetic breeding records have been fabricated. Raw datasets inside `datasets/raw/` remain strictly untouched/immutable during preprocessing.

## Folder Organization

```text
datasets/
├── README.md
├── dataset_manifest.csv
├── scripts/
│   ├── download_datasets.py         # Reproducible downloader for accessible sources
│   ├── inspect_and_preprocess.py    # Integrity, quality audit, preprocessing & leak-free splits
│   └── visualize_datasets.py        # BBox/mask overlays & statistical verification plots
├── sources/                         # Original upstream READMEs, metadata, SHA-256 checksums
│   ├── breeding/
│   ├── health/
│   ├── pig_behavior/
│   ├── pig_detection/
│   ├── pig_tracking/
│   └── pig_weight/
├── raw/                             # Unmodified downloaded archives & extracted files
│   ├── health/                      # HotPig excerpt.mp4 + 24 pig CSV series
│   ├── pig_behavior/                # UFMG 414 MKV clips + JSON; HZAU metadata placeholders
│   ├── pig_detection/               # eDIIP YOLO interaction annotations
│   └── pig_weight/                  # PIGRGB-Weight GitHub subset (30 RGB + 10 masks)
├── processed/                       # Cleaned indexes, YOLO metadata, MOT CSV, DB readiness JSON
│   ├── breeding/
│   ├── health/
│   ├── pig_behavior/
│   ├── pig_detection/
│   ├── pig_tracking/
│   └── pig_weight/
├── splits/                          # Grouped train / validation / test sets (zero session/pig leakage)
│   ├── train/
│   ├── validation/
│   └── test/
└── reports/                         # Inventory, Quality, License, Readiness & PNG figures
    ├── dataset_inventory.md
    ├── dataset_license_report.md
    ├── dataset_quality_report.md
    ├── dataset_readiness_report.md
    ├── inspection_summary.json
    └── viz_*.png
```

## Verified Datasets Summary

| Dataset ID | Area | Access Status | Size (MB) | License | Notes |
| --- | --- | --- | --- | --- | --- |
| `DS-UFMG-BEH` | Detection, 7-Class Behavior, Tracking (9-pt Keypoints) | **Downloaded (SHA-256 verified)** | 358.00 | `CC-BY-4.0` | 414 MKV clips (6,210 annotated frames; 77,700 MOT instances); 1,242 extracted keyframes split cleanly by session (`v12/v14` train, `v16/v152` val, `v15/v17` test). |
| `DS-HOTPIG-VID` | Health / Thermoregulation Video | **Downloaded** | 78.36 | `CC-BY-4.0` | 6-minute `1920x1080` @ `10.0 fps` video; 360 frames extracted at `1 FPS` with contiguous temporal splits. |
| `DS-HOTPIG-TS` | Health / Heat-Stress Activity Series | **Downloaded** | 33.64 | `CC-BY-4.0` | 24 individual pig CSVs (`552,960` 1-minute rows; `2,142` missing telemetry rows flagged cleanly); split by `pig_id` (`P1–P16` train, `P17–P20` val, `P21–P24` test). |
| `DS-PIGRGB-WT` | Approximate Weight Estimation | **Downloaded Sample** | 71.22 | Academic / Citation | 30 RGB PNGs + 10 binary masks (`33.1`, `73.36`, `86.7 kg`); prototype verification only; full 9,579-image archive on Archive.org. |
| `DS-EDIIP` | Enrichment Interaction Labels | **Annotations Only** | 0.08 | `CC-BY-4.0` | 1,006 YOLO `.txt` annotation files (`2,126` bounding boxes across 7 classes); frames unavailable on Zenodo `20489577`. |
| `DS-HZAU-BEH` | Multi-Behavior & Tracking | **Access Gated** | 9.34 | `CC-BY-NC-4.0` | GitHub repository holds `.gitkeep` folders; author approval required (`wanghaiyan@mail.hzau.edu.cn`). |
| `DS-PIGDETECT` / `DS-PIGTRACK` / `DS-PIGREID` | Multi-GB Benchmarks | **Documented (Too Large)** | ~114 GB total | `CC-BY-4.0` | Upstream `ReadMe-*.txt` saved under `datasets/sources/`; left undownloaded to avoid multi-hundred-GB storage bloat. |
| `DS-SK-FARM-DB` | Breeding, Farrowing, Health | **Internal DB Empty** | 0.00 | Internal | `database/farm_portal.db` currently holds `0` operational breeding/farrowing/pig rows; XGBoost/LSTM training deferred until farm records are entered. |

## Reproducible Execution Commands

From `pig_farm_portal/`:

```powershell
# 1. Download verified accessible datasets & ReadMe documentation
.\.venv\Scripts\python.exe datasets\scripts\download_datasets.py

# 2. Run quality checks, SHA-256 verification, preprocessing, and leak-free splits
.\.venv\Scripts\python.exe datasets\scripts\inspect_and_preprocess.py

# 3. Generate sample overlays & statistical verification charts
.\.venv\Scripts\python.exe datasets\scripts\visualize_datasets.py

# 4. Run automated Stage 10 verification tests
.\.venv\Scripts\python.exe -m pytest tests\datasets\test_stage10_datasets.py -v
```

## Scientific & Veterinary Guardrails

- Normal mobile/pen RGB cameras **cannot** measure actual pig body temperature (`rectal/core thermal`) or heart rate (`BPM`); thermal stress datasets (`HotPig`) only expose **observable behavioural changes** under controlled `TN` vs `HS` ambient regimes.
- Visual weight estimation (`PIGRGB-Weight`) is **approximate only** and depends on known camera height (`1.78–1.88 m` overhead in source setup) plus local scale calibration/validation before operational use.
- No public flat-file commercial sow conception/farrowing/litter-size dataset is shipped or invented; SK Swine Farm operational data remains the designated primary future training source for reproductive prediction.
