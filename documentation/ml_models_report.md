# Machine Learning Models & Prediction Integration Report (Prompt 13 / Stage 13)

## 1. Dataset & Farm Database Analysis

### A. SK Swine Farm Operational Database (`database/farm_portal.db`)
Audited programmatically by `ai_engine/training/data_audit.py` and `ai_engine/training/train_breeding_models.py`:
- `pig_master`: **0 rows** (`0` sows, `0` boars)
- `breed_master`: **4 rows** (`SK-BREED-01` through `SK-BREED-04` configurable placeholders)
- `breeding_records`: **0 rows** (`0/200` minimum labeled breeding outcomes)
- `farrowing_records`: **0 rows** (`0/150` minimum litter records; `0/100` paired mating-farrowing cycles)
- **Limitation:** No unrestricted public flat-file commercial sow conception/farrowing dataset exists, and the SK Swine Farm operational database currently contains `0` historical breeding/farrowing cycles. **Per project rules, zero synthetic farm records or fabricated metrics were created.**

### B. Prepared Public Tabular Dataset (`DS-HOTPIG-TS` — INRAE HotPig, Zenodo `17090997`, `CC-BY-4.0`)
- Raw records: `552,960` 1-minute rows across `24` individual pigs (`P1`–`P24`).
- Pig-grouped, leakage-free 30-minute observation windows (`min >= 20 clean minutes/window`, `TN` vs `HS`, excluding `2,142` flagged missing-telemetry rows and transitional `TU`/`TD` periods):
  - **Train (`P1–P16`):** `10,748` windows (`5,376 HS`, `5,372 TN`)
  - **Validation (`P17–P20`):** `2,620` windows (`1,344 HS`, `1,276 TN`)
  - **Test (`P21–P24`):** `2,688` windows (`1,344 HS`, `1,344 TN`)
- **Features (`11` observable behavioural & intake signals):** `mean_feed_g_per_min`, `mean_standing_pct`, `mean_seating_pct`, `mean_lying_pct`, `mean_eating_pct`, `mean_drinking_pct`, `mean_cuddling_pct`, `mean_curious_pct`, `idle_rate`, `active_rate`, `is_day_share`.

---

## 2. Implemented ML Pipeline & Models

| Model | Algorithm | Status on Real Workspace | Handling & Limitations |
| --- | --- | --- | --- |
| **A. Breeding Success Prediction** | `XGBClassifier` vs `LogisticRegression` & `DummyClassifier` (`GroupShuffleSplit` on `sow_id`, `scale_pos_weight`) | **Pipeline Ready / Awaiting SK Farm Data (`insufficient_data`)** | Refuses training (`0/200` DB rows); returns `status: "model_unavailable"` with zero fake probability until `>= 200` labeled breeding cycles exist. Verified end-to-end on isolated populated test DB in `pytest`. |
| **B. Litter Size Estimation** | `XGBRegressor` vs `Ridge` & `DummyRegressor` (`GroupShuffleSplit` on `sow_id`) | **Pipeline Ready / Awaiting SK Farm Data (`insufficient_data`)** | Refuses training (`0/150` DB rows); returns `status: "model_unavailable"` cleanly. Verified end-to-end on isolated test DB in `pytest`. |
| **C. Farrowing Date Estimation** | Biological Breed Gestation Baseline (`~114 days`, `111–117d` window) + `XGBRegressor` residual model | **114-Day Biological Baseline Operational (`baseline_formula_only`)** | Computes expected farrowing dates from `mating_date + breed.avg_gestation_days`, compares with any actual `farrowing_records` in DB (`0` paired cycles currently), and upgrades automatically once `>= 100` paired cycles are trained. |
| **D. Sequential Breeding Analysis** | LSTM Feasibility Gate -> Sow Parity Trend & Markov Logistic Alternative | **LSTM Deferred Honestly (`insufficient_data`)** | Evaluates per-sow parity sequences (`>= 500` cycles, `>= 80` sows with `>= 3` cycles required). Refuses fake LSTM training at `0` rows; provides Markov transition & timeline summary. |
| **E. Heat-Stress Behavioural Shift Risk** | `XGBClassifier` (`hotpig-xgb-v1`) vs `RandomForestClassifier`, `LogisticRegression`, `DummyClassifier` | **Trained, Evaluated & Loaded (`ai_engine/artifacts/hotpig_heatstress_xgb.joblib`)** | Trained on real pig-grouped INRAE HotPig splits; outputs observable behavioural shift risk only (cannot measure rectal body temperature or diagnose illness). |

