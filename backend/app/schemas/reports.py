"""Pydantic schemas for Stage 9 Centralized Reports, Analytics, Exports & Dataset Readiness."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

DatePreset = Literal[
    "today",
    "last_7_days",
    "last_30_days",
    "current_month",
    "previous_month",
    "current_year",
    "custom",
    "all_time",
]

ReportModule = Literal[
    "farm_summary",
    "pigs",
    "breeds",
    "breeding",
    "farrowing",
    "vaccinations",
    "health",
    "purchases",
    "biosecurity",
    "movements",
    "activity",
]

ExportFormat = Literal["csv", "xlsx", "pdf"]


class LabelCountPoint(BaseModel):
    label: str
    count: int


class MonthCountPoint(BaseModel):
    month: str
    count: int


class MonthValuePoint(BaseModel):
    month: str
    count: int
    amount: float


class PigBreedReportSection(BaseModel):
    total_pigs: int
    active_pigs: int
    inactive_pigs: int
    male_count: int
    female_count: int
    by_breed: list[LabelCountPoint]
    by_gender: list[LabelCountPoint]
    by_age_group: list[LabelCountPoint]
    by_health_status: list[LabelCountPoint]
    by_location: list[LabelCountPoint]
    monthly_registrations: list[MonthCountPoint]
    breed_catalog_summary: list[dict[str, Any]]


class BreedingFarrowingReportSection(BaseModel):
    total_breeding_records: int
    confirmed_pregnancies: int
    not_pregnant_count: int
    pending_check_count: int
    conception_rate_pct: float | None = None
    breeding_data_note: str
    breeding_by_month: list[MonthCountPoint]
    pregnancy_check_results: list[LabelCountPoint]
    completed_farrowings: int
    total_piglets_born: int
    total_born_alive: int
    total_stillborn: int
    total_mummified: int
    avg_litter_size: float | None = None
    avg_born_alive: float | None = None
    farrowing_data_note: str
    farrowing_by_month: list[dict[str, Any]]


class VaccinationHealthReportSection(BaseModel):
    total_vaccinations: int
    completed_vaccinations: int
    upcoming_vaccinations: int
    due_today_vaccinations: int
    overdue_vaccinations: int
    vaccinations_by_month: list[dict[str, Any]]
    total_health_records: int
    active_treatment_cases: int
    health_status_distribution: list[LabelCountPoint]
    observations_by_category: list[LabelCountPoint]
    quarantine_history: list[dict[str, Any]]
    health_note: str


class PurchaseFinancialReportSection(BaseModel):
    restricted: bool = False
    restriction_reason: str | None = None
    total_purchases: int = 0
    total_expenditure: float = 0.0
    paid_amount: float = 0.0
    pending_amount: float = 0.0
    partial_payment_records: int = 0
    monthly_expenditure: list[MonthValuePoint] = []
    by_category: list[dict[str, Any]] = []
    by_supplier: list[dict[str, Any]] = []
    recent_purchases: list[dict[str, Any]] = []


class BiosecurityMovementReportSection(BaseModel):
    total_biosecurity_events: int
    open_incidents: int
    resolved_incidents: int
    incidents_by_category: list[LabelCountPoint]
    incidents_by_severity: list[LabelCountPoint]
    visitor_count: int
    present_visitors: int
    visitor_activity: list[dict[str, Any]]
    active_quarantines: int
    completed_quarantines: int
    cleaning_completion: list[LabelCountPoint]
    overdue_cleaning_tasks: int
    total_movements: int
    movement_history: list[dict[str, Any]]
    biosecurity_note: str


class FarmActivitySummarySection(BaseModel):
    total_audit_events: int
    actions_breakdown: list[LabelCountPoint]
    modules_breakdown: list[LabelCountPoint]
    upcoming_reminders: list[dict[str, Any]]


class ReportsOverviewResponse(BaseModel):
    preset: str
    date_from: date | None = None
    date_to: date | None = None
    generated_at_utc: datetime
    pig_breed: PigBreedReportSection
    breeding_farrowing: BreedingFarrowingReportSection
    vaccination_health: VaccinationHealthReportSection
    purchase_financial: PurchaseFinancialReportSection
    biosecurity_movement: BiosecurityMovementReportSection
    farm_activity: FarmActivitySummarySection


class DatasetDomainReadiness(BaseModel):
    domain: str
    source_table: str
    available_records: int
    recommended_minimum: int
    sufficient_for_training: bool
    usable_fields: list[str]
    missing_or_inconsistent_fields: list[str]
    completeness_pct: float
    assessment_note: str


class DatasetReadinessResponse(BaseModel):
    generated_at_utc: datetime
    overall_training_ready: bool
    summary_note: str
    privacy_and_export_notes: list[str]
    domains: list[DatasetDomainReadiness]


class ReportArchiveItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_code: str
    report_type: str
    title: str
    date_from: date | None
    date_to: date | None
    created_at: datetime
