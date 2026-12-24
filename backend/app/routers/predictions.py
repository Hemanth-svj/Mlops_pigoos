"""FastAPI AI/ML Prediction Centre routes."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi import Query
from sqlalchemy.orm import Session

from ai_engine.models.predictors import (
    analyze_sequential_breeding,
    get_ml_overview,
    predict_breeding_success,
    predict_farrowing_date,
    predict_hotpig_heat_stress,
    predict_litter_size,
)
from backend.app.core.permissions import (
    ROLE_ADMIN,
    ROLE_FARM_MANAGER,
    ROLE_VETERINARIAN,
    require_roles,
)
from backend.app.dependencies import get_db
from backend.app.schemas.predictions import (
    FarrowingDatePredictionRequest,
    HeatStressBehaviorRequest,
    PredictionHistoryItem,
    ReproductivePredictionRequest,
    SequentialAnalysisRequest,
)
from database.models import AIPrediction, User
from mlops.monitoring.inference_logger import generate_request_id, log_inference_event
from mlops.monitoring.model_health import check_model_health
from mlops.monitoring.prometheus_metrics import record_inference_metric

router = APIRouter(prefix="/predictions", tags=["AI/ML Prediction Centre"])

PREDICTION_ROLES = (ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", None) or generate_request_id()


def _observe_prediction(
    *,
    request: Request,
    endpoint: str,
    model_name: str,
    model_version: str,
    model_status: str,
    latency_ms: float,
    http_status_code: int,
    success: bool,
    error_type: str | None = None,
) -> None:
    outcome = "success" if success else ("unavailable" if "unavailable" in model_status else "error")
    record_inference_metric(
        model_name=model_name,
        model_version=model_version,
        duration_seconds=latency_ms / 1000.0,
        outcome=outcome,
        error_type=error_type,
    )
    log_inference_event(
        request_id=_request_id(request),
        endpoint=endpoint,
        model_name=model_name,
        model_version=model_version,
        model_status=model_status,
        inference_latency_ms=latency_ms,
        http_status_code=http_status_code,
        success=success,
        error_type=error_type,
    )


@router.get("/overview")
def predictions_overview(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*PREDICTION_ROLES)),
) -> dict:
    """Return real ML readiness audit, evaluation metrics, model availability, and recent predictions."""
    return get_ml_overview(db)


@router.get("/history", response_model=list[PredictionHistoryItem])
def list_prediction_history(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*PREDICTION_ROLES)),
) -> list[AIPrediction]:
    return (
        db.query(AIPrediction)
        .order_by(AIPrediction.created_at.desc(), AIPrediction.id.desc())
        .limit(limit)
        .all()
    )


@router.post("/breeding-success")
def forecast_breeding_success(
    request: Request,
    payload: ReproductivePredictionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*PREDICTION_ROLES)),
) -> dict:
    t0 = time.perf_counter()
    try:
        res = predict_breeding_success(
            db,
            sow_id=payload.sow_id,
            boar_id=payload.boar_id,
            breed_id=payload.breed_id,
            cycle_number=payload.cycle_number,
            mating_type=payload.mating_type,
            mating_date=payload.mating_date,
            user_id=current_user.id,
        )
        m_status = str(res.get("status", "unknown"))
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/breeding-success",
            model_name="breeding_success_xgb",
            model_version="xgb-conception-v1" if m_status == "predicted" else "gated",
            model_status=m_status,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=200,
            success=m_status == "predicted",
            error_type=None if m_status == "predicted" else "ModelUnavailable",
        )
        return res
    except HTTPException as exc:
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/breeding-success",
            model_name="breeding_success_xgb",
            model_version="gated",
            model_status="error",
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=exc.status_code,
            success=False,
            error_type=f"HTTP_{exc.status_code}",
        )
        raise


@router.post("/litter-size")
def forecast_litter_size(
    request: Request,
    payload: ReproductivePredictionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*PREDICTION_ROLES)),
) -> dict:
    t0 = time.perf_counter()
    try:
        res = predict_litter_size(
            db,
            sow_id=payload.sow_id,
            boar_id=payload.boar_id,
            breed_id=payload.breed_id,
            cycle_number=payload.cycle_number,
            mating_type=payload.mating_type,
            mating_date=payload.mating_date,
            user_id=current_user.id,
        )
        m_status = str(res.get("status", "unknown"))
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/litter-size",
            model_name="litter_size_xgb",
            model_version="xgb-litter-v1" if m_status == "predicted" else "gated",
            model_status=m_status,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=200,
            success=m_status == "predicted",
            error_type=None if m_status == "predicted" else "ModelUnavailable",
        )
        return res
    except HTTPException as exc:
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/litter-size",
            model_name="litter_size_xgb",
            model_version="gated",
            model_status="error",
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=exc.status_code,
            success=False,
            error_type=f"HTTP_{exc.status_code}",
        )
        raise


@router.post("/farrowing-date")
def forecast_farrowing_date(
    request: Request,
    payload: FarrowingDatePredictionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*PREDICTION_ROLES)),
) -> dict:
    t0 = time.perf_counter()
    try:
        res = predict_farrowing_date(
            db,
            mating_date=payload.mating_date,
            breed_id=payload.breed_id,
            sow_id=payload.sow_id,
            breeding_record_id=payload.breeding_record_id,
            cycle_number=payload.cycle_number,
            mating_type=payload.mating_type,
            user_id=current_user.id,
        )
        m_status = str(res.get("status", "unknown"))
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/farrowing-date",
            model_name="farrowing_date_xgb",
            model_version="xgb-gestation-v1" if m_status == "predicted" else "gestation-baseline-114d",
            model_status=m_status,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=200,
            success=True,
        )
        return res
    except HTTPException as exc:
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/farrowing-date",
            model_name="farrowing_date_xgb",
            model_version="gestation-baseline-114d",
            model_status="error",
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=exc.status_code,
            success=False,
            error_type=f"HTTP_{exc.status_code}",
        )
        raise


@router.post("/sequential-analysis")
def forecast_sequential_breeding(
    request: Request,
    payload: SequentialAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*PREDICTION_ROLES)),
) -> dict:
    t0 = time.perf_counter()
    try:
        res = analyze_sequential_breeding(
            db,
            sow_id=payload.sow_id,
            user_id=current_user.id,
        )
        m_status = str(res.get("status", "unknown"))
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/sequential-analysis",
            model_name="sequential_breeding_lstm",
            model_version="gated",
            model_status=m_status,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=200,
            success=False,
            error_type="ModelUnavailable",
        )
        return res
    except HTTPException as exc:
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/sequential-analysis",
            model_name="sequential_breeding_lstm",
            model_version="gated",
            model_status="error",
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=exc.status_code,
            success=False,
            error_type=f"HTTP_{exc.status_code}",
        )
        raise


@router.post("/heat-stress-risk")
def forecast_heat_stress_behaviour(
    request: Request,
    payload: HeatStressBehaviorRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*PREDICTION_ROLES)),
) -> dict:
    t0 = time.perf_counter()
    health = check_model_health("hotpig_heat_stress", verify_loadable=False)
    model_version = health.get("model_version", "hotpig-xgb-v1")
    if not health["available"]:
        err_type = health.get("error_type") or "ModelUnavailable"
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/heat-stress-risk",
            model_name="hotpig_heat_stress",
            model_version=model_version,
            model_status=health["status"],
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            success=False,
            error_type=err_type,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="HotPig Heat-Stress model is unavailable or failed integrity verification.",
        )

    features = payload.model_dump(exclude={"pig_id"})
    try:
        res = predict_hotpig_heat_stress(
            db,
            features=features,
            pig_id=payload.pig_id,
            user_id=current_user.id,
        )
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/heat-stress-risk",
            model_name="hotpig_heat_stress",
            model_version=str(res.get("model_version", model_version)),
            model_status="available",
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=200,
            success=True,
        )
        return res
    except HTTPException as exc:
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/heat-stress-risk",
            model_name="hotpig_heat_stress",
            model_version=model_version,
            model_status="error",
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=exc.status_code,
            success=False,
            error_type=f"HTTP_{exc.status_code}",
        )
        raise
    except Exception:
        _observe_prediction(
            request=request,
            endpoint="/api/v1/predictions/heat-stress-risk",
            model_name="hotpig_heat_stress",
            model_version=model_version,
            model_status="error",
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status_code=500,
            success=False,
            error_type="InferenceError",
        )
        raise HTTPException(
            status_code=500,
            detail="Heat-stress inference failed.",
        ) from None
