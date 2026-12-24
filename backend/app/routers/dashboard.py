"""Read-only Dashboard KPIs, live database charts, and alerts aggregation endpoint."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.permissions import ALL_ROLES, require_roles
from backend.app.dependencies import get_db
from backend.app.schemas.dashboard import (
    BreedingPerformancePoint,
    BreedingStagePoint,
    BreedPopulationPoint,
    DashboardAlertItem,
    DashboardCharts,
    DashboardKPIs,
    DashboardSummaryResponse,
    HealthStatusPoint,
    MonthlyFarrowingPoint,
    PurchaseExpenditurePoint,
    RecentActivityItem,
    VaccinationCompliancePoint,
    VaccinationTrendPoint,
)
from database.models import (
    AuditLog,
    BiosecurityEvent,
    BreedMaster,
    BreedingRecord,
    FarrowingRecord,
    HealthTreatmentRecord,
    PigMaster,
    PurchaseRecord,
    User,
    VaccinationRecord,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    summary="Get live database KPIs, chart datasets, alerts, and recent farm activities",
)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> DashboardSummaryResponse:
    today = date.today()
    in_7_days = today + timedelta(days=7)
    in_14_days = today + timedelta(days=14)

    # --- 1. KPI Counts (100% live DB queries) ---
    active_pigs_q = db.query(PigMaster).filter(PigMaster.is_active.is_(True))
    total_pigs = active_pigs_q.count()
    male_pigs = active_pigs_q.filter(PigMaster.gender == "male").count()
    female_pigs = active_pigs_q.filter(PigMaster.gender == "female").count()
    active_breeds = db.query(BreedMaster).filter(BreedMaster.is_active.is_(True)).count()
    healthy_pigs = active_pigs_q.filter(PigMaster.health_status == "healthy").count()
    sick_only_pigs = active_pigs_q.filter(PigMaster.health_status == "sick").count()
    under_treatment_pigs = active_pigs_q.filter(
        PigMaster.health_status == "under_treatment"
    ).count()
    quarantined_pigs = active_pigs_q.filter(PigMaster.health_status == "quarantined").count()
    sick_pigs = active_pigs_q.filter(
        PigMaster.health_status.in_(
            ["sick", "under_observation", "under_treatment", "quarantined"]
        )
    ).count()
    pregnant_sows = active_pigs_q.filter(PigMaster.reproductive_status == "pregnant").count()

    active_breeding_records = (
        db.query(BreedingRecord)
        .filter(BreedingRecord.lifecycle_stage.notin_(["next_breeding", "closed"]))
        .count()
    )

    upcoming_farrowing_rows = (
        db.query(BreedingRecord)
        .filter(
            BreedingRecord.lifecycle_stage == "pregnancy",
            BreedingRecord.expected_farrowing_date.is_not(None),
            BreedingRecord.expected_farrowing_date >= today,
            BreedingRecord.expected_farrowing_date <= in_14_days,
        )
        .order_by(BreedingRecord.expected_farrowing_date.asc())
        .all()
    )

    overdue_vacc_rows = (
        db.query(VaccinationRecord)
        .filter(
            VaccinationRecord.status.in_(["scheduled", "overdue"]),
            VaccinationRecord.scheduled_date.is_not(None),
            VaccinationRecord.scheduled_date < today,
        )
        .order_by(VaccinationRecord.scheduled_date.asc())
        .all()
    )

    due_today_vacc_rows = (
        db.query(VaccinationRecord)
        .filter(
            VaccinationRecord.status == "scheduled",
            VaccinationRecord.scheduled_date.is_not(None),
            VaccinationRecord.scheduled_date == today,
        )
        .order_by(VaccinationRecord.id.desc())
        .all()
    )

    upcoming_vacc_rows = (
        db.query(VaccinationRecord)
        .filter(
            VaccinationRecord.status == "scheduled",
            VaccinationRecord.scheduled_date.is_not(None),
            VaccinationRecord.scheduled_date > today,
            VaccinationRecord.scheduled_date <= in_7_days,
        )
        .order_by(VaccinationRecord.scheduled_date.asc())
        .all()
    )

    due_next_dose_rows = (
        db.query(VaccinationRecord)
        .filter(
            VaccinationRecord.status == "completed",
            VaccinationRecord.next_due_date.is_not(None),
            VaccinationRecord.next_due_date <= in_7_days,
        )
        .order_by(VaccinationRecord.next_due_date.asc())
        .all()
    )

    unresolved_bio_rows = (
        db.query(BiosecurityEvent)
        .filter(BiosecurityEvent.resolved.is_(False))
        .order_by(BiosecurityEvent.event_date.desc())
        .all()
    )

    farrow_agg = (
        db.query(
            func.count(FarrowingRecord.id),
            func.coalesce(func.sum(FarrowingRecord.total_born), 0),
        )
        .first()
    )
    completed_farrowings = int(farrow_agg[0] or 0) if farrow_agg else 0
    total_piglets_born = int(farrow_agg[1] or 0) if farrow_agg else 0

    kpis = DashboardKPIs(
        total_pigs=total_pigs,
        male_pigs=male_pigs,
        female_pigs=female_pigs,
        active_breeds=active_breeds,
        healthy_pigs=healthy_pigs,
        sick_pigs=sick_pigs,
        sick_only_pigs=sick_only_pigs,
        under_treatment_pigs=under_treatment_pigs,
        quarantined_pigs=quarantined_pigs,
        pregnant_sows=pregnant_sows,
        active_breeding_records=active_breeding_records,
        upcoming_farrowing=len(upcoming_farrowing_rows),
        completed_farrowings=completed_farrowings,
        total_piglets_born=total_piglets_born,
        vaccinations_due=(
            len(overdue_vacc_rows)
            + len(due_today_vacc_rows)
            + len(upcoming_vacc_rows)
            + len(due_next_dose_rows)
        ),
        vaccinations_due_today=len(due_today_vacc_rows),
        upcoming_vaccinations_count=len(upcoming_vacc_rows),
        overdue_vaccinations_count=len(overdue_vacc_rows),
        biosecurity_alerts=len(unresolved_bio_rows),
    )

    # --- 2. Chart Datasets (empty list when no records exist) ---
    breed_pop: list[BreedPopulationPoint] = []
    if total_pigs > 0:
        breed_rows = (
            db.query(BreedMaster.breed_name, BreedMaster.data_origin, func.count(PigMaster.id))
            .join(PigMaster, PigMaster.breed_id == BreedMaster.id)
            .filter(PigMaster.is_active.is_(True))
            .group_by(BreedMaster.id)
            .order_by(func.count(PigMaster.id).desc())
            .all()
        )
        breed_pop = [
            BreedPopulationPoint(breed_name=r[0], data_origin=r[1], count=int(r[2]))
            for r in breed_rows
        ]

    health_pop: list[HealthStatusPoint] = []
    if total_pigs > 0:
        health_rows = (
            db.query(PigMaster.health_status, func.count(PigMaster.id))
            .filter(PigMaster.is_active.is_(True))
            .group_by(PigMaster.health_status)
            .all()
        )
        health_pop = [HealthStatusPoint(status=r[0], count=int(r[1])) for r in health_rows]

    breeding_perf: list[BreedingPerformancePoint] = []
    breeding_rows = (
        db.query(
            BreedMaster.breed_name,
            func.count(BreedingRecord.id),
        )
        .join(BreedingRecord, BreedingRecord.breed_id == BreedMaster.id)
        .group_by(BreedMaster.id)
        .all()
    )
    for breed_name, br_count in breeding_rows:
        confirmed = (
            db.query(BreedingRecord)
            .join(BreedMaster, BreedingRecord.breed_id == BreedMaster.id)
            .filter(BreedMaster.breed_name == breed_name, BreedingRecord.pregnancy_confirmed.is_(True))
            .count()
        )
        evaluated = (
            db.query(BreedingRecord)
            .join(BreedMaster, BreedingRecord.breed_id == BreedMaster.id)
            .filter(
                BreedMaster.breed_name == breed_name,
                BreedingRecord.pregnancy_confirmed.is_not(None),
            )
            .count()
        )
        rate = round((confirmed / evaluated) * 100.0, 2) if evaluated > 0 else 0.0
        breeding_perf.append(
            BreedingPerformancePoint(
                breed_name=breed_name,
                total_breedings=int(br_count),
                confirmed_pregnancies=confirmed,
                conception_rate_pct=rate,
            )
        )

    monthly_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"farrowing_count": 0, "total_born": 0, "born_alive": 0, "weaned_count": 0}
    )
    for farrow in db.query(FarrowingRecord).order_by(FarrowingRecord.actual_farrowing_date.asc()).all():
        month_key = farrow.actual_farrowing_date.strftime("%Y-%m")
        monthly_map[month_key]["farrowing_count"] += 1
        monthly_map[month_key]["total_born"] += farrow.total_born or 0
        monthly_map[month_key]["born_alive"] += farrow.born_alive or 0
        monthly_map[month_key]["weaned_count"] += farrow.weaned_count or 0

    monthly_trends = [
        MonthlyFarrowingPoint(month=m, **vals) for m, vals in sorted(monthly_map.items())
    ]

    vacc_rows = (
        db.query(VaccinationRecord.status, func.count(VaccinationRecord.id))
        .group_by(VaccinationRecord.status)
        .all()
    )
    vacc_compliance = [
        VaccinationCompliancePoint(status=r[0], count=int(r[1])) for r in vacc_rows
    ]

    vacc_trend_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"completed": 0, "pending_or_overdue": 0}
    )
    for v in db.query(VaccinationRecord).all():
        ref_dt = v.administered_date or v.scheduled_date or v.created_at.date()
        month_key = ref_dt.strftime("%Y-%m")
        if v.status == "completed":
            vacc_trend_map[month_key]["completed"] += 1
        else:
            vacc_trend_map[month_key]["pending_or_overdue"] += 1
    vacc_trends = [
        VaccinationTrendPoint(month=m, **vals) for m, vals in sorted(vacc_trend_map.items())
    ]

    purchase_rows = (
        db.query(
            PurchaseRecord.category,
            func.coalesce(
                func.sum(func.coalesce(PurchaseRecord.final_amount, PurchaseRecord.total_cost)),
                0.0,
            ),
            func.count(PurchaseRecord.id),
        )
        .group_by(PurchaseRecord.category)
        .order_by(
            func.sum(func.coalesce(PurchaseRecord.final_amount, PurchaseRecord.total_cost)).desc()
        )
        .all()
    )
    purchase_expenditure = [
        PurchaseExpenditurePoint(
            category=r[0], total_spend=round(float(r[1]), 2), record_count=int(r[2])
        )
        for r in purchase_rows
    ]

    stage_rows = (
        db.query(BreedingRecord.lifecycle_stage, func.count(BreedingRecord.id))
        .group_by(BreedingRecord.lifecycle_stage)
        .all()
    )
    breeding_activity_by_stage = [
        BreedingStagePoint(stage=r[0], count=int(r[1])) for r in stage_rows
    ]

    charts = DashboardCharts(
        population_by_breed=breed_pop,
        population_by_health_status=health_pop,
        breeding_performance=breeding_perf,
        breeding_activity_by_stage=breeding_activity_by_stage,
        monthly_farrowing_trends=monthly_trends,
        vaccination_compliance=vacc_compliance,
        vaccination_completion_trends=vacc_trends,
        purchase_expenditure=purchase_expenditure,
    )

    # --- 3. Structured Alerts (Critical / Warning / Info) ---
    alerts: list[DashboardAlertItem] = []

    for v in overdue_vacc_rows[:10]:
        alerts.append(
            DashboardAlertItem(
                id=f"vacc-overdue-{v.id}",
                level="critical",
                category="vaccination",
                title=f"Overdue Vaccination: {v.vaccine_name}",
                description=f"Pig #{v.pig_id} scheduled on {v.scheduled_date} is overdue.",
                due_date=v.scheduled_date,
                entity_type="vaccination_records",
                entity_id=v.id,
            )
        )

    for b in unresolved_bio_rows[:10]:
        level = "critical" if b.severity in ("high", "critical") else "warning"
        alerts.append(
            DashboardAlertItem(
                id=f"bio-{b.id}",
                level=level,
                category="biosecurity",
                title=f"Unresolved Biosecurity Event ({b.event_category})",
                description=b.description,
                due_date=b.event_date.date() if b.event_date else None,
                entity_type="biosecurity_events",
                entity_id=b.id,
            )
        )

    attention_pigs = (
        active_pigs_q.filter(
            PigMaster.health_status.in_(
                ["sick", "under_observation", "under_treatment", "quarantined"]
            )
        )
        .order_by(PigMaster.updated_at.desc())
        .all()
    )
    for p in attention_pigs[:10]:
        level = "critical" if p.health_status in ("sick", "quarantined") else "warning"
        alerts.append(
            DashboardAlertItem(
                id=f"pig-health-{p.id}",
                level=level,
                category="health",
                title=f"Animal Health Attention: {p.pig_code}",
                description=f"Current health status is '{p.health_status}'.",
                entity_type="pig_master",
                entity_id=p.id,
            )
        )

    for v in due_today_vacc_rows[:10]:
        alerts.append(
            DashboardAlertItem(
                id=f"vacc-due-today-{v.id}",
                level="warning",
                category="vaccination",
                title=f"Vaccination Due Today: {v.vaccine_name}",
                description=f"Pig #{v.pig_id} is scheduled for vaccination today ({v.scheduled_date}).",
                due_date=v.scheduled_date,
                entity_type="vaccination_records",
                entity_id=v.id,
            )
        )

    for v in upcoming_vacc_rows[:10]:
        alerts.append(
            DashboardAlertItem(
                id=f"vacc-upcoming-{v.id}",
                level="warning",
                category="vaccination",
                title=f"Upcoming Vaccination: {v.vaccine_name}",
                description=f"Pig #{v.pig_id} scheduled for {v.scheduled_date}.",
                due_date=v.scheduled_date,
                entity_type="vaccination_records",
                entity_id=v.id,
            )
        )

    for f in upcoming_farrowing_rows[:10]:
        days_left = (f.expected_farrowing_date - today).days if f.expected_farrowing_date else 0
        level = "warning" if days_left <= 7 else "info"
        alerts.append(
            DashboardAlertItem(
                id=f"farrow-upcoming-{f.id}",
                level=level,
                category="farrowing",
                title=f"Expected Farrowing: Sow #{f.sow_id}",
                description=f"Breeding cycle #{f.cycle_number} expected on {f.expected_farrowing_date}.",
                due_date=f.expected_farrowing_date,
                entity_type="breeding_records",
                entity_id=f.id,
            )
        )

    recent_health_rows = (
        db.query(HealthTreatmentRecord)
        .order_by(HealthTreatmentRecord.record_date.desc(), HealthTreatmentRecord.id.desc())
        .limit(8)
        .all()
    )

    recent_audit_rows = (
        db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(15).all()
    )

    return DashboardSummaryResponse(
        kpis=kpis,
        charts=charts,
        alerts=alerts,
        upcoming_vaccinations=[
            {
                "id": v.id,
                "pig_id": v.pig_id,
                "pig_code": v.pig.pig_code if v.pig else None,
                "vaccine_name": v.vaccine_name,
                "scheduled_date": v.scheduled_date,
                "status": v.status,
            }
            for v in upcoming_vacc_rows
        ],
        due_today_vaccinations=[
            {
                "id": v.id,
                "pig_id": v.pig_id,
                "pig_code": v.pig.pig_code if v.pig else None,
                "vaccine_name": v.vaccine_name,
                "scheduled_date": v.scheduled_date,
                "status": "due_today",
            }
            for v in due_today_vacc_rows
        ],
        overdue_vaccinations=[
            {
                "id": v.id,
                "pig_id": v.pig_id,
                "pig_code": v.pig.pig_code if v.pig else None,
                "vaccine_name": v.vaccine_name,
                "scheduled_date": v.scheduled_date,
                "status": v.status,
            }
            for v in overdue_vacc_rows
        ],
        upcoming_farrowings=[
            {
                "id": f.id,
                "sow_id": f.sow_id,
                "cycle_number": f.cycle_number,
                "expected_farrowing_date": f.expected_farrowing_date,
                "lifecycle_stage": f.lifecycle_stage,
            }
            for f in upcoming_farrowing_rows
        ],
        animals_requiring_attention=[
            {
                "id": p.id,
                "pig_code": p.pig_code,
                "health_status": p.health_status,
                "current_location_id": p.current_location_id,
            }
            for p in attention_pigs
        ],
        recent_health_records=[
            {
                "id": h.id,
                "pig_id": h.pig_id,
                "pig_code": h.pig.pig_code if h.pig else None,
                "record_date": h.record_date,
                "event_type": h.event_type,
                "symptoms": h.symptoms,
                "medication_name": h.medication_name,
                "outcome_status": h.outcome_status,
            }
            for h in recent_health_rows
        ],
        unresolved_biosecurity_incidents=[
            {
                "id": b.id,
                "event_category": b.event_category,
                "severity": b.severity,
                "description": b.description,
                "event_date": b.event_date,
            }
            for b in unresolved_bio_rows
        ],
        recent_activities=[RecentActivityItem.model_validate(a) for a in recent_audit_rows],
        generated_at_utc=datetime.now(timezone.utc),
    )
