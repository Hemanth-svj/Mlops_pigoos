"""Safe local CPU and memory monitoring for the backend process."""

from __future__ import annotations

from typing import Any

try:
    import psutil  # type: ignore

    _PROCESS: Any | None = psutil.Process()
    # Prime cpu_percent once so subsequent non-blocking calls return meaningful deltas.
    _PROCESS.cpu_percent(interval=None)
except Exception:
    psutil = None  # type: ignore
    _PROCESS = None


def get_process_resources() -> dict[str, float | None]:
    """Return current process CPU% and RSS memory in MB, failing gracefully."""
    if _PROCESS is None:
        return {"cpu_percent": None, "memory_mb": None}
    cpu_pct: float | None = None
    mem_mb: float | None = None
    try:
        cpu_pct = round(float(_PROCESS.cpu_percent(interval=None)), 2)
    except Exception:
        cpu_pct = None
    try:
        mem_mb = round(float(_PROCESS.memory_info().rss) / (1024 * 1024), 2)
    except Exception:
        mem_mb = None
    return {"cpu_percent": cpu_pct, "memory_mb": mem_mb}
