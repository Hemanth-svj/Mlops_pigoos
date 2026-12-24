"""Reproducible Stage 10 dataset downloader for verified open-access swine datasets.

Downloads only verified, accessible, manageable-size datasets and metadata files
into datasets/sources/ and datasets/raw/ without fabricating any data.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
SOURCES_DIR = ROOT / "sources"
RAW_DIR = ROOT / "raw"

DOWNLOAD_PLAN = [
    # 1. Pig Behavior + Individual Tracking (HZAU-HaiyanWang, ~9.5 MB)
    {
        "id": "DS-01",
        "name": "HZAU Pig Behavior Monitoring & Individual Tracking Dataset",
        "url": "https://github.com/HZAU-HaiyanWang/pig-behavior-dataset/archive/refs/heads/main.zip",
        "dest": RAW_DIR / "pig_behavior" / "hzau_pig_behavior_dataset.zip",
        "extract_dir": RAW_DIR / "pig_behavior" / "hzau_pig_behavior",
    },
    # 2. eDIIP Pig Interaction Dataset (Zenodo 20558913, CC-BY-4.0, 0.22 MB)
    {
        "id": "DS-02",
        "name": "Enhanced Dataset for Pig Interaction Identification (eDIIP)",
        "url": "https://zenodo.org/api/records/20558913/files/eDIIP.zip/content",
        "dest": RAW_DIR / "pig_detection" / "eDIIP.zip",
        "extract_dir": RAW_DIR / "pig_detection" / "eDIIP",
    },
    # 3. PIGRGB-Weight (GitHub maweihong/PIGRGB-Weight, ~24.8 MB)
    {
        "id": "DS-03",
        "name": "PIGRGB-Weight Sample Archive (GitHub)",
        "url": "https://github.com/maweihong/PIGRGB-Weight/archive/refs/heads/main.zip",
        "dest": RAW_DIR / "pig_weight" / "pigrgb_weight_github.zip",
        "extract_dir": RAW_DIR / "pig_weight" / "pigrgb_weight",
    },
    # 4. HotPig Behavioural Dataset under Heat Stress - manageable subset (Zenodo 17090997, CC-BY-4.0)
    {
        "id": "DS-04a",
        "name": "HotPig Metadata & Time-Series Behaviour Data (series.zip)",
        "url": "https://zenodo.org/api/records/17090997/files/series.zip/content",
        "dest": RAW_DIR / "health" / "hotpig_series.zip",
        "extract_dir": RAW_DIR / "health" / "hotpig_series",
    },
    {
        "id": "DS-04b",
        "name": "HotPig Metadata Text",
        "url": "https://zenodo.org/api/records/17090997/files/metadata.txt/content",
        "dest": SOURCES_DIR / "health" / "hotpig_metadata.txt",
        "extract_dir": None,
    },
    {
        "id": "DS-04c",
        "name": "HotPig Video Excerpt (excerpt.mp4, ~78 MB)",
        "url": "https://zenodo.org/api/records/17090997/files/excerpt.mp4/content",
        "dest": RAW_DIR / "health" / "hotpig_excerpt.mp4",
        "extract_dir": None,
    },
    # 5. Source documentation for large multi-GB Zenodo benchmarks (PigDetect, PigTracking, PigReID)
    {
        "id": "SRC-01",
        "name": "PigDetect ReadMe (Zenodo 18155376)",
        "url": "https://zenodo.org/api/records/18155376/files/ReadMe-PigDetect.txt/content",
        "dest": SOURCES_DIR / "pig_detection" / "ReadMe-PigDetect.txt",
        "extract_dir": None,
    },
    {
        "id": "SRC-02",
        "name": "PigTracking ReadMe (Zenodo 18155637)",
        "url": "https://zenodo.org/api/records/18155637/files/ReadMe-PigTracking.txt/content",
        "dest": SOURCES_DIR / "pig_tracking" / "ReadMe-PigTracking.txt",
        "extract_dir": None,
    },
    {
        "id": "SRC-03",
        "name": "PigReID ReadMe (Zenodo 18224572)",
        "url": "https://zenodo.org/api/records/18224572/files/ReadMe-PigReIdentification.txt/content",
        "dest": SOURCES_DIR / "pig_tracking" / "ReadMe-PigReIdentification.txt",
        "extract_dir": None,
    },
    # 6. UFMG Pig Behavior Clips, Annotations & Tracking IDs (Zenodo 24226319, CC-BY-4.0, ~195 MB)
    {
        "id": "DS-05a",
        "name": "UFMG Pig Behavior README (Zenodo 24226319)",
        "url": "https://zenodo.org/api/records/24226319/files/README.md/content",
        "dest": SOURCES_DIR / "pig_behavior" / "ufmg_README.md",
        "extract_dir": None,
    },
    {
        "id": "DS-05b",
        "name": "UFMG Pig Behavior Manifest CSV (Zenodo 24226319)",
        "url": "https://zenodo.org/api/records/24226319/files/manifest.csv/content",
        "dest": SOURCES_DIR / "pig_behavior" / "ufmg_manifest.csv",
        "extract_dir": None,
    },
    {
        "id": "DS-05c",
        "name": "UFMG Pig Behavior SHA256SUMS (Zenodo 24226319)",
        "url": "https://zenodo.org/api/records/24226319/files/SHA256SUMS.txt/content",
        "dest": SOURCES_DIR / "pig_behavior" / "ufmg_SHA256SUMS.txt",
        "extract_dir": None,
    },
    {
        "id": "DS-05d",
        "name": "UFMG Pig Behavior Metadata (Zenodo 24226319)",
        "url": "https://zenodo.org/api/records/24226319/files/metadata.zip/content",
        "dest": RAW_DIR / "pig_behavior" / "ufmg_metadata.zip",
        "extract_dir": RAW_DIR / "pig_behavior" / "ufmg_pig_behavior",
    },
    {
        "id": "DS-05e",
        "name": "UFMG Pig Behavior Consolidated Annotations (Zenodo 24226319, 32.6 MB)",
        "url": "https://zenodo.org/api/records/24226319/files/annotations.zip/content",
        "dest": RAW_DIR / "pig_behavior" / "ufmg_annotations.zip",
        "extract_dir": RAW_DIR / "pig_behavior" / "ufmg_pig_behavior",
    },
    {
        "id": "DS-05f",
        "name": "UFMG Pig Behavior 414 Video Clips (Zenodo 24226319, 162.2 MB)",
        "url": "https://zenodo.org/api/records/24226319/files/clips.zip/content",
        "dest": RAW_DIR / "pig_behavior" / "ufmg_clips.zip",
        "extract_dir": RAW_DIR / "pig_behavior" / "ufmg_pig_behavior",
    },
]


def ensure_dirs() -> None:
    subfolders = ["pig_detection", "pig_behavior", "pig_tracking", "pig_weight", "breeding", "health"]
    for sub in subfolders:
        (SOURCES_DIR / sub).mkdir(parents=True, exist_ok=True)
        (RAW_DIR / sub).mkdir(parents=True, exist_ok=True)
        (ROOT / "processed" / sub).mkdir(parents=True, exist_ok=True)
    for split in ["train", "validation", "test"]:
        (ROOT / "splits" / split).mkdir(parents=True, exist_ok=True)
    (ROOT / "reports").mkdir(parents=True, exist_ok=True)


def download_file(url: str, dest: Path) -> int:
    if dest.exists() and dest.stat().st_size > 0:
        return dest.stat().st_size
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 256):
                if chunk:
                    f.write(chunk)
    return dest.stat().st_size


def extract_zip_safe(zip_path: Path, extract_dir: Path) -> None:
    marker = extract_dir / f".extracted_{zip_path.stem}"
    if marker.exists():
        return
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(extract_dir)
    marker.write_text("ok", encoding="utf-8")


def main() -> None:
    ensure_dirs()
    for item in DOWNLOAD_PLAN:
        print(f"[{item['id']}] Downloading {item['name']}...")
        try:
            size_bytes = download_file(item["url"], item["dest"])
            print(f"   -> Saved {size_bytes / (1024 * 1024):.2f} MB to {item['dest'].relative_to(ROOT)}")
            if item["extract_dir"] is not None and item["dest"].suffix.lower() == ".zip":
                extract_zip_safe(item["dest"], item["extract_dir"])
                print(f"   -> Extracted to {item['extract_dir'].relative_to(ROOT)}")
                # Handle nested zip inside PIGRGB-Weight if present
                for nested in item["extract_dir"].rglob("*.zip"):
                    nested_out = nested.parent / nested.stem
                    extract_zip_safe(nested, nested_out)
                    print(f"   -> Extracted nested archive {nested.name}")
        except Exception as exc:
            print(f"   -> ERROR downloading {item['id']}: {exc}")


if __name__ == "__main__":
    main()
