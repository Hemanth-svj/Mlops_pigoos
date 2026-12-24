"""System health checks (Stage 1) and Health, Treatment & Quarantine APIs (Stage 2 & 6)."""

from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, inspect, or_, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.permissions import (
    ALL_ROLES,
    ROLE_ADMIN,
    ROLE_FARM_MANAGER,
    ROLE_STAFF,
    ROLE_VETERINARIAN,
    get_optional_current_user,
    require_roles,
)
from backend.app.dependencies import get_db
from backend.app.schemas.common import MessageResponse, PaginatedResponse
from backend.app.schemas.health_record import (
    HealthSummaryResponse,
    HealthTreatmentCreate,
    HealthTreatmentResponse,
    HealthTreatmentUpdate,
    QuarantinedPigItem,
    QuarantineReleaseRequest,
)
from backend.app.services.audit_service import record_audit_log
from database.models import (
    BiosecurityEvent,
    FarmLocation,
    HealthTreatmentRecord,
    PigMaster,
    PigWeightLog,
    User,
)

router = APIRouter(prefix="/health", tags=["Health & Treatment"])
system_router = APIRouter(prefix="/system", tags=["System Health"])


def _system_health_payload() -> dict:
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "api_prefix": settings.API_V1_PREFIX,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


def _serialize_health(record: HealthTreatmentRecord) -> HealthTreatmentResponse:
    item = HealthTreatmentResponse.model_validate(record)
    if record.pig:
        item.pig_code = record.pig.pig_code
        item.pig_name = record.pig.name_or_tag
        item.pig_health_status = record.pig.health_status
    return item


