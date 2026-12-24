"""Pydantic schemas for Breeding Management and lifecycle transitions."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

BreedingStage = Literal[
    "heat", "mating", "pregnancy", "farrowing", "weaning", "next_breeding", "closed"
]
MatingType = Literal["natural", "artificial_insemination"]


def _validate_breeding_date_order(
    *,
    heat_detected_date: date | None,
    mating_date: date | None,
    pregnancy_check_date: date | None,
    expected_farrowing_date: date | None,
    weaning_date: date | None,
    next_recommended_breeding_date: date | None,
) -> None:
    if heat_detected_date and mating_date and mating_date < heat_detected_date:
        raise ValueError("mating_date cannot be earlier than heat_detected_date.")
    if mating_date and pregnancy_check_date and pregnancy_check_date < mating_date:
        raise ValueError("pregnancy_check_date cannot be earlier than mating_date.")
    if mating_date and expected_farrowing_date and expected_farrowing_date < mating_date:
        raise ValueError("expected_farrowing_date cannot be earlier than mating_date.")
    if mating_date and weaning_date and weaning_date < mating_date:
        raise ValueError("weaning_date cannot be earlier than mating_date.")
    if weaning_date and next_recommended_breeding_date and next_recommended_breeding_date < weaning_date:
        raise ValueError("next_recommended_breeding_date cannot be earlier than weaning_date.")


class BreedingCreate(BaseModel):
    sow_id: int = Field(gt=0)
    boar_id: int | None = Field(default=None, gt=0)
    breed_id: int | None = Field(default=None, gt=0)
    cycle_number: int | None = Field(default=None, ge=1)
    lifecycle_stage: BreedingStage = "heat"
    heat_detected_date: date | None = None
    mating_date: date | None = None
    mating_type: MatingType = "natural"
    sire_reference: str | None = Field(default=None, max_length=100)
    pregnancy_check_date: date | None = None
    pregnancy_confirmed: bool | None = None
    expected_farrowing_date: date | None = None
    conception_success: bool | None = None
    weaning_date: date | None = None
    next_recommended_breeding_date: date | None = None
    remarks: str | None = None

    @model_validator(mode="after")
    def validate_dates_and_boar(self) -> "BreedingCreate":
        if self.boar_id is not None and self.boar_id == self.sow_id:
            raise ValueError("boar_id cannot be the same as sow_id.")
        _validate_breeding_date_order(
            heat_detected_date=self.heat_detected_date,
            mating_date=self.mating_date,
            pregnancy_check_date=self.pregnancy_check_date,
            expected_farrowing_date=self.expected_farrowing_date,
            weaning_date=self.weaning_date,
            next_recommended_breeding_date=self.next_recommended_breeding_date,
        )
        return self


class BreedingUpdate(BaseModel):
    boar_id: int | None = Field(default=None, gt=0)
    breed_id: int | None = Field(default=None, gt=0)
    cycle_number: int | None = Field(default=None, ge=1)
    heat_detected_date: date | None = None
    mating_date: date | None = None
    mating_type: MatingType | None = None
    sire_reference: str | None = Field(default=None, max_length=100)
    pregnancy_check_date: date | None = None
    pregnancy_confirmed: bool | None = None
    expected_farrowing_date: date | None = None
    conception_success: bool | None = None
    weaning_date: date | None = None
    next_recommended_breeding_date: date | None = None
    remarks: str | None = None


class BreedingStageTransition(BaseModel):
    target_stage: BreedingStage
    mating_date: date | None = None
    mating_type: MatingType | None = None
    boar_id: int | None = Field(default=None, gt=0)
    pregnancy_check_date: date | None = None
    pregnancy_confirmed: bool | None = None
    conception_success: bool | None = None
    expected_farrowing_date: date | None = None
    weaning_date: date | None = None
    next_recommended_breeding_date: date | None = None
    remarks: str | None = None


class BreedingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sow_id: int
    boar_id: int | None
    breed_id: int
    cycle_number: int
    lifecycle_stage: str
    heat_detected_date: date | None
    mating_date: date | None
    mating_type: str
    sire_reference: str | None
    pregnancy_check_date: date | None
    pregnancy_confirmed: bool | None
    expected_farrowing_date: date | None
    conception_success: bool | None
    weaning_date: date | None
    next_recommended_breeding_date: date | None
    remarks: str | None
    created_at: datetime
    updated_at: datetime


class BreedingSummaryResponse(BaseModel):
    total_breeding_records: int
    active_breeding_records: int
    pregnant_sows: int
    successful_matings: int
    unsuccessful_matings: int
    pending_pregnancy_checks: int
    upcoming_expected_farrowings: list[dict[str, Any]]
    recent_records: list[BreedingResponse]
