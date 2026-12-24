# Stage 10 Dataset Quality Report

Every figure in this report comes directly from automated file, OpenCV, MD5/SHA-256, and Pandas verification via `datasets/scripts/inspect_and_preprocess.py` (`seed=42`).

## 1. File Integrity, Resolution & Duplicate Audit

| Dataset | Items Audited | Corrupt / Unreadable | Duplicate Hashes | Checksum Verification | Frame Dimensions & FPS |
| --- | --- | --- | --- | --- | --- |
| **UFMG 24226319 Clips** | `414` `.mkv` clips (`77,700` JSON instances) | `0` missing, `0` unreadable | `0` | `414/414` exact `SHA-256` & `size_bytes` match | `640x480` RGB @ `5.0 fps` (413 clips = `15` frames, 1 clip = `17` frames) |
| **HotPig Excerpt Video** | `1` `.mp4` (`3,600` frames) | `0` | N/A | File intact (`78.36 MB`) | `1920x1080` RGB @ `10.0 fps` (`360.0 s`) -> preprocessed to `360` `1 FPS` frames (`960x540`) |
| **HotPig Tabular Series** | `24` `.csv` files (`552,960` rows) | `0` parse failures | 1 file/pig (`P1`–`P24`) | `17` columns consistent across all 24 files | `23,040` rows per pig (1-min interval) |
| **PIGRGB-Weight Sample** | `30` RGB + `10` Mask PNGs | `0` corrupt | `0` duplicate MD5 | Paired filenames verified (`33.1kg_1..10`) | All `960x540` (`3-channel` RGB / binary mask) |
| **eDIIP Labels Only** | `1,006` YOLO `.txt` (`2,126` boxes) | `0` invalid normalized coords | N/A | `0` empty files; **0 paired images locally** | Normalized `[0, 1]` YOLO coords |

## 2. Bounding-Box, Coordinate, and Label Completeness Checks

- **UFMG (`24226319`) Annotations:**
  - Out-of-bounds bounding boxes (`x1 < 0` or `x2 > w`): **`0`**
  - Degenerate bounding boxes (`x2 <= x1` or `y2 <= y1`): **`0`**
  - Missing `behavior` label entries: **`0`**
  - Annotated 9-point skeleton keypoints + `track_id` present across all `77,700` instances.
  - Note: `exploring` (`18,165` instances) is present alongside the 6 standard evaluation classes (`eating`, `walking`, `sleeping`, `lying awake`, `running`, `drinking`). We retained all 7 verified classes in `ufmg_data.yaml` cleanly; downstream Stage 11 training scripts can evaluate both 7-class and 6-class configurations (excluding `exploring` per upstream paper).

![UFMG Ground-Truth BBox Samples](viz_ufmg_annotated_samples.png)

## 3. Class Imbalance & Missing Data Findings

### A. Behavior & Activity Class Skew
- **UFMG (`6,210` frames / `77,700` instances):** Top classes are `eating` (`19,020`, `24.5%`) and `exploring` (`18,165`, `23.4%`), whereas `running` (`4,050`, `5.2%`) and `drinking` (`3,780`, `4.9%`) represent minority behaviors (~5:1 class imbalance). Class-weighted loss or focal loss is recommended in Stage 11 training.
- **HotPig Tabular (`552,960` rows):** Strongly imbalanced toward `idle` (`411,708`, `74.5%`), followed by `active` (`73,462`, `13.3%`), `drinking` (`46,260`, `8.4%`), `unknown` (`12,927`, `2.3%`), `curious` (`4,918`, `0.9%`), and `cuddling` (`3,685`, `0.7%`). Notice that `mate` binary indicator has limited signal and `eating` state rows are not separately dominant in `state` strings compared to `eating` frame counts.

![Observed Class Distributions](viz_behavior_class_distribution.png)

### B. Telemetry Missingness (`HotPig`) & Sample Size Caveats (`PIGRGB-Weight`)
- **HotPig Missing Data (`2,142` rows = `0.387%` of `552,960` rows):**
  - Exactly `4` pigs exhibit missing `TN` telemetry intervals across 10 feature columns (`conditions`, `feed`, `unknown`, `standing`, `seating`, `lying`, `eating`, `drinking`, `cuddling`, `curious`):
    - `P15`: `66` rows (`0.29%`)
    - `P16`: `66` rows (`0.29%`)
    - `P19`: `1,005` rows (`4.36%`)
    - `P20`: `1,005` rows (`4.36%`)
    - Remaining `20` pigs (`P1–P14`, `P17–P18`, `P21–P24`): `0` missing rows.
  - **Cleaning Decision:** Raw values were **never altered**, and fake sensor rows were **not fabricated**. Preprocessed splits include a deterministic `has_missing_telemetry` boolean column so downstream models can drop or window-mask `NaN` intervals explicitly without biasing metrics.
- **PIGRGB-Weight Sample Caveat:**
  - The GitHub sample includes `30` RGB images across only `3` distinct pig weights (`33.1`, `73.36`, `86.7` kg). Training a generalizable visual weight estimator requires the full Archive.org dataset (`9,579` RGB + `3,394` masks) and camera-height calibration.
- **SK Swine Farm DB (`farm_portal.db`):**
  - Currently holds `4` configurable breed slots and `3` sample farm locations, with **`0` breeding/farrowing/pig operational rows**.

![Data Quality & Missing Summary](viz_data_quality_missing_summary.png)
![HotPig Video Frames & PIGRGB-Weight Samples](viz_hotpig_video_and_weight_samples.png)

## 4. Leak-Free Splitting Strategy Verification

| Dataset Split | Grouping Key (Zero Leakage Guarantee) | Train | Validation | Test |
| --- | --- | --- | --- | --- |
| **UFMG Video Keyframes** | Recording Session Prefix (`v12/v14` / `v16/v152` / `v15/v17`) | `315` clips (`945` frames, `11,967` boxes) | `51` clips (`153` frames, `2,016` boxes) | `48` clips (`144` frames, `1,557` boxes) |
| **HotPig Video Frames** | Contiguous Time Segment (`0–240s` / `240–300s` / `300–360s`) | `240` frames | `60` frames | `60` frames |
| **HotPig Tabular Series** | Individual Pig ID (`P1–P16` / `P17–P20` / `P21–P24`) | `368,640` rows (`16` pigs) | `92,160` rows (`4` pigs) | `92,160` rows (`4` pigs) |
| **PIGRGB-Weight Sample** | Weight / Pig Group (`73.36kg` / `33.1kg` / `86.7kg`) | `10` images | `10` images | `10` images |

All 7 UFMG behavior classes are represented across `train`, `validation`, and `test`, with **zero shared recording sessions** and **zero shared pigs** across any split boundary.
