"""Stage 8 Farm Locations, Biosecurity Events, Visitors, Quarantine, Cleaning, Movements & Analytics APIs."""

from __future__ import annotations

import csv
import io
import uuid
from collections import defaultdict
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from backend.app.core.permissions import (
    ALL_ROLES,
    ROLE_ADMIN,
    ROLE_FARM_MANAGER,
    ROLE_STAFF,
    ROLE_VETERINARIAN,
    require_roles,
)
from backend.app.dependencies import get_db
from backend.app.schemas.biosecurity import (
    AnimalMovementCreate,
    AnimalMovementResponse,
    BiosecurityAlertItem,
    BiosecurityAnalyticsResponse,
    BiosecurityCategoryCount,
    BiosecurityEventCreate,
    BiosecurityEventResponse,
    BiosecurityEventUpdate,
    BiosecurityResolveRequest,
    BiosecuritySeverityCount,
    BiosecuritySummaryResponse,
    CleaningCompleteRequest,
    CleaningStatusCount,
    CleaningTaskCreate,
    CleaningTaskResponse,
    CleaningTaskUpdate,
    FarmLocationCreate,
    FarmLocationResponse,
    FarmLocationUpdate,
    QuarantineCaseItem,
    QuarantineOverviewResponse,
    QuarantineStartRequest,
    VisitorCreate,
    VisitorDailyCount,
    VisitorExitRequest,
    VisitorResponse,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.services.audit_service import record_audit_log
from database.models import (
    AnimalMovement,
    BiosecurityEvent,
    CleaningTask,
    FarmLocation,
    HealthTreatmentRecord,
    PigMaster,
    User,
    VisitorLog,
)

locations_router = APIRouter(prefix="/locations", tags=["Farm Locations"])
biosecurity_router = APIRouter(prefix="/biosecurity", tags=["Biosecurity Management"])


def _serialize_event(event: BiosecurityEvent) -> BiosecurityEventResponse:
    item = BiosecurityEventResponse.model_validate(event)
    item.location_name = event.location.name if event.location else None
    item.pig_code = event.pig.pig_code if event.pig else None
    return item


def _serialize_visitor(v: VisitorLog, *, mask_contact: bool) -> VisitorResponse:
    item = VisitorResponse.model_validate(v)
    item.destination_location_name = v.destination_location.name if v.destination_location else None
    item.is_currently_present = v.exit_time is None
    if mask_contact and item.contact_number:
        item.contact_number = "Restricted"
    return item


def _compute_cleaning_effective_status(task: CleaningTask, today: date | None = None) -> str:
    ref = today or date.today()
    if task.status == "completed":
        return "completed"
    if task.status == "overdue" or task.scheduled_date < ref:
        return "overdue"
    return task.status


def _serialize_cleaning(task: CleaningTask, today: date | None = None) -> CleaningTaskResponse:
    item = CleaningTaskResponse.model_validate(task)
    item.location_name = task.location.name if task.location else None
    item.effective_status = _compute_cleaning_effective_status(task, today)
    return item


def _serialize_movement(m: AnimalMovement) -> AnimalMovementResponse:
    item = AnimalMovementResponse.model_validate(m)
    item.pig_code = m.pig.pig_code if m.pig else None
    item.source_location_name = m.source_location.name if m.source_location else None
    item.destination_location_name = (
        m.destination_location.name if m.destination_location else None
    )
    return item


def _collect_quarantine_cases(db: Session) -> list[QuarantineCaseItem]:
    q_records = (
        db.query(HealthTreatmentRecord)
        .filter(
            or_(
                HealthTreatmentRecord.event_type == "quarantine",
                HealthTreatmentRecord.outcome_status == "isolated",
                HealthTreatmentRecord.health_status_recorded == "quarantined",
            )
        )
        .order_by(HealthTreatmentRecord.record_date.desc(), HealthTreatmentRecord.id.desc())
        .all()
    )
    cases: list[QuarantineCaseItem] = []
    for rec in q_records:
        if not rec.pig:
            continue
        is_active = (
            rec.quarantine_release_date is None and rec.pig.health_status == "quarantined"
        )
        cases.append(
            QuarantineCaseItem(
                health_record_id=rec.id,
                pig_id=rec.pig_id,
                pig_code=rec.pig.pig_code,
                pig_name=rec.pig.name_or_tag,
                pig_health_status=rec.pig.health_status,
                location_id=rec.location_id or rec.pig.current_location_id,
                location_name=(
                    rec.location.name
                    if rec.location
                    else (rec.pig.current_location.name if rec.pig.current_location else None)
                ),
                start_date=rec.record_date,
                release_date=rec.quarantine_release_date,
                reason=rec.quarantine_reason or rec.symptoms or rec.notes,
                responsible_person=rec.veterinarian_name or rec.recorded_by,
                observations=rec.symptoms or rec.notes,
                status="active" if is_active else "released",
            )
        )
    return cases


# ==============================================================================
# FARM LOCATIONS
# ==============================================================================


@locations_router.get("", response_model=list[FarmLocationResponse], summary="List farm locations")
def list_locations(
    zone_type: str | None = Query(default=None),
    biosecurity_level: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> list[FarmLocation]:
    query = db.query(FarmLocation)
    if zone_type:
        query = query.filter(FarmLocation.zone_type == zone_type)
    if biosecurity_level:
        query = query.filter(FarmLocation.biosecurity_level == biosecurity_level)
    if status_filter:
        query = query.filter(FarmLocation.status == status_filter)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                FarmLocation.location_code.ilike(term),
                FarmLocation.name.ilike(term),
                FarmLocation.farm_id.ilike(term),
            )
        )
    return query.order_by(FarmLocation.id.asc()).all()


