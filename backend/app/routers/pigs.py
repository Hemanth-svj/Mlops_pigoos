"""Pig Management CRUD, search/filter, safe archival, weight logs, and full history APIs."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from backend.app.core.permissions import (
    ALL_ROLES,
    ROLE_ADMIN,
    ROLE_FARM_MANAGER,
    ROLE_VETERINARIAN,
    require_roles,
)
from backend.app.dependencies import get_db
from backend.app.schemas.common import MessageResponse, PaginatedResponse
from backend.app.schemas.pig import (
    PigCreate,
    PigHistoryResponse,
    PigResponse,
    PigUpdate,
    PigWeightCreate,
    PigWeightResponse,
)
from backend.app.routers.vaccinations import compute_effective_vaccination_status
from backend.app.services.audit_service import record_audit_log
from database.models import (
    BiosecurityEvent,
    BreedMaster,
    BreedingRecord,
    FarmLocation,
    FarrowingRecord,
    HealthTreatmentRecord,
    PigMaster,
    PigWeightLog,
    PurchaseRecord,
    User,
    VaccinationRecord,
)

router = APIRouter(prefix="/pigs", tags=["Pig Management"])


def _validate_pig_references(
    db: Session,
    *,
    breed_id: int | None = None,
    location_id: int | None = None,
    sire_id: int | None = None,
    dam_id: int | None = None,
    self_id: int | None = None,
) -> None:
    if breed_id is not None and not db.query(BreedMaster).filter(BreedMaster.id == breed_id).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Breed not found.")
    if (
        location_id is not None
        and not db.query(FarmLocation).filter(FarmLocation.id == location_id).first()
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm location not found.")
    if sire_id is not None:
        if self_id is not None and sire_id == self_id:
            raise HTTPException(status_code=400, detail="A pig cannot be its own sire.")
        sire = db.query(PigMaster).filter(PigMaster.id == sire_id).first()
        if not sire:
            raise HTTPException(status_code=404, detail="Referenced sire not found.")
        if sire.gender != "male":
            raise HTTPException(status_code=400, detail="Referenced sire must have gender 'male'.")
    if dam_id is not None:
        if self_id is not None and dam_id == self_id:
            raise HTTPException(status_code=400, detail="A pig cannot be its own dam.")
        dam = db.query(PigMaster).filter(PigMaster.id == dam_id).first()
        if not dam:
            raise HTTPException(status_code=404, detail="Referenced dam not found.")
        if dam.gender != "female":
            raise HTTPException(status_code=400, detail="Referenced dam must have gender 'female'.")


@router.get("", response_model=PaginatedResponse[PigResponse], summary="Search, filter, sort, and list pigs")
def list_pigs(
    search: str | None = Query(default=None),
    breed_id: int | None = Query(default=None),
    gender: str | None = Query(default=None),
    health_status: str | None = Query(default=None),
    location_id: int | None = Query(default=None),
    is_active: bool | None = Query(default=True),
    min_age_months: int | None = Query(default=None, ge=0, le=240),
    max_age_months: int | None = Query(default=None, ge=0, le=240),
    sort_by: str = Query(
        default="id",
        pattern="^(id|pig_code|date_of_birth|current_weight_kg|health_status|created_at)$",
    ),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> PaginatedResponse[PigResponse]:
    query = db.query(PigMaster)
    if is_active is not None:
        query = query.filter(PigMaster.is_active.is_(is_active))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(PigMaster.pig_code.ilike(term), PigMaster.name_or_tag.ilike(term))
        )
    if breed_id is not None:
        query = query.filter(PigMaster.breed_id == breed_id)
    if gender:
        query = query.filter(PigMaster.gender == gender)
    if health_status:
        query = query.filter(PigMaster.health_status == health_status)
    if location_id is not None:
        query = query.filter(PigMaster.current_location_id == location_id)

    today = date.today()
    if min_age_months is not None:
        max_dob = today - timedelta(days=int(min_age_months * 30.4375))
        query = query.filter(PigMaster.date_of_birth.is_not(None), PigMaster.date_of_birth <= max_dob)
    if max_age_months is not None:
        min_dob = today - timedelta(days=int((max_age_months + 1) * 30.4375))
        query = query.filter(PigMaster.date_of_birth.is_not(None), PigMaster.date_of_birth >= min_dob)

    sort_columns = {
        "id": PigMaster.id,
        "pig_code": PigMaster.pig_code,
        "date_of_birth": PigMaster.date_of_birth,
        "current_weight_kg": PigMaster.current_weight_kg,
        "health_status": PigMaster.health_status,
        "created_at": PigMaster.created_at,
    }
    order_col = sort_columns.get(sort_by, PigMaster.id)
    order_expr = asc(order_col) if sort_order == "asc" else desc(order_col)

    total = query.count()
    items = (
        query.order_by(order_expr, PigMaster.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.post(
    "",
    response_model=PigResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new individual pig profile",
)
def create_pig(
    payload: PigCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> PigMaster:
    code = payload.pig_code.strip()
    if db.query(PigMaster).filter(PigMaster.pig_code == code).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Pig ID '{code}' already exists.",
        )

    _validate_pig_references(
        db,
        breed_id=payload.breed_id,
        location_id=payload.current_location_id,
        sire_id=payload.sire_id,
        dam_id=payload.dam_id,
    )

    pig = PigMaster(
        pig_code=code,
        name_or_tag=payload.name_or_tag,
        breed_id=payload.breed_id,
        sire_id=payload.sire_id,
        dam_id=payload.dam_id,
        current_location_id=payload.current_location_id,
        gender=payload.gender,
        pig_category=payload.pig_category,
        date_of_birth=payload.date_of_birth,
        acquisition_date=payload.acquisition_date,
        acquisition_source=payload.acquisition_source,
        current_weight_kg=payload.current_weight_kg,
        health_status=payload.health_status,
        reproductive_status=payload.reproductive_status,
        parity_count=payload.parity_count,
        notes=payload.notes,
    )
    db.add(pig)
    db.flush()

    if payload.current_weight_kg is not None:
        db.add(
            PigWeightLog(
                pig_id=pig.id,
                measured_date=payload.acquisition_date or date.today(),
                weight_kg=payload.current_weight_kg,
                measurement_method="scale",
                notes="Initial weight recorded at registration",
            )
        )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="pig_master",
        entity_id=pig.id,
        details={"pig_code": pig.pig_code, "breed_id": pig.breed_id, "gender": pig.gender},
    )
    db.commit()
    db.refresh(pig)
    return pig


@router.get("/{pig_id}", response_model=PigResponse, summary="Get individual pig profile")
def get_pig(
    pig_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> PigMaster:
    pig = db.query(PigMaster).filter(PigMaster.id == pig_id).first()
    if not pig:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pig not found.")
    return pig


@router.put("/{pig_id}", response_model=PigResponse, summary="Update pig profile")
def update_pig(
    pig_id: int,
    payload: PigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> PigMaster:
    pig = db.query(PigMaster).filter(PigMaster.id == pig_id).first()
    if not pig:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pig not found.")

    updates = payload.model_dump(exclude_unset=True)
    _validate_pig_references(
        db,
        breed_id=updates.get("breed_id"),
        location_id=updates.get("current_location_id"),
        sire_id=updates.get("sire_id"),
        dam_id=updates.get("dam_id"),
        self_id=pig_id,
    )

    new_dob = updates.get("date_of_birth", pig.date_of_birth)
    new_acq = updates.get("acquisition_date", pig.acquisition_date)
    today = date.today()
    if new_dob and new_dob > today:
        raise HTTPException(status_code=422, detail="date_of_birth cannot be in the future.")
    if new_acq and new_acq > today:
        raise HTTPException(status_code=422, detail="acquisition_date cannot be in the future.")
    if new_dob and new_acq and new_acq < new_dob:
        raise HTTPException(
            status_code=422, detail="acquisition_date cannot be earlier than date_of_birth."
        )

    for key, value in updates.items():
        setattr(pig, key, value)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="pig_master",
        entity_id=pig.id,
        details=updates,
    )
    db.commit()
    db.refresh(pig)
    return pig


@router.delete(
    "/{pig_id}",
    response_model=MessageResponse,
    summary="Delete an unlinked pig or safely archive/deactivate when history exists",
)
def delete_or_archive_pig(
    pig_id: int,
    archive: bool = Query(default=False, description="Set true to safely deactivate instead of deleting"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> MessageResponse:
    pig = db.query(PigMaster).filter(PigMaster.id == pig_id).first()
    if not pig:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pig not found.")

    linked_counts = {
        "breeding": db.query(BreedingRecord)
        .filter(or_(BreedingRecord.sow_id == pig_id, BreedingRecord.boar_id == pig_id))
        .count(),
        "farrowing": db.query(FarrowingRecord).filter(FarrowingRecord.sow_id == pig_id).count(),
        "vaccinations": db.query(VaccinationRecord).filter(VaccinationRecord.pig_id == pig_id).count(),
        "health": db.query(HealthTreatmentRecord).filter(HealthTreatmentRecord.pig_id == pig_id).count(),
        "biosecurity": db.query(BiosecurityEvent).filter(BiosecurityEvent.pig_id == pig_id).count(),
        "offspring": db.query(PigMaster)
        .filter(or_(PigMaster.sire_id == pig_id, PigMaster.dam_id == pig_id))
        .count(),
    }
    has_important_links = any(count > 0 for count in linked_counts.values())

    if archive:
        pig.is_active = False
        record_audit_log(
            db,
            user_id=current_user.id,
            action="deactivate",
            entity_type="pig_master",
            entity_id=pig.id,
            details={"pig_code": pig.pig_code, "reason": "archived"},
        )
        db.commit()
        return MessageResponse(message=f"Pig '{pig.pig_code}' safely archived (is_active=false).")

    if has_important_links:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot hard-delete pig '{pig.pig_code}' because linked records exist "
                f"({linked_counts}). Pass '?archive=true' to safely deactivate this animal."
            ),
        )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="delete",
        entity_type="pig_master",
        entity_id=pig.id,
        details={"pig_code": pig.pig_code},
    )
    db.delete(pig)
    db.commit()
    return MessageResponse(message=f"Pig '{pig.pig_code}' deleted.")


@router.get("/{pig_id}/history", response_model=PigHistoryResponse, summary="Get full pig history")
def get_pig_history(
    pig_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> PigHistoryResponse:
    pig = db.query(PigMaster).filter(PigMaster.id == pig_id).first()
    if not pig:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pig not found.")

    weights = (
        db.query(PigWeightLog)
        .filter(PigWeightLog.pig_id == pig_id)
        .order_by(PigWeightLog.measured_date.desc(), PigWeightLog.id.desc())
        .all()
    )
    breedings = (
        db.query(BreedingRecord)
        .filter(or_(BreedingRecord.sow_id == pig_id, BreedingRecord.boar_id == pig_id))
        .order_by(BreedingRecord.cycle_number.desc(), BreedingRecord.id.desc())
        .all()
    )
    farrowings = (
        db.query(FarrowingRecord)
        .filter(FarrowingRecord.sow_id == pig_id)
        .order_by(FarrowingRecord.actual_farrowing_date.desc())
        .all()
    )
    vaccines = (
        db.query(VaccinationRecord)
        .filter(VaccinationRecord.pig_id == pig_id)
        .order_by(VaccinationRecord.id.desc())
        .all()
    )
    health_logs = (
        db.query(HealthTreatmentRecord)
        .filter(HealthTreatmentRecord.pig_id == pig_id)
        .order_by(HealthTreatmentRecord.record_date.desc(), HealthTreatmentRecord.id.desc())
        .all()
    )
    bio_events = (
        db.query(BiosecurityEvent)
        .filter(BiosecurityEvent.pig_id == pig_id)
        .order_by(BiosecurityEvent.event_date.desc())
        .all()
    )

    can_view_purchase_details = current_user.role in (
        ROLE_ADMIN,
        ROLE_FARM_MANAGER,
        ROLE_VETERINARIAN,
    )
    pig_purchases = []
    if can_view_purchase_details:
        purchase_rows = (
            db.query(PurchaseRecord)
            .filter(PurchaseRecord.pig_id == pig_id)
            .order_by(PurchaseRecord.purchase_date.desc(), PurchaseRecord.id.desc())
            .all()
        )
        pig_purchases = [
            {
                "id": pr.id,
                "purchase_code": pr.purchase_code,
                "purchase_date": pr.purchase_date,
                "supplier_id": pr.supplier_id,
                "supplier_name": pr.supplier.supplier_name if pr.supplier else pr.supplier_name,
                "unit_cost": pr.unit_cost,
                "final_amount": round(
                    pr.final_amount if pr.final_amount is not None else pr.total_cost, 2
                ),
                "payment_status": pr.payment_status,
                "batch_or_invoice_no": pr.batch_or_invoice_no,
                "item_name": pr.item_name,
            }
            for pr in purchase_rows
        ]

    return PigHistoryResponse(
        pig=PigResponse.model_validate(pig),
        weight_logs=[PigWeightResponse.model_validate(w) for w in weights],
        breeding_records=[
            {
                "id": b.id,
                "sow_id": b.sow_id,
                "boar_id": b.boar_id,
                "cycle_number": b.cycle_number,
                "lifecycle_stage": b.lifecycle_stage,
                "heat_detected_date": b.heat_detected_date,
                "mating_date": b.mating_date,
                "mating_type": b.mating_type,
                "pregnancy_confirmed": b.pregnancy_confirmed,
                "expected_farrowing_date": b.expected_farrowing_date,
                "conception_success": b.conception_success,
                "weaning_date": b.weaning_date,
            }
            for b in breedings
        ],
        farrowing_records=[
            {
                "id": f.id,
                "breeding_record_id": f.breeding_record_id,
                "actual_farrowing_date": f.actual_farrowing_date,
                "total_born": f.total_born,
                "born_alive": f.born_alive,
                "stillborn": f.stillborn,
                "mummified": f.mummified,
                "weaned_count": f.weaned_count,
                "weaning_date": f.weaning_date,
            }
            for f in farrowings
        ],
        vaccination_records=[
            {
                "id": v.id,
                "vaccine_name": v.vaccine_name,
                "vaccine_type": v.vaccine_type,
                "disease_target": v.disease_target,
                "dose_number": v.dose_number,
                "dosage_ml": v.dosage_ml,
                "administration_method": v.administration_method,
                "batch_number": v.batch_number,
                "scheduled_date": v.scheduled_date,
                "administered_date": v.administered_date,
                "next_due_date": v.next_due_date,
                "administered_by": v.administered_by,
                "status": v.status,
                "effective_status": compute_effective_vaccination_status(v),
                "notes": v.notes,
            }
            for v in vaccines
        ],
        health_treatment_records=[
            {
                "id": h.id,
                "related_health_record_id": h.related_health_record_id,
                "record_date": h.record_date,
                "event_type": h.event_type,
                "symptoms": h.symptoms,
                "suspected_condition": h.suspected_condition,
                "diagnosis": h.diagnosis,
                "severity": h.severity,
                "health_status_recorded": h.health_status_recorded,
                "treatment_given": h.treatment_given,
                "medication_name": h.medication_name,
                "dosage": h.dosage,
                "withdrawal_days": h.withdrawal_days,
                "treatment_end_date": h.treatment_end_date,
                "body_temperature_c": h.body_temperature_c,
                "outcome_status": h.outcome_status,
                "veterinarian_name": h.veterinarian_name,
                "administered_by": h.administered_by,
                "recorded_by": h.recorded_by,
                "quarantine_reason": h.quarantine_reason,
                "quarantine_release_date": h.quarantine_release_date,
                "notes": h.notes,
            }
            for h in health_logs
        ],
        biosecurity_events=[
            {
                "id": e.id,
                "event_date": e.event_date,
                "event_category": e.event_category,
                "severity": e.severity,
                "description": e.description,
                "resolved": e.resolved,
            }
            for e in bio_events
        ],
        purchase_records=pig_purchases,
        purchase_visibility_restricted=not can_view_purchase_details,
    )


@router.post(
    "/{pig_id}/weights",
    response_model=PigWeightResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a new weight measurement for a pig",
)
def add_pig_weight(
    pig_id: int,
    payload: PigWeightCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> PigWeightLog:
    pig = db.query(PigMaster).filter(PigMaster.id == pig_id).first()
    if not pig:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pig not found.")

    latest_existing = (
        db.query(PigWeightLog)
        .filter(PigWeightLog.pig_id == pig_id)
        .order_by(PigWeightLog.measured_date.desc())
        .first()
    )
    weight_entry = PigWeightLog(
        pig_id=pig_id,
        measured_date=payload.measured_date,
        weight_kg=payload.weight_kg,
        measurement_method=payload.measurement_method,
        notes=payload.notes,
    )
    db.add(weight_entry)

    if not latest_existing or payload.measured_date >= latest_existing.measured_date:
        pig.current_weight_kg = payload.weight_kg

    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="pig_weight_logs",
        entity_id=weight_entry.id,
        details={"pig_id": pig_id, "weight_kg": payload.weight_kg},
    )
    db.commit()
    db.refresh(weight_entry)
    return weight_entry
