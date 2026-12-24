"""Phase 2 tests for dataset manifest, SHA-256 model registry, and local MLflow logging."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import mlflow
import pytest

from mlops.registry.model_registry import (
    REQUIRED_MODEL_FIELDS,
    ArtifactMissingError,
    ChecksumMismatchError,
    ModelRegistryError,
    compute_sha256,
    load_manifest,
    load_verified_artifact,
    register_model,
    verify_model_artifact,
)
from mlops.tracking.mlflow_logger import get_tracking_uri, log_model_run

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_phase2_dataset_manifest_valid() -> None:
    manifest_path = PROJECT_ROOT / "datasets" / "reports" / "phase2_dataset_manifest.json"
    assert manifest_path.is_file(), "phase2_dataset_manifest.json must exist"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert "17090997" in data["verified_zenodo_records"]
    assert "24226319" in data["verified_zenodo_records"]
    for rec_id in ("17090997", "24226319"):
        rec = data["verified_zenodo_records"][rec_id]
        assert rec["license"], f"Missing license for Zenodo {rec_id}"
        assert rec["doi"], f"Missing DOI for Zenodo {rec_id}"

    assert len(data["files"]) >= 9
    for item in data["files"]:
        assert len(item["sha256"]) == 64
        assert item["size_bytes"] > 0
        assert item["source_url"].startswith("https://zenodo.org/")


def test_model_registry_create_and_verify(tmp_path: Path) -> None:
    artifact = tmp_path / "dummy_trained.joblib"
    joblib.dump({"ok": True, "score": 0.9}, artifact)
    manifest = tmp_path / "manifest.json"

    entry = register_model(
        model_key="unit_test_model",
        model_name="Unit Test Model",
        version="v0.0.1-test",
        algorithm="UnitTest",
        dataset_source="unit_test_only",
        artifact_path=artifact,
        metrics={"accuracy": 0.9},
        manifest_path=manifest,
        base_dir=tmp_path,
    )
    assert REQUIRED_MODEL_FIELDS.issubset(set(entry.keys()))
    assert entry["sha256"] == compute_sha256(artifact)

    loaded_manifest = load_manifest(manifest)
    assert "unit_test_model" in loaded_manifest["models"]

    verification = verify_model_artifact("unit_test_model", manifest_path=manifest, base_dir=tmp_path)
    assert verification["verified"] is True

    obj = load_verified_artifact("unit_test_model", manifest_path=manifest, base_dir=tmp_path)
    assert obj == {"ok": True, "score": 0.9}


def test_model_registry_rejects_untrained_placeholder(tmp_path: Path) -> None:
    artifact = tmp_path / "placeholder.joblib"
    joblib.dump({}, artifact)
    manifest = tmp_path / "manifest.json"

    with pytest.raises(ModelRegistryError):
        register_model(
            model_key="fake_model",
            model_name="Placeholder",
            version="v0.0.0",
            algorithm="None",
            dataset_source="none",
            artifact_path=artifact,
            metrics={},
            status="placeholder",
            manifest_path=manifest,
            base_dir=tmp_path,
        )


def test_model_registry_missing_artifact_error(tmp_path: Path) -> None:
    artifact = tmp_path / "will_be_deleted.joblib"
    joblib.dump({"x": 1}, artifact)
    manifest = tmp_path / "manifest.json"

    register_model(
        model_key="vanishing_model",
        model_name="Vanishing",
        version="v1",
        algorithm="Test",
        dataset_source="unit_test_only",
        artifact_path=artifact,
        metrics={"acc": 1.0},
        manifest_path=manifest,
        base_dir=tmp_path,
    )
    artifact.unlink()

    with pytest.raises(ArtifactMissingError):
        verify_model_artifact("vanishing_model", manifest_path=manifest, base_dir=tmp_path)


def test_model_registry_checksum_mismatch_rejected(tmp_path: Path) -> None:
    artifact = tmp_path / "tampered.joblib"
    joblib.dump({"x": 1}, artifact)
    manifest = tmp_path / "manifest.json"

    register_model(
        model_key="tampered_model",
        model_name="Tampered",
        version="v1",
        algorithm="Test",
        dataset_source="unit_test_only",
        artifact_path=artifact,
        metrics={"acc": 0.5},
        manifest_path=manifest,
        base_dir=tmp_path,
    )
    # Tamper with artifact bytes after registration
    joblib.dump({"x": 999}, artifact)

    with pytest.raises(ChecksumMismatchError):
        verify_model_artifact("tampered_model", manifest_path=manifest, base_dir=tmp_path)
    with pytest.raises(ChecksumMismatchError):
        load_verified_artifact("tampered_model", manifest_path=manifest, base_dir=tmp_path)


def test_mlflow_local_experiment_logging(tmp_path: Path) -> None:
    db_path = tmp_path / "mlflow.db"
    art_dir = tmp_path / "mlartifacts"
    sample_art = tmp_path / "metrics.json"
    sample_art.write_text(json.dumps({"accuracy": 0.81}), encoding="utf-8")

    run_id = log_model_run(
        experiment_name="pytest-local-experiment",
        run_name="unit-test-run",
        model_version="v1-test",
        algorithm="XGBClassifier",
        dataset_source="unit_test_only",
        params={"seed": 42, "max_depth": 4},
        metrics={"test": {"accuracy": 0.81, "roc_auc": 0.85}},
        artifact_paths=[sample_art],
        tracking_db=db_path,
        artifacts_dir=art_dir,
    )
    assert run_id and len(run_id) >= 16

    mlflow.set_tracking_uri(get_tracking_uri(db_path))
    run = mlflow.get_run(run_id)
    assert run.data.metrics["test_accuracy"] == pytest.approx(0.81)
    assert run.data.metrics["test_roc_auc"] == pytest.approx(0.85)
    assert run.data.params["seed"] == "42"
    assert run.data.tags["tracking_mode"] == "local_sqlite"


def test_registered_production_models_metadata_and_checksums() -> None:
    manifest_path = PROJECT_ROOT / "artifacts" / "model_manifest.json"
    assert manifest_path.is_file(), "artifacts/model_manifest.json must exist after Phase 2 training"
    manifest = load_manifest(manifest_path)

    for key in ("hotpig_heat_stress", "pig_detector_xgb", "pig_behavior_xgb"):
        assert key in manifest["models"], f"Missing trained model '{key}' in manifest"
        entry = manifest["models"][key]
        assert REQUIRED_MODEL_FIELDS.issubset(set(entry.keys()))
        assert entry["status"] == "trained"
        assert entry["mlflow_run_id"]
        check = verify_model_artifact(key, manifest_path=manifest_path, base_dir=PROJECT_ROOT)
        assert check["verified"] is True

    for gated_key in (
        "breeding_success_xgb",
        "litter_size_xgb",
        "farrowing_date_xgb",
        "sequential_breeding_lstm",
    ):
        assert gated_key in manifest["gated_models"]
        assert manifest["gated_models"][gated_key]["status"] == "model_unavailable"
