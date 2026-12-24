"""Phase 3 tests: structured JSONL logging, Prometheus metrics, model health & hardening."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
from fastapi.testclient import TestClient

from backend.app.main import app
from mlops.monitoring.inference_logger import (
    generate_request_id,
    log_inference_event,
    sanitize_metadata,
)
from mlops.monitoring.model_health import (
    check_model_health,
    refresh_all_model_availability_gauges,
)
from mlops.monitoring.prometheus_metrics import (
    METRICS_REGISTRY,
    record_inference_metric,
    refresh_resource_gauges,
)
from mlops.registry.model_registry import register_model

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_request_id_generation_is_unique() -> None:
    ids = {generate_request_id() for _ in range(100)}
    assert len(ids) == 100
    assert all(isinstance(i, str) and len(i) == 32 for i in ids)


def test_json_inference_log_format_and_required_fields(tmp_path: Path) -> None:
    log_file = tmp_path / "inference_events.jsonl"
    req_id = generate_request_id()
    event = log_inference_event(
        request_id=req_id,
        endpoint="/api/v1/predictions/heat-stress-risk",
        model_name="hotpig_heat_stress",
        model_version="hotpig-xgb-v1",
        model_status="available",
        inference_latency_ms=12.345,
        http_status_code=200,
        success=True,
        error_type=None,
        log_path=log_file,
    )
    assert event is not None
    lines = log_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    parsed = json.loads(lines[0])
    required = {
        "timestamp",
        "request_id",
        "endpoint",
        "model_name",
        "model_version",
        "model_status",
        "inference_latency_ms",
        "http_status_code",
        "success",
        "error_type",
        "cpu_percent",
        "memory_mb",
    }
    assert required.issubset(set(parsed.keys()))
    assert parsed["request_id"] == req_id
    assert parsed["success"] is True


def test_sensitive_information_excluded_from_logs(tmp_path: Path) -> None:
    log_file = tmp_path / "safe.jsonl"
    cleaned = sanitize_metadata(
        {
            "password": "super-secret-password",
            "jwt_token": "eyJhbGciOiJIUzI1NiJ9",
            "api_key": "sk-live-12345",
            "authorization": "Bearer abc",
            "image_bytes": b"\x89PNG\r\n",
            "user_email": "someone@example.com",
            "safe_note": "ok",
        }
    )
    assert cleaned["password"] == "[REDACTED]"
    assert cleaned["jwt_token"] == "[REDACTED]"
    assert cleaned["api_key"] == "[REDACTED]"
    assert cleaned["authorization"] == "[REDACTED]"
    assert cleaned["user_email"] == "[REDACTED]"
    assert cleaned["image_bytes"] == "[REDACTED]"
    assert cleaned["safe_note"] == "ok"

    log_inference_event(
        request_id=generate_request_id(),
        endpoint="/test",
        model_name="m",
        model_version="v1",
        model_status="available",
        inference_latency_ms=1.0,
        http_status_code=200,
        success=True,
        extra={"password": "do-not-leak", "api_key": "secret-key"},
        log_path=log_file,
    )
    raw = log_file.read_text(encoding="utf-8")
    assert "do-not-leak" not in raw
    assert "secret-key" not in raw


def test_log_rotation_and_failure_safety(tmp_path: Path) -> None:
    log_file = tmp_path / "rotate.jsonl"
    for i in range(15):
        ev = log_inference_event(
            request_id=f"req-{i}",
            endpoint="/test",
            model_name="hotpig_heat_stress",
            model_version="hotpig-xgb-v1",
            model_status="available",
            inference_latency_ms=float(i),
            http_status_code=200,
            success=True,
            extra={"note": "x" * 200},
            log_path=log_file,
            max_bytes=800,
            backup_count=2,
        )
        assert ev is not None
    rotated_files = list(tmp_path.glob("rotate.jsonl*"))
    assert len(rotated_files) >= 2

    # Failure safety: passing a directory path where a file is expected must not raise
    result = log_inference_event(
        request_id="safe-fail",
        endpoint="/test",
        model_name="m",
        model_version="v1",
        model_status="available",
        inference_latency_ms=1.0,
        http_status_code=200,
        success=True,
        log_path=tmp_path,
    )
    assert result is None


def test_prometheus_metrics_endpoint_and_http_counters() -> None:
    with TestClient(app) as client:
        r_health = client.get("/api/v1/health")
        assert r_health.status_code == 200
        assert "x-request-id" in {k.lower() for k in r_health.headers.keys()}

        r_root = client.get("/")
        assert r_root.status_code == 200
        assert r_root.json()["metrics_endpoint"] == "/metrics"

        r_metrics = client.get("/metrics")
        assert r_metrics.status_code == 200
        text = r_metrics.text
        assert "pigfarm_http_requests_total" in text
        assert "pigfarm_http_requests_success_total" in text
        assert "pigfarm_http_requests_failed_total" in text
        assert "pigfarm_http_request_duration_seconds_bucket" in text
        assert "pigfarm_http_requests_in_progress" in text
        assert "pigfarm_model_availability" in text
        assert "pigfarm_process_cpu_percent" in text
        assert "pigfarm_process_memory_rss_mb" in text
        # Confirm route template label used, not raw request ID
        assert 'route="/health"' in text
        assert r_health.headers["x-request-id"] not in text


def test_inference_success_and_error_metrics() -> None:
    before_ok = (
        METRICS_REGISTRY.get_sample_value(
            "pigfarm_model_inference_requests_total",
            {"model_name": "unit_m", "model_version": "v1", "outcome": "success"},
        )
        or 0.0
    )
    before_err = (
        METRICS_REGISTRY.get_sample_value(
            "pigfarm_model_inference_errors_total",
            {"model_name": "unit_m", "model_version": "v1", "error_type": "TestErr"},
        )
        or 0.0
    )
    record_inference_metric(
        model_name="unit_m",
        model_version="v1",
        duration_seconds=0.042,
        outcome="success",
    )
    record_inference_metric(
        model_name="unit_m",
        model_version="v1",
        duration_seconds=0.015,
        outcome="error",
        error_type="TestErr",
    )
    after_ok = METRICS_REGISTRY.get_sample_value(
        "pigfarm_model_inference_requests_total",
        {"model_name": "unit_m", "model_version": "v1", "outcome": "success"},
    )
    after_err = METRICS_REGISTRY.get_sample_value(
        "pigfarm_model_inference_errors_total",
        {"model_name": "unit_m", "model_version": "v1", "error_type": "TestErr"},
    )
    assert after_ok == before_ok + 1.0
    assert after_err == before_err + 1.0


def test_model_health_checksum_mismatch_and_missing_artifact(tmp_path: Path) -> None:
    art = tmp_path / "m.joblib"
    joblib.dump({"ok": True}, art)
    manifest = tmp_path / "manifest.json"
    register_model(
        model_key="check_m",
        model_name="Check Model",
        version="v1",
        algorithm="Test",
        dataset_source="unit_test_only",
        artifact_path=art,
        metrics={"acc": 0.9},
        manifest_path=manifest,
        base_dir=tmp_path,
    )

    # Healthy
    ok = check_model_health("check_m", manifest_path=manifest, base_dir=tmp_path)
    assert ok["available"] is True
    assert ok["checksum_verified"] is True
    assert ok["status"] == "available"

    # Tampered (checksum mismatch)
    joblib.dump({"ok": False, "tampered": 1}, art)
    bad = check_model_health("check_m", manifest_path=manifest, base_dir=tmp_path)
    assert bad["available"] is False
    assert bad["checksum_verified"] is False
    assert bad["status"] == "checksum_mismatch"
    assert bad["error_type"] == "ChecksumMismatchError"

    # Missing artifact
    art.unlink()
    miss = check_model_health("check_m", manifest_path=manifest, base_dir=tmp_path)
    assert miss["available"] is False
    assert miss["artifact_exists"] is False
    assert miss["status"] == "artifact_missing"
    assert miss["error_type"] == "ArtifactMissingError"


def test_production_model_availability_and_resources() -> None:
    status_map = refresh_all_model_availability_gauges(verify_loadable=True)
    for key in ("hotpig_heat_stress", "pig_detector_xgb", "pig_behavior_xgb"):
        assert status_map["models"][key]["available"] is True
        assert status_map["models"][key]["checksum_verified"] is True
    for gated in (
        "breeding_success_xgb",
        "litter_size_xgb",
        "farrowing_date_xgb",
        "sequential_breeding_lstm",
    ):
        assert status_map["gated_models"][gated]["available"] is False
        assert status_map["gated_models"][gated]["status"] == "model_unavailable"

    res = refresh_resource_gauges()
    assert res["memory_mb"] is not None and res["memory_mb"] > 0
    assert res["cpu_percent"] is not None and res["cpu_percent"] >= 0
