"""Phase 2 dataset downloader, license verifier, manifest builder & preprocessor.

Downloads ONLY the two approved public CC-BY-4.0 datasets:
  - INRAE HotPig (Zenodo 17090997)
  - UFMG Pig Behavior, Detection, Skeleton & Tracking (Zenodo 24226319)

Computes SHA-256 checksums, verifies official licenses via the Zenodo REST API,
writes datasets/reports/phase2_dataset_manifest.json, and runs the existing
leakage-free preprocessing functions for both datasets plus non-PII DB audit.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from datasets.scripts.download_datasets import (
    DOWNLOAD_PLAN,
    ROOT as DATASETS_ROOT,
    download_file,
    ensure_dirs,
    extract_zip_safe,
)
from datasets.scripts.inspect_and_preprocess import (
    REPORTS_DIR,
    dir_size_mb,
    inspect_sk_farm_db,
    process_hotpig_tabular,
    process_hotpig_video,
    process_ufmg_dataset,
)

PROJECT_ROOT = DATASETS_ROOT.parent
MANIFEST_PATH = REPORTS_DIR / "phase2_dataset_manifest.json"

APPROVED_IDS = {
    "DS-04a",  # HotPig series.zip
    "DS-04b",  # HotPig metadata.txt
    "DS-04c",  # HotPig excerpt.mp4
    "DS-05a",  # UFMG README.md
    "DS-05b",  # UFMG manifest.csv
    "DS-05c",  # UFMG SHA256SUMS.txt
    "DS-05d",  # UFMG metadata.zip
    "DS-05e",  # UFMG annotations.zip
    "DS-05f",  # UFMG clips.zip
}

ZENODO_RECORDS = {
    "17090997": "INRAE HotPig Behavioural Dataset under Heat Stress",
    "24226319": "UFMG Pig Behavior, Detection, Skeleton & Tracking Dataset",
}


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_zenodo_licenses() -> dict[str, dict[str, Any]]:
    verified: dict[str, dict[str, Any]] = {}
    for rec_id, label in ZENODO_RECORDS.items():
        url = f"https://zenodo.org/api/records/{rec_id}"
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        meta = data.get("metadata", {})
        license_info = meta.get("license", {})
        license_id = license_info.get("id") if isinstance(license_info, dict) else str(license_info)
        if not license_id:
            raise RuntimeError(f"Could not verify license for Zenodo record {rec_id}")
        verified[rec_id] = {
            "label": label,
            "title": meta.get("title"),
            "doi": meta.get("doi"),
            "license": license_id,
            "official_url": f"https://zenodo.org/records/{rec_id}",
            "api_url": url,
            "publication_date": meta.get("publication_date"),
        }
        print(f"[LICENSE VERIFIED] Zenodo {rec_id}: {license_id} (DOI: {meta.get('doi')})")
    return verified


def main() -> None:
    ensure_dirs()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    licenses = verify_zenodo_licenses()

    downloaded_files: list[dict[str, Any]] = []
    now_utc = datetime.now(timezone.utc).isoformat()

    for item in DOWNLOAD_PLAN:
        if item["id"] not in APPROVED_IDS:
            continue
        dest: Path = item["dest"]
        existed = dest.exists() and dest.stat().st_size > 0
        print(f"[{item['id']}] {'Reusing' if existed else 'Downloading'} {item['name']}...")
        size_bytes = download_file(item["url"], dest)
        digest = sha256_file(dest)
        rel_path = str(dest.resolve().relative_to(PROJECT_ROOT.resolve())).replace("\\", "/")
        print(f"   -> {size_bytes / (1024 * 1024):.2f} MB | SHA-256: {digest[:16]}... | {rel_path}")
        if item["extract_dir"] is not None and dest.suffix.lower() == ".zip":
            extract_zip_safe(dest, item["extract_dir"])
            print(f"   -> Extracted to {item['extract_dir'].relative_to(DATASETS_ROOT)}")
        downloaded_files.append(
            {
                "id": item["id"],
                "name": item["name"],
                "source_url": item["url"],
                "local_path": rel_path,
                "size_bytes": size_bytes,
                "size_mb": round(size_bytes / (1024 * 1024), 4),
                "sha256": digest,
                "downloaded_at_utc": now_utc,
                "reused_existing": existed,
            }
        )

    print("\n--- Running existing leakage-free preprocessing for UFMG & HotPig ---")
    ufmg_summary = process_ufmg_dataset()
    hotpig_vid_summary = process_hotpig_video()
    hotpig_tab_summary = process_hotpig_tabular()
    db_summary = inspect_sk_farm_db()

    # Merge into inspection_summary.json cleanly (preserving keys expected by Stage 10 tests)
    summary_path = REPORTS_DIR / "inspection_summary.json"
    existing_summary: dict[str, Any] = {}
    if summary_path.exists():
        existing_summary = json.loads(summary_path.read_text(encoding="utf-8"))
    existing_summary.update(
        {
            "seed": 42,
            "ufmg_24226319": ufmg_summary,
            "hotpig_video": hotpig_vid_summary,
            "hotpig_tabular": hotpig_tab_summary,
            "sk_swine_farm_db": db_summary,
            "storage_mb": {
                "raw_total": dir_size_mb(DATASETS_ROOT / "raw"),
                "sources_total": dir_size_mb(DATASETS_ROOT / "sources"),
                "processed_total": dir_size_mb(DATASETS_ROOT / "processed"),
                "splits_total": dir_size_mb(DATASETS_ROOT / "splits"),
            },
        }
    )
    summary_path.write_text(json.dumps(existing_summary, indent=2), encoding="utf-8")

    manifest = {
        "manifest_version": "1.0.0",
        "generated_at_utc": now_utc,
        "verified_zenodo_records": licenses,
        "files": downloaded_files,
        "preprocessing_summary": {
            "ufmg_total_clips": ufmg_summary["total_clips"],
            "ufmg_sha256_mismatches": ufmg_summary["sha256_mismatches"],
            "ufmg_extracted_keyframes": ufmg_summary["extracted_keyframes_total"],
            "hotpig_video_frames": hotpig_vid_summary.get("extracted_frames"),
            "hotpig_tabular_splits": hotpig_tab_summary.get("split_window_counts"),
            "sk_farm_breeding_rows": db_summary.get("table_row_counts", {}).get("breeding_records", 0),
        },
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nPhase 2 dataset manifest saved to: {MANIFEST_PATH.relative_to(PROJECT_ROOT)}")
    print("UFMG SHA-256 mismatches:", ufmg_summary["sha256_mismatches"])
    print("Storage MB:", existing_summary["storage_mb"])


if __name__ == "__main__":
    main()
