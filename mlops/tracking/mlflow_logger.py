"""Local-only MLflow experiment logging for PigFarm AI models.

Uses a local SQLite tracking backend (``sqlite:///artifacts/mlflow.db``) and
local artifact storage (``artifacts/mlartifacts``). No remote tracking server
or cloud storage is used.
"""

from __future__ import annotations

import json
import platform
from pathlib import Path
from typing import Any

import mlflow

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ARTIFACTS_ROOT = PROJECT_ROOT / "artifacts"
DEFAULT_TRACKING_DB = DEFAULT_ARTIFACTS_ROOT / "mlflow.db"
DEFAULT_MLARTIFACTS_DIR = DEFAULT_ARTIFACTS_ROOT / "mlartifacts"

EXPERIMENTS = {
    "hotpig_heat_stress": "pigfarm-hotpig-heat-stress",
    "pig_detector_xgb": "pigfarm-cv-pig-detector",
    "pig_behavior_xgb": "pigfarm-cv-pig-behavior",
}


def get_tracking_uri(tracking_db: Path = DEFAULT_TRACKING_DB) -> str:
    """Return SQLite tracking URI using POSIX forward slashes for Windows safety."""
    tracking_db.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{tracking_db.resolve().as_posix()}"


def get_artifact_location(artifacts_dir: Path = DEFAULT_MLARTIFACTS_DIR) -> str:
    """Return local file:// artifact URI."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    return artifacts_dir.resolve().as_uri()


def configure_mlflow(
    *,
    tracking_db: Path = DEFAULT_TRACKING_DB,
    artifacts_dir: Path = DEFAULT_MLARTIFACTS_DIR,
) -> str:
    """Configure MLflow to use strictly local SQLite + local artifact store."""
    uri = get_tracking_uri(tracking_db)
    mlflow.set_tracking_uri(uri)
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    return uri


def _ensure_experiment(name: str, artifacts_dir: Path) -> str:
    exp = mlflow.get_experiment_by_name(name)
    if exp is not None:
        return exp.experiment_id
    return mlflow.create_experiment(
        name=name,
        artifact_location=(artifacts_dir / name).resolve().as_uri(),
    )


def _flatten_numeric_metrics(metrics: dict[str, Any], prefix: str = "") -> dict[str, float]:
    flat: dict[str, float] = {}
    for k, v in metrics.items():
        key = f"{prefix}{k}" if not prefix else f"{prefix}_{k}"
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            flat[key] = float(v)
        elif isinstance(v, dict):
            flat.update(_flatten_numeric_metrics(v, key))
    return flat


def log_model_run(
    *,
    experiment_name: str,
    run_name: str,
    model_version: str,
    algorithm: str,
    dataset_source: str,
    params: dict[str, Any],
    metrics: dict[str, Any],
    artifact_paths: list[Path] | None = None,
    tags: dict[str, str] | None = None,
    dataset_manifest_path: Path | None = None,
    tracking_db: Path = DEFAULT_TRACKING_DB,
    artifacts_dir: Path = DEFAULT_MLARTIFACTS_DIR,
) -> str:
    """Log a single genuinely executed training/evaluation run to local MLflow."""
    configure_mlflow(tracking_db=tracking_db, artifacts_dir=artifacts_dir)
    exp_id = _ensure_experiment(experiment_name, artifacts_dir)

    with mlflow.start_run(experiment_id=exp_id, run_name=run_name) as run:
        run_tags = {
            "project": "PigFarm AI MLOps",
            "model_version": model_version,
            "algorithm": algorithm,
            "dataset_source": dataset_source,
            "python_version": platform.python_version(),
            "tracking_mode": "local_sqlite",
        }
        if tags:
            run_tags.update(tags)
        mlflow.set_tags(run_tags)

        # Stringify params safely for MLflow param limits
        clean_params = {
            str(k): (json.dumps(v) if isinstance(v, (dict, list)) else str(v))[:500]
            for k, v in params.items()
        }
        mlflow.log_params(clean_params)

        flat_metrics = _flatten_numeric_metrics(metrics)
        if flat_metrics:
            mlflow.log_metrics(flat_metrics)

        if dataset_manifest_path and dataset_manifest_path.is_file():
            mlflow.log_artifact(str(dataset_manifest_path), artifact_path="dataset_manifest")

        if artifact_paths:
            for ap in artifact_paths:
                p = Path(ap)
                if p.is_file():
                    mlflow.log_artifact(str(p), artifact_path="model_artifacts")

        return run.info.run_id