---

## 3. Actual Measured Evaluation Metrics (`DS-HOTPIG-TS` Held-Out Unseen Test Pigs `P21–P24`, N = `2,688` Windows)

| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC | Confusion Matrix `[[TN->TN, TN->HS], [HS->TN, HS->HS]]` |
| --- | --- | --- | --- | --- | --- | --- |
| **XGBoost (`hotpig-xgb-v1`)** | **0.7984** | 0.8493 | 0.7254 | 0.7825 | **0.8551** | `[[1171, 173], [369, 975]]` |
| **Random Forest Baseline** | 0.7980 | 0.8438 | **0.7314** | **0.7836** | 0.8522 | `[[1162, 182], [361, 983]]` |
| **Logistic Regression Baseline** | 0.7868 | **0.8661** | 0.6786 | 0.7610 | 0.8447 | `[[1203, 141], [432, 912]]` |
| **Dummy Majority Baseline** | 0.5000 | 0.5000 | 1.0000 | 0.6667 | N/A | `[[0, 1344], [0, 1344]]` |

- **Top XGBoost Feature Importances:** `mean_drinking_pct` (`0.3115`), `mean_lying_pct` (`0.1294`), `is_day_share` (`0.0949`), `mean_standing_pct` (`0.0921`), `mean_cuddling_pct` (`0.0908`).

---

## 4. Saved Artifacts & Scripts

- Training & Audit Scripts:
  - `ai_engine/preprocessing/breeding_features.py`
  - `ai_engine/training/data_audit.py`
  - `ai_engine/training/train_breeding_models.py`
  - `ai_engine/training/train_hotpig_welfare.py`
- Saved Inference Loader:
  - `ai_engine/models/predictors.py` (thread-safe mtime-cached `joblib.load`; zero startup retraining)
- Artifacts (`ai_engine/artifacts/`):
  - `hotpig_heatstress_xgb.joblib`
  - `hotpig_heatstress_metrics.json`
  - `reproductive_models_status.json`
  - *(Plus `breeding_success_xgb.joblib`, `litter_size_xgb.joblib`, `farrowing_date_xgb.joblib`, `sequential_breeding_markov.joblib` generated automatically whenever SK Swine Farm DB crosses sample thresholds.)*

---

## 5. Backend API Endpoints (`/api/v1/predictions/*`, RBAC: `admin`, `farm_manager`, `veterinarian`)

- `GET /api/v1/predictions/overview` — Live DB readiness audit, loaded model status, HotPig evaluation metrics, actual DB farrowing comparisons, form options, and recent prediction logs.
- `GET /api/v1/predictions/history` — Recent persisted `ai_predictions` rows.
- `POST /api/v1/predictions/breeding-success` — Runs Model A or returns `model_unavailable`.
- `POST /api/v1/predictions/litter-size` — Runs Model B or returns `model_unavailable`.
- `POST /api/v1/predictions/farrowing-date` — Runs Model C or `114-day` biological baseline + DB comparison.
- `POST /api/v1/predictions/sequential-analysis` — Runs Model D LSTM gate check & sow parity timeline / Markov estimate.
- `POST /api/v1/predictions/heat-stress-risk` — Runs trained `hotpig_heatstress_xgb.joblib` classifier.

---

## 6. Known Limitations & Package Constraints

1. **Zero SK Swine Farm Historical Records Yet:** Reproductive ML models (A, B, D) cannot reliably generalize until the farm logs historical breeding & farrowing records in production.
2. **Windows Application Control Compatibility:** `scikit-learn==1.6.1` (pinned in `backend/requirements.txt`) is required on this host because newer `1.10.0` Cython `murmurhash` DLLs triggered Windows Application Control blocks.
3. **No MLOps Infrastructure:** Offline scripts + `.joblib` artifacts + SQLite `ml_model_runs` / `ai_predictions` tracking are used intentionally without MLflow/Docker/CI/CD.
