# Computer Vision & Pig Behaviour Recognition Report (Prompt 14)

## 1. Datasets Verified, Used, and Documented

| Dataset ID | Purpose in Stage 14 | License & Access | Actual Scope & Limitations |
| --- | --- | --- | --- |
| **UFMG Pig Behavior, Detection, Skeleton & Tracking** (`Zenodo 24226319`) | **Primary Training, Validation & Unseen Test Dataset** | `CC-BY-4.0` (commercial & derivative use permitted with attribution) | `414` `.mkv` clips (`6,210` annotated frames; `77,700` BBox + 9-pt keypoint + `track_id` + 7 behavior classes: `walking`, `running`, `eating`, `drinking`, `lying awake`, `sleeping`, `exploring`). Strictly partitioned by recording session (`v12`, `v14` train; `v16`, `v152` validation; `v15`, `v17` unseen test) so zero frames/clips leak across splits. |
| **HotPig Behavioural Dataset** (`Zenodo 17090997`) | **Supporting Pen Video Excerpt Inspection** | `CC-BY-4.0` | `excerpt.mp4` (`3,600` frames @ `10.0 fps`); pre-baked prediction boxes in upstream video, so excluded from training labels. |
| **PIGRGB-Weight Sample** (`maweihong/PIGRGB-Weight`) | **Single-pig Angle Diversity Supplement / Weight Deferral** | Research Citation Required | Local sample contains only `30` RGB PNGs + `10` binary masks (`3` weight buckets). Weight regression is **disabled** until full Archive.org set (`9,579` images) & scale calibration are trained. |
| **eDIIP (`Zenodo 20558913`) & HZAU (`CC-BY-NC-4.0`)** | **Interaction Class Audit** | `CC-BY-4.0` / `CC-BY-NC-4.0` | `eDIIP` exposes annotations without images locally; `HZAU` requires author email permission. Consequently, aggressive/biting interactions are **not falsely classified**. |

---

## 2. Environment Constraint & Dual-Architecture Implementation

- **Host Constraint Documented:** On Windows with Application Control (WDAC), PyTorch native C++ extension DLLs (`torch._C` from `torch 2.16.0+cpu`) are blocked by system policy, while `opencv-python 5.1.0`, `xgboost 2.1.4`, `scikit-learn 1.6.1`, and `onnxruntime 1.32.0` execute cleanly.
- **Solution Implemented:**
  1. **`computer_vision/training/train_yolov8_ufmg.py`**: Standard Ultralytics `YOLOv8` fine-tuning + `best.onnx` exporter (`ufmg_data.yaml`) ready for GPU/Colab execution, exporting `computer_vision/weights/pig_detector_yolov8.onnx`.
  2. **`computer_vision/training/train_detector.py` + `train_behavior.py`**: Immediately runnable CPU-native OpenCV + Hard-Negative-Mined XGBoost Object Detector (`pig_detector_xgb.joblib`) paired with a Temporal + Spatial 7-Class Video Behaviour Classifier (`pig_behavior_xgb.joblib`), loaded once via thread-safe mtime caching in `computer_vision/inference/analyzer.py`.

---

## 3. Actual Unseen Test Evaluation Results (`UFMG Sessions v15 + v17`)

### A. Pig Object Detection (`pig_detector_xgb.joblib`, `18,865` training ROIs w/ hard-negative mining)
Tuned on validation sessions `v16`/`v152` (selected confidence threshold = `0.88`, NMS IoU = `0.32`), then evaluated on **all `144` unseen test frames** (`1,557` ground-truth pigs):

| Metric | Unseen Test `IoU @ 0.50` | Unseen Test `IoU @ 0.40` |
| --- | --- | --- |
| **True Positives (TP)** | `839` | `1,027` |
| **False Positives (FP)** | `559` | `371` |
| **False Negatives (FN)** | `718` | `530` |
| **Precision** | `0.6001` (`60.0%`) | `0.7346` (`73.5%`) |
| **Recall** | `0.5389` (`53.9%`) | `0.6596` (`66.0%`) |
| **F1-Score** | `0.5679` | `0.6951` |
| **mAP** | `0.4129` (`mAP@0.50`) | `0.5994` (`AP@0.40`) |
| **Per-Frame Count MAE** | `1.84` pigs/frame | `1.84` pigs/frame |

### B. 7-Class Temporal & Spatial Behaviour Recognition (`pig_behavior_xgb.joblib`)
Trained with inverse-frequency class weights (`31,912` train instances across `315` clips, early-stopped on `5,376` validation instances across `51` clips), and evaluated across **all `48` unseen test video clips** (`7,785` tracked instances):

| Model | Accuracy | Macro Precision | Macro Recall | Macro F1 | Weighted F1 |
| --- | --- | --- | --- | --- | --- |
| **XGBoost Temporal+Spatial (`pig-beh-xgb-v1`)** | **`0.5232`** | **`0.4521`** | **`0.4782`** | **`0.4363`** | **`0.5175`** |
| **Logistic Regression Baseline** | `0.4870` | `0.4298` | `0.4425` | `0.4155` | `0.4881` |
| **Dummy Majority Baseline** | `0.2004` | `0.0286` | `0.1429` | `0.0477` | `0.0669` |

- **Per-Class F1 (`XGBoost`, Unseen Test):** `eating` (`0.9027`, support `1560`), `walking` (`0.5467`, `1530`), `exploring` (`0.4689`, `1725`), `running` (`0.4395`, `765`), `lying awake` (`0.2952`, `1770`), `drinking` (`0.2935`, `375`), `sleeping` (`0.1075`, `60`).

---

## 4. Image/Video Processing, Health Safety & Limitations

- **Supported Features:** Aspect-preserving resize (`max side 640px`), brightness/sharpness lighting check (`low_light`, `overexposed`, `blurry` warnings), pig detection + NMS + count, annotated bounding-box JPEG/MP4 export, video centroid tracking (`2.0 FPS` sampling, max 36 sampled frames) feeding inter-frame `absdiff` motion + speed features, and non-blocking FastAPI `BackgroundTasks` video worker (`HTTP 202` + status polling).
- **Strict Medical Boundaries:** Explicitly warns users that mobile RGB cameras **cannot measure body temperature or heart rate**, disables visual weight estimation (`approx_weight_estimate_kg = None`) pending full calibration data, and flags elevated group inactivity (`>=85%` lying/sleeping) or agitation (`>=30%` running) strictly for **human/veterinary review**.

---

## 5. Backend APIs & Setup

- **Router (`backend/app/routers/vision.py`):**
  - `GET /api/v1/vision/status` — model availability, actual metrics, upload size limits, safety warnings
  - `GET /api/v1/vision/analyses` & `GET /api/v1/vision/analyses/{id}` — analysis history & polling
  - `POST /api/v1/vision/analyze-image` — synchronous image upload validation (`.jpg/.jpeg/.png/.webp/.bmp`, max `10 MB`)
  - `POST /api/v1/vision/analyze-video` — non-blocking background video queue (`.mp4/.avi/.mov/.mkv/.webm`, max `50 MB`, returns `202`)
  - `GET /api/v1/vision/media/{id}/{original|annotated|preview}` — authenticated media download/rendering
  - `DELETE /api/v1/vision/analyses/{id}` — owner or Admin/Manager deletion
- **Setup Commands:**
  ```powershell
  .\.venv\Scripts\python.exe -m computer_vision.training.train_detector
  .\.venv\Scripts\python.exe -m computer_vision.training.train_behavior
  # Optional on GPU / Linux / Colab:
  python -m computer_vision.training.train_yolov8_ufmg --epochs 50
  ```