@locations_router.post(
    "",
    response_model=FarmLocationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new farm location or biosecurity zone",
)
def create_location(
    payload: FarmLocationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> FarmLocation:
    code = payload.location_code.strip().upper()
    name_clean = payload.name.strip()
    if (
        db.query(FarmLocation)
        .filter(func.lower(FarmLocation.location_code) == code.lower())
        .first()
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Location code '{code}' already exists.",
        )
    if (
        db.query(FarmLocation)
        .filter(func.lower(FarmLocation.name) == name_clean.lower())
        .first()
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Location name '{name_clean}' already exists.",
        )

    loc = FarmLocation(
        farm_id=payload.farm_id.strip().upper(),
        location_code=code,
        name=name_clean,
        zone_type=payload.zone_type,
        biosecurity_level=payload.biosecurity_level,
        description=payload.description,
        capacity=payload.capacity,
        status=payload.status,
        is_sample_data=payload.is_sample_data,
        notes=payload.notes,
    )
    db.add(loc)
    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="farm_locations",
        entity_id=loc.id,
        details={"location_code": loc.location_code, "zone_type": loc.zone_type},
    )
    db.commit()
    db.refresh(loc)
    return loc


@locations_router.get("/{location_id}", response_model=FarmLocationResponse, summary="Get location by ID")
def get_location(
    location_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> FarmLocation:
    loc = db.query(FarmLocation).filter(FarmLocation.id == location_id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Farm location not found.")
    return loc


@locations_router.put("/{location_id}", response_model=FarmLocationResponse, summary="Update location")
def update_location(
    location_id: int,
    payload: FarmLocationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> FarmLocation:
    loc = db.query(FarmLocation).filter(FarmLocation.id == location_id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Farm location not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"]:
        clean_name = updates["name"].strip()
        dup = (
            db.query(FarmLocation)
            .filter(
                func.lower(FarmLocation.name) == clean_name.lower(),
                FarmLocation.id != location_id,
            )
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another location named '{clean_name}' already exists.",
            )
        updates["name"] = clean_name

    for key, value in updates.items():
        setattr(loc, key, value)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="farm_locations",
        entity_id=loc.id,
        details=updates,
    )
    db.commit()
    db.refresh(loc)
    return loc


# ==============================================================================
# BIOSECURITY SUMMARY, ALERTS, ANALYTICS & EXPORT
# ==============================================================================


@biosecurity_router.get(
    "/summary",
    response_model=BiosecuritySummaryResponse,
    summary="Get real database Biosecurity Dashboard KPIs and alerts",
)
def get_biosecurity_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> BiosecuritySummaryResponse:
    today = date.today()
    total_events = db.query(BiosecurityEvent).count()
    open_incidents_q = db.query(BiosecurityEvent).filter(BiosecurityEvent.resolved.is_(False))
    open_incidents = open_incidents_q.count()

    active_quarantine_pigs = (
        db.query(PigMaster)
        .filter(PigMaster.is_active.is_(True), PigMaster.health_status == "quarantined")
        .order_by(PigMaster.updated_at.desc())
        .all()
    )

    total_visitors = db.query(VisitorLog).count()
    present_visitors = (
        db.query(VisitorLog)
        .filter(VisitorLog.exit_time.is_(None))
        .order_by(VisitorLog.entry_time.desc())
        .all()
    )
    recent_entries_count = (
        db.query(VisitorLog).filter(VisitorLog.visit_date == today).count()
        + db.query(BiosecurityEvent)
        .filter(BiosecurityEvent.event_category.in_(["visitor_entry", "vehicle_entry"]))
        .count()
    )

    cleaning_tasks = db.query(CleaningTask).all()
    pending_cleaning = 0
    overdue_cleaning_list: list[CleaningTask] = []
    for ct in cleaning_tasks:
        eff = _compute_cleaning_effective_status(ct, today)
        if eff == "overdue":
            overdue_cleaning_list.append(ct)
            pending_cleaning += 1
        elif eff in ("pending", "in_progress"):
            pending_cleaning += 1

    total_movements = db.query(AnimalMovement).count()

    alerts: list[BiosecurityAlertItem] = []

    for p in active_quarantine_pigs[:8]:
        alerts.append(
            BiosecurityAlertItem(
                id=f"bio-quarantine-{p.id}",
                level="critical",
                category="quarantine",
                title=f"Active Quarantine: {p.pig_code}",
                description="Animal is isolated under active quarantine monitoring.",
                target_tab="quarantine",
                entity_id=p.id,
            )
        )

    high_open = (
        open_incidents_q.filter(BiosecurityEvent.severity.in_(["high", "critical"]))
        .order_by(BiosecurityEvent.event_date.desc())
        .limit(8)
        .all()
    )
    for ev in high_open:
        alerts.append(
            BiosecurityAlertItem(
                id=f"bio-incident-{ev.id}",
                level="critical",
                category="incident",
                title=f"High-Severity Incident: {ev.event_category.replace('_', ' ')}",
                description=ev.description,
                target_tab="events",
                entity_id=ev.id,
            )
        )

    for ct in overdue_cleaning_list[:8]:
        alerts.append(
            BiosecurityAlertItem(
                id=f"bio-cleaning-{ct.id}",
                level="warning",
                category="cleaning",
                title=f"Overdue Cleaning: {ct.cleaning_activity}",
                description=f"{ct.location.name if ct.location else 'Location'} scheduled for {ct.scheduled_date}.",
                target_tab="cleaning",
                entity_id=ct.id,
            )
        )

    for v in present_visitors[:8]:
        is_missing_past_exit = v.visit_date < today
        alerts.append(
            BiosecurityAlertItem(
                id=f"bio-visitor-{v.id}",
                level="warning" if is_missing_past_exit else "info",
                category="visitor",
                title=(
                    f"Missing Visitor Exit ({v.visit_date}): {v.visitor_name}"
                    if is_missing_past_exit
                    else f"Visitor Currently Present: {v.visitor_name}"
                ),
                description=f"Purpose: {v.purpose_of_visit}",
                target_tab="visitors",
                entity_id=v.id,
            )
        )

    recent_rows = (
        db.query(BiosecurityEvent)
        .order_by(BiosecurityEvent.event_date.desc(), BiosecurityEvent.id.desc())
        .limit(8)
        .all()
    )

    return BiosecuritySummaryResponse(
        total_events=total_events,
        open_incidents=open_incidents,
        active_quarantine_cases=len(active_quarantine_pigs),
        recent_entries_count=recent_entries_count,
        total_visitors=total_visitors,
        present_visitors_count=len(present_visitors),
        pending_cleaning_tasks=pending_cleaning,
        overdue_cleaning_tasks=len(overdue_cleaning_list),
        total_movements=total_movements,
        alerts=alerts,
        recent_events=[_serialize_event(e) for e in recent_rows],
    )


@biosecurity_router.get(
    "/analytics",
    response_model=BiosecurityAnalyticsResponse,
    summary="Generate biosecurity reports and analytics from actual database records",
)
def get_biosecurity_analytics(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)),
) -> BiosecurityAnalyticsResponse:
    ev_q = db.query(BiosecurityEvent)
    vis_q = db.query(VisitorLog)
    cln_q = db.query(CleaningTask)
    mov_q = db.query(AnimalMovement)

    if date_from:
        dt_from = datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc)
        ev_q = ev_q.filter(BiosecurityEvent.event_date >= dt_from)
        vis_q = vis_q.filter(VisitorLog.visit_date >= date_from)
        cln_q = cln_q.filter(CleaningTask.scheduled_date >= date_from)
        mov_q = mov_q.filter(AnimalMovement.movement_at >= dt_from)
    if date_to:
        dt_to = datetime.combine(date_to, datetime.max.time(), tzinfo=timezone.utc)
        ev_q = ev_q.filter(BiosecurityEvent.event_date <= dt_to)
        vis_q = vis_q.filter(VisitorLog.visit_date <= date_to)
        cln_q = cln_q.filter(CleaningTask.scheduled_date <= date_to)
        mov_q = mov_q.filter(AnimalMovement.movement_at <= dt_to)

    cat_map: dict[str, int] = defaultdict(int)
    sev_map: dict[str, int] = defaultdict(int)
    for ev in ev_q.all():
        cat_map[ev.event_category] += 1
        sev_map[ev.severity] += 1

    vis_map: dict[str, int] = defaultdict(int)
    for v in vis_q.order_by(VisitorLog.visit_date.asc()).all():
        vis_map[v.visit_date.isoformat()] += 1

    today = date.today()
    cln_map: dict[str, int] = defaultdict(int)
    for ct in cln_q.all():
        cln_map[_compute_cleaning_effective_status(ct, today)] += 1

    quarantine_cases = _collect_quarantine_cases(db)
    if date_from:
        quarantine_cases = [c for c in quarantine_cases if c.start_date >= date_from]
    if date_to:
        quarantine_cases = [c for c in quarantine_cases if c.start_date <= date_to]

    movements = [
        _serialize_movement(m)
        for m in mov_q.order_by(AnimalMovement.movement_at.desc(), AnimalMovement.id.desc()).all()
    ]

    return BiosecurityAnalyticsResponse(
        incidents_by_category=[
            BiosecurityCategoryCount(category=k, count=v) for k, v in sorted(cat_map.items())
        ],
        incidents_by_severity=[
            BiosecuritySeverityCount(severity=k, count=v) for k, v in sorted(sev_map.items())
        ],
        visitor_activity=[
            VisitorDailyCount(visit_date=k, visitor_count=v) for k, v in sorted(vis_map.items())
        ],
        cleaning_completion=[
            CleaningStatusCount(status=k, count=v) for k, v in sorted(cln_map.items())
        ],
        quarantine_history=quarantine_cases,
        movement_history=movements,
    )


