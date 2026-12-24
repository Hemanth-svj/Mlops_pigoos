"""Pydantic schemas for Farrowing Management."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


def _validate_farrowing_counts_and_dates(
    *,
    total_born: int,
    born_alive: int,
    stillborn: int,
    mummified: int,
    male_piglets: int | None = None,
    female_piglets: int | None = None,
    actual_farrowing_date: date,
    weaning_date: date | None,
    weaned_count: int | None,
) -> None:
    if born_alive + stillborn + mummified > total_born:
        raise ValueError("born_alive + stillborn + mummified cannot exceed total_born.")
    if male_piglets is not None and male_piglets < 0:
        raise ValueError("male_piglets cannot be negative.")
    if female_piglets is not None and female_piglets < 0:
        raise ValueError("female_piglets cannot be negative.")
    if (male_piglets is not None or female_piglets is not None) and (
        (male_piglets or 0) + (female_piglets or 0) > born_alive
    ):
        raise ValueError("male_piglets + female_piglets cannot exceed born_alive.")
    if weaned_count is not None and weaned_count > born_alive:
        raise ValueError("weaned_count cannot exceed born_alive.")
    if actual_farrowing_date > date.today():
        raise ValueError("actual_farrowing_date cannot be in the future.")
    if weaning_date is not None and weaning_date < actual_farrowing_date:
        raise ValueError("weaning_date cannot be earlier than actual_farrowing_date.")


class FarrowingCreate(BaseModel):
    breeding_record_id: int = Field(gt=0)
    sow_id: int = Field(gt=0)
    farrowing_pen_id: int | None = Field(default=None, gt=0)
    actual_farrowing_date: date
    total_born: int = Field(ge=0, le=40)
    born_alive: int = Field(ge=0, le=40)
    stillborn: int = Field(default=0, ge=0, le=40)
    mummified: int = Field(default=0, ge=0, le=40)
    male_piglets: int | None = Field(default=None, ge=0, le=40)
    female_piglets: int | None = Field(default=None, ge=0, le=40)
    avg_birth_weight_kg: float | None = Field(default=None, gt=0, le=10)
    weaning_date: date | None = None
    weaned_count: int | None = Field(default=None, ge=0, le=40)
    avg_weaning_weight_kg: float | None = Field(default=None, gt=0, le=50)
    post_farrowing_sow_condition: str | None = Field(default=None, max_length=80)
    assistance_required: bool = False
    notes: str | None = None

    @model_validator(mode="after")
    def validate_all(self) -> "FarrowingCreate":
        _validate_farrowing_counts_and_dates(
            total_born=self.total_born,
            born_alive=self.born_alive,
            stillborn=self.stillborn,
            mummified=self.mummified,
            male_piglets=self.male_piglets,
            female_piglets=self.female_piglets,
            actual_farrowing_date=self.actual_farrowing_date,
            weaning_date=self.weaning_date,
            weaned_count=self.weaned_count,
        )
        return self


class FarrowingUpdate(BaseModel):
    farrowing_pen_id: int | None = Field(default=None, gt=0)
    actual_farrowing_date: date | None = None
    total_born: int | None = Field(default=None, ge=0, le=40)
    born_alive: int | None = Field(default=None, ge=0, le=40)
    stillborn: int | None = Field(default=None, ge=0, le=40)
    mummified: int | None = Field(default=None, ge=0, le=40)
    male_piglets: int | None = Field(default=None, ge=0, le=40)
    female_piglets: int | None = Field(default=None, ge=0, le=40)
    avg_birth_weight_kg: float | None = Field(default=None, gt=0, le=10)
    weaning_date: date | None = None
    weaned_count: int | None = Field(default=None, ge=0, le=40)
    avg_weaning_weight_kg: float | None = Field(default=None, gt=0, le=50)
    post_farrowing_sow_condition: str | None = Field(default=None, max_length=80)
    assistance_required: bool | None = None
    notes: str | None = None


class FarrowingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    breeding_record_id: int
    sow_id: int
    farrowing_pen_id: int | None
    recorded_by_user_id: int | None = None
    actual_farrowing_date: date
    total_born: int
    born_alive: int
    stillborn: int
    mummified: int
    male_piglets: int | None = None
    female_piglets: int | None = None
    avg_birth_weight_kg: float | None
    weaning_date: date | None
    weaned_count: int | None
    avg_weaning_weight_kg: float | None
    post_farrowing_sow_condition: str | None
    assistance_required: bool
    notes: str | None
    created_at: datetime
    updated_at: datetime | None = None


class FarrowingSummaryResponse(BaseModel):
    total_farrowing_records: int
    upcoming_farrowing_events: int
    completed_farrowing_records: int
    total_piglets_born: int
    total_born_alive: int
    avg_litter_size: float | None
    upcoming_events: list[dict[str, Any]]
    recent_records: list[FarrowingResponse]


class FarrowingDetailResponse(BaseModel):
    farrowing: FarrowingResponse
    sow: dict[str, Any]
    breeding_record: dict[str, Any]
    pen_name: str | None = None
    recorded_by_name: str | None = None
