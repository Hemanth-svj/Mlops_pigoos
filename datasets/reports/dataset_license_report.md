# Stage 10 Dataset License & Usage Compliance Report

This report documents the verified licenses, attribution requirements, and commercial/non-commercial usage boundaries for every dataset examined during Stage 10.

## 1. License Summary Matrix

| Dataset ID | Dataset Name | License | Commercial Use | Redistribution / Derivatives | Required Attribution / Citation |
| --- | --- | --- | --- | --- | --- |
| **DS-UFMG-BEH** | UFMG Pig Behavior & Skeleton Dataset (`Zenodo 24226319`) | `CC-BY-4.0` | Permitted (with attribution) | Permitted (with attribution) | Cite Santos, Leite de Castro, & Oliveira Santos (2026), UFMG Brazil, DOI `10.5281/zenodo.24226319`. |
| **DS-HOTPIG-VID / TS** | HotPig Heat-Stress Dataset (`Zenodo 17090997`) | `CC-BY-4.0` | Permitted (with attribution) | Permitted (with attribution) | Cite Bonneau de Beaufort, Xavier, Renaudeau, Largouët, & Gondret (2025), INRAE, DOI `10.5281/zenodo.17090997`. |
| **DS-EDIIP** | Enhanced Pig Interaction Dataset (`Zenodo 20558913`) | `CC-BY-4.0` | Permitted (with attribution) | Permitted (with attribution) | Cite Tasoren, Kyriazakis, & McLaughlin (2026), *PEID: IEEE Access*, DOI `10.5281/zenodo.20558913`. |
| **DS-PIGDETECT / TRACK / REID** | Longitudinal Pig Benchmarks (`Zenodo 18155376 / 18155637 / 18224572`) | `CC-BY-4.0` | Permitted (with attribution) | Permitted (with attribution) | Cite Bernotas, Hansen, Smith, & Jack (2026), DOI references in `datasets/sources/`. *(Not downloaded locally due to ~114 GB size.)* |
| **DS-PIGRGB-WT** | PIGRGB-Weight (`maweihong/PIGRGB-Weight`) | Research / Academic Notice (no SPDX file on GitHub repo) | **Caution: Unverified commercial terms** | Academic/ML sharing per repo `README.md` | Cite `maweihong/PIGRGB-Weight` authors; verify licensing explicitly before commercial deployment. |
| **DS-HZAU-BEH** | HZAU Pig Behavior Dataset (`HZAU-HaiyanWang`) | `CC-BY-NC-4.0` | **Prohibited (Non-Commercial Only)** | Access gated by author email approval | Cannot be redistributed or used commercially without written permission (`wanghaiyan@mail.hzau.edu.cn`). |
| **DS-EDINBURGH** | Edinburgh Pig Behavior Video Dataset | University of Edinburgh Academic Terms | Verify institutional terms | External Google Drive batches | Cite SRUC / University of Edinburgh `PIGDATA`. |
| **DS-SK-FARM-DB** | SK Swine Farm Portal SQLite DB | Internal Farm Operational Data | Internal owner authorization | **No external sharing / PII stripped** | Internal analytics & portal ML training only; PII (`users`, `visitor_logs`) excluded from dataset artifacts. |

## 2. Compliance Controls Applied in Stage 10

1. **No Access Bypass:** `HZAU-HaiyanWang/pig-behavior-dataset` was left as metadata placeholders (`sources/` + documentation) without attempting to scrape or bypass author-approval contact requirements.
2. **No Redistribution of Unverified Archives:** Multi-GB Zenodo datasets (`PigDetect`, `PigTracking`, `PigReID`) were not mirrored unnecessarily; their `ReadMe-*.txt` provenance files live cleanly under `datasets/sources/`.
3. **Git Exclusion:** `.gitignore` should keep large local archives/artifacts (`datasets/raw/`, `datasets/processed/`, `datasets/splits/` binaries) out of Git commits while tracking `datasets/scripts/`, `datasets/reports/`, `datasets/dataset_manifest.csv`, and `datasets/README.md`.
4. **Strict Non-PII Handling:** Internal database readiness exports inspect table row counts and schema coverage **only** (`sk_farm_readiness.json`), explicitly excluding `users` credentials/emails and `visitor_logs` contact numbers.
