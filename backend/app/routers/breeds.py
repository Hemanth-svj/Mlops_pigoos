"""Breed Management CRUD and live database performance endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from backend.app.core.permissions import ALL_ROLES, ROLE_ADMIN, ROLE_FARM_MANAGER, require_roles
from backend.app.dependencies import get_db
from backend.app.schemas.breed import (
    BreedCreate,
    BreedDetailSummaryResponse,
    BreedPerformanceResponse,
    BreedResponse,
    BreedUpdate,
)
from backend.app.schemas.common import MessageResponse
from backend.app.services.audit_service import record_audit_log
from database.models import BreedMaster, BreedingRecord, FarrowingRecord, PigMaster, User

router = APIRouter(prefix="/breeds", tags=["Breed Management"])


@router.get("", response_model=list[BreedResponse], summary="List and search breeds")
def list_breeds(
    search: str | None = Query(default=None),
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> list[BreedMaster]:
    query = db.query(BreedMaster)
    if not include_inactive:
        query = query.filter(BreedMaster.is_active.is_(True))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(BreedMaster.breed_code.ilike(term), BreedMaster.breed_name.ilike(term))
        )
    return query.order_by(BreedMaster.id.asc()).all()


@router.get(
    "/performance",
    response_model=list[BreedPerformanceResponse],
    summary="Live breed-level performance metrics from database records",
)
def get_breed_performance(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> list[BreedPerformanceResponse]:
    breeds = db.query(BreedMaster).order_by(BreedMaster.id.asc()).all()
    results: list[BreedPerformanceResponse] = []

    for breed in breeds:
        total_pigs = db.query(PigMaster).filter(PigMaster.breed_id == breed.id).count()
        active_pigs = (
            db.query(PigMaster)
            .filter(PigMaster.breed_id == breed.id, PigMaster.is_active.is_(True))
            .count()
        )
        total_breedings = (
            db.query(BreedingRecord).filter(BreedingRecord.breed_id == breed.id).count()
        )
        confirmed_pregnancies = (
            db.query(BreedingRecord)
            .filter(
                BreedingRecord.breed_id == breed.id,
                BreedingRecord.pregnancy_confirmed.is_(True),
            )
            .count()
        )
        evaluated_breedings = (
            db.query(BreedingRecord)
            .filter(
                BreedingRecord.breed_id == breed.id,
                BreedingRecord.pregnancy_confirmed.is_not(None),
            )
            .count()
        )
        conception_rate = (
            round((confirmed_pregnancies / evaluated_breedings) * 100.0, 2)
            if evaluated_breedings > 0
            else None
        )

        farrow_stats = (
            db.query(
                func.count(FarrowingRecord.id),
                func.avg(FarrowingRecord.total_born),
                func.avg(FarrowingRecord.born_alive),
                func.avg(FarrowingRecord.weaned_count),
            )
            .join(BreedingRecord, FarrowingRecord.breeding_record_id == BreedingRecord.id)
            .filter(BreedingRecord.breed_id == breed.id)
            .first()
        )

        total_farrowings = int(farrow_stats[0] or 0) if farrow_stats else 0
        avg_total_born = round(float(farrow_stats[1]), 2) if farrow_stats and farrow_stats[1] is not None else None
        avg_born_alive = round(float(farrow_stats[2]), 2) if farrow_stats and farrow_stats[2] is not None else None
        avg_weaned = round(float(farrow_stats[3]), 2) if farrow_stats and farrow_stats[3] is not None else None

        results.append(
            BreedPerformanceResponse(
                breed_id=breed.id,
                breed_code=breed.breed_code,
                breed_name=breed.breed_name,
                data_origin=breed.data_origin,
                total_pigs=total_pigs,
                active_pigs=active_pigs,
                total_breedings=total_breedings,
                confirmed_pregnancies=confirmed_pregnancies,
                conception_rate_pct=conception_rate,
                total_farrowings=total_farrowings,
                avg_total_born=avg_total_born,
                avg_born_alive=avg_born_alive,
                avg_weaned_count=avg_weaned,
            )
        )
    return results


@router.post(
    "",
    response_model=BreedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new breed entry",
)
def create_breed(
    payload: BreedCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> BreedMaster:
    code = payload.breed_code.strip()
    name = payload.breed_name.strip()
    dup = (
        db.query(BreedMaster)
        .filter(or_(BreedMaster.breed_code == code, BreedMaster.breed_name == name))
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A breed with this breed_code or breed_name already exists.",
        )

    breed = BreedMaster(
        breed_code=code,
        breed_name=name,
        species=payload.species,
        data_origin=payload.data_origin,
        origin_region=payload.origin_region,
        avg_gestation_days=payload.avg_gestation_days,
        avg_litter_size=payload.avg_litter_size,
        target_weaning_days=payload.target_weaning_days,
        is_active=payload.is_active,
        notes=payload.notes,
    )
    db.add(breed)
    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="breed_master",
        entity_id=breed.id,
        details={"breed_code": breed.breed_code, "breed_name": breed.breed_name},
    )
    db.commit()
    db.refresh(breed)
    return breed


@router.get("/{breed_id}/summary", response_model=BreedDetailSummaryResponse, summary="Get breed summary with gender and health breakdown")
def get_breed_summary(
    breed_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> BreedDetailSummaryResponse:
    breed = db.query(BreedMaster).filter(BreedMaster.id == breed_id).first()
    if not breed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Breed not found.")

    pigs_q = db.query(PigMaster).filter(PigMaster.breed_id == breed_id)
    total_pigs = pigs_q.count()
    active_pigs = pigs_q.filter(PigMaster.is_active.is_(True)).count()
    male_count = pigs_q.filter(PigMaster.gender == "male").count()
    female_count = pigs_q.filter(PigMaster.gender == "female").count()

    health_rows = (
        db.query(PigMaster.health_status, func.count(PigMaster.id))
        .filter(PigMaster.breed_id == breed_id)
        .group_by(PigMaster.health_status)
        .all()
    )
    health_dist = {str(status_name): int(cnt) for status_name, cnt in health_rows}

    return BreedDetailSummaryResponse(
        breed=BreedResponse.model_validate(breed),
        total_pigs=total_pigs,
        active_pigs=active_pigs,
        male_count=male_count,
        female_count=female_count,
        health_status_distribution=health_dist,
    )


@router.get("/{breed_id}", response_model=BreedResponse, summary="Get breed by ID")
def get_breed(
    breed_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> BreedMaster:
    breed = db.query(BreedMaster).filter(BreedMaster.id == breed_id).first()
    if not breed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Breed not found.")
    return breed


@router.put("/{breed_id}", response_model=BreedResponse, summary="Update breed details")
def update_breed(
    breed_id: int,
    payload: BreedUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> BreedMaster:
    breed = db.query(BreedMaster).filter(BreedMaster.id == breed_id).first()
    if not breed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Breed not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "breed_code" in updates or "breed_name" in updates:
        new_code = (updates.get("breed_code") or breed.breed_code).strip()
        new_name = (updates.get("breed_name") or breed.breed_name).strip()
        dup = (
            db.query(BreedMaster)
            .filter(
                BreedMaster.id != breed_id,
                or_(BreedMaster.breed_code == new_code, BreedMaster.breed_name == new_name),
            )
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another breed already uses that breed_code or breed_name.",
            )

    for key, value in updates.items():
        setattr(breed, key, value.strip() if isinstance(value, str) else value)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="breed_master",
        entity_id=breed.id,
        details=updates,
    )
    db.commit()
    db.refresh(breed)
    return breed


@router.delete("/{breed_id}", response_model=MessageResponse, summary="Delete unreferenced breed")
def delete_breed(
    breed_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> MessageResponse:
    breed = db.query(BreedMaster).filter(BreedMaster.id == breed_id).first()
    if not breed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Breed not found.")

    pig_refs = db.query(PigMaster).filter(PigMaster.breed_id == breed_id).count()
    breeding_refs = db.query(BreedingRecord).filter(BreedingRecord.breed_id == breed_id).count()
    if pig_refs > 0 or breeding_refs > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot delete breed '{breed.breed_code}': referenced by "
                f"{pig_refs} pig(s) and {breeding_refs} breeding record(s)."
            ),
        )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="delete",
        entity_type="breed_master",
        entity_id=breed.id,
        details={"breed_code": breed.breed_code},
    )
    db.delete(breed)
    db.commit()
    return MessageResponse(message=f"Breed '{breed.breed_code}' deleted.")
