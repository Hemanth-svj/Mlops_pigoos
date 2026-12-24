"""Model availability & SHA-256 integrity checks integrated with Prometheus."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mlops.monitoring.prometheus_metrics import MODEL_AVAILABILITY
from mlops.registry.model_registry import (
    DEFAULT_MANIFEST_PATH,
    PROJECT_ROOT,
    ArtifactMissingError,
    ChecksumMismatchError,
    ModelRegistryError,
    load_manifest,
    load_verified_artifact,
    verify_model_artifact,
)

TRAINED_MODEL_KEYS = (
    "hotpig_heat_stress",
    "pig_detector_xgb",
    "pig_behavior_xgb",
)


def check_model_health(
    model_key: str,
    *,
    verify_loadable: bool = True,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    base_dir: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Verify existence, SHA-256 checksum, and optional loadability for one model."""
    manifest = load_manifest(manifest_path)
    entry = manifest.get("models", {}).get(model_key)
    if entry is None:
        return {
            "model_name": model_key,
            "model_version": "unknown",
            "artifact_exists": False,
            "checksum_verified": False,
            "loadable": False,
            "available": False,
            "status": "not_registered",
            "error_type": "ModelNotRegistered",
        }

    version = str(entry.get("version", "unknown"))
    try:
        verify_model_artifact(model_key, manifest_path=manifest_path, base_dir=base_dir)
        artifact_exists = True
        checksum_verified = True
    except ArtifactMissingError:
        return {
            "model_name": model_key,
            "model_version": version,
            "artifact_exists": False,
            "checksum_verified": False,
            "loadable": False,
            "available": False,
            "status": "artifact_missing",
            "error_type": "ArtifactMissingError",
        }
    except ChecksumMismatchError:
        return {
            "model_name": model_key,
            "model_version": version,
            "artifact_exists": True,
            "checksum_verified": False,
            "loadable": False,
            "available": False,
            "status": "checksum_mismatch",
            "error_type": "ChecksumMismatchError",
        }
    except ModelRegistryError:
        return {
            "model_name": model_key,
            "model_version": version,
            "artifact_exists": False,
            "checksum_verified": False,
            "loadable": False,
            "available": False,
            "status": "registry_error",
            "error_type": "ModelRegistryError",
        }

    loadable = True
    if verify_loadable:
        try:
            load_verified_artifact(model_key, manifest_path=manifest_path, base_dir=base_dir)
        except Exception:
            loadable = False

    available = artifact_exists and checksum_verified and loadable
    status = "available" if available else "load_failed"
    return {
        "model_name": model_key,
        "model_version": version,
        "artifact_exists": artifact_exists,
        "checksum_verified": checksum_verified,
        "loadable": loadable,
        "available": available,
        "status": status,
        "error_type": None if available else "ArtifactLoadError",
    }


def refresh_all_model_availability_gauges(
    *,
    verify_loadable: bool = True,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    base_dir: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Check all registered & gated models and update Prometheus availability gauges."""
    manifest = load_manifest(manifest_path)
    results: dict[str, Any] = {"models": {}, "gated_models": {}}

    # Clear existing label sets so status transitions don't leave stale 1.0 gauges.
    MODEL_AVAILABILITY.clear()

    for key in sorted(manifest.get("models", {}).keys()):
        st = check_model_health(
            key,
            verify_loadable=verify_loadable,
            manifest_path=manifest_path,
            base_dir=base_dir,
        )
        results["models"][key] = st
        MODEL_AVAILABILITY.labels(
            model_name=st["model_name"],
            model_version=st["model_version"],
            status=st["status"],
        ).set(1.0 if st["available"] else 0.0)

    for gated_key, gated_entry in sorted(manifest.get("gated_models", {}).items()):
        version = str(gated_entry.get("status", "model_unavailable"))
        results["gated_models"][gated_key] = {
            "model_name": gated_key,
            "model_version": "gated",
            "available": False,
            "status": version,
            "required_threshold": gated_entry.get("required_threshold"),
            "current_count": gated_entry.get("current_count", 0),
        }
        MODEL_AVAILABILITY.labels(
            model_name=gated_key,
            model_version="gated",
            status=version,
        ).set(0.0)

    return results