def _query_health_records(
    db: Session,
    *,
    pig_id: int | None,
    search: str | None = None,
    event_type: str | None,
    outcome_status: str | None,
    severity: str | None = None,
    health_status: str | None = None,
    related_health_record_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort_by: str = "record_date",
    sort_order: str = "desc",
    page: int,
    page_size: int,
) -> PaginatedResponse[HealthTreatmentResponse]:
    query = db.query(HealthTreatmentRecord).join(
        PigMaster, HealthTreatmentRecord.pig_id == PigMaster.id
    )
    if pig_id is not None:
        query = query.filter(HealthTreatmentRecord.pig_id == pig_id)
    if related_health_record_id is not None:
        query = query.filter(
            HealthTreatmentRecord.related_health_record_id == related_health_record_id
        )
    if event_type:
        query = query.filter(HealthTreatmentRecord.event_type == event_type)
    if outcome_status:
        query = query.filter(HealthTreatmentRecord.outcome_status == outcome_status)
    if severity:
        query = query.filter(HealthTreatmentRecord.severity == severity)
    if health_status:
        query = query.filter(
            or_(
                HealthTreatmentRecord.health_status_recorded == health_status,
                PigMaster.health_status == health_status,
            )
        )
    if date_from:
        query = query.filter(HealthTreatmentRecord.record_date >= date_from)
    if date_to:
        query = query.filter(HealthTreatmentRecord.record_date <= date_to)
    if search:
        raw = search.strip()
        term = f"%{raw}%"
        conditions = [
            PigMaster.pig_code.ilike(term),
            PigMaster.name_or_tag.ilike(term),
            HealthTreatmentRecord.symptoms.ilike(term),
            HealthTreatmentRecord.suspected_condition.ilike(term),
            HealthTreatmentRecord.diagnosis.ilike(term),
            HealthTreatmentRecord.medication_name.ilike(term),
            HealthTreatmentRecord.treatment_given.ilike(term),
            HealthTreatmentRecord.veterinarian_name.ilike(term),
            HealthTreatmentRecord.recorded_by.ilike(term),
        ]
        if raw.isdigit():
            conditions.append(HealthTreatmentRecord.id == int(raw))
        query = query.filter(or_(*conditions))

    sort_map = {
        "id": HealthTreatmentRecord.id,
        "record_date": HealthTreatmentRecord.record_date,
        "event_type": HealthTreatmentRecord.event_type,
        "outcome_status": HealthTreatmentRecord.outcome_status,
    }
    order_col = sort_map.get(sort_by, HealthTreatmentRecord.record_date)
    order_expr = asc(order_col) if sort_order == "asc" else desc(order_col)

    total = query.count()
    items = (
        query.order_by(order_expr, HealthTreatmentRecord.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=[_serialize_health(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@system_router.get("/health", summary="Verify backend service health")
def check_system_health() -> dict:
    """Dedicated unauthenticated backend service health endpoint."""
    return _system_health_payload()


@router.get(
    "/database",
    tags=["Health"],
    summary="Verify database connectivity and schema (Stage 1)",
)
def check_database_health(db: Session = Depends(get_db)) -> dict:
    """Execute a live query and inspect registered database tables."""
    try:
        db.execute(text("SELECT 1"))
        bind = db.get_bind()
        inspector = inspect(bind)
        all_tables = sorted(inspector.get_table_names())
        domain_tables = [t for t in all_tables if t != "alembic_version"]
        return {
            "status": "ok",
            "database_connected": True,
            "dialect": bind.dialect.name,
            "table_count": len(domain_tables),
            "migrations_table_present": "alembic_version" in all_tables,
            "tables": domain_tables,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        }
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connectivity check failed: {exc.__class__.__name__}",
        ) from exc


@router.get(
    "/summary",
    response_model=HealthSummaryResponse,
    summary="Get real database health and active treatment summary KPIs",
)
def get_health_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> HealthSummaryResponse:
    active_pigs_q = db.query(PigMaster).filter(PigMaster.is_active.is_(True))
    total_active_pigs = active_pigs_q.count()
    healthy_pigs = active_pigs_q.filter(PigMaster.health_status == "healthy").count()
    sick_pigs = active_pigs_q.filter(PigMaster.health_status == "sick").count()
    under_observation_pigs = active_pigs_q.filter(
        PigMaster.health_status == "under_observation"
    ).count()
    under_treatment_pigs = active_pigs_q.filter(
        PigMaster.health_status == "under_treatment"
    ).count()
    quarantined_pigs = active_pigs_q.filter(PigMaster.health_status == "quarantined").count()

    total_health_records = db.query(HealthTreatmentRecord).count()
    active_treatment_cases = (
        db.query(HealthTreatmentRecord)
        .filter(
            HealthTreatmentRecord.event_type == "treatment",
            HealthTreatmentRecord.outcome_status.in_(["ongoing", "isolated", "chronic"]),
        )
        .count()
    )
    recent_rows = (
        db.query(HealthTreatmentRecord)
        .order_by(HealthTreatmentRecord.record_date.desc(), HealthTreatmentRecord.id.desc())
        .limit(6)
        .all()
    )
    return HealthSummaryResponse(
        healthy_pigs=healthy_pigs,
        sick_pigs=sick_pigs,
        under_observation_pigs=under_observation_pigs,
        under_treatment_pigs=under_treatment_pigs,
        quarantined_pigs=quarantined_pigs,
        total_active_pigs=total_active_pigs,
        total_health_records=total_health_records,
        active_treatment_cases=active_treatment_cases,
        recent_records=[_serialize_health(r) for r in recent_rows],
    )


@router.get(
    "/quarantined",
    response_model=list[QuarantinedPigItem],
    summary="List currently quarantined pigs with quarantine record details",
)
def list_quarantined_pigs(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> list[QuarantinedPigItem]:
    pigs = (
        db.query(PigMaster)
        .filter(PigMaster.is_active.is_(True), PigMaster.health_status == "quarantined")
        .order_by(PigMaster.updated_at.desc(), PigMaster.id.desc())
        .all()
    )
    results: list[QuarantinedPigItem] = []
    for pig in pigs:
        latest_q = (
            db.query(HealthTreatmentRecord)
            .filter(
                HealthTreatmentRecord.pig_id == pig.id,
                or_(
                    HealthTreatmentRecord.event_type == "quarantine",
                    HealthTreatmentRecord.outcome_status == "isolated",
                    HealthTreatmentRecord.health_status_recorded == "quarantined",
                ),
            )
            .order_by(HealthTreatmentRecord.record_date.desc(), HealthTreatmentRecord.id.desc())
            .first()
        )
        results.append(
            QuarantinedPigItem(
                pig_id=pig.id,
                pig_code=pig.pig_code,
                pig_name=pig.name_or_tag,
                location_id=pig.current_location_id,
                location_name=pig.current_location.name if pig.current_location else None,
                health_record_id=latest_q.id if latest_q else None,
                quarantine_start_date=latest_q.record_date if latest_q else None,
                quarantine_reason=(
                    (latest_q.quarantine_reason or latest_q.symptoms or latest_q.notes)
                    if latest_q
                    else None
                ),
                quarantine_release_date=latest_q.quarantine_release_date if latest_q else None,
                veterinarian_name=latest_q.veterinarian_name if latest_q else None,
                symptoms=latest_q.symptoms if latest_q else None,
            )
        )
    return results


@router.patch(
    "/quarantine/{pig_id}/release",
    response_model=MessageResponse,
    summary="Explicitly release a quarantined pig after clinical review",
)
def release_pig_quarantine(
    pig_id: int,
    payload: QuarantineReleaseRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_VETERINARIAN)),
) -> MessageResponse:
    pig = db.query(PigMaster).filter(PigMaster.id == pig_id).first()
    if not pig:
        raise HTTPException(status_code=404, detail="Pig not found.")
    if pig.health_status != "quarantined":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Pig '{pig.pig_code}' is not currently quarantined.",
        )

    open_q_records = (
        db.query(HealthTreatmentRecord)
        .filter(
            HealthTreatmentRecord.pig_id == pig.id,
            HealthTreatmentRecord.quarantine_release_date.is_(None),
            or_(
                HealthTreatmentRecord.event_type == "quarantine",
                HealthTreatmentRecord.outcome_status == "isolated",
                HealthTreatmentRecord.health_status_recorded == "quarantined",
            ),
        )
        .all()
    )
    for rec in open_q_records:
        if payload.release_date < rec.record_date:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"release_date cannot be earlier than quarantine start date ({rec.record_date})."
                ),
            )
        rec.quarantine_release_date = payload.release_date
        if rec.outcome_status == "isolated":
            rec.outcome_status = (
                "recovered" if payload.new_health_status == "healthy" else "ongoing"
            )
        if payload.notes:
            rec.notes = f"{rec.notes}\nRelease note: {payload.notes}".strip() if rec.notes else f"Release note: {payload.notes}"

    open_bio_events = (
        db.query(BiosecurityEvent)
        .filter(
            BiosecurityEvent.pig_id == pig.id,
            BiosecurityEvent.event_category == "quarantine_action",
            BiosecurityEvent.resolved.is_(False),
        )
        .all()
    )
    for ev in open_bio_events:
        ev.resolved = True
        ev.corrective_action = (
            payload.notes
            or f"Released from quarantine on {payload.release_date.isoformat()} by {current_user.full_name}"
        )

    previous_status = pig.health_status
    pig.health_status = payload.new_health_status

    record_audit_log(
        db,
        user_id=current_user.id,
        action="release_quarantine",
        entity_type="pig_master",
        entity_id=pig.id,
        details={
            "previous_health_status": previous_status,
            "new_health_status": payload.new_health_status,
            "release_date": payload.release_date,
            "notes": payload.notes,
        },
    )
    db.commit()
    return MessageResponse(
        message=f"Quarantine released for {pig.pig_code}; status updated to '{payload.new_health_status}'."
    )