@biosecurity_router.get("/export.csv", summary="Export biosecurity events as CSV")
def export_biosecurity_csv(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)),
):
    query = db.query(BiosecurityEvent)
    if date_from:
        query = query.filter(
            BiosecurityEvent.event_date >= datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc)
        )
    if date_to:
        query = query.filter(
            BiosecurityEvent.event_date <= datetime.combine(date_to, datetime.max.time(), tzinfo=timezone.utc)
        )
    rows = query.order_by(BiosecurityEvent.event_date.desc(), BiosecurityEvent.id.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Event ID",
            "Event Date",
            "Category",
            "Severity",
            "Location",
            "Pig ID",
            "Reported By",
            "Assigned To",
            "Resolution Status",
            "Description",
            "Corrective Action",
        ]
    )
    for e in rows:
        writer.writerow(
            [
                e.id,
                e.event_date.isoformat() if e.event_date else "",
                e.event_category,
                e.severity,
                e.location.name if e.location else "",
                e.pig.pig_code if e.pig else "",
                e.reported_by or "",
                e.assigned_to or "",
                e.resolution_status,
                e.description,
                e.corrective_action or "",
            ]
        )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="export_csv",
        entity_type="biosecurity_events",
        entity_id="filtered_export",
        details={"row_count": len(rows)},
    )
    db.commit()
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="biosecurity_events_export.csv"'},
    )


