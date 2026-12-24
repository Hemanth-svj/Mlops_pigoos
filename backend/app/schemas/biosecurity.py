"""Pydantic schemas for Farm Locations, Biosecurity Events, Visitors, Cleaning, Quarantine & Movements."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ZoneType = Literal[
    "pig_housing",
    "breeding_area",
    "farrowing",
    "gestation",
    "nursery",
    "grower",
    "boar_pen",
    "quarantine",
    "feed_store",
    "veterinary_area",
    "cleaning_area",
    "entry_gate",
]
BiosecurityLevel = Literal["high_restriction", "controlled", "quarantine"]
LocationStatus = Literal["active", "inactive", "sanitizing", "locked"]

BiosecurityCategory = Literal[
    "disease_exposure",
    "unauthorized_entry",
    "hygiene_violation",
    "cleaning_issue",
    "animal_movement",
    "quarantine_action",
    "sanitation",
    "disinfection",
    "visitor_entry",
    "vehicle_entry",
    "breach_incident",
    "checklist",
    "other",
]
BiosecuritySeverity = Literal["info", "low", "medium", "high", "critical"]
ResolutionStatus = Literal["open", "in_progress", "resolved", "closed"]
CleaningStatus = Literal["pending", "in_progress", "completed", "overdue"]

PHONE_RE = re.compile(r"^[+\d\s().-]{7,25}$")


class FarmLocationCreate(BaseModel):
    farm_id: str = Field(default="SK-SWINE-01", min_length=2, max_length=40)
    location_code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    zone_type: ZoneType = "pig_housing"
    biosecurity_level: BiosecurityLevel = "controlled"
    description: str | None = None
    capacity: int | None = Field(default=None, ge=0, le=5000)
    status: LocationStatus = "active"
    is_sample_data: bool = False
    notes: str | None = None


class FarmLocationUpdate(BaseModel):
    farm_id: str | None = Field(default=None, min_length=2, max_length=40)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    zone_type: ZoneType | None = None
    biosecurity_level: BiosecurityLevel | None = None
    description: str | None = None
    capacity: int | None = Field(default=None, ge=0, le=5000)
    last_sanitized_at: datetime | None = None
    status: LocationStatus | None = None
    notes: str | None = None


class FarmLocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    farm_id: str = "SK-SWINE-01"
    location_code: str
    name: str
    zone_type: str
    biosecurity_level: str
    description: str | None = None
    capacity: int | None
    last_sanitized_at: datetime | None
    status: str
    is_sample_data: bool
    notes: str | None
    created_at: datetime
    updated_at: datetime | None = None


class BiosecurityEventCreate(BaseModel):
    location_id: int | None = Field(default=None, gt=0)
    pig_id: int | None = Field(default=None, gt=0)
    event_date: datetime | None = None
    event_category: BiosecurityCategory
    severity: BiosecuritySeverity = "info"
    compliance_passed: bool = True
    checklist_items: dict[str, Any] | None = None
    description: str = Field(min_length=3)
    corrective_action: str | None = None
    reported_by: str | None = Field(default=None, max_length=100)
    assigned_to: str | None = Field(default=None, max_length=100)
    resolution_status: ResolutionStatus = "open"
    resolved: bool = False
    follow_up_notes: str | None = None
    move_pig_to_location: bool = False


class BiosecurityEventUpdate(BaseModel):
    location_id: int | None = Field(default=None, gt=0)
    pig_id: int | None = Field(default=None, gt=0)
    event_date: datetime | None = None
    event_category: BiosecurityCategory | None = None
    severity: BiosecuritySeverity | None = None
    compliance_passed: bool | None = None
    checklist_items: dict[str, Any] | None = None
    description: str | None = Field(default=None, min_length=3)
    corrective_action: str | None = None
    reported_by: str | None = Field(default=None, max_length=100)
    assigned_to: str | None = Field(default=None, max_length=100)
    resolution_status: ResolutionStatus | None = None
    resolved: bool | None = None
    follow_up_notes: str | None = None


class BiosecurityResolveRequest(BaseModel):
    corrective_action: str | None = None
    resolution_status: Literal["resolved", "closed"] = "resolved"
    follow_up_notes: str | None = None


class BiosecurityEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    location_id: int | None
    location_name: str | None = None
    pig_id: int | None
    pig_code: str | None = None
    logged_by_user_id: int | None
    event_date: datetime
    event_category: str
    severity: str
    compliance_passed: bool
    checklist_items: dict[str, Any] | None
    description: str
    corrective_action: str | None
    reported_by: str | None = None
    assigned_to: str | None = None
    resolution_status: str = "open"
    resolved: bool
    resolved_at: datetime | None = None
    follow_up_notes: str | None = None
    created_at: datetime


class VisitorCreate(BaseModel):
    visitor_code: str | None = Field(default=None, min_length=2, max_length=40)
    visitor_name: str = Field(min_length=2, max_length=120)
    organization: str | None = Field(default=None, max_length=150)
    contact_number: str | None = Field(default=None, max_length=30)
    purpose_of_visit: str = Field(min_length=2, max_length=200)
    visit_date: date | None = None
    entry_time: datetime | None = None
    exit_time: datetime | None = None
    destination_location_id: int | None = Field(default=None, gt=0)
    people_accompanying: int = Field(default=0, ge=0, le=100)
    biosecurity_declaration: bool = True
    protective_equipment_used: str | None = Field(default=None, max_length=200)
    approved_by: str | None = Field(default=None, max_length=100)
    notes: str | None = None

    @field_validator("contact_number")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if not PHONE_RE.match(cleaned):
            raise ValueError("Enter a valid contact number (7 to 25 digits/symbols).")
        return cleaned

    @model_validator(mode="after")
    def validate_times(self) -> "VisitorCreate":
        if self.visit_date and self.visit_date > date.today():
            raise ValueError("visit_date cannot be in the future.")
        if self.entry_time and self.exit_time and self.exit_time < self.entry_time:
            raise ValueError("exit_time cannot be earlier than entry_time.")
        return self


class VisitorExitRequest(BaseModel):
    exit_time: datetime | None = None
    notes: str | None = None


class VisitorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    visitor_code: str
    visitor_name: str
    organization: str | None
    contact_number: str | None
    purpose_of_visit: str
    visit_date: date
    entry_time: datetime
    exit_time: datetime | None
    destination_location_id: int | None
    destination_location_name: str | None = None
    people_accompanying: int
    biosecurity_declaration: bool
    protective_equipment_used: str | None
    approved_by: str | None
    logged_by_user_id: int | None
    notes: str | None
    is_currently_present: bool = False
    created_at: datetime


class CleaningTaskCreate(BaseModel):
    task_code: str | None = Field(default=None, min_length=2, max_length=40)
    location_id: int = Field(gt=0)
    cleaning_activity: str = Field(min_length=2, max_length=180)
    scheduled_date: date
    completion_date: date | None = None
    responsible_person: str | None = Field(default=None, max_length=100)
    status: CleaningStatus = "pending"
    disinfectant_name: str | None = Field(default=None, max_length=120)
    verified_by: str | None = Field(default=None, max_length=100)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> "CleaningTaskCreate":
        if self.completion_date and self.completion_date < self.scheduled_date:
            raise ValueError("completion_date cannot be earlier than scheduled_date.")
        if self.status == "completed" and self.completion_date is None:
            self.completion_date = date.today()
        return self


class CleaningTaskUpdate(BaseModel):
    location_id: int | None = Field(default=None, gt=0)
    cleaning_activity: str | None = Field(default=None, min_length=2, max_length=180)
    scheduled_date: date | None = None
    completion_date: date | None = None
    responsible_person: str | None = Field(default=None, max_length=100)
    status: CleaningStatus | None = None
    disinfectant_name: str | None = Field(default=None, max_length=120)
    verified_by: str | None = Field(default=None, max_length=100)
    notes: str | None = None


class CleaningCompleteRequest(BaseModel):
    completion_date: date | None = None
    disinfectant_name: str | None = Field(default=None, max_length=120)
    verified_by: str | None = Field(default=None, max_length=100)
    notes: str | None = None


class CleaningTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_code: str
    location_id: int
    location_name: str | None = None
    cleaning_activity: str
    scheduled_date: date
    completion_date: date | None
    responsible_person: str | None
    status: str
    effective_status: str = "pending"
    disinfectant_name: str | None
    verified_by: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime | None = None


class AnimalMovementCreate(BaseModel):
    movement_code: str | None = Field(default=None, min_length=2, max_length=40)
    pig_id: int = Field(gt=0)
    source_location_id: int | None = Field(default=None, gt=0)
    destination_location_id: int = Field(gt=0)
    movement_at: datetime | None = None
    reason: str = Field(min_length=2, max_length=200)
    approved_by: str | None = Field(default=None, max_length=100)
    recorded_by: str | None = Field(default=None, max_length=100)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_movement(self) -> "AnimalMovementCreate":
        if (
            self.source_location_id is not None
            and self.source_location_id == self.destination_location_id
        ):
            raise ValueError("Source and destination locations cannot be the same.")
        return self


class AnimalMovementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    movement_code: str
    pig_id: int
    pig_code: str | None = None
    source_location_id: int | None
    source_location_name: str | None = None
    destination_location_id: int
    destination_location_name: str | None = None
    movement_at: datetime
    reason: str
    approved_by: str | None
    recorded_by: str | None
    notes: str | None
    created_at: datetime


class QuarantineStartRequest(BaseModel):
    pig_id: int = Field(gt=0)
    location_id: int | None = Field(default=None, gt=0)
    start_date: date | None = None
    reason: str = Field(min_length=3, max_length=200)
    responsible_person: str | None = Field(default=None, max_length=100)
    observations: str | None = None


class QuarantineCaseItem(BaseModel):
    health_record_id: int
    pig_id: int
    pig_code: str
    pig_name: str | None = None
    pig_health_status: str
    location_id: int | None = None
    location_name: str | None = None
    start_date: date
    release_date: date | None = None
    reason: str | None = None
    responsible_person: str | None = None
    observations: str | None = None
    status: Literal["active", "released"]


class QuarantineOverviewResponse(BaseModel):
    active_cases: list[QuarantineCaseItem]
    history_cases: list[QuarantineCaseItem]


class BiosecurityAlertItem(BaseModel):
    id: str
    level: Literal["critical", "warning", "info"]
    category: str
    title: str
    description: str
    target_tab: str
    entity_id: int | None = None


class BiosecuritySummaryResponse(BaseModel):
    total_events: int
    open_incidents: int
    active_quarantine_cases: int
    recent_entries_count: int
    total_visitors: int
    present_visitors_count: int
    pending_cleaning_tasks: int
    overdue_cleaning_tasks: int
    total_movements: int
    alerts: list[BiosecurityAlertItem]
    recent_events: list[BiosecurityEventResponse]


class BiosecurityCategoryCount(BaseModel):
    category: str
    count: int


class BiosecuritySeverityCount(BaseModel):
    severity: str
    count: int


class VisitorDailyCount(BaseModel):
    visit_date: str
    visitor_count: int


class CleaningStatusCount(BaseModel):
    status: str
    count: int


class BiosecurityAnalyticsResponse(BaseModel):
    incidents_by_category: list[BiosecurityCategoryCount]
    incidents_by_severity: list[BiosecuritySeverityCount]
    visitor_activity: list[VisitorDailyCount]
    cleaning_completion: list[CleaningStatusCount]
    quarantine_history: list[QuarantineCaseItem]
    movement_history: list[AnimalMovementResponse]