@router.get(
    "/records",
    response_model=PaginatedResponse[HealthTreatmentResponse],
    summary="List health and treatment records (authenticated)",
)
def list_health_records_explicit(
    pig_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    outcome_status: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    health_status: str | None = Query(default=None),
    related_health_record_id: int | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    sort_by: str = Query(
        default="record_date",
        pattern="^(id|record_date|event_type|outcome_status)$",
    ),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> PaginatedResponse[HealthTreatmentResponse]:
    return _query_health_records(
        db,
        pig_id=pig_id,
        search=search,
        event_type=event_type,
        outcome_status=outcome_status,
        severity=severity,
        health_status=health_status,
        related_health_record_id=related_health_record_id,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "",
    summary="Stage 1 backend health check (unauthenticated) or Health & Treatment list (authenticated)",
)
def health_root(
    pig_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    outcome_status: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    health_status: str | None = Query(default=None),
    related_health_record_id: int | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    sort_by: str = Query(
        default="record_date",
        pattern="^(id|record_date|event_type|outcome_status)$",
    ),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
):
    """Preserve Stage 1 unauthenticated /api/v1/health status check while serving
    Health & Treatment records when called with an authenticated Bearer token.
    """
    has_filters = any(
        v is not None
        for v in (
            pig_id,
            search,
            event_type,
            outcome_status,
            severity,
            health_status,
            related_health_record_id,
            date_from,
            date_to,
        )
    )
    if current_user is None:
        if has_filters:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication is required to query health records.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return _system_health_payload()

    return _query_health_records(
        db,
        pig_id=pig_id,
        search=search,
        event_type=event_type,
        outcome_status=outcome_status,
        severity=severity,
        health_status=health_status,
        related_health_record_id=related_health_record_id,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


def _apply_pig_health_sync(
    db: Session,
    *,
    pig: PigMaster,
    current_user: User,
    event_type: str,
    outcome_status: str,
    quarantine_applied: bool,
    health_status_recorded: str | None,
    location_id: int | None,
    symptoms: str | None,
    quarantine_reason: str | None,
    notes: str | None,
) -> None:
    previous_status = pig.health_status
    if (
        quarantine_applied
        or event_type == "quarantine"
        or outcome_status == "isolated"
        or health_status_recorded == "quarantined"
    ):
        pig.health_status = "quarantined"
        db.add(
            BiosecurityEvent(
                location_id=location_id or pig.current_location_id,
                pig_id=pig.id,
                logged_by_user_id=current_user.id,
                event_category="quarantine_action",
                severity="high",
                compliance_passed=True,
                description=(
                    f"Quarantine applied via health record: "
                    f"{quarantine_reason or symptoms or notes or 'Clinical isolation'}"
                ),
                resolved=False,
            )
        )
    elif outcome_status == "deceased" or health_status_recorded == "deceased":
        pig.health_status = "deceased"
        pig.is_active = False
    elif outcome_status == "recovered":
        pig.health_status = "healthy"
    elif health_status_recorded is not None:
        pig.health_status = health_status_recorded
    elif event_type == "treatment" and outcome_status in ("ongoing", "chronic"):
        if pig.health_status != "quarantined":
            pig.health_status = "under_treatment"

    if pig.health_status != previous_status:
        record_audit_log(
            db,
            user_id=current_user.id,
            action="health_status_change",
            entity_type="pig_master",
            entity_id=pig.id,
            details={
                "previous_health_status": previous_status,
                "new_health_status": pig.health_status,
                "trigger_event_type": event_type,
            },
        )


@router.post(
    "",
    response_model=HealthTreatmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a clinical observation, treatment, or quarantine record",
)
def create_health_record(
    payload: HealthTreatmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(ROLE_ADMIN, ROLE_VETERINARIAN, ROLE_FARM_MANAGER, ROLE_STAFF)
    ),
) -> HealthTreatmentResponse:
    if current_user.role == ROLE_STAFF:
        if payload.event_type not in ("clinical_observation", "weight_check"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff may only log daily clinical_observation or weight_check entries.",
            )
        if (
            payload.treatment_given
            or payload.medication_name
            or payload.dosage
            or payload.diagnosis
            or payload.quarantine_applied
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only veterinarians or administrators may record medical treatments, diagnosis, or quarantine.",
            )
    elif current_user.role == ROLE_FARM_MANAGER:
        if payload.event_type == "treatment" or (
            payload.treatment_given or payload.medication_name or payload.dosage or payload.diagnosis
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only veterinarians or administrators may record veterinary diagnoses or treatments.",
            )

    pig = db.query(PigMaster).filter(PigMaster.id == payload.pig_id).first()
    if not pig:
        raise HTTPException(status_code=404, detail="Referenced pig not found.")
    if payload.location_id is not None and not (
        db.query(FarmLocation).filter(FarmLocation.id == payload.location_id).first()
    ):
        raise HTTPException(status_code=404, detail="Referenced farm location not found.")

    if payload.related_health_record_id is not None:
        parent_rec = (
            db.query(HealthTreatmentRecord)
            .filter(HealthTreatmentRecord.id == payload.related_health_record_id)
            .first()
        )
        if not parent_rec:
            raise HTTPException(status_code=404, detail="Related health record not found.")
        if parent_rec.pig_id != payload.pig_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Related health record does not belong to the selected pig.",
            )

    record = HealthTreatmentRecord(
        pig_id=payload.pig_id,
        location_id=payload.location_id,
        recorded_by_user_id=current_user.id,
        related_health_record_id=payload.related_health_record_id,
        record_date=payload.record_date,
        event_type=payload.event_type,
        symptoms=payload.symptoms,
        suspected_condition=payload.suspected_condition,
        diagnosis=payload.diagnosis,
        severity=payload.severity,
        health_status_recorded=payload.health_status_recorded,
        treatment_given=payload.treatment_given,
        medication_name=payload.medication_name,
        dosage=payload.dosage,
        withdrawal_days=payload.withdrawal_days,
        treatment_end_date=payload.treatment_end_date,
        observed_weight_kg=payload.observed_weight_kg,
        body_temperature_c=payload.body_temperature_c,
        outcome_status=payload.outcome_status,
        veterinarian_name=payload.veterinarian_name,
        administered_by=payload.administered_by,
        recorded_by=payload.recorded_by or current_user.full_name,
        quarantine_reason=payload.quarantine_reason,
        quarantine_release_date=payload.quarantine_release_date,
        notes=payload.notes,
    )
    db.add(record)

    if payload.observed_weight_kg is not None:
        db.add(
            PigWeightLog(
                pig_id=pig.id,
                measured_date=payload.record_date,
                weight_kg=payload.observed_weight_kg,
                measurement_method="scale",
                notes="Logged via health record",
            )
        )
        pig.current_weight_kg = payload.observed_weight_kg

    db.flush()

    _apply_pig_health_sync(
        db,
        pig=pig,
        current_user=current_user,
        event_type=payload.event_type,
        outcome_status=payload.outcome_status,
        quarantine_applied=payload.quarantine_applied,
        health_status_recorded=payload.health_status_recorded,
        location_id=payload.location_id,
        symptoms=payload.symptoms,
        quarantine_reason=payload.quarantine_reason,
        notes=payload.notes,
    )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="health_treatment_records",
        entity_id=record.id,
        details={
            "pig_id": record.pig_id,
            "event_type": record.event_type,
            "outcome_status": record.outcome_status,
            "related_health_record_id": record.related_health_record_id,
        },
    )
    db.commit()
    db.refresh(record)
    return _serialize_health(record)


