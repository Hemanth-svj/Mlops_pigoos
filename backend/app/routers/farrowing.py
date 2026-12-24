"""Farrowing Management CRUD, summary, and detail endpoints with breeding/sow synchronization."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, func, or_
from sqlalchemy.orm import Session

from backend.app.core.permissions import ALL_ROLES, ROLE_ADMIN, ROLE_FARM_MANAGER, require_roles
from backend.app.dependencies import get_db
from backend.app.schemas.common import MessageResponse, PaginatedResponse
from backend.app.schemas.farrowing import (
    FarrowingCreate,
    FarrowingDetailResponse,
    FarrowingResponse,
    FarrowingSummaryResponse,
    FarrowingUpdate,
    _validate_farrowing_counts_and_dates,
)
from backend.app.services.audit_service import record_audit_log
from database.models import BreedingRecord, FarmLocation, FarrowingRecord, PigMaster, User

router = APIRouter(prefix="/farrowing", tags=["Farrowing Management"])


@router.get(
    "/summary",
    response_model=FarrowingSummaryResponse,
    summary="Live Farrowing Management KPIs, upcoming farrowing queue, and recent litters",
)
def get_farrowing_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> FarrowingSummaryResponse:
    today = date.today()
    agg = (
        db.query(
            func.count(FarrowingRecord.id),
            func.coalesce(func.sum(FarrowingRecord.total_born), 0),
            func.coalesce(func.sum(FarrowingRecord.born_alive), 0),
            func.avg(FarrowingRecord.total_born),
        )
        .first()
    )

    total_farrowings = int(agg[0] or 0) if agg else 0
    total_piglets_born = int(agg[1] or 0) if agg else 0
    total_born_alive = int(agg[2] or 0) if agg else 0
    avg_litter_size = (
        round(float(agg[3]), 2) if agg and total_farrowings > 0 and agg[3] is not None else None
    )

    upcoming_rows = (
        db.query(BreedingRecord)
        .filter(
            BreedingRecord.lifecycle_stage == "pregnancy",
            ~BreedingRecord.farrowing_record.has(),
            BreedingRecord.expected_farrowing_date.is_not(None),
            BreedingRecord.expected_farrowing_date >= today,
        )
        .order_by(BreedingRecord.expected_farrowing_date.asc())
        .all()
    )

    recent_rows = (
        db.query(FarrowingRecord)
        .order_by(FarrowingRecord.actual_farrowing_date.desc(), FarrowingRecord.id.desc())
        .limit(10)
        .all()
    )

    return FarrowingSummaryResponse(
        total_farrowing_records=total_farrowings,
        upcoming_farrowing_events=len(upcoming_rows),
        completed_farrowing_records=total_farrowings,
        total_piglets_born=total_piglets_born,
        total_born_alive=total_born_alive,
        avg_litter_size=avg_litter_size,
        upcoming_events=[
            {
                "breeding_record_id": r.id,
                "sow_id": r.sow_id,
                "cycle_number": r.cycle_number,
                "expected_farrowing_date": r.expected_farrowing_date,
                "mating_date": r.mating_date,
            }
            for r in upcoming_rows[:10]
        ],
        recent_records=[FarrowingResponse.model_validate(r) for r in recent_rows],
    )


@router.get("", response_model=PaginatedResponse[FarrowingResponse], summary="Search, filter, sort, and list farrowing records")
def list_farrowing_records(
    search: str | None = Query(default=None),
    sow_id: int | None = Query(default=None),
    breeding_record_id: int | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    farrowing_status: str | None = Query(default=None, pattern="^(farrowed|weaned)$"),
    sort_by: str = Query(
        default="actual_farrowing_date",
        pattern="^(id|actual_farrowing_date|total_born|born_alive)$",
    ),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> PaginatedResponse[FarrowingResponse]:
    query = db.query(FarrowingRecord)
    if search:
        term = f"%{search.strip()}%"
        query = query.join(PigMaster, FarrowingRecord.sow_id == PigMaster.id)
        filters = [PigMaster.pig_code.ilike(term), PigMaster.name_or_tag.ilike(term)]
        if search.strip().isdigit():
            filters.append(FarrowingRecord.id == int(search.strip()))
            filters.append(FarrowingRecord.breeding_record_id == int(search.strip()))
        query = query.filter(or_(*filters))

    if sow_id is not None:
        query = query.filter(FarrowingRecord.sow_id == sow_id)
    if breeding_record_id is not None:
        query = query.filter(FarrowingRecord.breeding_record_id == breeding_record_id)
    if date_from is not None:
        query = query.filter(FarrowingRecord.actual_farrowing_date >= date_from)
    if date_to is not None:
        query = query.filter(FarrowingRecord.actual_farrowing_date <= date_to)
    if farrowing_status == "weaned":
        query = query.filter(FarrowingRecord.weaning_date.is_not(None))
    elif farrowing_status == "farrowed":
        query = query.filter(FarrowingRecord.weaning_date.is_(None))

    sort_map = {
        "id": FarrowingRecord.id,
        "actual_farrowing_date": FarrowingRecord.actual_farrowing_date,
        "total_born": FarrowingRecord.total_born,
        "born_alive": FarrowingRecord.born_alive,
    }
    order_col = sort_map.get(sort_by, FarrowingRecord.actual_farrowing_date)
    order_expr = asc(order_col) if sort_order == "asc" else desc(order_col)

    total = query.count()
    items = (
        query.order_by(order_expr, FarrowingRecord.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.post(
    "",
    response_model=FarrowingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a farrowing event linked to breeding record and sow",
)
def create_farrowing_record(
    payload: FarrowingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> FarrowingRecord:
    breeding = (
        db.query(BreedingRecord)
        .filter(BreedingRecord.id == payload.breeding_record_id)
        .first()
    )
    if not breeding:
        raise HTTPException(status_code=404, detail="Referenced breeding record not found.")
    if breeding.farrowing_record is not None:
        raise HTTPException(
            status_code=409,
            detail="A farrowing record already exists for this breeding_record_id.",
        )
    if breeding.sow_id != payload.sow_id:
        raise HTTPException(
            status_code=422,
            detail="sow_id does not match the sow linked to the breeding record.",
        )
    if breeding.lifecycle_stage in ("heat", "closed") or breeding.pregnancy_confirmed is False:
        raise HTTPException(
            status_code=422,
            detail=f"Cannot record farrowing for breeding record in stage '{breeding.lifecycle_stage}'.",
        )
    if breeding.mating_date and payload.actual_farrowing_date < breeding.mating_date:
        raise HTTPException(
            status_code=422,
            detail="actual_farrowing_date cannot be earlier than the breeding mating_date.",
        )

    if payload.farrowing_pen_id is not None:
        pen = db.query(FarmLocation).filter(FarmLocation.id == payload.farrowing_pen_id).first()
        if not pen:
            raise HTTPException(status_code=404, detail="Farrowing pen location not found.")

    sow = db.query(PigMaster).filter(PigMaster.id == payload.sow_id).first()
    if not sow:
        raise HTTPException(status_code=404, detail="Sow not found.")

    record = FarrowingRecord(
        breeding_record_id=payload.breeding_record_id,
        sow_id=payload.sow_id,
        farrowing_pen_id=payload.farrowing_pen_id,
        recorded_by_user_id=current_user.id,
        actual_farrowing_date=payload.actual_farrowing_date,
        total_born=payload.total_born,
        born_alive=payload.born_alive,
        stillborn=payload.stillborn,
        mummified=payload.mummified,
        male_piglets=payload.male_piglets,
        female_piglets=payload.female_piglets,
        avg_birth_weight_kg=payload.avg_birth_weight_kg,
        weaning_date=payload.weaning_date,
        weaned_count=payload.weaned_count,
        avg_weaning_weight_kg=payload.avg_weaning_weight_kg,
        post_farrowing_sow_condition=payload.post_farrowing_sow_condition,
        assistance_required=payload.assistance_required,
        notes=payload.notes,
    )
    db.add(record)

    # Synchronize breeding lifecycle, sow parity, and reproductive status transactionally
    breeding.pregnancy_confirmed = True
    breeding.conception_success = True
    if payload.weaning_date is not None:
        breeding.lifecycle_stage = "weaning"
        breeding.weaning_date = payload.weaning_date
        sow.reproductive_status = "weaned"
    else:
        breeding.lifecycle_stage = "farrowing"
        sow.reproductive_status = "lactating"
    sow.parity_count = (sow.parity_count or 0) + 1

    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="farrowing_records",
        entity_id=record.id,
        details={
            "breeding_record_id": record.breeding_record_id,
            "sow_id": record.sow_id,
            "total_born": record.total_born,
            "born_alive": record.born_alive,
        },
    )
    db.commit()
    db.refresh(record)
    return record


@router.get(
    "/{record_id}/details",
    response_model=FarrowingDetailResponse,
    summary="Get full farrowing details with sow summary and linked breeding record",
)
def get_farrowing_details(
    record_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> FarrowingDetailResponse:
    record = db.query(FarrowingRecord).filter(FarrowingRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Farrowing record not found.")

    sow = record.sow
    br = record.breeding_record
    pen = record.farrowing_pen
    recorder = (
        db.query(User).filter(User.id == record.recorded_by_user_id).first()
        if record.recorded_by_user_id
        else None
    )

    return FarrowingDetailResponse(
        farrowing=FarrowingResponse.model_validate(record),
        sow={
            "id": sow.id,
            "pig_code": sow.pig_code,
            "name_or_tag": sow.name_or_tag,
            "breed_id": sow.breed_id,
            "parity_count": sow.parity_count,
            "health_status": sow.health_status,
            "reproductive_status": sow.reproductive_status,
        },
        breeding_record={
            "id": br.id,
            "cycle_number": br.cycle_number,
            "boar_id": br.boar_id,
            "heat_detected_date": br.heat_detected_date,
            "mating_date": br.mating_date,
            "mating_type": br.mating_type,
            "pregnancy_check_date": br.pregnancy_check_date,
            "expected_farrowing_date": br.expected_farrowing_date,
            "lifecycle_stage": br.lifecycle_stage,
        },
        pen_name=pen.name if pen else None,
        recorded_by_name=recorder.full_name if recorder else None,
    )


@router.get("/{record_id}", response_model=FarrowingResponse, summary="Get farrowing record by ID")
def get_farrowing_record(
    record_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> FarrowingRecord:
    record = db.query(FarrowingRecord).filter(FarrowingRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Farrowing record not found.")
    return record


@router.put("/{record_id}", response_model=FarrowingResponse, summary="Update farrowing or weaning details")
def update_farrowing_record(
    record_id: int,
    payload: FarrowingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> FarrowingRecord:
    record = db.query(FarrowingRecord).filter(FarrowingRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Farrowing record not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "farrowing_pen_id" in updates and updates["farrowing_pen_id"] is not None:
        if not db.query(FarmLocation).filter(FarmLocation.id == updates["farrowing_pen_id"]).first():
            raise HTTPException(status_code=404, detail="Farrowing pen location not found.")

    total_born = updates.get("total_born", record.total_born)
    born_alive = updates.get("born_alive", record.born_alive)
    stillborn = updates.get("stillborn", record.stillborn)
    mummified = updates.get("mummified", record.mummified)
    male_piglets = updates.get("male_piglets", record.male_piglets)
    female_piglets = updates.get("female_piglets", record.female_piglets)
    actual_date = updates.get("actual_farrowing_date", record.actual_farrowing_date)
    weaning_date = updates.get("weaning_date", record.weaning_date)
    weaned_count = updates.get("weaned_count", record.weaned_count)

    try:
        _validate_farrowing_counts_and_dates(
            total_born=total_born,
            born_alive=born_alive,
            stillborn=stillborn,
            mummified=mummified,
            male_piglets=male_piglets,
            female_piglets=female_piglets,
            actual_farrowing_date=actual_date,
            weaning_date=weaning_date,
            weaned_count=weaned_count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if record.breeding_record and record.breeding_record.mating_date and actual_date < record.breeding_record.mating_date:
        raise HTTPException(
            status_code=422,
            detail="actual_farrowing_date cannot be earlier than the breeding mating_date.",
        )

    for key, value in updates.items():
        setattr(record, key, value)

    if weaning_date is not None and record.breeding_record:
        record.breeding_record.weaning_date = weaning_date
        if record.breeding_record.lifecycle_stage == "farrowing":
            record.breeding_record.lifecycle_stage = "weaning"
        if record.sow:
            record.sow.reproductive_status = "weaned"

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="farrowing_records",
        entity_id=record.id,
        details=updates,
    )
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{record_id}", response_model=MessageResponse, summary="Delete farrowing record")
def delete_farrowing_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> MessageResponse:
    record = db.query(FarrowingRecord).filter(FarrowingRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Farrowing record not found.")

    sow = record.sow
    if sow and (sow.parity_count or 0) > 0:
        sow.parity_count -= 1

    record_audit_log(
        db,
        user_id=current_user.id,
        action="delete",
        entity_type="farrowing_records",
        entity_id=record.id,
        details={"sow_id": record.sow_id, "breeding_record_id": record.breeding_record_id},
    )
    db.delete(record)
    db.commit()
    return MessageResponse(message=f"Farrowing record #{record_id} deleted.")