# ==============================================================================
# BIOSECURITY EVENTS & INCIDENTS
# ==============================================================================


@biosecurity_router.get(
    "/events",
    response_model=PaginatedResponse[BiosecurityEventResponse],
    summary="List biosecurity events with search and filters",
)
def list_biosecurity_events(
    event_category: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    resolved: bool | None = Query(default=None),
    resolution_status: str | None = Query(default=None),
    location_id: int | None = Query(default=None),
    pig_id: int | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> PaginatedResponse[BiosecurityEventResponse]:
    query = db.query(BiosecurityEvent)
    if event_category:
        query = query.filter(BiosecurityEvent.event_category == event_category)
    if severity:
        query = query.filter(BiosecurityEvent.severity == severity)
    if resolved is not None:
        query = query.filter(BiosecurityEvent.resolved.is_(resolved))
    if resolution_status:
        query = query.filter(BiosecurityEvent.resolution_status == resolution_status)
    if location_id is not None:
        query = query.filter(BiosecurityEvent.location_id == location_id)
    if pig_id is not None:
        query = query.filter(BiosecurityEvent.pig_id == pig_id)
    if date_from:
        query = query.filter(
            BiosecurityEvent.event_date
            >= datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc)
        )
    if date_to:
        query = query.filter(
            BiosecurityEvent.event_date
            <= datetime.combine(date_to, datetime.max.time(), tzinfo=timezone.utc)
        )
    if search:
        raw = search.strip()
        term = f"%{raw}%"
        conds = [
            BiosecurityEvent.description.ilike(term),
            BiosecurityEvent.corrective_action.ilike(term),
            BiosecurityEvent.reported_by.ilike(term),
            BiosecurityEvent.assigned_to.ilike(term),
        ]
        if raw.isdigit():
            conds.append(BiosecurityEvent.id == int(raw))
        query = query.filter(or_(*conds))

    total = query.count()
    items = (
        query.order_by(BiosecurityEvent.event_date.desc(), BiosecurityEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=[_serialize_event(e) for e in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@biosecurity_router.post(
    "/events",
    response_model=BiosecurityEventResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Log a biosecurity event or incident",
)
def create_biosecurity_event(
    payload: BiosecurityEventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> BiosecurityEventResponse:
    if current_user.role == ROLE_STAFF and payload.event_category == "quarantine_action":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff cannot initiate quarantine_action; contact a veterinarian or manager.",
        )

    loc = None
    if payload.location_id is not None:
        loc = db.query(FarmLocation).filter(FarmLocation.id == payload.location_id).first()
        if not loc:
            raise HTTPException(status_code=404, detail="Referenced farm location not found.")

    pig = None
    if payload.pig_id is not None:
        pig = db.query(PigMaster).filter(PigMaster.id == payload.pig_id).first()
        if not pig:
            raise HTTPException(status_code=404, detail="Referenced pig not found.")

    event_time = payload.event_date or datetime.now(timezone.utc)
    is_resolved = payload.resolved or payload.resolution_status in ("resolved", "closed")
    res_status = payload.resolution_status if not payload.resolved else "resolved"

    event = BiosecurityEvent(
        location_id=payload.location_id,
        pig_id=payload.pig_id,
        logged_by_user_id=current_user.id,
        event_date=event_time,
        event_category=payload.event_category,
        severity=payload.severity,
        compliance_passed=payload.compliance_passed,
        checklist_items=payload.checklist_items,
        description=payload.description,
        corrective_action=payload.corrective_action,
        reported_by=payload.reported_by or current_user.full_name,
        assigned_to=payload.assigned_to,
        resolution_status=res_status,
        resolved=is_resolved,
        resolved_at=datetime.now(timezone.utc) if is_resolved else None,
        follow_up_notes=payload.follow_up_notes,
    )
    db.add(event)

    if payload.event_category in ("sanitation", "disinfection") and loc is not None:
        loc.last_sanitized_at = event_time
    if payload.event_category == "animal_movement" and payload.move_pig_to_location and pig and loc:
        pig.current_location_id = loc.id
    if payload.event_category == "quarantine_action" and pig:
        pig.health_status = "quarantined"
        if loc is not None:
            pig.current_location_id = loc.id

    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="biosecurity_events",
        entity_id=event.id,
        details={
            "event_category": event.event_category,
            "severity": event.severity,
            "location_id": event.location_id,
            "pig_id": event.pig_id,
        },
    )
    db.commit()
    db.refresh(event)
    return _serialize_event(event)


@biosecurity_router.get(
    "/events/{event_id}",
    response_model=BiosecurityEventResponse,
    summary="Get biosecurity event by ID",
)
def get_biosecurity_event(
    event_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> BiosecurityEventResponse:
    event = db.query(BiosecurityEvent).filter(BiosecurityEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Biosecurity event not found.")
    return _serialize_event(event)


@biosecurity_router.put(
    "/events/{event_id}",
    response_model=BiosecurityEventResponse,
    summary="Update biosecurity event",
)
def update_biosecurity_event(
    event_id: int,
    payload: BiosecurityEventUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)
    ),
) -> BiosecurityEventResponse:
    event = db.query(BiosecurityEvent).filter(BiosecurityEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Biosecurity event not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "location_id" in updates and updates["location_id"] is not None:
        if not db.query(FarmLocation).filter(FarmLocation.id == updates["location_id"]).first():
            raise HTTPException(status_code=404, detail="Referenced farm location not found.")
    if "pig_id" in updates and updates["pig_id"] is not None:
        if not db.query(PigMaster).filter(PigMaster.id == updates["pig_id"]).first():
            raise HTTPException(status_code=404, detail="Referenced pig not found.")

    if "resolution_status" in updates:
        if updates["resolution_status"] in ("resolved", "closed"):
            updates["resolved"] = True
            updates["resolved_at"] = datetime.now(timezone.utc)
        else:
            updates["resolved"] = False
            updates["resolved_at"] = None
    elif "resolved" in updates:
        updates["resolution_status"] = "resolved" if updates["resolved"] else "open"
        updates["resolved_at"] = datetime.now(timezone.utc) if updates["resolved"] else None

    for key, value in updates.items():
        setattr(event, key, value)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="biosecurity_events",
        entity_id=event.id,
        details=updates,
    )
    db.commit()
    db.refresh(event)
    return _serialize_event(event)


@biosecurity_router.patch(
    "/events/{event_id}/resolve",
    response_model=BiosecurityEventResponse,
    summary="Mark biosecurity event or incident as resolved",
)
def resolve_biosecurity_event(
    event_id: int,
    payload: BiosecurityResolveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)
    ),
) -> BiosecurityEventResponse:
    event = db.query(BiosecurityEvent).filter(BiosecurityEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Biosecurity event not found.")

    event.resolved = True
    event.resolution_status = payload.resolution_status
    event.resolved_at = datetime.now(timezone.utc)
    if payload.corrective_action is not None:
        event.corrective_action = payload.corrective_action
    if payload.follow_up_notes is not None:
        event.follow_up_notes = payload.follow_up_notes

    record_audit_log(
        db,
        user_id=current_user.id,
        action="resolve",
        entity_type="biosecurity_events",
        entity_id=event.id,
        details={
            "resolved": True,
            "resolution_status": event.resolution_status,
            "corrective_action": event.corrective_action,
        },
    )
    db.commit()
    db.refresh(event)
    return _serialize_event(event)


# ==============================================================================
# VISITOR & ENTRY MANAGEMENT
# ==============================================================================


@biosecurity_router.get(
    "/visitors",
    response_model=PaginatedResponse[VisitorResponse],
    summary="List visitor entry/exit logs with search and presence filter",
)
def list_visitors(
    search: str | None = Query(default=None),
    present_only: bool = Query(default=False),
    visit_date_from: date | None = Query(default=None),
    visit_date_to: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> PaginatedResponse[VisitorResponse]:
    query = db.query(VisitorLog)
    if present_only:
        query = query.filter(VisitorLog.exit_time.is_(None))
    if visit_date_from:
        query = query.filter(VisitorLog.visit_date >= visit_date_from)
    if visit_date_to:
        query = query.filter(VisitorLog.visit_date <= visit_date_to)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                VisitorLog.visitor_code.ilike(term),
                VisitorLog.visitor_name.ilike(term),
                VisitorLog.organization.ilike(term),
                VisitorLog.purpose_of_visit.ilike(term),
            )
        )

    mask_contact = current_user.role == ROLE_STAFF
    total = query.count()
    items = (
        query.order_by(VisitorLog.entry_time.desc(), VisitorLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=[_serialize_visitor(v, mask_contact=mask_contact) for v in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@biosecurity_router.post(
    "/visitors",
    response_model=VisitorResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a farm visitor entry",
)
def register_visitor(
    payload: VisitorCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> VisitorResponse:
    if payload.destination_location_id is not None and not (
        db.query(FarmLocation).filter(FarmLocation.id == payload.destination_location_id).first()
    ):
        raise HTTPException(status_code=404, detail="Referenced destination location not found.")

    code = (payload.visitor_code or f"VIS-{uuid.uuid4().hex[:6].upper()}").strip().upper()
    if db.query(VisitorLog).filter(VisitorLog.visitor_code == code).first():
        raise HTTPException(status_code=409, detail=f"Visitor ID '{code}' already exists.")

    entry_dt = payload.entry_time or datetime.now(timezone.utc)
    visit_dt = payload.visit_date or entry_dt.date()

    visitor = VisitorLog(
        visitor_code=code,
        visitor_name=payload.visitor_name.strip(),
        organization=payload.organization.strip() if payload.organization else None,
        contact_number=payload.contact_number,
        purpose_of_visit=payload.purpose_of_visit.strip(),
        visit_date=visit_dt,
        entry_time=entry_dt,
        exit_time=payload.exit_time,
        destination_location_id=payload.destination_location_id,
        people_accompanying=payload.people_accompanying,
        biosecurity_declaration=payload.biosecurity_declaration,
        protective_equipment_used=payload.protective_equipment_used,
        approved_by=payload.approved_by or current_user.full_name,
        logged_by_user_id=current_user.id,
        notes=payload.notes,
    )
    db.add(visitor)
    db.flush()

    db.add(
        BiosecurityEvent(
            location_id=payload.destination_location_id,
            logged_by_user_id=current_user.id,
            event_date=entry_dt,
            event_category="visitor_entry",
            severity="info" if payload.biosecurity_declaration else "medium",
            compliance_passed=payload.biosecurity_declaration,
            description=f"Visitor {visitor.visitor_name} ({visitor.visitor_code}) entered for: {visitor.purpose_of_visit}",
            reported_by=current_user.full_name,
            resolution_status="resolved" if payload.biosecurity_declaration else "open",
            resolved=payload.biosecurity_declaration,
        )
    )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="visitor_logs",
        entity_id=visitor.id,
        details={"visitor_code": visitor.visitor_code, "visit_date": visit_dt},
    )
    db.commit()
    db.refresh(visitor)
    return _serialize_visitor(visitor, mask_contact=current_user.role == ROLE_STAFF)


@biosecurity_router.patch(
    "/visitors/{visitor_id}/exit",
    response_model=VisitorResponse,
    summary="Record visitor exit time",
)
def record_visitor_exit(
    visitor_id: int,
    payload: VisitorExitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> VisitorResponse:
    visitor = db.query(VisitorLog).filter(VisitorLog.id == visitor_id).first()
    if not visitor:
        raise HTTPException(status_code=404, detail="Visitor record not found.")
    if visitor.exit_time is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Exit has already been recorded for this visitor.",
        )

    exit_dt = payload.exit_time or datetime.now(timezone.utc)
    entry_cmp = (
        visitor.entry_time.replace(tzinfo=timezone.utc)
        if visitor.entry_time.tzinfo is None
        else visitor.entry_time
    )
    exit_cmp = exit_dt.replace(tzinfo=timezone.utc) if exit_dt.tzinfo is None else exit_dt
    if exit_cmp < entry_cmp:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="exit_time cannot be earlier than entry_time.",
        )

    visitor.exit_time = exit_cmp
    if payload.notes:
        visitor.notes = f"{visitor.notes}\nExit note: {payload.notes}".strip() if visitor.notes else f"Exit note: {payload.notes}"

    record_audit_log(
        db,
        user_id=current_user.id,
        action="visitor_exit",
        entity_type="visitor_logs",
        entity_id=visitor.id,
        details={"visitor_code": visitor.visitor_code, "exit_time": exit_cmp.isoformat()},
    )
    db.commit()
    db.refresh(visitor)
    return _serialize_visitor(visitor, mask_contact=current_user.role == ROLE_STAFF)


# ==============================================================================
# QUARANTINE WORKFLOW (INTEGRATED WITH PIG & HEALTH)
# ==============================================================================


@biosecurity_router.get(
    "/quarantine",
    response_model=QuarantineOverviewResponse,
    summary="List active and historical quarantine cases",
)
def get_quarantine_overview(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> QuarantineOverviewResponse:
    cases = _collect_quarantine_cases(db)
    return QuarantineOverviewResponse(
        active_cases=[c for c in cases if c.status == "active"],
        history_cases=cases,
    )


@biosecurity_router.post(
    "/quarantine",
    response_model=QuarantineCaseItem,
    status_code=status.HTTP_201_CREATED,
    summary="Initiate authorized quarantine for a pig",
)
def start_quarantine(
    payload: QuarantineStartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)
    ),
) -> QuarantineCaseItem:
    pig = db.query(PigMaster).filter(PigMaster.id == payload.pig_id).first()
    if not pig:
        raise HTTPException(status_code=404, detail="Referenced pig not found.")
    if pig.health_status == "quarantined":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Pig '{pig.pig_code}' is already under active quarantine.",
        )

    loc = None
    if payload.location_id is not None:
        loc = db.query(FarmLocation).filter(FarmLocation.id == payload.location_id).first()
        if not loc:
            raise HTTPException(status_code=404, detail="Referenced isolation location not found.")

    start_dt = payload.start_date or date.today()
    if start_dt > date.today():
        raise HTTPException(status_code=422, detail="start_date cannot be in the future.")

    try:
        prev_status = pig.health_status
        pig.health_status = "quarantined"
        if loc is not None:
            pig.current_location_id = loc.id

        h_rec = HealthTreatmentRecord(
            pig_id=pig.id,
            location_id=payload.location_id or pig.current_location_id,
            recorded_by_user_id=current_user.id,
            record_date=start_dt,
            event_type="quarantine",
            symptoms=payload.observations,
            health_status_recorded="quarantined",
            outcome_status="isolated",
            veterinarian_name=payload.responsible_person or current_user.full_name,
            recorded_by=current_user.full_name,
            quarantine_reason=payload.reason.strip(),
            notes=payload.observations,
        )
        db.add(h_rec)

        db.add(
            BiosecurityEvent(
                location_id=payload.location_id or pig.current_location_id,
                pig_id=pig.id,
                logged_by_user_id=current_user.id,
                event_category="quarantine_action",
                severity="high",
                compliance_passed=True,
                description=f"Quarantine started for {pig.pig_code}: {payload.reason.strip()}",
                reported_by=current_user.full_name,
                assigned_to=payload.responsible_person or current_user.full_name,
                resolution_status="open",
                resolved=False,
            )
        )
        db.flush()
        record_audit_log(
            db,
            user_id=current_user.id,
            action="start_quarantine",
            entity_type="pig_master",
            entity_id=pig.id,
            details={
                "previous_health_status": prev_status,
                "new_health_status": "quarantined",
                "reason": payload.reason,
                "health_record_id": h_rec.id,
            },
        )
        db.commit()
        db.refresh(h_rec)
        return QuarantineCaseItem(
            health_record_id=h_rec.id,
            pig_id=pig.id,
            pig_code=pig.pig_code,
            pig_name=pig.name_or_tag,
            pig_health_status=pig.health_status,
            location_id=h_rec.location_id,
            location_name=loc.name if loc else (pig.current_location.name if pig.current_location else None),
            start_date=h_rec.record_date,
            release_date=None,
            reason=h_rec.quarantine_reason,
            responsible_person=h_rec.veterinarian_name,
            observations=h_rec.symptoms,
            status="active",
        )
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