@router.get("/{record_id}", response_model=HealthTreatmentResponse, summary="Get health record by ID")
def get_health_record(
    record_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> HealthTreatmentResponse:
    record = db.query(HealthTreatmentRecord).filter(HealthTreatmentRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Health record not found.")
    return _serialize_health(record)


@router.put("/{record_id}", response_model=HealthTreatmentResponse, summary="Update health/treatment record")
def update_health_record(
    record_id: int,
    payload: HealthTreatmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_VETERINARIAN)),
) -> HealthTreatmentResponse:
    record = db.query(HealthTreatmentRecord).filter(HealthTreatmentRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Health record not found.")

    updates = payload.model_dump(exclude_unset=True)
    eff_record_date = updates.get("record_date", record.record_date)
    if eff_record_date and eff_record_date > date.today():
        raise HTTPException(status_code=422, detail="record_date cannot be in the future.")

    eff_end_date = updates.get("treatment_end_date", record.treatment_end_date)
    if eff_end_date is not None and eff_record_date is not None and eff_end_date < eff_record_date:
        raise HTTPException(
            status_code=422, detail="treatment_end_date cannot be earlier than record_date."
        )

    eff_release_date = updates.get("quarantine_release_date", record.quarantine_release_date)
    if (
        eff_release_date is not None
        and eff_record_date is not None
        and eff_release_date < eff_record_date
    ):
        raise HTTPException(
            status_code=422,
            detail="quarantine_release_date cannot be earlier than record_date.",
        )

    if "location_id" in updates and updates["location_id"] is not None:
        if not db.query(FarmLocation).filter(FarmLocation.id == updates["location_id"]).first():
            raise HTTPException(status_code=404, detail="Referenced farm location not found.")

    if "related_health_record_id" in updates and updates["related_health_record_id"] is not None:
        parent_rec = (
            db.query(HealthTreatmentRecord)
            .filter(HealthTreatmentRecord.id == updates["related_health_record_id"])
            .first()
        )
        if not parent_rec:
            raise HTTPException(status_code=404, detail="Related health record not found.")
        if parent_rec.pig_id != record.pig_id:
            raise HTTPException(
                status_code=422, detail="Related health record must belong to the same pig."
            )

    quarantine_applied = updates.pop("quarantine_applied", None)
    for key, value in updates.items():
        setattr(record, key, value)

    if record.pig:
        prev_status = record.pig.health_status
        if quarantine_applied is True:
            record.pig.health_status = "quarantined"
        elif updates.get("outcome_status") == "recovered":
            record.pig.health_status = "healthy"
        elif updates.get("outcome_status") == "deceased":
            record.pig.health_status = "deceased"
            record.pig.is_active = False
        elif "health_status_recorded" in updates and updates["health_status_recorded"] is not None:
            record.pig.health_status = updates["health_status_recorded"]
        if record.pig.health_status != prev_status:
            record_audit_log(
                db,
                user_id=current_user.id,
                action="health_status_change",
                entity_type="pig_master",
                entity_id=record.pig.id,
                details={
                    "previous_health_status": prev_status,
                    "new_health_status": record.pig.health_status,
                    "health_record_id": record.id,
                },
            )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="health_treatment_records",
        entity_id=record.id,
        details=updates,
    )
    db.commit()
    db.refresh(record)
    return _serialize_health(record)


@router.delete("/{record_id}", response_model=MessageResponse, summary="Delete health record")
def delete_health_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_VETERINARIAN)),
) -> MessageResponse:
    record = db.query(HealthTreatmentRecord).filter(HealthTreatmentRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Health record not found.")

    record_audit_log(
        db,
        user_id=current_user.id,
        action="delete",
        entity_type="health_treatment_records",
        entity_id=record.id,
        details={"pig_id": record.pig_id, "event_type": record.event_type},
    )
    db.delete(record)
    db.commit()
    return MessageResponse(message=f"Health record #{record_id} deleted.")
