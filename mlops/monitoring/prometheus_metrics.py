"""Idempotent Prometheus metrics definitions for PigFarm AI MLOps."""

from __future__ import annotations

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

from mlops.monitoring.resource_monitor import get_process_resources

# Dedicated registry prevents duplicate timeseries errors during tests/reloads.
METRICS_REGISTRY = CollectorRegistry(auto_describe=True)

HTTP_REQUESTS_TOTAL = Counter(
    "pigfarm_http_requests_total",
    "Total HTTP requests handled by the PigFarm AI backend.",
    labelnames=("method", "route", "status_code"),
    registry=METRICS_REGISTRY,
)

HTTP_REQUESTS_SUCCESS_TOTAL = Counter(
    "pigfarm_http_requests_success_total",
    "Total successful HTTP requests (status < 400).",
    labelnames=("method", "route"),
    registry=METRICS_REGISTRY,
)

HTTP_REQUESTS_FAILED_TOTAL = Counter(
    "pigfarm_http_requests_failed_total",
    "Total failed HTTP requests (status >= 400).",
    labelnames=("method", "route", "status_class"),
    registry=METRICS_REGISTRY,
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "pigfarm_http_request_duration_seconds",
    "HTTP request duration in seconds by route template.",
    labelnames=("method", "route"),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
    registry=METRICS_REGISTRY,
)

HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "pigfarm_http_requests_in_progress",
    "Number of HTTP requests currently in progress.",
    registry=METRICS_REGISTRY,
)

MODEL_INFERENCE_REQUESTS_TOTAL = Counter(
    "pigfarm_model_inference_requests_total",
    "Total model inference requests grouped by model and outcome.",
    labelnames=("model_name", "model_version", "outcome"),
    registry=METRICS_REGISTRY,
)

MODEL_INFERENCE_DURATION_SECONDS = Histogram(
    "pigfarm_model_inference_duration_seconds",
    "Model inference execution latency in seconds.",
    labelnames=("model_name", "model_version"),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
    registry=METRICS_REGISTRY,
)

MODEL_AVAILABILITY = Gauge(
    "pigfarm_model_availability",
    "Model availability status (1=verified and loadable, 0=unavailable/invalid).",
    labelnames=("model_name", "model_version", "status"),
    registry=METRICS_REGISTRY,
)

MODEL_INFERENCE_ERRORS_TOTAL = Counter(
    "pigfarm_model_inference_errors_total",
    "Total model inference errors grouped by error type.",
    labelnames=("model_name", "model_version", "error_type"),
    registry=METRICS_REGISTRY,
)

PROCESS_CPU_PERCENT = Gauge(
    "pigfarm_process_cpu_percent",
    "Current backend process CPU usage percentage.",
    registry=METRICS_REGISTRY,
)

PROCESS_MEMORY_RSS_MB = Gauge(
    "pigfarm_process_memory_rss_mb",
    "Current backend process resident set size (RSS) memory in megabytes.",
    registry=METRICS_REGISTRY,
)


def refresh_resource_gauges() -> dict[str, float | None]:
    """Update CPU and memory Prometheus gauges safely."""
    res = get_process_resources()
    if res["cpu_percent"] is not None:
        PROCESS_CPU_PERCENT.set(res["cpu_percent"])
    if res["memory_mb"] is not None:
        PROCESS_MEMORY_RSS_MB.set(res["memory_mb"])
    return res


def record_http_metric(
    *,
    method: str,
    route_template: str,
    status_code: int,
    duration_seconds: float,
) -> None:
    """Record low-cardinality HTTP request metrics."""
    status_str = str(status_code)
    HTTP_REQUESTS_TOTAL.labels(method=method, route=route_template, status_code=status_str).inc()
    HTTP_REQUEST_DURATION_SECONDS.labels(method=method, route=route_template).observe(
        max(0.0, float(duration_seconds))
    )
    if status_code < 400:
        HTTP_REQUESTS_SUCCESS_TOTAL.labels(method=method, route=route_template).inc()
    else:
        status_class = f"{status_code // 100}xx"
        HTTP_REQUESTS_FAILED_TOTAL.labels(
            method=method, route=route_template, status_class=status_class
        ).inc()


def record_inference_metric(
    *,
    model_name: str,
    model_version: str,
    duration_seconds: float,
    outcome: str,
    error_type: str | None = None,
) -> None:
    """Record model inference counters and latency histogram."""
    MODEL_INFERENCE_REQUESTS_TOTAL.labels(
        model_name=model_name, model_version=model_version, outcome=outcome
    ).inc()
    MODEL_INFERENCE_DURATION_SECONDS.labels(
        model_name=model_name, model_version=model_version
    ).observe(max(0.0, float(duration_seconds)))
    if error_type:
        MODEL_INFERENCE_ERRORS_TOTAL.labels(
            model_name=model_name, model_version=model_version, error_type=error_type
        ).inc()


def render_metrics() -> tuple[bytes, str]:
    """Refresh resource gauges and render Prometheus text exposition."""
    refresh_resource_gauges()
    return generate_latest(METRICS_REGISTRY), CONTENT_TYPE_LATEST
