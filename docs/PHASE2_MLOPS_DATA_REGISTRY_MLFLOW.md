# Phase 2 — Data, Model Artifacts, Model Registry & MLflow Tracking

## 1. Verified Public Datasets & Licenses

Only the two approved public `CC-BY-4.0` datasets were downloaded from official Zenodo endpoints and verified via the Zenodo REST API:

| Dataset | Zenodo Record | DOI | License | Contents Used |
| --- | --- | --- | --- | --- |
| **INRAE HotPig** | `17090997` | `10.5281/zenodo.17090997` | `cc-by-4.0` | `series.zip` (24-pig 1-min telemetry, `P1`–`P24`), `metadata.txt`, `excerpt.mp4` |
| **UFMG Pig Behavior, Detection, Skeleton & Tracking** | `24226319` | `10.5281/zenodo.24226319` | `cc-by-4.0` | `414` `.mkv` clips, `annotations.zip`, `metadata.zip`, `manifest.csv`, `SHA256SUMS.txt` |

- **Manifest:** `datasets/reports/phase2_dataset_manifest.json` (source URLs, sizes, SHA-256 checksums, download timestamps, license verification).
- **Integrity:** All **414/414** UFMG clips verified with **`0` SHA-256 mismatches**.
- **Leakage-free splits:**
  - **HotPig:** `P1–P16` (train), `P17–P20` (validation), `P21–P24` (unseen test).
  - **UFMG:** `v12, v14` (train, 315 clips), `v16, v152` (validation, 51 clips), `v15, v17` (unseen test, 48 clips).
- **Storage note:** `datasets/raw/`, `datasets/processed/`, `datasets/splits/`, `ai_engine/artifacts/*.joblib`, `computer_vision/weights/*.joblib`, and `artifacts/mlflow.db*` are all gitignored and never pushed to GitHub.

### Reproducible Download & Preprocessing Command
```powershell
.\.venv\Scripts\python.exe -m mlops.scripts.setup_phase2_datasets
```

---

## 2. Trained Models, Commands & Actual Evaluation Results

All three public-data models were trained using the original unmodified training scripts:

```powershell
# Runs all 3 training scripts, logs to local MLflow, and registers SHA-256 checksums:
.\.venv\Scripts\python.exe -u -m mlops.scripts.run_phase2_training_and_tracking
```

| Model | Version | Algorithm | Artifact Path | Key Observed Unseen Test Metrics |
| --- | --- | --- | --- | --- |
| **HotPig Heat-Stress** | `hotpig-xgb-v1` | `XGBClassifier` | `ai_engine/artifacts/hotpig_heatstress_xgb.joblib` | Acc `0.7984`, Prec `0.8493`, Rec `0.7254`, F1 `0.7825`, ROC-AUC `0.8551` |
| **UFMG Pig Detector** | `pig-det-xgb-v1` | OpenCV proposals + HNM `XGBClassifier` | `computer_vision/weights/pig_detector_xgb.joblib` | IoU@0.50: P `0.6010`, R `0.5331`, F1 `0.5650`, mAP@0.50 `0.4116`, MAE `1.736` \| IoU@0.40: P `0.7379`, R `0.6545`, F1 `0.6937`, mAP `0.5980` |
| **UFMG 7-Class Behaviour** | `pig-beh-xgb-v1` | Temporal+Spatial `XGBClassifier` | `computer_vision/weights/pig_behavior_xgb.joblib` | Acc `0.5232`, Macro P `0.4521`, Macro R `0.4782`, Macro F1 `0.4363`, Weighted F1 `0.5175` |

*Note:* YOLOv8 (`train_yolov8_ufmg.py`) was **not** trained (no GPU/PyTorch training executed; CPU-native OpenCV + XGBoost detector is used).

### Farm-Data-Dependent Models (Honestly Gated — `model_unavailable`)

Zero synthetic farm records were fabricated. The following models remain gated in both runtime code and `artifacts/model_manifest.json`:

| Model | Required Genuine SK Swine Farm Threshold | Current DB Count | Status |
| --- | --- | --- | --- |
| `breeding_success_xgb` | `>= 200` labeled breeding cycles | `0` | `model_unavailable` |
| `litter_size_xgb` | `>= 150` completed farrowing records | `0` | `model_unavailable` |
| `farrowing_date_xgb` | `>= 100` paired mating-farrowing cycles | `0` | `model_unavailable` (114-day biological baseline active) |
| `sequential_breeding_lstm` | `>= 500` sequential cycles (`>= 80` sows, `>= 3` parities) | `0` | `model_unavailable` |

---

## 3. Local SHA-256 Model Registry (`mlops/registry/model_registry.py`)

- **Manifest:** `artifacts/model_manifest.json`
- Stores: `model_key`, `model_name`, `version`, `algorithm`, `dataset_source`, `trained_at_utc`, `artifact_path`, `artifact_size_bytes`, `sha256`, `metrics`, `parameters`, `dependency_versions`, `mlflow_run_id`, `dataset_manifest_ref`, and `status`.
- Refuses to register untrained/placeholder models (`status != "trained"`).
- Verifies artifact existence and exact SHA-256 digest before loading (`ArtifactMissingError` / `ChecksumMismatchError`).

---

## 4. Local MLflow Experiment Tracking (`mlops/tracking/mlflow_logger.py`)

- **Tracking URI (local only):** `sqlite:///artifacts/mlflow.db`
- **Local Artifact Store:** `artifacts/mlartifacts/`
- **No remote server or cloud storage is used.**

| Experiment Name | Run Name | MLflow Run ID |
| --- | --- | --- |
| `pigfarm-hotpig-heat-stress` | `hotpig-xgb-v1` | `fc947a46761f4f1886930de0a0b5a9de` |
| `pigfarm-cv-pig-detector` | `pig-det-xgb-v1` | `6c1a0c1d859e48a79ed6ed18221e7051` |
| `pigfarm-cv-pig-behavior` | `pig-beh-xgb-v1` | `d504ddc9766d45aa8eb481bf9cfc894f` |

### Launch Local MLflow UI
```powershell
.\.venv\Scripts\mlflow.exe ui --backend-store-uri sqlite:///artifacts/mlflow.db --host 127.0.0.1 --port 5000
```
Open `http://127.0.0.1:5000` in your browser.
