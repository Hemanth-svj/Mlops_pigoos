"""FastAPI Computer Vision endpoints for mobile RGB image & non-blocking video analysis."""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Literal, Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import settings
from backend.app.core.permissions import ALL_ROLES, ROLE_ADMIN, ROLE_FARM_MANAGER, require_roles
from backend.app.dependencies import get_db
from backend.app.schemas.common import MessageResponse
from backend.app.schemas.vision import VisionAnalysisResponse, VisionStatusResponse
from backend.app.services.audit_service import record_audit_log
from computer_vision.inference.analyzer import (
    analyze_image_file,
    analyze_video_file,
    get_cv_status,
)
from database.models import FarmLocation, PigMaster, User, VisionAnalysis
from mlops.monitoring.inference_logger import generate_request_id, log_inference_event
from mlops.monitoring.model_health import check_model_health
from mlops.monitoring.prometheus_metrics import record_inference_metric

router = APIRouter(prefix="/vision", tags=["Computer Vision & Behaviour Recognition"])

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
ALLOWED_VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


def _preview_path_for(annotated_path: str | None) -> Path | None:
    if not annotated_path:
        return None
    p = Path(annotated_path)
    if p.suffix.lower() in {".jpg", ".jpeg", ".png"}:
        return p if p.is_file() else None
    cand = p.with_name(f"{p.stem}_preview.jpg")
    return cand if cand.is_file() else None


def _serialize_vision(rec: VisionAnalysis) -> VisionAnalysisResponse:
    if rec.model_used == "processing":
        job_status = "processing"
    elif rec.model_used == "failed":
        job_status = "failed"
    else:
        job_status = "completed"

    ann_exists = bool(rec.annotated_output_path and Path(rec.annotated_output_path).is_file())
    prev_exists = _preview_path_for(rec.annotated_output_path) is not None

    return VisionAnalysisResponse(
        id=rec.id,
        location_id=rec.location_id,
        pig_id=rec.pig_id,
        uploaded_by_user_id=rec.uploaded_by_user_id,
        media_type=rec.media_type,
        original_filename=rec.original_filename,
        status=job_status,
        detected_pig_count=rec.detected_pig_count,
        behaviour_summary=rec.behaviour_summary,
        approx_weight_estimate_kg=rec.approx_weight_estimate_kg,
        model_used=rec.model_used,
        processing_time_ms=rec.processing_time_ms,
        warnings=rec.warnings,
        has_annotated_output=ann_exists,
        has_preview_image=prev_exists,
        created_at=rec.created_at,
    )


def _validate_optional_refs(db: Session, pig_id: int | None, location_id: int | None) -> None:
    if pig_id is not None:
        if db.query(PigMaster).filter(PigMaster.id == pig_id).first() is None:
            raise HTTPException(status_code=404, detail=f"Pig ID {pig_id} was not found.")
    if location_id is not None:
        if db.query(FarmLocation).filter(FarmLocation.id == location_id).first() is None:
            raise HTTPException(status_code=404, detail=f"Farm location {location_id} was not found.")


def _run_video_background_job(
    analysis_id: int,
    src_path: Path,
    ann_video_path: Path,
    preview_path: Path,
    conf_threshold: float | None,
    db_bind,
) -> None:
    """Process uploaded video safely in background worker without blocking FastAPI event loop."""
    WorkerSession = sessionmaker(autocommit=False, autoflush=False, bind=db_bind, class_=Session)
    with WorkerSession() as db:
        rec = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
        if rec is None:
            return
        try:
            res = analyze_video_file(
                src_path,
                ann_video_path,
                preview_path,
                conf_threshold=conf_threshold,
            )
            rec.detected_pig_count = res["detected_pig_count"]
            rec.behaviour_summary = res["behaviour_summary"]
            rec.approx_weight_estimate_kg = res["approx_weight_estimate_kg"]
            rec.model_used = res["model_used"]
            rec.processing_time_ms = res["processing_time_ms"]
            rec.warnings = res["warnings"]
            rec.annotated_output_path = str(ann_video_path)
        except Exception as exc:
            rec.model_used = "failed"
            rec.warnings = [f"Video analysis failed: {exc}"]
        db.commit()


