# Stage 10 Dataset Inventory Report

Generated from verified downloads, live API queries (Zenodo REST API, GitHub API), and local checksum inspection (`datasets/reports/inspection_summary.json`).

## 1. Datasets Successfully Downloaded & Prepared Locally

### A. UFMG Pig Behavior, Detection, Skeleton & Tracking Dataset (`DS-UFMG-BEH`)
- **Official Source & DOI:** Zenodo Record [`24226319`](https://zenodo.org/records/24226319) — DOI `10.5281/zenodo.24226319`
- **Authors / Organization:** Francisco Heider Willy dos Santos, Cristiano Leite de Castro, Daianne Carneiro de Oliveira Santos (Federal University of Minas Gerais — UFMG, Brazil)
- **Publication Date:** `2026-11-14` | **License:** `CC-BY-4.0`
- **Local Footprint:** `358.00 MB` in `datasets/raw/pig_behavior/ufmg_pig_behavior/` (archives + extracted clips + JSON + metadata)
- **Raw Contents:**
  - `414` `.mkv` RGB video clips (`640x480`, `5.0 fps`; 413 clips have `15` frames, 1 clip has `17` frames) across 6 recording sessions (`v12`, `v14`, `v15`, `v152`, `v16`, `v17`).
  - Consolidated annotation JSON (`anotacoes_consolidadas.json`): `77,700` animal-frame annotations across `6,210` JSON frames (`5,180` clip-track sequences), each carrying `bbox_xyxy`, `9` anatomical keypoints, `track_id`, and behavior label.
  - **7 Behavior Classes:** `eating` (`19,020`), `exploring` (`18,165`), `walking` (`13,275`), `sleeping` (`9,810`), `lying awake` (`9,600`), `running` (`4,050`), `drinking` (`3,780`).
- **Cryptographic Verification:** All `414/414` clips passed exact byte-size and `SHA-256` verification against `ufmg_manifest.csv`.

### B. HotPig Behavioural Dataset under Heat Stress (`DS-HOTPIG-VID`, `DS-HOTPIG-TS`)
- **Official Source & DOI:** Zenodo Record [`17090997`](https://zenodo.org/records/17090997) — DOI `10.5281/zenodo.17090997`
- **Authors / Organization:** Louis Bonneau de Beaufort, Caroline Xavier, David Renaudeau, Christine Largouët, Florence Gondret (INRAE / Institut Agro, France)
- **Publication Date:** `2025-09-10` | **License:** `CC-BY-4.0`
- **Downloaded Subset Footprint:** `78.36 MB` (`excerpt.mp4`) + `33.64 MB` (`series.zip` + 24 CSVs) + `metadata.txt`
  *(Note: Optional full raw `frames.zip` [592.68 MB] and `demo.mp4` [4,028.40 MB] were intentionally omitted during Stage 10 to conserve storage while retaining full 24-pig behavioral telemetry and a 6-minute video excerpt.)*
- **Contents:**
  - `hotpig_excerpt.mp4`: `1920x1080`, `10.0 fps`, `3,600` frames (`360.0 s`).
  - `P1.csv`–`P24.csv`: `552,960` 1-minute rows (`23,040` rows/pig) across `17` columns capturing environmental condition (`TN`, `HS`, `TU`, `TD`), feed intake, frame counts (`standing`, `seating`, `lying`, `eating`, `drinking`, `cuddling`, `curious`, `unknown`), binary indicators, and dominant `state` (`idle`, `active`, `drinking`, `unknown`, `curious`, `cuddling`).

### C. PIGRGB-Weight Sample Subset (`DS-PIGRGB-WT`)
- **Official Source:** GitHub [`maweihong/PIGRGB-Weight`](https://github.com/maweihong/PIGRGB-Weight) (full 9,579 RGB + 3,394 mask dataset linked at [`archive.org/details/pigrgb-weight`](https://archive.org/details/pigrgb-weight))
- **Local Footprint:** `71.22 MB` (GitHub archive + nested `PIGRGB-Weight.zip` + extracted sample PNGs + `README.pdf`)
- **Contents:** `30` RGB PNG images (`960x540x3`) covering 3 weight buckets (`33.1 kg`, `73.36 kg`, `86.7 kg`, 10 shots each) + `10` paired manually annotated binary silhouette masks (`33.1kg_1.png`–`33.1kg_10.png`).

### D. Enhanced Dataset for Pig Interaction Identification — eDIIP (`DS-EDIIP`)
- **Official Source & DOI:** Zenodo Record [`20558913`](https://zenodo.org/records/20558913) — DOI `10.5281/zenodo.20558913`
- **Authors:** Ali Egemen Tasoren, Ilias Kyriazakis, Niall McLaughlin (*PEID: Pig Enrichment Object Interaction Detection*, IEEE Access)
- **Publication Date:** `2026-09-30` | **License:** `CC-BY-4.0`
- **Local Footprint:** `0.08 MB` (`1,006` YOLO `.txt` annotation files + `classes.txt`, containing `2,126` bounding boxes across `biting`, `snout touch`, `head touch`, `body touch`, `softwood beam`, `plastic toy`, `jute bag`).
- **Limitation Observed:** Contains YOLO bounding-box/interaction annotations **only**; underlying video frames from the original DIIP deposit (`Zenodo 20489577`) returned an empty public file list during live inspection.

## 2. Access-Gated, Multi-GB, and Unavailable Datasets (Documented Only)

| Dataset | Area | Observed Status & Reason Not Fully Downloaded |
| --- | --- | --- |
| **HZAU Pig Behavior Monitoring Dataset** (`DS-HZAU-BEH`) | Behavior & Tracking | GitHub repo (`HZAU-HaiyanWang/pig-behavior-dataset`) stores only `.gitkeep` directory stubs + `overview.png`. Full images/videos (`CC-BY-NC-4.0`) require direct email request to `wanghaiyan@mail.hzau.edu.cn`. |
| **PigDetect** (`DS-PIGDETECT`, Zenodo `18155376`) | Detection & Masks | `20,977.55 MB` (`~21 GB`). Left on Zenodo; `ReadMe-PigDetect.txt` saved to `datasets/sources/pig_detection/`. |
| **PigTracking** (`DS-PIGTRACK`, Zenodo `18155637`) | Multi-Object Tracking | `46,036.74 MB` (`~46 GB`). Left on Zenodo; `ReadMe-PigTracking.txt` saved to `datasets/sources/pig_tracking/`. |
| **PigReID** (`DS-PIGREID`, Zenodo `18224572`) | Individual Re-ID | `47,654.11 MB` (`~47.7 GB`). Left on Zenodo; `ReadMe-PigReIdentification.txt` saved to `datasets/sources/pig_tracking/`. |
| **Edinburgh Pig Behavior Video** (`DS-EDINBURGH`) | Color + Depth Video | Academic page HTTP 200 (`~3.43M` frames at 6 FPS across Google Drive batches). Kept documented in `sources/` as optional large-scale expansion. |
| **UNALM/UPC Pig Weight** (`Zenodo 25318161`) | Weight & Polygon Seg | API `files` array was empty (`[]`) at inspection time despite abstract listing 1,568 segmentation images; left un-downloaded. |
| **PigLife** (`AIFARMS/piglife-cvmodels`) | Detection & Behavior | GitHub hosts Mask R-CNN / YOLOv8 code only; `aifarms.org` timed out (10 s) when queried. |
| **Public Breeding & Farrowing Tabular Datasets** | Conception / Litter Size / LSTM | No unrestricted public flat-file dataset of farm-level sow conception success, mating dates, parity, and litter counts exists across verified Zenodo/GitHub repositories (commercial farms treat breeding records as proprietary, and public swine data focuses on genomic SNP/QTL studies). SK Swine Farm operational database records (`database/farm_portal.db`) are designated as the primary training source once collected. |

## 3. Storage & Verification Charts

![Verified Dataset Storage Footprint](viz_dataset_storage_summary.png)
