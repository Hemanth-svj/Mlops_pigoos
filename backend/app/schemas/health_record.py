"""Pydantic schemas for Health, Treatment, and Quarantine Management."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

HealthEventType = Literal[
    "clinical_observation", "treatment", "quarantine", "weight_check", "mortality"
]
HealthOutcomeStatus = Literal["ongoing", "recovered", "isolated", "chronic", "deceased"]
SeverityLevel = Literal["mild", "moderate", "severe", "critical"]
HealthStatusRecorded = Literal[
    "healthy", "under_observation", "under_treatment", "sick", "quarantined", "deceased"
]


class HealthTreatmentCreate(BaseModel):
    pig_id: int = Field(gt=0)
    location_id: int | None = Field(default=None, gt=0)
    related_health_record_id: int | None = Field(default=None, gt=0)
    record_date: date
    event_type: HealthEventType = "clinical_observation"
    symptoms: str | None = None
    suspected_condition: str | None = Field(default=None, max_length=150)
    diagnosis: str | None = Field(default=None, max_length=200)
    severity: SeverityLevel | None = None
    health_status_recorded: HealthStatusRecorded | None = None
    treatment_given: str | None = None
    medication_name: str | None = Field(default=None, max_length=120)
    dosage: str | None = Field(default=None, max_length=80)
    withdrawal_days: int = Field(default=0, ge=0, le=365)
    treatment_end_date: date | None = None
    observed_weight_kg: float | None = Field(default=None, gt=0, le=1000)
    body_temperature_c: float | None = Field(
        default=None,
        ge=30.0,
        le=45.0,
        description="Manually measured thermometer reading in Celsius.",
    )
    outcome_status: HealthOutcomeStatus = "ongoing"
    quarantine_applied: bool = False
    quarantine_reason: str | None = Field(default=None, max_length=200)
    quarantine_release_date: date | None = None
    veterinarian_name: str | None = Field(default=None, max_length=100)
    administered_by: str | None = Field(default=None, max_length=100)
    recorded_by: str | None = Field(default=None, max_length=100)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_dates_and_treatment(self) -> "HealthTreatmentCreate":
        if self.record_date > date.today():
            raise ValueError("record_date cannot be in the future.")
        if self.treatment_end_date is not None and self.treatment_end_date < self.record_date:
            raise ValueError("treatment_end_date cannot be earlier than record_date.")
        if (
            self.quarantine_release_date is not None
            and self.quarantine_release_date < self.record_date
        ):
            raise ValueError("quarantine_release_date cannot be earlier than record_date.")
        if self.event_type == "treatment" and not (
            (self.medication_name and self.medication_name.strip())
            or (self.treatment_given and self.treatment_given.strip())
        ):
            raise ValueError(
                "medication_name or treatment_given is required for treatment records."
            )
        return self


class HealthTreatmentUpdate(BaseModel):
    location_id: int | None = Field(default=None, gt=0)
    related_health_record_id: int | None = Field(default=None, gt=0)
    record_date: date | None = None
    event_type: HealthEventType | None = None
    symptoms: str | None = None
    suspected_condition: str | None = Field(default=None, max_length=150)
    diagnosis: str | None = Field(default=None, max_length=200)
    severity: SeverityLevel | None = None
    health_status_recorded: HealthStatusRecorded | None = None
    treatment_given: str | None = None
    medication_name: str | None = Field(default=None, max_length=120)
    dosage: str | None = Field(default=None, max_length=80)
    withdrawal_days: int | None = Field(default=None, ge=0, le=365)
    treatment_end_date: date | None = None
    observed_weight_kg: float | None = Field(default=None, gt=0, le=1000)
    body_temperature_c: float | None = Field(default=None, ge=30.0, le=45.0)
    outcome_status: HealthOutcomeStatus | None = None
    quarantine_applied: bool | None = None
    quarantine_reason: str | None = Field(default=None, max_length=200)
    quarantine_release_date: date | None = None
    veterinarian_name: str | None = Field(default=None, max_length=100)
    administered_by: str | None = Field(default=None, max_length=100)
    recorded_by: str | None = Field(default=None, max_length=100)
    notes: str | None = None


class QuarantineReleaseRequest(BaseModel):
    release_date: date
    new_health_status: Literal["healthy", "under_observation", "under_treatment"] = "healthy"
    notes: str | None = None

    @model_validator(mode="after")
    def validate_release_date(self) -> "QuarantineReleaseRequest":
        if self.release_date > date.today():
            raise ValueError("release_date cannot be in the future.")
        return self


class HealthTreatmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pig_id: int
    pig_code: str | None = None
    pig_name: str | None = None
    pig_health_status: str | None = None
    location_id: int | None
    recorded_by_user_id: int | None
    related_health_record_id: int | None = None
    record_date: date
    event_type: str
    symptoms: str | None
    suspected_condition: str | None
    diagnosis: str | None = None
    severity: str | None = None
    health_status_recorded: str | None = None
    treatment_given: str | None
    medication_name: str | None
    dosage: str | None
    withdrawal_days: int
    treatment_end_date: date | None = None
    observed_weight_kg: float | None
    body_temperature_c: float | None
    outcome_status: str
    veterinarian_name: str | None
    administered_by: str | None = None
    recorded_by: str | None = None
    quarantine_reason: str | None = None
    quarantine_release_date: date | None = None
    notes: str | None
    created_at: datetime
    updated_at: datetime | None = None


class HealthSummaryResponse(BaseModel):
    healthy_pigs: int
    sick_pigs: int
    under_observation_pigs: int
    under_treatment_pigs: int
    quarantined_pigs: int
    total_active_pigs: int
    total_health_records: int
    active_treatment_cases: int
    recent_records: list[HealthTreatmentResponse]


class QuarantinedPigItem(BaseModel):
    pig_id: int
    pig_code: str
    pig_name: str | None = None
    location_id: int | None = None
    location_name: str | None = None
    health_record_id: int | None = None
    quarantine_start_date: date | None = None
    quarantine_reason: str | None = None
    quarantine_release_date: date | None = None
    veterinarian_name: str | None = None
    symptoms: str | None = None