@router.get("/status", response_model=VisionStatusResponse)
def vision_system_status(
    _current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> VisionStatusResponse:
    st = get_cv_status()
    return VisionStatusResponse(
        **st,
        max_image_size_mb=settings.MAX_IMAGE_SIZE_MB,
        max_video_size_mb=settings.MAX_VIDEO_SIZE_MB,
    )


@router.get("/analyses", response_model=list[VisionAnalysisResponse])
def list_vision_analyses(
    media_type: Optional[Literal["image", "video"]] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> list[VisionAnalysisResponse]:
    q = db.query(VisionAnalysis)
    if media_type:
        q = q.filter(VisionAnalysis.media_type == media_type)
    rows = q.order_by(VisionAnalysis.created_at.desc(), VisionAnalysis.id.desc()).limit(limit).all()
    return [_serialize_vision(r) for r in rows]


@router.get("/analyses/{analysis_id}", response_model=VisionAnalysisResponse)
def get_vision_analysis(
    analysis_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> VisionAnalysisResponse:
    rec = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
    if rec is None:
        raise HTTPException(status_code=404, detail="Vision analysis record not found.")
    return _serialize_vision(rec)


@router.post("/analyze-image", response_model=VisionAnalysisResponse, status_code=status.HTTP_201_CREATED)
async def upload_and_analyze_image(
    request: Request,
    file: UploadFile = File(...),
    pig_id: Optional[int] = Form(default=None),
    location_id: Optional[int] = Form(default=None),
    confidence_threshold: Optional[float] = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> VisionAnalysisResponse:
    t0 = time.perf_counter()
    req_id = getattr(request.state, "request_id", None) or generate_request_id()
    _validate_optional_refs(db, pig_id, location_id)
    det_health = check_model_health("pig_detector_xgb", verify_loadable=False)
    beh_health = check_model_health("pig_behavior_xgb", verify_loadable=False)
    cv_st = get_cv_status()
    if (
        not det_health["available"]
        or not beh_health["available"]
        or not cv_st["detector_loaded"]
        or not cv_st["behavior_loaded"]
    ):
        err_type = det_health.get("error_type") or beh_health.get("error_type") or "ModelUnavailable"
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        for mk, mv, mst in (
            ("pig_detector_xgb", det_health["model_version"], det_health["status"]),
            ("pig_behavior_xgb", beh_health["model_version"], beh_health["status"]),
        ):
            record_inference_metric(
                model_name=mk,
                model_version=mv,
                duration_seconds=elapsed_ms / 1000.0,
                outcome="unavailable",
                error_type=err_type,
            )
            log_inference_event(
                request_id=req_id,
                endpoint="/api/v1/vision/analyze-image",
                model_name=mk,
                model_version=mv,
                model_status=mst,
                inference_latency_ms=elapsed_ms,
                http_status_code=503,
                success=False,
                error_type=err_type,
            )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Computer Vision model weights are unavailable or failed integrity verification.",
        )

    if confidence_threshold is not None and not (0.20 <= confidence_threshold <= 0.99):
        raise HTTPException(status_code=422, detail="confidence_threshold must be between 0.20 and 0.99.")

    orig_name = Path(file.filename or "upload.jpg").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported image extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTS))}.",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=422, detail="Uploaded image file is empty.")
    max_bytes = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Image exceeds {settings.MAX_IMAGE_SIZE_MB} MB limit.",
        )

    uid = uuid.uuid4().hex
    img_dir = Path(settings.UPLOAD_DIR) / "images"
    proc_dir = Path(settings.UPLOAD_DIR) / "processed"
    img_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)

    stored_path = img_dir / f"{uid}{ext}"
    ann_path = proc_dir / f"annotated_{uid}.jpg"
    stored_path.write_bytes(raw_bytes)

    try:
        result = await run_in_threadpool(
            analyze_image_file,
            stored_path,
            ann_path,
            conf_threshold=confidence_threshold,
        )
    except ValueError as exc:
        stored_path.unlink(missing_ok=True)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        for mk, mv in (
            ("pig_detector_xgb", det_health["model_version"]),
            ("pig_behavior_xgb", beh_health["model_version"]),
        ):
            record_inference_metric(
                model_name=mk,
                model_version=mv,
                duration_seconds=elapsed_ms / 1000.0,
                outcome="error",
                error_type="ValidationError",
            )
            log_inference_event(
                request_id=req_id,
                endpoint="/api/v1/vision/analyze-image",
                model_name=mk,
                model_version=mv,
                model_status="available",
                inference_latency_ms=elapsed_ms,
                http_status_code=422,
                success=False,
                error_type="ValidationError",
            )
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        for mk, mv in (
            ("pig_detector_xgb", det_health["model_version"]),
            ("pig_behavior_xgb", beh_health["model_version"]),
        ):
            record_inference_metric(
                model_name=mk,
                model_version=mv,
                duration_seconds=elapsed_ms / 1000.0,
                outcome="error",
                error_type="InferenceError",
            )
            log_inference_event(
                request_id=req_id,
                endpoint="/api/v1/vision/analyze-image",
                model_name=mk,
                model_version=mv,
                model_status="available",
                inference_latency_ms=elapsed_ms,
                http_status_code=500,
                success=False,
                error_type="InferenceError",
            )
        raise HTTPException(status_code=500, detail="Image analysis error.") from None

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    for mk, mv in (
        ("pig_detector_xgb", det_health["model_version"]),
        ("pig_behavior_xgb", beh_health["model_version"]),
    ):
        record_inference_metric(
            model_name=mk,
            model_version=mv,
            duration_seconds=elapsed_ms / 1000.0,
            outcome="success",
        )
        log_inference_event(
            request_id=req_id,
            endpoint="/api/v1/vision/analyze-image",
            model_name=mk,
            model_version=mv,
            model_status="available",
            inference_latency_ms=elapsed_ms,
            http_status_code=201,
            success=True,
        )

    rec = VisionAnalysis(
        location_id=location_id,
        pig_id=pig_id,
        uploaded_by_user_id=current_user.id,
        media_type="image",
        original_filename=orig_name[:255],
        stored_path=str(stored_path),
        annotated_output_path=str(ann_path),
        detected_pig_count=result["detected_pig_count"],
        behaviour_summary={
            **result["behaviour_summary"],
            "detections": result["detections"],
            "original_dimensions": result["original_dimensions"],
            "processed_dimensions": result["processed_dimensions"],
        },
        approx_weight_estimate_kg=result["approx_weight_estimate_kg"],
        model_used=result["model_used"],
        processing_time_ms=result["processing_time_ms"],
        warnings=result["warnings"],
    )
    db.add(rec)
    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="vision_analyze_image",
        entity_type="vision_analyses",
        entity_id=rec.id,
        details={"filename": rec.original_filename, "pig_count": rec.detected_pig_count},
    )
    db.commit()
    db.refresh(rec)
    return _serialize_vision(rec)


