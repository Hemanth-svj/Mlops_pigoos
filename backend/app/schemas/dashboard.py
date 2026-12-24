"""Pydantic schemas for the Stage 3 Farmer Dashboard summary, charts, and alerts."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class DashboardKPIs(BaseModel):
    total_pigs: int
    male_pigs: int
    female_pigs: int
    active_breeds: int
    healthy_pigs: int
    sick_pigs: int
    sick_only_pigs: int
    under_treatment_pigs: int
    quarantined_pigs: int
    pregnant_sows: int
    active_breeding_records: int
    upcoming_farrowing: int
    completed_farrowings: int
    total_piglets_born: int
    vaccinations_due: int
    vaccinations_due_today: int
    upcoming_vaccinations_count: int
    overdue_vaccinations_count: int
    biosecurity_alerts: int


class BreedPopulationPoint(BaseModel):
    breed_name: str
    data_origin: str
    count: int


class HealthStatusPoint(BaseModel):
    status: str
    count: int


class BreedingPerformancePoint(BaseModel):
    breed_name: str
    total_breedings: int
    confirmed_pregnancies: int
    conception_rate_pct: float


class BreedingStagePoint(BaseModel):
    stage: str
    count: int


class MonthlyFarrowingPoint(BaseModel):
    month: str
    farrowing_count: int
    total_born: int
    born_alive: int
    weaned_count: int


class VaccinationCompliancePoint(BaseModel):
    status: str
    count: int


class VaccinationTrendPoint(BaseModel):
    month: str
    completed: int
    pending_or_overdue: int


class PurchaseExpenditurePoint(BaseModel):
    category: str
    total_spend: float
    record_count: int


class DashboardCharts(BaseModel):
    population_by_breed: list[BreedPopulationPoint]
    population_by_health_status: list[HealthStatusPoint]
    breeding_performance: list[BreedingPerformancePoint]
    breeding_activity_by_stage: list[BreedingStagePoint]
    monthly_farrowing_trends: list[MonthlyFarrowingPoint]
    vaccination_compliance: list[VaccinationCompliancePoint]
    vaccination_completion_trends: list[VaccinationTrendPoint]
    purchase_expenditure: list[PurchaseExpenditurePoint]


class DashboardAlertItem(BaseModel):
    id: str
    level: Literal["critical", "warning", "info"]
    category: str
    title: str
    description: str
    due_date: date | None = None
    entity_type: str | None = None
    entity_id: int | None = None


class RecentActivityItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action: str
    entity_type: str
    entity_id: str | None
    user_id: int | None
    details: dict[str, Any] | None
    created_at: datetime


class DashboardSummaryResponse(BaseModel):
    kpis: DashboardKPIs
    charts: DashboardCharts
    alerts: list[DashboardAlertItem]
    upcoming_vaccinations: list[dict[str, Any]]
    due_today_vaccinations: list[dict[str, Any]]
    overdue_vaccinations: list[dict[str, Any]]
    upcoming_farrowings: list[dict[str, Any]]
    animals_requiring_attention: list[dict[str, Any]]
    recent_health_records: list[dict[str, Any]]
    unresolved_biosecurity_incidents: list[dict[str, Any]]
    recent_activities: list[RecentActivityItem]
    generated_at_utc: datetime
