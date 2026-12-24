# Stage 10 AI & ML Readiness Assessment Report

This report evaluates the exact readiness of every AI/ML and Computer Vision capability planned for **Stage 11 (Model Training & Integration)** based on Stage 10 verification outputs (`inspection_summary.json` and `sk_farm_readiness.json`).

## 1. Module-by-Module Readiness Matrix

| Planned Portal AI Feature | Target Model / Architecture | Primary Verified Data Source | Current Readiness | Observed Blockers & Requirements for Stage 11 |
| --- | --- | --- | --- | --- |
| **1. Pig Detection & Counting (Images & Video)** | YOLOv8 / Object Detector | `UFMG 24226319` (`1,242` prepared keyframes; `15,540` train+val+test bboxes) | **READY** | Ready immediately for Stage 11 YOLOv8 fine-tuning (`processed/pig_behavior/ufmg_data.yaml`). Can be merged with `PigDetect` (`20.9 GB`) later if higher pen-density generalization is needed. |
| **2. Pig Behaviour Recognition** | YOLOv8-cls / SlowFast / Keypoint Classifier | `UFMG 24226319` (`7` observable behaviors across `414` clips, `6,210` frames) + `HotPig` excerpt | **READY** | Ready for Stage 11 behavior classification & video frame-level inference across `walking`, `running`, `eating`, `drinking`, `lying awake`, `sleeping`, and `exploring`. Handle `~5:1` imbalance (`eating` vs `drinking`). |
| **3. Individual Pig Tracking (Videos)** | ByteTrack / MOT Tracker + Track Metrics | `UFMG 24226319` (`5,180` clip-track trajectories, `77,700` track ID boxes) | **READY** | Ready for video tracking evaluation & per-clip ID persistence benchmarks (`processed/pig_tracking/ufmg_mot_tracks.csv`). Cross-day Re-ID requires `PigReID` (`47.6 GB`) in future work. |
| **4. Health & Heat-Stress Behavioural Anomaly Detection** | Time-Series Classifier / Anomaly Scorer | `HotPig 24-Pig Series` (`552,960` 1-min rows across `TN`/`HS`/`TU`/`TD`) | **READY (Telemetry)** | Ready for observable behavioral shift detection (e.g., feed drop & lying/active transitions under heat stress). **Constraint:** Output strictly framed as observable activity anomaly — **not** veterinary disease diagnosis or internal temperature measurement. |
| **5. Approximate Visual Weight Estimation** | Segmentation / Regression | `PIGRGB-Weight` Sample (`30` RGB + `10` masks across `3` pigs) | **PARTIAL / PROTOTYPE ONLY** | **Not yet ready for production model training.** `30` sample images across `3` weight buckets (`33.1`, `73.36`, `86.7` kg) cannot generalize across diverse lighting, breeds, or mobile camera angles. Requires full `archive.org/details/pigrgb-weight` download (`9,579` images) + farm calibration + explicit *"approximate estimate"* disclaimer. |
| **6. Conception Success, Litter Size, Pregnancy Outcome & LSTM Breeding History** | XGBoost & Sequential LSTM | `SK Swine Farm DB` (`database/farm_portal.db`) | **NOT READY (0 Farm Records)** | Database currently contains `0` `pig_master`, `0` `breeding_records`, and `0` `farrowing_records` rows (`4` breed placeholders, `3` sample locations). Public datasets do not supply commercial farm conception/farrowing histories. |

## 2. SK Swine Farm Database Readiness Audit (`database/farm_portal.db`)

Verified directly via read-only SQLite inspection (`pii_exported = false`):

- **Current Operational Table Counts:**
  - `breed_master`: `4` rows (`SK-BREED-01` through `SK-BREED-04`, `data_origin = "configurable_placeholder"`)
  - `farm_locations`: `3` rows (sample locations)
  - `pig_master`: `0` rows
  - `breeding_records`: `0` rows
  - `farrowing_records`: `0` rows
  - `vaccination_records`: `0` rows
  - `health_treatment_records`: `0` rows
  - `purchase_records`: `0` rows
  - `biosecurity_events`: `0` rows
  - `pig_weight_logs`: `0` rows
- **Minimum Data Requirements Before Stage 11 Tabular Breeding ML Training:**
  - **Conception Success / Litter Size (`XGBoost`):** Requires `>= 200` completed historical `breeding_records` paired with verified `farrowing_records`, sow parity, breed code, mating type, boar reference, and weight logs.
  - **Sequential Breeding History (`LSTM`):** Requires `>= 500` multi-cycle sequential breeding episodes covering `>= 3` consecutive parities per sow across real SK Swine Farm records.
  - **Strict Honesty Rule:** Until real historical records (or an explicit, user-approved clearly labeled synthetic benchmark dataset for pipeline validation) exist, the portal must **never** claim an AI breeding model was trained on SK Swine Farm production history.

## 3. Recommended Stage 11 Implementation Sequence

1. **Computer Vision Module (Immediately Unblocked):** Train/evaluate YOLOv8 pig detection + 7-class observable behavior pipeline using `datasets/processed/pig_behavior/ufmg_data.yaml`, and connect OpenCV video clip analysis + ByteTrack tracking metrics on real pen RGB uploads.
2. **Activity / Welfare Monitoring Prototype (Immediately Unblocked):** Build and validate a heat-stress/inactivity anomaly baseline on `HotPig` tabular splits (`splits/{train,validation,test}/hotpig_tabular/`), labeled strictly as an observable behavioral decision-support score.
3. **Approximate Weight Pipeline (Deferred Full Download):** Build modular silhouette area-to-weight estimation interface only after downloading full `PIGRGB-Weight` (`archive.org/details/pigrgb-weight`) or collecting calibrated SK farm scale-truth photos; always display *"Approximate visual estimate — scale verification required"*.
4. **Reproductive ML Pipeline (`XGBoost` + `LSTM`):** Implement clean feature extraction & training pipeline reading `breeding_records` + `farrowing_records` + `pig_master`, paired with an explicit minimum-record gate (`>= 200` rows) and clear distinction between a real-data-trained model vs any clearly labeled development validation benchmark.
