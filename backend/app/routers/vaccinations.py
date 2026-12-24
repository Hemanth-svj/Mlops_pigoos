"""Vaccination Management CRUD, summary, reminders, and completion endpoints."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, func, or_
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
from backend.app.schemas.common import MessageResponse, PaginatedResponse
from backend.app.schemas.vaccination import (
    VaccinationCompleteRequest,
    VaccinationCreate,
    VaccinationReminderItem,
    VaccinationRemindersResponse,
    VaccinationResponse,
    VaccinationSummaryResponse,
    VaccinationUpdate,
)
from backend.app.services.audit_service import record_audit_log
from database.models import FarmLocation, PigMaster, User, VaccinationRecord

router = APIRouter(prefix="/vaccinations", tags=["Vaccination Management"])


def compute_effective_vaccination_status(record: VaccinationRecord, today: date | None = None) -> str:
    """Derive current reminder status strictly from stored status and calendar date."""
    ref_day = today or date.today()
    if record.status == "completed":
        return "completed"
    if record.status == "skipped":
        return "skipped"
    if record.status == "overdue":
        return "overdue"
    if record.scheduled_date is None:
        return "upcoming"
    if record.scheduled_date < ref_day:
        return "overdue"
    if record.scheduled_date == ref_day:
        return "due_today"
    return "upcoming"


def compute_next_due_status(record: VaccinationRecord, today: date | None = None) -> str | None:
    if record.status != "completed" or record.next_due_date is None:
        return None
    ref_day = today or date.today()
    if record.next_due_date < ref_day:
        return "overdue"
    if record.next_due_date == ref_day:
        return "due_today"
    return "upcoming"


def _serialize_vaccination(record: VaccinationRecord, today: date | None = None) -> VaccinationResponse:
    ref_day = today or date.today()
    base = VaccinationResponse.model_validate(record)
    base.pig_code = record.pig.pig_code if record.pig else None
    base.pig_name = record.pig.name_or_tag if record.pig else None
    base.effective_status = compute_effective_vaccination_status(record, ref_day)
    base.next_due_status = compute_next_due_status(record, ref_day)
    return base


@router.get(
    "/summary",
    response_model=VaccinationSummaryResponse,
    summary="Get real database vaccination KPIs and coverage metrics",
)
def get_vaccination_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> VaccinationSummaryResponse:
    today = date.today()
    records = db.query(VaccinationRecord).all()

    completed_count = 0
    upcoming_count = 0
    due_today_count = 0
    overdue_count = 0
    skipped_count = 0
    booster_due_count = 0

    for rec in records:
        eff = compute_effective_vaccination_status(rec, today)
        if eff == "completed":
            completed_count += 1
            if rec.next_due_date is not None and rec.next_due_date <= today + timedelta(days=7):
                booster_due_count += 1
        elif eff == "upcoming":
            upcoming_count += 1
        elif eff == "due_today":
            due_today_count += 1
        elif eff == "overdue":
            overdue_count += 1
        elif eff == "skipped":
            skipped_count += 1

    total_active_pigs = db.query(PigMaster).filter(PigMaster.is_active.is_(True)).count()
    vaccinated_active_pigs = 0
    coverage_pct: float | None = None
    if total_active_pigs > 0:
        vaccinated_active_pigs = (
            db.query(func.count(func.distinct(VaccinationRecord.pig_id)))
            .join(PigMaster, VaccinationRecord.pig_id == PigMaster.id)
            .filter(PigMaster.is_active.is_(True), VaccinationRecord.status == "completed")
            .scalar()
            or 0
        )
        coverage_pct = round((vaccinated_active_pigs / total_active_pigs) * 100.0, 1)

    return VaccinationSummaryResponse(
        total_records=len(records),
        completed_count=completed_count,
        upcoming_count=upcoming_count,
        due_today_count=due_today_count,
        overdue_count=overdue_count,
        skipped_count=skipped_count,
        booster_due_count=booster_due_count,
        total_active_pigs=total_active_pigs,
        vaccinated_active_pigs=int(vaccinated_active_pigs),
        vaccination_coverage_pct=coverage_pct,
    )


@router.get(
    "/reminders",
    response_model=VaccinationRemindersResponse,
    summary="Get due-today, upcoming, overdue, and booster vaccination reminders",
)
def get_vaccination_reminders(
    window_days: int = Query(default=14, ge=1, le=90),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> VaccinationRemindersResponse:
    today = date.today()
    window_end = today + timedelta(days=window_days)
    records = db.query(VaccinationRecord).all()

    due_today: list[VaccinationReminderItem] = []
    upcoming: list[VaccinationReminderItem] = []
    overdue: list[VaccinationReminderItem] = []
    booster_reminders: list[VaccinationReminderItem] = []

    for rec in records:
        pig_code = rec.pig.pig_code if rec.pig else None
        pig_name = rec.pig.name_or_tag if rec.pig else None
        eff = compute_effective_vaccination_status(rec, today)

        if eff == "due_today" and rec.scheduled_date is not None:
            due_today.append(
                VaccinationReminderItem(
                    id=rec.id,
                    pig_id=rec.pig_id,
                    pig_code=pig_code,
                    pig_name=pig_name,
                    vaccine_name=rec.vaccine_name,
                    vaccine_type=rec.vaccine_type,
                    due_date=rec.scheduled_date,
                    reminder_category="due_today",
                    source_status=rec.status,
                    days_offset=0,
                )
            )
        elif eff == "overdue":
            due_dt = rec.scheduled_date or today
            overdue.append(
                VaccinationReminderItem(
                    id=rec.id,
                    pig_id=rec.pig_id,
                    pig_code=pig_code,
                    pig_name=pig_name,
                    vaccine_name=rec.vaccine_name,
                    vaccine_type=rec.vaccine_type,
                    due_date=due_dt,
                    reminder_category="overdue",
                    source_status=rec.status,
                    days_offset=(due_dt - today).days,
                )
            )
        elif eff == "upcoming" and rec.scheduled_date is not None and rec.scheduled_date <= window_end:
            upcoming.append(
                VaccinationReminderItem(
                    id=rec.id,
                    pig_id=rec.pig_id,
                    pig_code=pig_code,
                    pig_name=pig_name,
                    vaccine_name=rec.vaccine_name,
                    vaccine_type=rec.vaccine_type,
                    due_date=rec.scheduled_date,
                    reminder_category="upcoming",
                    source_status=rec.status,
                    days_offset=(rec.scheduled_date - today).days,
                )
            )
        elif eff == "completed" and rec.next_due_date is not None and rec.next_due_date <= window_end:
            booster_reminders.append(
                VaccinationReminderItem(
                    id=rec.id,
                    pig_id=rec.pig_id,
                    pig_code=pig_code,
                    pig_name=pig_name,
                    vaccine_name=rec.vaccine_name,
                    vaccine_type=rec.vaccine_type,
                    due_date=rec.next_due_date,
                    reminder_category="booster_due",
                    source_status=rec.status,
                    days_offset=(rec.next_due_date - today).days,
                )
            )

    due_today.sort(key=lambda x: x.due_date)
    upcoming.sort(key=lambda x: x.due_date)
    overdue.sort(key=lambda x: x.due_date)
    booster_reminders.sort(key=lambda x: x.due_date)

    return VaccinationRemindersResponse(
        due_today=due_today,
        upcoming=upcoming,
        overdue=overdue,
        booster_reminders=booster_reminders,
    )


@router.get(
    "",
    response_model=PaginatedResponse[VaccinationResponse],
    summary="List vaccination records with search, date/status filters, and sorting",
)
def list_vaccinations(
    pig_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    reminder_filter: str | None = Query(
        default=None,
        pattern="^(completed|upcoming|due_today|overdue|skipped)$",
    ),
    vaccine_name: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    overdue_only: bool = Query(default=False),
    sort_by: str = Query(
        default="id",
        pattern="^(id|scheduled_date|administered_date|next_due_date|vaccine_name|status)$",
    ),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> PaginatedResponse[VaccinationResponse]:
    today = date.today()
    query = db.query(VaccinationRecord).join(PigMaster, VaccinationRecord.pig_id == PigMaster.id)

    if pig_id is not None:
        query = query.filter(VaccinationRecord.pig_id == pig_id)
    if search:
        raw = search.strip()
        term = f"%{raw}%"
        conditions = [
            PigMaster.pig_code.ilike(term),
            PigMaster.name_or_tag.ilike(term),
            VaccinationRecord.vaccine_name.ilike(term),
            VaccinationRecord.disease_target.ilike(term),
            VaccinationRecord.batch_number.ilike(term),
        ]
        if raw.isdigit():
            conditions.append(VaccinationRecord.id == int(raw))
        query = query.filter(or_(*conditions))
    if status_filter:
        query = query.filter(VaccinationRecord.status == status_filter)
    if vaccine_name:
        query = query.filter(VaccinationRecord.vaccine_name.ilike(f"%{vaccine_name.strip()}%"))
    if overdue_only or reminder_filter == "overdue":
        query = query.filter(
            or_(
                VaccinationRecord.status == "overdue",
                (
                    VaccinationRecord.status == "scheduled"
                )
                & VaccinationRecord.scheduled_date.is_not(None)
                & (VaccinationRecord.scheduled_date < today),
            )
        )
    elif reminder_filter == "due_today":
        query = query.filter(
            VaccinationRecord.status == "scheduled",
            VaccinationRecord.scheduled_date == today,
        )
    elif reminder_filter == "upcoming":
        query = query.filter(
            VaccinationRecord.status == "scheduled",
            or_(
                VaccinationRecord.scheduled_date.is_(None),
                VaccinationRecord.scheduled_date > today,
            ),
        )
    elif reminder_filter == "completed":
        query = query.filter(VaccinationRecord.status == "completed")
    elif reminder_filter == "skipped":
        query = query.filter(VaccinationRecord.status == "skipped")

    effective_date_col = func.coalesce(
        VaccinationRecord.administered_date, VaccinationRecord.scheduled_date
    )
    if date_from:
        query = query.filter(effective_date_col >= date_from)
    if date_to:
        query = query.filter(effective_date_col <= date_to)

    sort_map = {
        "id": VaccinationRecord.id,
        "scheduled_date": VaccinationRecord.scheduled_date,
        "administered_date": VaccinationRecord.administered_date,
        "next_due_date": VaccinationRecord.next_due_date,
        "vaccine_name": VaccinationRecord.vaccine_name,
        "status": VaccinationRecord.status,
    }
    order_col = sort_map.get(sort_by, VaccinationRecord.id)
    order_expr = asc(order_col) if sort_order == "asc" else desc(order_col)

    total = query.count()
    items = (
        query.order_by(order_expr, VaccinationRecord.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=[_serialize_vaccination(item, today) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=VaccinationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a vaccination schedule or administration record",
)
def create_vaccination(
    payload: VaccinationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(ROLE_ADMIN, ROLE_VETERINARIAN, ROLE_FARM_MANAGER, ROLE_STAFF)
    ),
) -> VaccinationResponse:
    if not db.query(PigMaster).filter(PigMaster.id == payload.pig_id).first():
        raise HTTPException(status_code=404, detail="Referenced pig not found.")
    if payload.location_id is not None and not (
        db.query(FarmLocation).filter(FarmLocation.id == payload.location_id).first()
    ):
        raise HTTPException(status_code=404, detail="Referenced farm location not found.")

    record = VaccinationRecord(
        pig_id=payload.pig_id,
        location_id=payload.location_id,
        administered_by_user_id=current_user.id if payload.status == "completed" else None,
        vaccine_name=payload.vaccine_name.strip(),
        vaccine_type=payload.vaccine_type.strip() if payload.vaccine_type else None,
        disease_target=payload.disease_target.strip() if payload.disease_target else None,
        dose_number=payload.dose_number,
        dosage_ml=payload.dosage_ml,
        administration_method=(
            payload.administration_method.strip() if payload.administration_method else None
        ),
        batch_number=payload.batch_number.strip() if payload.batch_number else None,
        scheduled_date=payload.scheduled_date,
        administered_date=payload.administered_date,
        next_due_date=payload.next_due_date,
        status=payload.status,
        administered_by=(
            payload.administered_by.strip()
            if payload.administered_by
            else (current_user.full_name if payload.status == "completed" else None)
        ),
        notes=payload.notes,
    )
    db.add(record)
    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="vaccination_records",
        entity_id=record.id,
        details={
            "pig_id": record.pig_id,
            "vaccine_name": record.vaccine_name,
            "status": record.status,
        },
    )
    db.commit()
    db.refresh(record)
    return _serialize_vaccination(record)


@router.get("/{record_id}", response_model=VaccinationResponse, summary="Get vaccination record by ID")
def get_vaccination(
    record_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> VaccinationResponse:
    record = db.query(VaccinationRecord).filter(VaccinationRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Vaccination record not found.")
    return _serialize_vaccination(record)


@router.put("/{record_id}", response_model=VaccinationResponse, summary="Update vaccination record")
def update_vaccination(
    record_id: int,
    payload: VaccinationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(ROLE_ADMIN, ROLE_VETERINARIAN, ROLE_FARM_MANAGER)
    ),
) -> VaccinationResponse:
    record = db.query(VaccinationRecord).filter(VaccinationRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Vaccination record not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "location_id" in updates and updates["location_id"] is not None:
        if not db.query(FarmLocation).filter(FarmLocation.id == updates["location_id"]).first():
            raise HTTPException(status_code=404, detail="Referenced farm location not found.")

    admin_date = updates.get("administered_date", record.administered_date)
    next_due = updates.get("next_due_date", record.next_due_date)
    new_status = updates.get("status", record.status)

    if admin_date and admin_date > date.today():
        raise HTTPException(status_code=422, detail="administered_date cannot be in the future.")
    if next_due and admin_date and next_due < admin_date:
        raise HTTPException(
            status_code=422, detail="next_due_date cannot be earlier than administered_date."
        )
    if new_status == "completed" and admin_date is None:
        raise HTTPException(
            status_code=422, detail="administered_date is required when status is 'completed'."
        )

    for key, value in updates.items():
        if isinstance(value, str) and key != "notes":
            value = value.strip() or None
        setattr(record, key, value)

    if record.status == "completed" and record.administered_by_user_id is None:
        record.administered_by_user_id = current_user.id
        if not record.administered_by:
            record.administered_by = current_user.full_name

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="vaccination_records",
        entity_id=record.id,
        details=updates,
    )
    db.commit()
    db.refresh(record)
    return _serialize_vaccination(record)


@router.patch(
    "/{record_id}/complete",
    response_model=VaccinationResponse,
    summary="Mark a scheduled vaccination as administered/completed",
)
def complete_vaccination(
    record_id: int,
    payload: VaccinationCompleteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(ROLE_ADMIN, ROLE_VETERINARIAN, ROLE_FARM_MANAGER, ROLE_STAFF)
    ),
) -> VaccinationResponse:
    record = db.query(VaccinationRecord).filter(VaccinationRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Vaccination record not found.")

    record.status = "completed"
    record.administered_date = payload.administered_date
    record.administered_by_user_id = current_user.id
    record.administered_by = payload.administered_by or current_user.full_name
    if payload.administration_method is not None:
        record.administration_method = payload.administration_method
    if payload.batch_number is not None:
        record.batch_number = payload.batch_number
    if payload.dosage_ml is not None:
        record.dosage_ml = payload.dosage_ml
    if payload.next_due_date is not None:
        record.next_due_date = payload.next_due_date
    if payload.notes is not None:
        record.notes = payload.notes

    record_audit_log(
        db,
        user_id=current_user.id,
        action="complete",
        entity_type="vaccination_records",
        entity_id=record.id,
        details={
            "administered_date": record.administered_date,
            "next_due_date": record.next_due_date,
        },
    )
    db.commit()
    db.refresh(record)
    return _serialize_vaccination(record)


@router.delete("/{record_id}", response_model=MessageResponse, summary="Delete vaccination record")
def delete_vaccination(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_VETERINARIAN)),
) -> MessageResponse:
    record = db.query(VaccinationRecord).filter(VaccinationRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Vaccination record not found.")

    record_audit_log(
        db,
        user_id=current_user.id,
        action="delete",
        entity_type="vaccination_records",
        entity_id=record.id,
        details={"pig_id": record.pig_id, "vaccine_name": record.vaccine_name},
    )
    db.delete(record)
    db.commit()
    return MessageResponse(message=f"Vaccination record #{record_id} deleted.")
