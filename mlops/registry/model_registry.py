"""Local SHA-256 model registry for PigFarm AI.

Stores versioned metadata in a structured JSON manifest (default:
``artifacts/model_manifest.json``), computes SHA-256 checksums for every
registered model artifact, and strictly rejects missing, untrained, or
checksum-mismatched artifacts on verification/loading.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST_PATH = PROJECT_ROOT / "artifacts" / "model_manifest.json"

REQUIRED_MODEL_FIELDS = {
    "model_name",
    "version",
    "algorithm",
    "dataset_source",
    "trained_at_utc",
    "artifact_path",
    "sha256",
    "metrics",
    "status",
}


class ModelRegistryError(RuntimeError):
    """Raised when a model artifact is missing, invalid, or fails verification."""


class ArtifactMissingError(ModelRegistryError):
    """Raised when a registered artifact file does not exist on disk."""


class ChecksumMismatchError(ModelRegistryError):
    """Raised when an artifact's computed SHA-256 differs from the manifest."""


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute lowercase hex SHA-256 digest of a file."""
    path = Path(file_path)
    if not path.is_file():
        raise ArtifactMissingError(f"Artifact file not found: {path}")
    hasher = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _to_repo_relative(path: Path, base_dir: Path) -> str:
    try:
        return str(path.resolve().relative_to(base_dir.resolve())).replace("\\", "/")
    except ValueError:
        return str(path.resolve()).replace("\\", "/")


def _resolve_artifact_path(stored_path: str, base_dir: Path) -> Path:
    p = Path(stored_path)
    if p.is_absolute():
        return p
    return (base_dir / p).resolve()


def load_manifest(manifest_path: Path = DEFAULT_MANIFEST_PATH) -> dict[str, Any]:
    """Load registry manifest JSON or initialize a clean structure."""
    path = Path(manifest_path)
    if not path.exists():
        return {
            "registry_version": "1.0.0",
            "project": "PigFarm AI MLOps",
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            "models": {},
            "gated_models": {},
        }
    return json.loads(path.read_text(encoding="utf-8"))


def save_manifest(manifest: dict[str, Any], manifest_path: Path = DEFAULT_MANIFEST_PATH) -> Path:
    """Persist registry manifest JSON atomically."""
    path = Path(manifest_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(manifest, indent=2, sort_keys=False), encoding="utf-8")
    tmp_path.replace(path)
    return path


def register_model(
    *,
    model_key: str,
    model_name: str,
    version: str,
    algorithm: str,
    dataset_source: str,
    artifact_path: Path,
    metrics: dict[str, Any],
    trained_at_utc: str | None = None,
    parameters: dict[str, Any] | None = None,
    dependency_versions: dict[str, str] | None = None,
    mlflow_run_id: str | None = None,
    dataset_manifest_ref: str | None = None,
    status: str = "trained",
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    base_dir: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Register a genuinely trained model artifact with its SHA-256 checksum."""
    if status != "trained":
        raise ModelRegistryError(
            f"Refusing to register '{model_key}' with status='{status}'. "
            "Only genuinely trained models may be registered as active artifacts."
        )
    art_path = Path(artifact_path)
    if not art_path.is_file() or art_path.stat().st_size == 0:
        raise ArtifactMissingError(
            f"Cannot register missing or empty artifact for '{model_key}': {art_path}"
        )

    sha256_hex = compute_sha256(art_path)
    entry: dict[str, Any] = {
        "model_key": model_key,
        "model_name": model_name,
        "version": version,
        "algorithm": algorithm,
        "dataset_source": dataset_source,
        "trained_at_utc": trained_at_utc or datetime.now(timezone.utc).isoformat(),
        "artifact_path": _to_repo_relative(art_path, base_dir),
        "artifact_size_bytes": art_path.stat().st_size,
        "sha256": sha256_hex,
        "metrics": metrics,
        "parameters": parameters or {},
        "dependency_versions": dependency_versions or {},
        "mlflow_run_id": mlflow_run_id,
        "dataset_manifest_ref": dataset_manifest_ref,
        "status": "trained",
        "registered_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    missing = REQUIRED_MODEL_FIELDS - set(entry.keys())
    if missing:
        raise ModelRegistryError(f"Registry entry missing required fields: {sorted(missing)}")

    manifest = load_manifest(manifest_path)
    manifest.setdefault("models", {})[model_key] = entry
    save_manifest(manifest, manifest_path)
    return entry


def register_gated_model(
    *,
    model_key: str,
    model_name: str,
    algorithm: str,
    required_threshold: str,
    current_count: int,
    reason: str,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
) -> dict[str, Any]:
    """Document farm-data-dependent models honestly as model_unavailable."""
    entry = {
        "model_key": model_key,
        "model_name": model_name,
        "algorithm": algorithm,
        "status": "model_unavailable",
        "required_threshold": required_threshold,
        "current_count": current_count,
        "reason": reason,
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    manifest = load_manifest(manifest_path)
    manifest.setdefault("gated_models", {})[model_key] = entry
    save_manifest(manifest, manifest_path)
    return entry


def verify_model_artifact(
    model_key: str,
    *,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    base_dir: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Verify that a registered model artifact exists and matches its SHA-256."""
    manifest = load_manifest(manifest_path)
    entry = manifest.get("models", {}).get(model_key)
    if entry is None:
        raise ModelRegistryError(f"Model '{model_key}' is not registered in {manifest_path}")

    missing_fields = REQUIRED_MODEL_FIELDS - set(entry.keys())
    if missing_fields:
        raise ModelRegistryError(
            f"Manifest entry for '{model_key}' is missing required fields: {sorted(missing_fields)}"
        )

    art_path = _resolve_artifact_path(entry["artifact_path"], base_dir)
    if not art_path.is_file():
        raise ArtifactMissingError(
            f"Registered artifact for '{model_key}' is missing on disk: {art_path}"
        )

    actual_sha = compute_sha256(art_path)
    expected_sha = entry["sha256"]
    if actual_sha.lower() != expected_sha.lower():
        raise ChecksumMismatchError(
            f"SHA-256 mismatch for '{model_key}': expected {expected_sha}, got {actual_sha}"
        )

    return {
        "model_key": model_key,
        "version": entry["version"],
        "artifact_path": str(art_path),
        "sha256": actual_sha,
        "verified": True,
    }


def load_verified_artifact(
    model_key: str,
    *,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    base_dir: Path = PROJECT_ROOT,
) -> Any:
    """Verify SHA-256 checksum first, then load a registered joblib artifact."""
    check = verify_model_artifact(model_key, manifest_path=manifest_path, base_dir=base_dir)
    return joblib.load(check["artifact_path"])


def verify_all_models(
    *,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    base_dir: Path = PROJECT_ROOT,
) -> list[dict[str, Any]]:
    """Verify every registered trained model in the manifest."""
    manifest = load_manifest(manifest_path)
    results: list[dict[str, Any]] = []
    for key in sorted(manifest.get("models", {}).keys()):
        results.append(
            verify_model_artifact(key, manifest_path=manifest_path, base_dir=base_dir)
        )
    return results