# ==============================================================================
# CLEANING & DISINFECTION TASKS
# ==============================================================================


@biosecurity_router.get(
    "/cleaning-tasks",
    response_model=PaginatedResponse[CleaningTaskResponse],
    summary="List cleaning & disinfection tasks with location, status, and overdue filters",
)
def list_cleaning_tasks(
    location_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> PaginatedResponse[CleaningTaskResponse]:
    today = date.today()
    query = db.query(CleaningTask)
    if location_id is not None:
        query = query.filter(CleaningTask.location_id == location_id)
    if status_filter == "overdue":
        query = query.filter(
            CleaningTask.status != "completed",
            or_(CleaningTask.status == "overdue", CleaningTask.scheduled_date < today),
        )
    elif status_filter:
        query = query.filter(CleaningTask.status == status_filter)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                CleaningTask.task_code.ilike(term),
                CleaningTask.cleaning_activity.ilike(term),
                CleaningTask.responsible_person.ilike(term),
                CleaningTask.disinfectant_name.ilike(term),
            )
        )

    total = query.count()
    items = (
        query.order_by(CleaningTask.scheduled_date.desc(), CleaningTask.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=[_serialize_cleaning(t, today) for t in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@biosecurity_router.post(
    "/cleaning-tasks",
    response_model=CleaningTaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Schedule or record a cleaning & disinfection task",
)
def create_cleaning_task(
    payload: CleaningTaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> CleaningTaskResponse:
    loc = db.query(FarmLocation).filter(FarmLocation.id == payload.location_id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Referenced farm location not found.")

    code = (payload.task_code or f"CLN-{uuid.uuid4().hex[:6].upper()}").strip().upper()
    if db.query(CleaningTask).filter(CleaningTask.task_code == code).first():
        raise HTTPException(status_code=409, detail=f"Task ID '{code}' already exists.")

    task = CleaningTask(
        task_code=code,
        location_id=payload.location_id,
        cleaning_activity=payload.cleaning_activity.strip(),
        scheduled_date=payload.scheduled_date,
        completion_date=payload.completion_date,
        responsible_person=payload.responsible_person or current_user.full_name,
        status=payload.status,
        disinfectant_name=payload.disinfectant_name,
        verified_by=payload.verified_by,
        logged_by_user_id=current_user.id,
        notes=payload.notes,
    )
    db.add(task)
    if task.status == "completed" and task.completion_date:
        loc.last_sanitized_at = datetime.combine(
            task.completion_date, datetime.min.time(), tzinfo=timezone.utc
        )

    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="cleaning_tasks",
        entity_id=task.id,
        details={"task_code": task.task_code, "location_id": task.location_id, "status": task.status},
    )
    db.commit()
    db.refresh(task)
    return _serialize_cleaning(task)


@biosecurity_router.patch(
    "/cleaning-tasks/{task_id}/complete",
    response_model=CleaningTaskResponse,
    summary="Complete and verify a cleaning & disinfection task",
)
def complete_cleaning_task(
    task_id: int,
    payload: CleaningCompleteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> CleaningTaskResponse:
    task = db.query(CleaningTask).filter(CleaningTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Cleaning task not found.")

    comp_date = payload.completion_date or date.today()
    if comp_date < task.scheduled_date:
        raise HTTPException(
            status_code=422, detail="completion_date cannot be earlier than scheduled_date."
        )

    task.status = "completed"
    task.completion_date = comp_date
    if payload.disinfectant_name is not None:
        task.disinfectant_name = payload.disinfectant_name
    task.verified_by = payload.verified_by or current_user.full_name
    if payload.notes is not None:
        task.notes = payload.notes

    if task.location:
        task.location.last_sanitized_at = datetime.combine(
            comp_date, datetime.min.time(), tzinfo=timezone.utc
        )

    db.add(
        BiosecurityEvent(
            location_id=task.location_id,
            logged_by_user_id=current_user.id,
            event_category="disinfection",
            severity="info",
            compliance_passed=True,
            description=f"Completed cleaning task {task.task_code}: {task.cleaning_activity}",
            reported_by=current_user.full_name,
            resolution_status="resolved",
            resolved=True,
            resolved_at=datetime.now(timezone.utc),
        )
    )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="complete",
        entity_type="cleaning_tasks",
        entity_id=task.id,
        details={"task_code": task.task_code, "completion_date": comp_date},
    )
    db.commit()
    db.refresh(task)
    return _serialize_cleaning(task)


# ==============================================================================
# ANIMAL MOVEMENT RECORDS (TRANSACTIONAL)
# ==============================================================================


@biosecurity_router.get(
    "/movements",
    response_model=PaginatedResponse[AnimalMovementResponse],
    summary="List historical animal movement records",
)
def list_animal_movements(
    pig_id: int | None = Query(default=None),
    location_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> PaginatedResponse[AnimalMovementResponse]:
    query = db.query(AnimalMovement).join(PigMaster, AnimalMovement.pig_id == PigMaster.id)
    if pig_id is not None:
        query = query.filter(AnimalMovement.pig_id == pig_id)
    if location_id is not None:
        query = query.filter(
            or_(
                AnimalMovement.source_location_id == location_id,
                AnimalMovement.destination_location_id == location_id,
            )
        )
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                AnimalMovement.movement_code.ilike(term),
                PigMaster.pig_code.ilike(term),
                AnimalMovement.reason.ilike(term),
            )
        )

    total = query.count()
    items = (
        query.order_by(AnimalMovement.movement_at.desc(), AnimalMovement.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=[_serialize_movement(m) for m in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@biosecurity_router.post(
    "/movements",
    response_model=AnimalMovementResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record an animal movement and transactionally update pig location",
)
def create_animal_movement(
    payload: AnimalMovementCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)
    ),
) -> AnimalMovementResponse:
    try:
        pig = db.query(PigMaster).filter(PigMaster.id == payload.pig_id).first()
        if not pig:
            raise HTTPException(status_code=404, detail="Referenced pig not found.")

        dest = (
            db.query(FarmLocation)
            .filter(FarmLocation.id == payload.destination_location_id)
            .first()
        )
        if not dest:
            raise HTTPException(status_code=404, detail="Destination location not found.")
        if dest.status == "inactive":
            raise HTTPException(
                status_code=422, detail=f"Destination '{dest.name}' is inactive."
            )

        src_id = payload.source_location_id if payload.source_location_id is not None else pig.current_location_id
        if src_id is not None and src_id == payload.destination_location_id:
            raise HTTPException(
                status_code=422,
                detail="Pig is already in the selected destination location.",
            )
        if src_id is not None and not (
            db.query(FarmLocation).filter(FarmLocation.id == src_id).first()
        ):
            raise HTTPException(status_code=404, detail="Source location not found.")

        code = (payload.movement_code or f"MOV-{uuid.uuid4().hex[:6].upper()}").strip().upper()
        if db.query(AnimalMovement).filter(AnimalMovement.movement_code == code).first():
            raise HTTPException(status_code=409, detail=f"Movement ID '{code}' already exists.")

        mv_time = payload.movement_at or datetime.now(timezone.utc)
        movement = AnimalMovement(
            movement_code=code,
            pig_id=pig.id,
            source_location_id=src_id,
            destination_location_id=dest.id,
            movement_at=mv_time,
            reason=payload.reason.strip(),
            approved_by=payload.approved_by or current_user.full_name,
            recorded_by=payload.recorded_by or current_user.full_name,
            recorded_by_user_id=current_user.id,
            notes=payload.notes,
        )
        db.add(movement)

        # Transactional location update on PigMaster + audit biosecurity event
        pig.current_location_id = dest.id
        db.add(
            BiosecurityEvent(
                location_id=dest.id,
                pig_id=pig.id,
                logged_by_user_id=current_user.id,
                event_date=mv_time,
                event_category="animal_movement",
                severity="info",
                compliance_passed=True,
                description=f"Moved {pig.pig_code} to {dest.name} ({code}): {movement.reason}",
                reported_by=current_user.full_name,
                resolution_status="resolved",
                resolved=True,
                resolved_at=mv_time,
            )
        )

        db.flush()
        record_audit_log(
            db,
            user_id=current_user.id,
            action="animal_movement",
            entity_type="animal_movements",
            entity_id=movement.id,
            details={
                "movement_code": movement.movement_code,
                "pig_id": pig.id,
                "source_location_id": src_id,
                "destination_location_id": dest.id,
            },
        )
        db.commit()
        db.refresh(movement)
        return _serialize_movement(movement)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