@router.post("/analyze-video", response_model=VisionAnalysisResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_and_analyze_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    pig_id: Optional[int] = Form(default=None),
    location_id: Optional[int] = Form(default=None),
    confidence_threshold: Optional[float] = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> VisionAnalysisResponse:
    _validate_optional_refs(db, pig_id, location_id)
    cv_st = get_cv_status()
    if not cv_st["detector_loaded"] or not cv_st["behavior_loaded"]:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Computer Vision model weights are not available yet. Run training scripts first.",
        )

    if confidence_threshold is not None and not (0.20 <= confidence_threshold <= 0.99):
        raise HTTPException(status_code=422, detail="confidence_threshold must be between 0.20 and 0.99.")

    orig_name = Path(file.filename or "upload.mp4").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported video extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_VIDEO_EXTS))}.",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=422, detail="Uploaded video file is empty.")
    max_bytes = settings.MAX_VIDEO_SIZE_MB * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Video exceeds {settings.MAX_VIDEO_SIZE_MB} MB limit.",
        )

    uid = uuid.uuid4().hex
    vid_dir = Path(settings.UPLOAD_DIR) / "videos"
    proc_dir = Path(settings.UPLOAD_DIR) / "processed"
    vid_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)

    stored_path = vid_dir / f"{uid}{ext}"
    ann_video_path = proc_dir / f"annotated_{uid}.mp4"
    preview_path = proc_dir / f"annotated_{uid}_preview.jpg"
    stored_path.write_bytes(raw_bytes)

    rec = VisionAnalysis(
        location_id=location_id,
        pig_id=pig_id,
        uploaded_by_user_id=current_user.id,
        media_type="video",
        original_filename=orig_name[:255],
        stored_path=str(stored_path),
        annotated_output_path=None,
        detected_pig_count=None,
        behaviour_summary=None,
        approx_weight_estimate_kg=None,
        model_used="processing",
        processing_time_ms=None,
        warnings=["Video analysis queued cleanly in background worker."],
    )
    db.add(rec)
    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="vision_queue_video",
        entity_type="vision_analyses",
        entity_id=rec.id,
        details={"filename": rec.original_filename},
    )
    db.commit()
    db.refresh(rec)

    background_tasks.add_task(
        _run_video_background_job,
        rec.id,
        stored_path,
        ann_video_path,
        preview_path,
        confidence_threshold,
        db.get_bind(),
    )
    return _serialize_vision(rec)


@router.get("/media/{analysis_id}/{kind}")
def get_vision_media_file(
    analysis_id: int,
    kind: Literal["original", "annotated", "preview"],
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*ALL_ROLES)),
):
    rec = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
    if rec is None:
        raise HTTPException(status_code=404, detail="Vision analysis record not found.")

    if kind == "original":
        target = Path(rec.stored_path)
    elif kind == "annotated":
        if not rec.annotated_output_path:
            raise HTTPException(status_code=404, detail="Annotated media is not ready or unavailable.")
        target = Path(rec.annotated_output_path)
    else:
        prev = _preview_path_for(rec.annotated_output_path)
        if prev is None:
            raise HTTPException(status_code=404, detail="Annotated preview frame not found.")
        target = prev

    if not target.is_file():
        raise HTTPException(status_code=404, detail="Requested media file was not found on disk.")

    return FileResponse(path=str(target), filename=target.name)


@router.delete("/analyses/{analysis_id}", response_model=MessageResponse)
def delete_vision_analysis(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> MessageResponse:
    rec = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
    if rec is None:
        raise HTTPException(status_code=404, detail="Vision analysis record not found.")

    if current_user.role not in (ROLE_ADMIN, ROLE_FARM_MANAGER) and rec.uploaded_by_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to delete another user's analysis.")

    for raw_p in [rec.stored_path, rec.annotated_output_path]:
        if raw_p:
            p = Path(raw_p)
            p.unlink(missing_ok=True)
            prev = p.with_name(f"{p.stem}_preview.jpg")
            prev.unlink(missing_ok=True)

    db.delete(rec)
    db.commit()
    return MessageResponse(message=f"Vision analysis #{analysis_id} deleted.")
