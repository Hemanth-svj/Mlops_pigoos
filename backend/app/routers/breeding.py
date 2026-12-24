"""Breeding Management APIs implementing the 6-stage breeding lifecycle."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session, aliased

from backend.app.core.permissions import (
    ALL_ROLES,
    ROLE_ADMIN,
    ROLE_FARM_MANAGER,
    ROLE_VETERINARIAN,
    require_roles,
)
from backend.app.dependencies import get_db
from backend.app.schemas.breeding import (
    BreedingCreate,
    BreedingResponse,
    BreedingStageTransition,
    BreedingSummaryResponse,
    BreedingUpdate,
    _validate_breeding_date_order,
)
from backend.app.schemas.common import MessageResponse, PaginatedResponse
from backend.app.services.audit_service import record_audit_log
from database.models import BreedMaster, BreedingRecord, FarrowingRecord, PigMaster, User

router = APIRouter(prefix="/breeding", tags=["Breeding Management"])

STAGE_ORDER = {
    "heat": 0,
    "mating": 1,
    "pregnancy": 2,
    "farrowing": 3,
    "weaning": 4,
    "next_breeding": 5,
}

STAGE_TO_SOW_STATUS = {
    "heat": "in_heat",
    "mating": "mated",
    "pregnancy": "pregnant",
    "farrowing": "lactating",
    "weaning": "weaned",
    "next_breeding": "open",
    "closed": "open",
}


def _validate_sow_boar_breed(
    db: Session,
    *,
    sow_id: int,
    boar_id: int | None,
    breed_id: int | None,
) -> tuple[PigMaster, BreedMaster]:
    sow = db.query(PigMaster).filter(PigMaster.id == sow_id).first()
    if not sow:
        raise HTTPException(status_code=404, detail="Sow not found.")
    if sow.gender != "female":
        raise HTTPException(status_code=422, detail="Breeding sow_id must reference a female pig.")
    if not sow.is_active:
        raise HTTPException(status_code=422, detail="Inactive/archived sow cannot enter breeding.")

    if boar_id is not None:
        if boar_id == sow_id:
            raise HTTPException(status_code=422, detail="boar_id cannot match sow_id.")
        boar = db.query(PigMaster).filter(PigMaster.id == boar_id).first()
        if not boar:
            raise HTTPException(status_code=404, detail="Boar not found.")
        if boar.gender != "male":
            raise HTTPException(status_code=422, detail="Breeding boar_id must reference a male pig.")

    resolved_breed_id = breed_id if breed_id is not None else sow.breed_id
    breed = db.query(BreedMaster).filter(BreedMaster.id == resolved_breed_id).first()
    if not breed:
        raise HTTPException(status_code=404, detail="Breed not found.")

    return sow, breed


def _compute_expected_farrowing(mating_date: date | None, breed: BreedMaster) -> date | None:
    if mating_date is None:
        return None
    gestation_days = breed.avg_gestation_days or 114
    return mating_date + timedelta(days=gestation_days)


@router.get(
    "/summary",
    response_model=BreedingSummaryResponse,
    summary="Live Breeding Management KPIs, upcoming farrowings, and recent cycles",
)
def get_breeding_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> BreedingSummaryResponse:
    today = date.today()
    total = db.query(BreedingRecord).count()
    active = (
        db.query(BreedingRecord)
        .filter(BreedingRecord.lifecycle_stage.notin_(["next_breeding", "closed"]))
        .count()
    )
    pregnant_sows = (
        db.query(BreedingRecord)
        .filter(BreedingRecord.lifecycle_stage == "pregnancy")
        .count()
    )
    successful_matings = (
        db.query(BreedingRecord)
        .filter(
            or_(
                BreedingRecord.conception_success.is_(True),
                BreedingRecord.pregnancy_confirmed.is_(True),
            )
        )
        .count()
    )
    unsuccessful_matings = (
        db.query(BreedingRecord)
        .filter(
            or_(
                BreedingRecord.conception_success.is_(False),
                BreedingRecord.pregnancy_confirmed.is_(False),
            )
        )
        .count()
    )
    pending_checks = (
        db.query(BreedingRecord)
        .filter(
            BreedingRecord.lifecycle_stage == "mating",
            BreedingRecord.pregnancy_confirmed.is_(None),
        )
        .count()
    )

    upcoming_rows = (
        db.query(BreedingRecord)
        .filter(
            BreedingRecord.lifecycle_stage == "pregnancy",
            BreedingRecord.expected_farrowing_date.is_not(None),
            BreedingRecord.expected_farrowing_date >= today,
        )
        .order_by(BreedingRecord.expected_farrowing_date.asc())
        .limit(10)
        .all()
    )
    recent_rows = (
        db.query(BreedingRecord).order_by(BreedingRecord.id.desc()).limit(10).all()
    )

    return BreedingSummaryResponse(
        total_breeding_records=total,
        active_breeding_records=active,
        pregnant_sows=pregnant_sows,
        successful_matings=successful_matings,
        unsuccessful_matings=unsuccessful_matings,
        pending_pregnancy_checks=pending_checks,
        upcoming_expected_farrowings=[
            {
                "id": r.id,
                "sow_id": r.sow_id,
                "cycle_number": r.cycle_number,
                "mating_date": r.mating_date,
                "expected_farrowing_date": r.expected_farrowing_date,
                "lifecycle_stage": r.lifecycle_stage,
            }
            for r in upcoming_rows
        ],
        recent_records=[BreedingResponse.model_validate(r) for r in recent_rows],
    )


@router.get("", response_model=PaginatedResponse[BreedingResponse], summary="Search, filter, sort, and list breeding records")
def list_breeding_records(
    search: str | None = Query(default=None),
    sow_id: int | None = Query(default=None),
    boar_id: int | None = Query(default=None),
    breed_id: int | None = Query(default=None),
    lifecycle_stage: str | None = Query(default=None),
    pregnancy_status: str | None = Query(default=None, pattern="^(confirmed|not_pregnant|pending)$"),
    mating_date_from: date | None = Query(default=None),
    mating_date_to: date | None = Query(default=None),
    has_farrowing: bool | None = Query(default=None),
    sort_by: str = Query(
        default="id",
        pattern="^(id|heat_detected_date|mating_date|expected_farrowing_date|lifecycle_stage)$",
    ),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> PaginatedResponse[BreedingResponse]:
    sow_alias = aliased(PigMaster)
    boar_alias = aliased(PigMaster)
    query = db.query(BreedingRecord)

    if search:
        term = f"%{search.strip()}%"
        query = query.outerjoin(sow_alias, BreedingRecord.sow_id == sow_alias.id).outerjoin(
            boar_alias, BreedingRecord.boar_id == boar_alias.id
        )
        filters = [
            sow_alias.pig_code.ilike(term),
            sow_alias.name_or_tag.ilike(term),
            boar_alias.pig_code.ilike(term),
            boar_alias.name_or_tag.ilike(term),
        ]
        if search.strip().isdigit():
            filters.append(BreedingRecord.id == int(search.strip()))
        query = query.filter(or_(*filters))

    if sow_id is not None:
        query = query.filter(BreedingRecord.sow_id == sow_id)
    if boar_id is not None:
        query = query.filter(BreedingRecord.boar_id == boar_id)
    if breed_id is not None:
        query = query.filter(BreedingRecord.breed_id == breed_id)
    if lifecycle_stage:
        query = query.filter(BreedingRecord.lifecycle_stage == lifecycle_stage)
    if pregnancy_status == "confirmed":
        query = query.filter(BreedingRecord.pregnancy_confirmed.is_(True))
    elif pregnancy_status == "not_pregnant":
        query = query.filter(BreedingRecord.pregnancy_confirmed.is_(False))
    elif pregnancy_status == "pending":
        query = query.filter(BreedingRecord.pregnancy_confirmed.is_(None))
    if mating_date_from is not None:
        query = query.filter(BreedingRecord.mating_date >= mating_date_from)
    if mating_date_to is not None:
        query = query.filter(BreedingRecord.mating_date <= mating_date_to)
    if has_farrowing is True:
        query = query.filter(BreedingRecord.farrowing_record.has())
    elif has_farrowing is False:
        query = query.filter(~BreedingRecord.farrowing_record.has())

    sort_map = {
        "id": BreedingRecord.id,
        "heat_detected_date": BreedingRecord.heat_detected_date,
        "mating_date": BreedingRecord.mating_date,
        "expected_farrowing_date": BreedingRecord.expected_farrowing_date,
        "lifecycle_stage": BreedingRecord.lifecycle_stage,
    }
    order_col = sort_map.get(sort_by, BreedingRecord.id)
    order_expr = asc(order_col) if sort_order == "asc" else desc(order_col)

    total = query.count()
    items = (
        query.order_by(order_expr, BreedingRecord.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.post(
    "",
    response_model=BreedingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new breeding cycle record",
)
def create_breeding_record(
    payload: BreedingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> BreedingRecord:
    sow, breed = _validate_sow_boar_breed(
        db, sow_id=payload.sow_id, boar_id=payload.boar_id, breed_id=payload.breed_id
    )

    active_cycle = (
        db.query(BreedingRecord)
        .filter(
            BreedingRecord.sow_id == sow.id,
            BreedingRecord.lifecycle_stage.notin_(["next_breeding", "closed"]),
        )
        .first()
    )
    if active_cycle is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Sow already has an active breeding record (#{active_cycle.id} at stage "
                f"'{active_cycle.lifecycle_stage}'). Complete or close it before starting a new cycle."
            ),
        )

    if payload.lifecycle_stage in ("mating", "pregnancy", "farrowing", "weaning", "next_breeding"):
        if payload.mating_date is None:
            raise HTTPException(
                status_code=422,
                detail=f"mating_date is required when initializing at stage '{payload.lifecycle_stage}'.",
            )
    if payload.lifecycle_stage in ("pregnancy", "farrowing", "weaning") and payload.pregnancy_confirmed is False:
        raise HTTPException(
            status_code=422,
            detail=f"Cannot initialize at stage '{payload.lifecycle_stage}' when pregnancy_confirmed is false.",
        )

    cycle_number = payload.cycle_number
    if cycle_number is None:
        max_cycle = (
            db.query(BreedingRecord.cycle_number)
            .filter(BreedingRecord.sow_id == sow.id)
            .order_by(BreedingRecord.cycle_number.desc())
            .first()
        )
        cycle_number = (max_cycle[0] + 1) if max_cycle else 1

    expected_farrowing = payload.expected_farrowing_date or _compute_expected_farrowing(
        payload.mating_date, breed
    )

    record = BreedingRecord(
        sow_id=sow.id,
        boar_id=payload.boar_id,
        breed_id=breed.id,
        cycle_number=cycle_number,
        lifecycle_stage=payload.lifecycle_stage,
        heat_detected_date=payload.heat_detected_date,
        mating_date=payload.mating_date,
        mating_type=payload.mating_type,
        sire_reference=payload.sire_reference,
        pregnancy_check_date=payload.pregnancy_check_date,
        pregnancy_confirmed=payload.pregnancy_confirmed,
        expected_farrowing_date=expected_farrowing,
        conception_success=payload.conception_success,
        weaning_date=payload.weaning_date,
        next_recommended_breeding_date=payload.next_recommended_breeding_date,
        remarks=payload.remarks,
    )
    db.add(record)
    sow.reproductive_status = STAGE_TO_SOW_STATUS.get(payload.lifecycle_stage, sow.reproductive_status)
    db.flush()

    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="breeding_records",
        entity_id=record.id,
        details={
            "sow_id": record.sow_id,
            "boar_id": record.boar_id,
            "lifecycle_stage": record.lifecycle_stage,
        },
    )
    db.commit()
    db.refresh(record)
    return record


@router.get("/{record_id}", response_model=BreedingResponse, summary="Get breeding record by ID")
def get_breeding_record(
    record_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> BreedingRecord:
    record = db.query(BreedingRecord).filter(BreedingRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Breeding record not found.")
    return record


@router.put("/{record_id}", response_model=BreedingResponse, summary="Update breeding record fields")
def update_breeding_record(
    record_id: int,
    payload: BreedingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)
    ),
) -> BreedingRecord:
    record = db.query(BreedingRecord).filter(BreedingRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Breeding record not found.")

    updates = payload.model_dump(exclude_unset=True)
    if current_user.role == ROLE_VETERINARIAN:
        vet_allowed = {
            "pregnancy_check_date",
            "pregnancy_confirmed",
            "conception_success",
            "expected_farrowing_date",
            "remarks",
        }
        disallowed = set(updates.keys()) - vet_allowed
        if disallowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Veterinarians may only update pregnancy-related fields, not: {', '.join(sorted(disallowed))}.",
            )
    _sow, breed = _validate_sow_boar_breed(
        db,
        sow_id=record.sow_id,
        boar_id=updates.get("boar_id", record.boar_id),
        breed_id=updates.get("breed_id", record.breed_id),
    )

    merged_dates = {
        "heat_detected_date": updates.get("heat_detected_date", record.heat_detected_date),
        "mating_date": updates.get("mating_date", record.mating_date),
        "pregnancy_check_date": updates.get("pregnancy_check_date", record.pregnancy_check_date),
        "expected_farrowing_date": updates.get(
            "expected_farrowing_date", record.expected_farrowing_date
        ),
        "weaning_date": updates.get("weaning_date", record.weaning_date),
        "next_recommended_breeding_date": updates.get(
            "next_recommended_breeding_date", record.next_recommended_breeding_date
        ),
    }
    try:
        _validate_breeding_date_order(**merged_dates)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if (
        "mating_date" in updates
        and updates["mating_date"] is not None
        and "expected_farrowing_date" not in updates
        and record.expected_farrowing_date is None
    ):
        updates["expected_farrowing_date"] = _compute_expected_farrowing(
            updates["mating_date"], breed
        )

    for key, value in updates.items():
        setattr(record, key, value)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="breeding_records",
        entity_id=record.id,
        details=updates,
    )
    db.commit()
    db.refresh(record)
    return record


@router.patch(
    "/{record_id}/stage",
    response_model=BreedingResponse,
    summary="Advance breeding record along the Heat -> Mating -> Pregnancy -> Farrowing -> Weaning -> Next Breeding lifecycle",
)
def transition_breeding_stage(
    record_id: int,
    payload: BreedingStageTransition,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)
    ),
) -> BreedingRecord:
    record = db.query(BreedingRecord).filter(BreedingRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Breeding record not found.")

    current_stage = record.lifecycle_stage
    target_stage = payload.target_stage

    if current_user.role == ROLE_VETERINARIAN:
        if not (current_stage == "mating" and target_stage in ("pregnancy", "closed")):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Veterinarians may only record pregnancy check transitions from 'mating' to 'pregnancy' or 'closed'.",
            )

    if current_stage in ("next_breeding", "closed"):
        raise HTTPException(
            status_code=422,
            detail=f"Breeding record is already in terminal stage '{current_stage}'.",
        )

    if target_stage != "closed":
        if STAGE_ORDER[target_stage] < STAGE_ORDER[current_stage]:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid backwards transition from '{current_stage}' to '{target_stage}'.",
            )
        if STAGE_ORDER[target_stage] > STAGE_ORDER[current_stage] + 1:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Cannot skip lifecycle stages from '{current_stage}' directly to "
                    f"'{target_stage}'."
                ),
            )

    sow, breed = _validate_sow_boar_breed(
        db,
        sow_id=record.sow_id,
        boar_id=payload.boar_id if payload.boar_id is not None else record.boar_id,
        breed_id=record.breed_id,
    )

    mating_date = payload.mating_date or record.mating_date
    pregnancy_check_date = payload.pregnancy_check_date or record.pregnancy_check_date
    pregnancy_confirmed = (
        payload.pregnancy_confirmed
        if payload.pregnancy_confirmed is not None
        else record.pregnancy_confirmed
    )
    conception_success = (
        payload.conception_success
        if payload.conception_success is not None
        else record.conception_success
    )
    weaning_date = payload.weaning_date or record.weaning_date
    next_rec_date = payload.next_recommended_breeding_date or record.next_recommended_breeding_date
    expected_farrowing = payload.expected_farrowing_date or record.expected_farrowing_date

    if target_stage == "mating" and mating_date is None:
        raise HTTPException(status_code=422, detail="mating_date is required to enter 'mating'.")
    if target_stage == "pregnancy":
        if mating_date is None:
            raise HTTPException(status_code=422, detail="mating_date must be set before 'pregnancy'.")
        if pregnancy_confirmed is False:
            raise HTTPException(
                status_code=422,
                detail="Cannot enter 'pregnancy' when pregnancy_confirmed is false; transition to 'closed' instead.",
            )
        if pregnancy_confirmed is None:
            pregnancy_confirmed = True
        if conception_success is None:
            conception_success = True
    if target_stage == "closed":
        if pregnancy_confirmed is None:
            pregnancy_confirmed = False
        if conception_success is None:
            conception_success = False
    if target_stage == "weaning" and weaning_date is None:
        raise HTTPException(status_code=422, detail="weaning_date is required to enter 'weaning'.")

    if expected_farrowing is None and mating_date is not None:
        expected_farrowing = _compute_expected_farrowing(mating_date, breed)

    try:
        _validate_breeding_date_order(
            heat_detected_date=record.heat_detected_date,
            mating_date=mating_date,
            pregnancy_check_date=pregnancy_check_date,
            expected_farrowing_date=expected_farrowing,
            weaning_date=weaning_date,
            next_recommended_breeding_date=next_rec_date,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    record.lifecycle_stage = target_stage
    if payload.boar_id is not None:
        record.boar_id = payload.boar_id
    if payload.mating_type is not None:
        record.mating_type = payload.mating_type
    record.mating_date = mating_date
    record.pregnancy_check_date = pregnancy_check_date
    record.pregnancy_confirmed = pregnancy_confirmed
    record.conception_success = conception_success
    record.expected_farrowing_date = expected_farrowing
    record.weaning_date = weaning_date
    record.next_recommended_breeding_date = next_rec_date
    if payload.remarks is not None:
        record.remarks = payload.remarks

    sow.reproductive_status = STAGE_TO_SOW_STATUS.get(target_stage, sow.reproductive_status)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="stage_transition",
        entity_type="breeding_records",
        entity_id=record.id,
        details={"from_stage": current_stage, "to_stage": target_stage},
    )
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{record_id}", response_model=MessageResponse, summary="Delete breeding record")
def delete_breeding_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> MessageResponse:
    record = db.query(BreedingRecord).filter(BreedingRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Breeding record not found.")
    if record.farrowing_record is not None:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete breeding record with a linked farrowing record.",
        )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="delete",
        entity_type="breeding_records",
        entity_id=record.id,
        details={"sow_id": record.sow_id, "cycle_number": record.cycle_number},
    )
    db.delete(record)
    db.commit()
    return MessageResponse(message=f"Breeding record #{record_id} deleted.")
