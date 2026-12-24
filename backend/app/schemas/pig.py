"""Pydantic schemas for Pig Management and weight logs."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

PigGender = Literal["female", "male"]
PigCategory = Literal["sow", "gilt", "boar", "piglet", "grower", "finisher"]
AcquisitionSource = Literal["born_on_farm", "purchased"]
HealthStatus = Literal[
    "healthy", "under_observation", "under_treatment", "sick", "quarantined", "deceased", "sold"
]
ReproductiveStatus = Literal[
    "open", "in_heat", "mated", "pregnant", "lactating", "weaned", "retired"
]
WeightMethod = Literal["scale", "tape_estimate"]


class PigCreate(BaseModel):
    pig_code: str = Field(min_length=2, max_length=50)
    name_or_tag: str | None = Field(default=None, max_length=100)
    breed_id: int = Field(gt=0)
    sire_id: int | None = Field(default=None, gt=0)
    dam_id: int | None = Field(default=None, gt=0)
    current_location_id: int | None = Field(default=None, gt=0)
    gender: PigGender
    pig_category: PigCategory = "grower"
    date_of_birth: date | None = None
    acquisition_date: date | None = None
    acquisition_source: AcquisitionSource = "born_on_farm"
    current_weight_kg: float | None = Field(default=None, gt=0, le=1000)
    health_status: HealthStatus = "healthy"
    reproductive_status: ReproductiveStatus = "open"
    parity_count: int = Field(default=0, ge=0, le=50)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> "PigCreate":
        today = date.today()
        if self.date_of_birth and self.date_of_birth > today:
            raise ValueError("date_of_birth cannot be in the future.")
        if self.acquisition_date and self.acquisition_date > today:
            raise ValueError("acquisition_date cannot be in the future.")
        if self.date_of_birth and self.acquisition_date and self.acquisition_date < self.date_of_birth:
            raise ValueError("acquisition_date cannot be earlier than date_of_birth.")
        return self


class PigUpdate(BaseModel):
    name_or_tag: str | None = Field(default=None, max_length=100)
    breed_id: int | None = Field(default=None, gt=0)
    sire_id: int | None = Field(default=None, gt=0)
    dam_id: int | None = Field(default=None, gt=0)
    current_location_id: int | None = Field(default=None, gt=0)
    gender: PigGender | None = None
    pig_category: PigCategory | None = None
    date_of_birth: date | None = None
    acquisition_date: date | None = None
    acquisition_source: AcquisitionSource | None = None
    current_weight_kg: float | None = Field(default=None, gt=0, le=1000)
    health_status: HealthStatus | None = None
    reproductive_status: ReproductiveStatus | None = None
    parity_count: int | None = Field(default=None, ge=0, le=50)
    is_active: bool | None = None
    notes: str | None = None


class PigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pig_code: str
    name_or_tag: str | None
    breed_id: int
    sire_id: int | None
    dam_id: int | None
    current_location_id: int | None
    gender: str
    pig_category: str
    date_of_birth: date | None
    acquisition_date: date | None
    acquisition_source: str
    current_weight_kg: float | None
    health_status: str
    reproductive_status: str
    parity_count: int
    is_active: bool
    notes: str | None
    created_at: datetime
    updated_at: datetime


class PigWeightCreate(BaseModel):
    measured_date: date
    weight_kg: float = Field(gt=0, le=1000)
    measurement_method: WeightMethod = "scale"
    notes: str | None = None

    @model_validator(mode="after")
    def validate_measured_date(self) -> "PigWeightCreate":
        if self.measured_date > date.today():
            raise ValueError("measured_date cannot be in the future.")
        return self


class PigWeightResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pig_id: int
    measured_date: date
    weight_kg: float
    measurement_method: str
    notes: str | None
    created_at: datetime


class PigHistoryResponse(BaseModel):
    pig: PigResponse
    weight_logs: list[PigWeightResponse]
    breeding_records: list[dict[str, Any]]
    farrowing_records: list[dict[str, Any]]
    vaccination_records: list[dict[str, Any]]
    health_treatment_records: list[dict[str, Any]]
    biosecurity_events: list[dict[str, Any]]
    purchase_records: list[dict[str, Any]] = []
    purchase_visibility_restricted: bool = False
