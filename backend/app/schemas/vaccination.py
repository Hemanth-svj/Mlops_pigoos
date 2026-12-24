"""Pydantic schemas for Vaccination Management."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

VaccinationStatus = Literal["scheduled", "completed", "overdue", "skipped"]
EffectiveVaccinationStatus = Literal["completed", "due_today", "upcoming", "overdue", "skipped"]


class VaccinationCreate(BaseModel):
    pig_id: int = Field(gt=0)
    location_id: int | None = Field(default=None, gt=0)
    vaccine_name: str = Field(min_length=2, max_length=120)
    vaccine_type: str | None = Field(default=None, max_length=80)
    disease_target: str | None = Field(default=None, max_length=120)
    dose_number: int = Field(default=1, ge=1, le=20)
    dosage_ml: float | None = Field(default=None, gt=0, le=500)
    administration_method: str | None = Field(default=None, max_length=60)
    batch_number: str | None = Field(default=None, max_length=60)
    scheduled_date: date | None = None
    administered_date: date | None = None
    next_due_date: date | None = None
    interval_days: int | None = Field(
        default=None,
        gt=0,
        le=1095,
        description="Optional user-supplied days until next dose to compute next_due_date.",
    )
    status: VaccinationStatus = "scheduled"
    administered_by: str | None = Field(default=None, max_length=100)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_dates_and_status(self) -> "VaccinationCreate":
        if self.administered_date and self.administered_date > date.today():
            raise ValueError("administered_date cannot be in the future.")
        if self.next_due_date and self.administered_date and self.next_due_date < self.administered_date:
            raise ValueError("next_due_date cannot be earlier than administered_date.")
        if (
            self.next_due_date
            and self.administered_date is None
            and self.scheduled_date
            and self.next_due_date < self.scheduled_date
        ):
            raise ValueError("next_due_date cannot be earlier than scheduled_date.")
        if self.status == "completed" and self.administered_date is None:
            raise ValueError("administered_date is required when status is 'completed'.")
        if self.status == "scheduled" and self.scheduled_date is None and self.administered_date is None:
            raise ValueError("Provide a scheduled_date for a scheduled vaccination.")
        if (
            self.next_due_date is None
            and self.administered_date is not None
            and self.interval_days is not None
        ):
            self.next_due_date = self.administered_date + timedelta(days=self.interval_days)
        return self


class VaccinationUpdate(BaseModel):
    location_id: int | None = Field(default=None, gt=0)
    vaccine_name: str | None = Field(default=None, min_length=2, max_length=120)
    vaccine_type: str | None = Field(default=None, max_length=80)
    disease_target: str | None = Field(default=None, max_length=120)
    dose_number: int | None = Field(default=None, ge=1, le=20)
    dosage_ml: float | None = Field(default=None, gt=0, le=500)
    administration_method: str | None = Field(default=None, max_length=60)
    batch_number: str | None = Field(default=None, max_length=60)
    scheduled_date: date | None = None
    administered_date: date | None = None
    next_due_date: date | None = None
    status: VaccinationStatus | None = None
    administered_by: str | None = Field(default=None, max_length=100)
    notes: str | None = None


class VaccinationCompleteRequest(BaseModel):
    administered_date: date
    administered_by: str | None = Field(default=None, max_length=100)
    administration_method: str | None = Field(default=None, max_length=60)
    batch_number: str | None = Field(default=None, max_length=60)
    dosage_ml: float | None = Field(default=None, gt=0, le=500)
    next_due_date: date | None = None
    interval_days: int | None = Field(default=None, gt=0, le=1095)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_completion(self) -> "VaccinationCompleteRequest":
        if self.administered_date > date.today():
            raise ValueError("administered_date cannot be in the future.")
        if self.next_due_date and self.next_due_date < self.administered_date:
            raise ValueError("next_due_date cannot be earlier than administered_date.")
        if self.next_due_date is None and self.interval_days is not None:
            self.next_due_date = self.administered_date + timedelta(days=self.interval_days)
        return self


class VaccinationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pig_id: int
    pig_code: str | None = None
    pig_name: str | None = None
    location_id: int | None
    administered_by_user_id: int | None
    vaccine_name: str
    vaccine_type: str | None = None
    disease_target: str | None
    dose_number: int
    dosage_ml: float | None
    administration_method: str | None = None
    batch_number: str | None
    scheduled_date: date | None
    administered_date: date | None
    next_due_date: date | None
    status: str
    effective_status: str = "scheduled"
    next_due_status: str | None = None
    administered_by: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime | None = None


class VaccinationSummaryResponse(BaseModel):
    total_records: int
    completed_count: int
    upcoming_count: int
    due_today_count: int
    overdue_count: int
    skipped_count: int
    booster_due_count: int
    total_active_pigs: int
    vaccinated_active_pigs: int
    vaccination_coverage_pct: float | None = None


class VaccinationReminderItem(BaseModel):
    id: int
    pig_id: int
    pig_code: str | None = None
    pig_name: str | None = None
    vaccine_name: str
    vaccine_type: str | None = None
    due_date: date
    reminder_category: Literal["due_today", "upcoming", "overdue", "booster_due"]
    source_status: str
    days_offset: int


class VaccinationRemindersResponse(BaseModel):
    due_today: list[VaccinationReminderItem]
    upcoming: list[VaccinationReminderItem]
    overdue: list[VaccinationReminderItem]
    booster_reminders: list[VaccinationReminderItem]
