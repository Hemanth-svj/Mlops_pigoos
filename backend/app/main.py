"""FastAPI application entry point for the Digital Farm Management Portal."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.core.config import settings
from backend.app.routers import (
    audit,
    auth,
    biosecurity,
    breeding,
    breeds,
    chatbot,
    dashboard,
    farrowing,
    health,
    pigs,
    predictions,
    purchases,
    reports,
    suppliers,
    vaccinations,
    vision,
)
from database.init_db import init_db
from mlops.monitoring.inference_logger import generate_request_id
from mlops.monitoring.model_health import refresh_all_model_availability_gauges
from mlops.monitoring.prometheus_metrics import (
    HTTP_REQUESTS_IN_PROGRESS,
    record_http_metric,
    refresh_resource_gauges,
    render_metrics,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure SQLAlchemy tables exist and refresh model health gauges on startup."""
    init_db()
    try:
        refresh_all_model_availability_gauges(verify_loadable=True)
        refresh_resource_gauges()
    except Exception:
        # Observability startup checks must never prevent the API from serving.
        pass
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Centralized Digital Farm Management Portal for Implementing Biosecurity "
        "in Pig & Poultry Farm (SK Swine Farm Architecture)."
    ),
    version="0.2.0-stage2",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    """Attach X-Request-ID and record low-cardinality Prometheus HTTP metrics."""
    request_id = generate_request_id()
    request.state.request_id = request_id
    start = time.perf_counter()
    HTTP_REQUESTS_IN_PROGRESS.inc()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    except Exception:
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error.", "request_id": request_id},
            headers={"X-Request-ID": request_id},
        )
    finally:
        elapsed = time.perf_counter() - start
        HTTP_REQUESTS_IN_PROGRESS.dec()
        route_obj = request.scope.get("route")
        route_template = getattr(route_obj, "path", None) or "unmatched"
        record_http_metric(
            method=request.method,
            route_template=route_template,
            status_code=status_code,
            duration_seconds=elapsed,
        )


# Register all Stage 1 & Stage 2 routers under /api/v1
api_prefix = settings.API_V1_PREFIX
app.include_router(health.system_router, prefix=api_prefix)
app.include_router(health.router, prefix=api_prefix)
app.include_router(auth.router, prefix=api_prefix)
app.include_router(pigs.router, prefix=api_prefix)
app.include_router(breeds.router, prefix=api_prefix)
app.include_router(breeding.router, prefix=api_prefix)
app.include_router(farrowing.router, prefix=api_prefix)
app.include_router(vaccinations.router, prefix=api_prefix)
app.include_router(purchases.router, prefix=api_prefix)
app.include_router(suppliers.router, prefix=api_prefix)
app.include_router(biosecurity.locations_router, prefix=api_prefix)
app.include_router(biosecurity.biosecurity_router, prefix=api_prefix)
app.include_router(dashboard.router, prefix=api_prefix)
app.include_router(reports.router, prefix=api_prefix)
app.include_router(chatbot.router, prefix=api_prefix)
app.include_router(predictions.router, prefix=api_prefix)
app.include_router(vision.router, prefix=api_prefix)
app.include_router(audit.router, prefix=api_prefix)


@app.get("/metrics", include_in_schema=False)
def prometheus_metrics() -> Response:
    """Expose Prometheus text-format metrics for local scraping."""
    payload, content_type = render_metrics()
    return Response(content=payload, media_type=content_type)


@app.get("/", tags=["Root"])
def read_root() -> dict[str, str]:
    """Basic root endpoint pointing to API health and Swagger/ReDoc documentation."""
    return {
        "application": settings.APP_NAME,
        "stage": "Stage 2 Authentication, RBAC & Core Operational APIs",
        "health_endpoint": f"{settings.API_V1_PREFIX}/health",
        "database_health_endpoint": f"{settings.API_V1_PREFIX}/health/database",
        "metrics_endpoint": "/metrics",
        "docs": "/docs",
        "redoc": "/redoc",
    }
