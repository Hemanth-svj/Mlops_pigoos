"""Stage 9 Centralized Reports, Analytics, Multi-Format Exports (CSV/XLSX/PDF) & Dataset Readiness APIs."""

from __future__ import annotations

import csv
import io
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.permissions import (
    ALL_ROLES,
    ROLE_ADMIN,
    ROLE_FARM_MANAGER,
    ROLE_STAFF,
    ROLE_VETERINARIAN,
    require_roles,
)
from backend.app.dependencies import get_db
from backend.app.routers.vaccinations import compute_effective_vaccination_status
from backend.app.schemas.reports import (
    BiosecurityMovementReportSection,
    BreedingFarrowingReportSection,
    DatasetDomainReadiness,
    DatasetReadinessResponse,
    DatePreset,
    ExportFormat,
    FarmActivitySummarySection,
    LabelCountPoint,
    MonthCountPoint,
    MonthValuePoint,
    PigBreedReportSection,
    PurchaseFinancialReportSection,
    ReportArchiveItem,
    ReportModule,
    ReportsOverviewResponse,
    VaccinationHealthReportSection,
)
from backend.app.services.audit_service import record_audit_log
from database.models import (
    AnimalMovement,
    AuditLog,
    BiosecurityEvent,
    BreedMaster,
    BreedingRecord,
    CleaningTask,
    FarmLocation,
    FarrowingRecord,
    HealthTreatmentRecord,
    PigMaster,
    PurchaseRecord,
    ReportsArchive,
    User,
    VaccinationRecord,
    VisitorLog,
)

router = APIRouter(prefix="/reports", tags=["Reports & Analytics"])


def resolve_date_range(
    preset: DatePreset, date_from: date | None, date_to: date | None
) -> tuple[date | None, date | None]:
    today = date.today()
    if preset == "today":
        return today, today
    if preset == "last_7_days":
        return today - timedelta(days=6), today
    if preset == "last_30_days":
        return today - timedelta(days=29), today
    if preset == "current_month":
        return today.replace(day=1), today
    if preset == "previous_month":
        first_this = today.replace(day=1)
        last_prev = first_this - timedelta(days=1)
        return last_prev.replace(day=1), last_prev
    if preset == "current_year":
        return date(today.year, 1, 1), today
    if preset == "all_time":
        return None, None
    # custom
    if date_from and date_to and date_to < date_from:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="date_to cannot be earlier than date_from.",
        )
    return date_from, date_to


def _in_date_range(dt_or_date: date | datetime | None, d_from: date | None, d_to: date | None) -> bool:
    if d_from is None and d_to is None:
        return True
    if dt_or_date is None:
        return False
    d_val = dt_or_date.date() if isinstance(dt_or_date, datetime) else dt_or_date
    if d_from and d_val < d_from:
        return False
    if d_to and d_val > d_to:
        return False
    return True


def _age_bucket(dob: date | None, ref: date) -> str:
    if dob is None:
        return "Unknown DOB"
    months = (ref - dob).days / 30.4375
    if months < 3:
        return "< 3 months"
    if months < 6:
        return "3–6 months"
    if months < 12:
        return "6–12 months"
    return "12+ months"


def _build_reports_payload(
    db: Session,
    *,
    current_user: User,
    preset: DatePreset,
    d_from: date | None,
    d_to: date | None,
    breed_id: int | None,
    gender: str | None,
    health_status: str | None,
    location_id: int | None,
    supplier_id: int | None,
    purchase_category: str | None,
    vaccination_status: str | None,
    incident_category: str | None,
    record_status: str | None,
) -> ReportsOverviewResponse:
    today = date.today()

    # 1. PIG & BREED
    pigs_q = db.query(PigMaster)
    if breed_id is not None:
        pigs_q = pigs_q.filter(PigMaster.breed_id == breed_id)
    if gender:
        pigs_q = pigs_q.filter(PigMaster.gender == gender)
    if health_status:
        pigs_q = pigs_q.filter(PigMaster.health_status == health_status)
    if location_id is not None:
        pigs_q = pigs_q.filter(PigMaster.current_location_id == location_id)
    all_pigs = pigs_q.all()
    pigs = [p for p in all_pigs if _in_date_range(p.created_at, d_from, d_to)]
    pig_ids_set = {p.id for p in pigs}

    breeds = db.query(BreedMaster).order_by(BreedMaster.breed_name.asc()).all()
    breed_name_map = {b.id: b.breed_name for b in breeds}
    locations = db.query(FarmLocation).all()
    loc_name_map = {l.id: l.name for l in locations}

    by_breed_map: dict[str, int] = defaultdict(int)
    by_gender_map: dict[str, int] = defaultdict(int)
    by_age_map: dict[str, int] = defaultdict(int)
    by_health_map: dict[str, int] = defaultdict(int)
    by_loc_map: dict[str, int] = defaultdict(int)
    reg_month_map: dict[str, int] = defaultdict(int)

    active_pigs = 0
    inactive_pigs = 0
    male_count = 0
    female_count = 0

    for p in pigs:
        if p.is_active:
            active_pigs += 1
        else:
            inactive_pigs += 1
        if p.gender == "male":
            male_count += 1
        else:
            female_count += 1

        by_breed_map[breed_name_map.get(p.breed_id, f"Breed #{p.breed_id}")] += 1
        by_gender_map[p.gender] += 1
        by_age_map[_age_bucket(p.date_of_birth, today)] += 1
        by_health_map[p.health_status] += 1
        by_loc_map[
            loc_name_map.get(p.current_location_id, "Unassigned")
            if p.current_location_id
            else "Unassigned"
        ] += 1
        reg_month_map[p.created_at.strftime("%Y-%m")] += 1

    breed_catalog_summary = [
        {
            "id": b.id,
            "breed_code": b.breed_code,
            "breed_name": b.breed_name,
            "is_active": b.is_active,
            "pig_count": sum(1 for p in pigs if p.breed_id == b.id),
        }
        for b in breeds
    ]

    pig_breed_section = PigBreedReportSection(
        total_pigs=len(pigs),
        active_pigs=active_pigs,
        inactive_pigs=inactive_pigs,
        male_count=male_count,
        female_count=female_count,
        by_breed=[LabelCountPoint(label=k, count=v) for k, v in sorted(by_breed_map.items())],
        by_gender=[LabelCountPoint(label=k, count=v) for k, v in sorted(by_gender_map.items())],
        by_age_group=[LabelCountPoint(label=k, count=v) for k, v in by_age_map.items()],
        by_health_status=[LabelCountPoint(label=k, count=v) for k, v in sorted(by_health_map.items())],
        by_location=[LabelCountPoint(label=k, count=v) for k, v in sorted(by_loc_map.items())],
        monthly_registrations=[
            MonthCountPoint(month=m, count=c) for m, c in sorted(reg_month_map.items())
        ],
        breed_catalog_summary=breed_catalog_summary,
    )

    # 2. BREEDING & FARROWING
    br_q = db.query(BreedingRecord)
    if breed_id is not None:
        br_q = br_q.filter(BreedingRecord.breed_id == breed_id)
    if record_status:
        br_q = br_q.filter(BreedingRecord.lifecycle_stage == record_status)
    breedings = [
        b
        for b in br_q.all()
        if _in_date_range(b.mating_date or b.heat_detected_date or b.created_at, d_from, d_to)
    ]

    confirmed_preg = sum(1 for b in breedings if b.pregnancy_confirmed is True)
    not_preg = sum(1 for b in breedings if b.pregnancy_confirmed is False)
    pending_check = sum(1 for b in breedings if b.pregnancy_confirmed is None)
    evaluated_preg = confirmed_preg + not_preg
    conception_rate = (
        round((confirmed_preg / evaluated_preg) * 100.0, 1) if evaluated_preg > 0 else None
    )
    breeding_note = (
        f"Conception rate computed from {evaluated_preg} evaluated pregnancy check(s)."
        if evaluated_preg > 0
        else "Insufficient evaluated pregnancy check records to compute conception rate."
    )

    br_month_map: dict[str, int] = defaultdict(int)
    for b in breedings:
        ref_dt = b.mating_date or b.heat_detected_date or b.created_at.date()
        br_month_map[ref_dt.strftime("%Y-%m")] += 1

    farrow_rows = [
        f
        for f in db.query(FarrowingRecord).all()
        if _in_date_range(f.actual_farrowing_date, d_from, d_to)
        and (breed_id is None or (f.sow and f.sow.breed_id == breed_id))
    ]
    total_born = sum(f.total_born or 0 for f in farrow_rows)
    total_alive = sum(f.born_alive or 0 for f in farrow_rows)
    total_still = sum(f.stillborn or 0 for f in farrow_rows)
    total_mum = sum(f.mummified or 0 for f in farrow_rows)
    avg_litter = round(total_born / len(farrow_rows), 2) if farrow_rows else None
    avg_alive = round(total_alive / len(farrow_rows), 2) if farrow_rows else None
    farrow_note = (
        f"Litter averages derived from {len(farrow_rows)} completed farrowing record(s)."
        if farrow_rows
        else "No completed farrowing records in selected range; litter averages omitted."
    )

    f_month_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"farrowings": 0, "total_born": 0, "born_alive": 0, "stillborn": 0}
    )
    for f in farrow_rows:
        mk = f.actual_farrowing_date.strftime("%Y-%m")
        f_month_map[mk]["farrowings"] += 1
        f_month_map[mk]["total_born"] += f.total_born or 0
        f_month_map[mk]["born_alive"] += f.born_alive or 0
        f_month_map[mk]["stillborn"] += f.stillborn or 0

    breeding_farrowing_section = BreedingFarrowingReportSection(
        total_breeding_records=len(breedings),
        confirmed_pregnancies=confirmed_preg,
        not_pregnant_count=not_preg,
        pending_check_count=pending_check,
        conception_rate_pct=conception_rate,
        breeding_data_note=breeding_note,
        breeding_by_month=[
            MonthCountPoint(month=m, count=c) for m, c in sorted(br_month_map.items())
        ],
        pregnancy_check_results=[
            LabelCountPoint(label="Confirmed Pregnant", count=confirmed_preg),
            LabelCountPoint(label="Not Pregnant", count=not_preg),
            LabelCountPoint(label="Pending Check", count=pending_check),
        ],
        completed_farrowings=len(farrow_rows),
        total_piglets_born=total_born,
        total_born_alive=total_alive,
        total_stillborn=total_still,
        total_mummified=total_mum,
        avg_litter_size=avg_litter,
        avg_born_alive=avg_alive,
        farrowing_data_note=farrow_note,
        farrowing_by_month=[
            {"month": m, **vals} for m, vals in sorted(f_month_map.items())
        ],
    )

    # 3. VACCINATION & HEALTH
    vacc_rows = [
        v
        for v in db.query(VaccinationRecord).all()
        if _in_date_range(v.administered_date or v.scheduled_date or v.created_at, d_from, d_to)
        and (not (breed_id or gender or health_status or location_id) or v.pig_id in pig_ids_set)
    ]
    if vaccination_status:
        vacc_rows = [
            v
            for v in vacc_rows
            if compute_effective_vaccination_status(v, today) == vaccination_status
            or v.status == vaccination_status
        ]

    v_completed = 0
    v_upcoming = 0
    v_due_today = 0
    v_overdue = 0
    v_month_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"completed": 0, "pending_or_overdue": 0}
    )
    for v in vacc_rows:
        eff = compute_effective_vaccination_status(v, today)
        if eff == "completed":
            v_completed += 1
        elif eff == "upcoming":
            v_upcoming += 1
        elif eff == "due_today":
            v_due_today += 1
        elif eff == "overdue":
            v_overdue += 1
        ref_dt = v.administered_date or v.scheduled_date or v.created_at.date()
        mk = ref_dt.strftime("%Y-%m")
        if eff == "completed":
            v_month_map[mk]["completed"] += 1
        else:
            v_month_map[mk]["pending_or_overdue"] += 1

    health_rows = [
        h
        for h in db.query(HealthTreatmentRecord).all()
        if _in_date_range(h.record_date, d_from, d_to)
        and (not (breed_id or gender or health_status or location_id) or h.pig_id in pig_ids_set)
    ]
    active_tx = sum(
        1
        for h in health_rows
        if h.event_type == "treatment" and h.outcome_status in ("ongoing", "isolated", "chronic")
    )
    obs_cat_map: dict[str, int] = defaultdict(int)
    q_history: list[dict[str, Any]] = []
    for h in health_rows:
        obs_cat_map[h.event_type] += 1
        if h.event_type == "quarantine" or h.outcome_status == "isolated":
            q_history.append(
                {
                    "id": h.id,
                    "pig_code": h.pig.pig_code if h.pig else f"Pig #{h.pig_id}",
                    "start_date": h.record_date.isoformat(),
                    "release_date": h.quarantine_release_date.isoformat()
                    if h.quarantine_release_date
                    else None,
                    "reason": h.quarantine_reason or h.symptoms or "Clinical isolation",
                    "outcome_status": h.outcome_status,
                }
            )

    vacc_health_section = VaccinationHealthReportSection(
        total_vaccinations=len(vacc_rows),
        completed_vaccinations=v_completed,
        upcoming_vaccinations=v_upcoming,
        due_today_vaccinations=v_due_today,
        overdue_vaccinations=v_overdue,
        vaccinations_by_month=[
            {"month": m, **vals} for m, vals in sorted(v_month_map.items())
        ],
        total_health_records=len(health_rows),
        active_treatment_cases=active_tx,
        health_status_distribution=[
            LabelCountPoint(label=k, count=v) for k, v in sorted(by_health_map.items())
        ],
        observations_by_category=[
            LabelCountPoint(label=k, count=v) for k, v in sorted(obs_cat_map.items())
        ],
        quarantine_history=q_history,
        health_note="Clinical observations are personnel-recorded notes and do not represent automated veterinary diagnoses.",
    )

    # 4. PURCHASE & FINANCIAL (RBAC enforced)
    if current_user.role == ROLE_STAFF:
        purchase_section = PurchaseFinancialReportSection(
            restricted=True,
            restriction_reason="Financial and supplier expenditure reports are restricted for Farm Staff.",
        )
    else:
        pur_q = db.query(PurchaseRecord)
        if current_user.role == ROLE_VETERINARIAN:
            pur_q = pur_q.filter(
                PurchaseRecord.category.in_(["livestock", "pig_livestock", "medicine", "vaccine"])
            )
        if supplier_id is not None:
            pur_q = pur_q.filter(PurchaseRecord.supplier_id == supplier_id)
        if purchase_category:
            pur_q = pur_q.filter(PurchaseRecord.category == purchase_category)
        if record_status:
            pur_q = pur_q.filter(PurchaseRecord.payment_status == record_status)

        pur_rows = [p for p in pur_q.all() if _in_date_range(p.purchase_date, d_from, d_to)]
        tot_exp = 0.0
        paid_amt = 0.0
        pend_amt = 0.0
        partial_cnt = 0
        p_month_map: dict[str, dict[str, float | int]] = defaultdict(
            lambda: {"count": 0, "amount": 0.0}
        )
        p_cat_map: dict[str, dict[str, float | int]] = defaultdict(
            lambda: {"count": 0, "amount": 0.0}
        )
        p_sup_map: dict[str, dict[str, float | int]] = defaultdict(
            lambda: {"count": 0, "amount": 0.0}
        )
        for pr in pur_rows:
            final_v = round(
                float(pr.final_amount if pr.final_amount is not None else pr.total_cost or 0.0), 2
            )
            paid_v = round(float(pr.amount_paid or 0.0), 2)
            out_v = round(max(0.0, final_v - paid_v), 2)
            tot_exp += final_v
            paid_amt += paid_v
            pend_amt += out_v
            if pr.payment_status == "partially_paid":
                partial_cnt += 1

            mk = pr.purchase_date.strftime("%Y-%m")
            p_month_map[mk]["count"] += 1
            p_month_map[mk]["amount"] += final_v
            p_cat_map[pr.category]["count"] += 1
            p_cat_map[pr.category]["amount"] += final_v
            sup_lbl = pr.supplier.supplier_name if pr.supplier else (pr.supplier_name or "Unassigned")
            p_sup_map[sup_lbl]["count"] += 1
            p_sup_map[sup_lbl]["amount"] += final_v

        purchase_section = PurchaseFinancialReportSection(
            restricted=False,
            total_purchases=len(pur_rows),
            total_expenditure=round(tot_exp, 2),
            paid_amount=round(paid_amt, 2),
            pending_amount=round(pend_amt, 2),
            partial_payment_records=partial_cnt,
            monthly_expenditure=[
                MonthValuePoint(
                    month=m, count=int(v["count"]), amount=round(float(v["amount"]), 2)
                )
                for m, v in sorted(p_month_map.items())
            ],
            by_category=[
                {
                    "category": c,
                    "count": int(v["count"]),
                    "amount": round(float(v["amount"]), 2),
                }
                for c, v in sorted(p_cat_map.items())
            ],
            by_supplier=[
                {
                    "supplier_name": s,
                    "count": int(v["count"]),
                    "amount": round(float(v["amount"]), 2),
                }
                for s, v in sorted(p_sup_map.items())
            ],
            recent_purchases=[
                {
                    "purchase_code": pr.purchase_code,
                    "purchase_date": pr.purchase_date.isoformat(),
                    "category": pr.category,
                    "item_name": pr.item_name,
                    "supplier_name": pr.supplier.supplier_name if pr.supplier else pr.supplier_name,
                    "final_amount": round(
                        float(pr.final_amount if pr.final_amount is not None else pr.total_cost), 2
                    ),
                    "amount_paid": round(float(pr.amount_paid or 0.0), 2),
                    "payment_status": pr.payment_status,
                }
                for pr in sorted(pur_rows, key=lambda x: (x.purchase_date, x.id), reverse=True)[:15]
            ],
        )

    # 5. BIOSECURITY & ANIMAL MOVEMENTS
    ev_q = db.query(BiosecurityEvent)
    if incident_category:
        ev_q = ev_q.filter(BiosecurityEvent.event_category == incident_category)
    if location_id is not None:
        ev_q = ev_q.filter(BiosecurityEvent.location_id == location_id)
    ev_rows = [e for e in ev_q.all() if _in_date_range(e.event_date, d_from, d_to)]

    ev_cat_map: dict[str, int] = defaultdict(int)
    ev_sev_map: dict[str, int] = defaultdict(int)
    open_inc = 0
    res_inc = 0
    for e in ev_rows:
        ev_cat_map[e.event_category] += 1
        ev_sev_map[e.severity] += 1
        if e.resolved:
            res_inc += 1
        else:
            open_inc += 1

    vis_rows = [
        v
        for v in db.query(VisitorLog).all()
        if _in_date_range(v.visit_date, d_from, d_to)
        and (location_id is None or v.destination_location_id == location_id)
    ]
    vis_daily: dict[str, int] = defaultdict(int)
    present_vis = 0
    for v in vis_rows:
        vis_daily[v.visit_date.isoformat()] += 1
        if v.exit_time is None:
            present_vis += 1

    cln_rows = [
        c
        for c in db.query(CleaningTask).all()
        if _in_date_range(c.scheduled_date, d_from, d_to)
        and (location_id is None or c.location_id == location_id)
    ]
    cln_map: dict[str, int] = defaultdict(int)
    overdue_cln = 0
    for c in cln_rows:
        eff = "completed" if c.status == "completed" else ("overdue" if c.scheduled_date < today else c.status)
        cln_map[eff] += 1
        if eff == "overdue":
            overdue_cln += 1

    mov_rows = [
        m
        for m in db.query(AnimalMovement).order_by(AnimalMovement.movement_at.desc()).all()
        if _in_date_range(m.movement_at, d_from, d_to)
        and (
            location_id is None
            or m.source_location_id == location_id
            or m.destination_location_id == location_id
        )
    ]

    active_q_count = sum(1 for q in q_history if q["release_date"] is None)
    completed_q_count = sum(1 for q in q_history if q["release_date"] is not None)

    biosecurity_section = BiosecurityMovementReportSection(
        total_biosecurity_events=len(ev_rows),
        open_incidents=open_inc,
        resolved_incidents=res_inc,
        incidents_by_category=[
            LabelCountPoint(label=k, count=v) for k, v in sorted(ev_cat_map.items())
        ],
        incidents_by_severity=[
            LabelCountPoint(label=k, count=v) for k, v in sorted(ev_sev_map.items())
        ],
        visitor_count=len(vis_rows),
        present_visitors=present_vis,
        visitor_activity=[
            {"visit_date": k, "count": v} for k, v in sorted(vis_daily.items())
        ],
        active_quarantines=active_q_count,
        completed_quarantines=completed_q_count,
        cleaning_completion=[LabelCountPoint(label=k, count=v) for k, v in sorted(cln_map.items())],
        overdue_cleaning_tasks=overdue_cln,
        total_movements=len(mov_rows),
        movement_history=[
            {
                "movement_code": m.movement_code,
                "pig_code": m.pig.pig_code if m.pig else f"Pig #{m.pig_id}",
                "from_location": m.source_location.name if m.source_location else "Unassigned",
                "to_location": m.destination_location.name if m.destination_location else "—",
                "movement_at": m.movement_at.isoformat(),
                "reason": m.reason,
            }
            for m in mov_rows[:25]
        ],
        biosecurity_note="Incident counts reflect logged biosecurity events only and do not imply confirmed disease outbreaks.",
    )

    # 6. FARM ACTIVITY SUMMARY & UPCOMING REMINDERS
    audit_rows = [
        a for a in db.query(AuditLog).all() if _in_date_range(a.created_at, d_from, d_to)
    ]
    act_map: dict[str, int] = defaultdict(int)
    mod_map: dict[str, int] = defaultdict(int)
    for a in audit_rows:
        act_map[a.action] += 1
        mod_map[a.entity_type] += 1

    reminders: list[dict[str, Any]] = []
    if v_overdue > 0:
        reminders.append(
            {
                "category": "vaccination",
                "level": "critical",
                "message": f"{v_overdue} overdue vaccination record(s) require attention.",
            }
        )
    if v_due_today > 0:
        reminders.append(
            {
                "category": "vaccination",
                "level": "warning",
                "message": f"{v_due_today} vaccination(s) scheduled for today.",
            }
        )
    if overdue_cln > 0:
        reminders.append(
            {
                "category": "biosecurity",
                "level": "warning",
                "message": f"{overdue_cln} overdue cleaning & disinfection task(s).",
            }
        )
    if open_inc > 0:
        reminders.append(
            {
                "category": "biosecurity",
                "level": "warning",
                "message": f"{open_inc} unresolved biosecurity event(s) open.",
            }
        )

    activity_section = FarmActivitySummarySection(
        total_audit_events=len(audit_rows),
        actions_breakdown=[LabelCountPoint(label=k, count=v) for k, v in sorted(act_map.items())],
        modules_breakdown=[LabelCountPoint(label=k, count=v) for k, v in sorted(mod_map.items())],
        upcoming_reminders=reminders,
    )

    return ReportsOverviewResponse(
        preset=preset,
        date_from=d_from,
        date_to=d_to,
        generated_at_utc=datetime.now(timezone.utc),
        pig_breed=pig_breed_section,
        breeding_farrowing=breeding_farrowing_section,
        vaccination_health=vacc_health_section,
        purchase_financial=purchase_section,
        biosecurity_movement=biosecurity_section,
        farm_activity=activity_section,
    )


@router.get(
    "/overview",
    response_model=ReportsOverviewResponse,
    summary="Get centralized farm reports and analytics across all 10 operational modules",
)
def get_reports_overview(
    preset: DatePreset = Query(default="all_time"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    breed_id: int | None = Query(default=None),
    gender: str | None = Query(default=None),
    health_status: str | None = Query(default=None),
    location_id: int | None = Query(default=None),
    supplier_id: int | None = Query(default=None),
    purchase_category: str | None = Query(default=None),
    vaccination_status: str | None = Query(default=None),
    incident_category: str | None = Query(default=None),
    record_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> ReportsOverviewResponse:
    d_from, d_to = resolve_date_range(preset, date_from, date_to)
    return _build_reports_payload(
        db,
        current_user=current_user,
        preset=preset,
        d_from=d_from,
        d_to=d_to,
        breed_id=breed_id,
        gender=gender,
        health_status=health_status,
        location_id=location_id,
        supplier_id=supplier_id,
        purchase_category=purchase_category,
        vaccination_status=vaccination_status,
        incident_category=incident_category,
        record_status=record_status,
    )


def _extract_export_rows(
    db: Session,
    *,
    module: ReportModule,
    current_user: User,
    overview: ReportsOverviewResponse,
    d_from: date | None,
    d_to: date | None,
) -> tuple[str, list[str], list[list[Any]]]:
    if module == "purchases":
        if current_user.role == ROLE_STAFF:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Farm Staff are not authorized to export financial purchase reports.",
            )
        headers = [
            "Purchase ID",
            "Purchase Date",
            "Category",
            "Item",
            "Supplier",
            "Final Amount",
            "Amount Paid",
            "Payment Status",
        ]
        rows = [
            [
                r["purchase_code"],
                r["purchase_date"],
                r["category"],
                r["item_name"],
                r["supplier_name"] or "",
                r["final_amount"],
                r["amount_paid"],
                r["payment_status"],
            ]
            for r in overview.purchase_financial.recent_purchases
        ]
        return "Purchase & Financial Report", headers, rows

    if module == "pigs":
        pigs = [
            p
            for p in db.query(PigMaster).order_by(PigMaster.id.asc()).all()
            if _in_date_range(p.created_at, d_from, d_to)
        ]
        headers = ["Pig ID", "Name/Tag", "Breed", "Gender", "Category", "DOB", "Weight (kg)", "Health Status", "Active"]
        rows = [
            [
                p.pig_code,
                p.name_or_tag or "",
                p.breed.breed_name if p.breed else str(p.breed_id),
                p.gender,
                p.pig_category,
                p.date_of_birth.isoformat() if p.date_of_birth else "",
                p.current_weight_kg if p.current_weight_kg is not None else "",
                p.health_status,
                "Yes" if p.is_active else "No",
            ]
            for p in pigs
        ]
        return "Pig Population Report", headers, rows

    if module == "breeds":
        headers = ["Breed Code", "Breed Name", "Active", "Registered Pigs"]
        rows = [
            [b["breed_code"], b["breed_name"], "Yes" if b["is_active"] else "No", b["pig_count"]]
            for b in overview.pig_breed.breed_catalog_summary
        ]
        return "Breed Distribution Report", headers, rows

    if module == "breeding":
        rows_db = [
            b
            for b in db.query(BreedingRecord).order_by(BreedingRecord.id.asc()).all()
            if _in_date_range(b.mating_date or b.heat_detected_date or b.created_at, d_from, d_to)
        ]
        headers = ["Record ID", "Sow ID", "Boar ID", "Stage", "Heat Date", "Mating Date", "Preg Confirmed", "Expected Farrowing"]
        rows = [
            [
                b.id,
                b.sow.pig_code if b.sow else b.sow_id,
                b.boar.pig_code if b.boar else (b.boar_id or ""),
                b.lifecycle_stage,
                b.heat_detected_date.isoformat() if b.heat_detected_date else "",
                b.mating_date.isoformat() if b.mating_date else "",
                "Yes" if b.pregnancy_confirmed is True else ("No" if b.pregnancy_confirmed is False else "Pending"),
                b.expected_farrowing_date.isoformat() if b.expected_farrowing_date else "",
            ]
            for b in rows_db
        ]
        return "Breeding Management Report", headers, rows

    if module == "farrowing":
        rows_db = [
            f
            for f in db.query(FarrowingRecord).order_by(FarrowingRecord.actual_farrowing_date.desc()).all()
            if _in_date_range(f.actual_farrowing_date, d_from, d_to)
        ]
        headers = ["Farrowing ID", "Sow ID", "Breeding ID", "Actual Date", "Total Born", "Born Alive", "Stillborn", "Mummified", "Weaned"]
        rows = [
            [
                f.id,
                f.sow.pig_code if f.sow else f.sow_id,
                f.breeding_record_id,
                f.actual_farrowing_date.isoformat(),
                f.total_born,
                f.born_alive,
                f.stillborn,
                f.mummified,
                f.weaned_count if f.weaned_count is not None else "",
            ]
            for f in rows_db
        ]
        return "Farrowing Outcomes Report", headers, rows

    if module == "vaccinations":
        today = date.today()
        rows_db = [
            v
            for v in db.query(VaccinationRecord).order_by(VaccinationRecord.id.desc()).all()
            if _in_date_range(v.administered_date or v.scheduled_date or v.created_at, d_from, d_to)
        ]
        headers = ["Record ID", "Pig ID", "Vaccine Name", "Scheduled Date", "Administered Date", "Next Due", "Effective Status", "Administered By"]
        rows = [
            [
                v.id,
                v.pig.pig_code if v.pig else v.pig_id,
                v.vaccine_name,
                v.scheduled_date.isoformat() if v.scheduled_date else "",
                v.administered_date.isoformat() if v.administered_date else "",
                v.next_due_date.isoformat() if v.next_due_date else "",
                compute_effective_vaccination_status(v, today),
                v.administered_by or "",
            ]
            for v in rows_db
        ]
        return "Vaccination Compliance Report", headers, rows

    if module == "health":
        rows_db = [
            h
            for h in db.query(HealthTreatmentRecord).order_by(HealthTreatmentRecord.record_date.desc()).all()
            if _in_date_range(h.record_date, d_from, d_to)
        ]
        headers = ["Record ID", "Pig ID", "Date", "Type", "Symptoms", "Diagnosis", "Medication", "Outcome"]
        rows = [
            [
                h.id,
                h.pig.pig_code if h.pig else h.pig_id,
                h.record_date.isoformat(),
                h.event_type,
                h.symptoms or "",
                h.diagnosis or "",
                h.medication_name or "",
                h.outcome_status,
            ]
            for h in rows_db
        ]
        return "Health & Treatment Report", headers, rows

    if module == "biosecurity":
        rows_db = [
            e
            for e in db.query(BiosecurityEvent).order_by(BiosecurityEvent.event_date.desc()).all()
            if _in_date_range(e.event_date, d_from, d_to)
        ]
        headers = ["Event ID", "Date", "Category", "Severity", "Location", "Resolution Status", "Description"]
        rows = [
            [
                e.id,
                e.event_date.date().isoformat() if e.event_date else "",
                e.event_category,
                e.severity,
                e.location.name if e.location else "",
                e.resolution_status,
                e.description,
            ]
            for e in rows_db
        ]
        return "Biosecurity Incidents & Events Report", headers, rows

    if module == "movements":
        headers = ["Movement Code", "Pig ID", "From Location", "To Location", "Timestamp", "Reason"]
        rows = [
            [
                m["movement_code"],
                m["pig_code"],
                m["from_location"],
                m["to_location"],
                m["movement_at"],
                m["reason"],
            ]
            for m in overview.biosecurity_movement.movement_history
        ]
        return "Animal Movement Report", headers, rows

    if module == "activity":
        headers = ["Module", "Action Count"]
        rows = [[m.label, m.count] for m in overview.farm_activity.modules_breakdown]
        return "Farm Activity Summary Report", headers, rows

    # farm_summary (complete multi-section summary, no AI predictions, RBAC-safe financial section)
    headers = ["Section", "Metric", "Value"]
    rows = [
        ["1. Pig Population", "Total Registered Pigs", overview.pig_breed.total_pigs],
        ["1. Pig Population", "Active / Inactive", f"{overview.pig_breed.active_pigs} / {overview.pig_breed.inactive_pigs}"],
        ["1. Pig Population", "Male / Female", f"{overview.pig_breed.male_count} / {overview.pig_breed.female_count}"],
        ["2. Breed Distribution", "Configured Breeds", len(overview.pig_breed.breed_catalog_summary)],
        ["3. Breeding & Farrowing", "Total Breeding Records", overview.breeding_farrowing.total_breeding_records],
        ["3. Breeding & Farrowing", "Confirmed Pregnancies", overview.breeding_farrowing.confirmed_pregnancies],
        ["3. Breeding & Farrowing", "Completed Farrowings", overview.breeding_farrowing.completed_farrowings],
        ["3. Breeding & Farrowing", "Total Piglets Born (Alive)", f"{overview.breeding_farrowing.total_piglets_born} ({overview.breeding_farrowing.total_born_alive})"],
        ["4. Vaccination Summary", "Total / Completed", f"{overview.vaccination_health.total_vaccinations} / {overview.vaccination_health.completed_vaccinations}"],
        ["4. Vaccination Summary", "Due Today / Overdue", f"{overview.vaccination_health.due_today_vaccinations} / {overview.vaccination_health.overdue_vaccinations}"],
        ["5. Health & Treatment", "Health Records / Active Treatments", f"{overview.vaccination_health.total_health_records} / {overview.vaccination_health.active_treatment_cases}"],
        [
            "6. Purchase Expenditure",
            "Total / Paid / Pending",
            "Restricted for Staff"
            if overview.purchase_financial.restricted
            else f"{overview.purchase_financial.total_expenditure:.2f} / {overview.purchase_financial.paid_amount:.2f} / {overview.purchase_financial.pending_amount:.2f}",
        ],
        ["7. Biosecurity Summary", "Total Events / Open Incidents", f"{overview.biosecurity_movement.total_biosecurity_events} / {overview.biosecurity_movement.open_incidents}"],
        ["7. Biosecurity Summary", "Active Quarantines / Overdue Cleaning", f"{overview.biosecurity_movement.active_quarantines} / {overview.biosecurity_movement.overdue_cleaning_tasks}"],
        ["8. Animal Movements", "Recorded Movements", overview.biosecurity_movement.total_movements],
        ["9. Reminders", "Active Operational Reminders", len(overview.farm_activity.upcoming_reminders)],
    ]
    return "Complete Digital Farm Summary Report", headers, rows


@router.get("/export", summary="Export filtered module or complete farm summary report as CSV, XLSX, or PDF")
def export_report(
    module: ReportModule = Query(default="farm_summary"),
    export_format: ExportFormat = Query(default="csv", alias="format"),
    preset: DatePreset = Query(default="all_time"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    breed_id: int | None = Query(default=None),
    gender: str | None = Query(default=None),
    health_status: str | None = Query(default=None),
    location_id: int | None = Query(default=None),
    supplier_id: int | None = Query(default=None),
    purchase_category: str | None = Query(default=None),
    vaccination_status: str | None = Query(default=None),
    incident_category: str | None = Query(default=None),
    record_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
):
    d_from, d_to = resolve_date_range(preset, date_from, date_to)
    overview = _build_reports_payload(
        db,
        current_user=current_user,
        preset=preset,
        d_from=d_from,
        d_to=d_to,
        breed_id=breed_id,
        gender=gender,
        health_status=health_status,
        location_id=location_id,
        supplier_id=supplier_id,
        purchase_category=purchase_category,
        vaccination_status=vaccination_status,
        incident_category=incident_category,
        record_status=record_status,
    )
    title, headers, rows = _extract_export_rows(
        db,
        module=module,
        current_user=current_user,
        overview=overview,
        d_from=d_from,
        d_to=d_to,
    )
    date_range_label = (
        f"{d_from.isoformat() if d_from else 'All'} to {d_to.isoformat() if d_to else 'Present'}"
    )
    gen_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # Archive metadata & audit log
    rep_code = f"REP-{uuid.uuid4().hex[:8].upper()}"
    db.add(
        ReportsArchive(
            generated_by_user_id=current_user.id,
            report_code=rep_code,
            report_type=f"{module}_{export_format}",
            title=title,
            date_from=d_from,
            date_to=d_to,
            filter_params={"preset": preset, "module": module, "format": export_format},
            summary_metrics={"row_count": len(rows)},
        )
    )
    record_audit_log(
        db,
        user_id=current_user.id,
        action=f"export_{export_format}",
        entity_type="reports_archive",
        entity_id=rep_code,
        details={"module": module, "row_count": len(rows), "date_range": date_range_label},
    )
    db.commit()

    filename_base = f"pigfarm_{module}_{date.today().isoformat()}"

    if export_format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([title])
        writer.writerow(["Generated", gen_ts, "Date Range", date_range_label])
        writer.writerow([])
        writer.writerow(headers)
        for row in rows:
            writer.writerow(row)
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename_base}.csv"'},
        )

    if export_format == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = module[:31]
        ws.append([title])
        ws.append(["Generated", gen_ts, "Date Range", date_range_label])
        ws.append([])
        ws.append(headers)
        header_fill = PatternFill(start_color="14532D", end_color="14532D", fill_type="solid")
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=4, column=col_idx)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = header_fill
        for row in rows:
            ws.append(row)
        xlsx_buf = io.BytesIO()
        wb.save(xlsx_buf)
        xlsx_buf.seek(0)
        return StreamingResponse(
            xlsx_buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename_base}.xlsx"'},
        )

    # PDF export
    pdf_buf = io.BytesIO()
    doc = SimpleDocTemplate(pdf_buf, pagesize=landscape(letter), topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>{title}</b>", styles["Title"]),
        Paragraph(
            f"Generated: {gen_ts} | Date Range: {date_range_label} | Decision-support report (no AI predictions).",
            styles["Normal"],
        ),
        Spacer(1, 12),
    ]
    table_data = [headers] + (
        [[str(c) for c in r] for r in rows] if rows else [["No records in selected range"] + [""] * (len(headers) - 1)]
    )
    tbl = Table(table_data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14532d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ]
        )
    )
    elements.append(tbl)
    doc.build(elements)
    pdf_buf.seek(0)
    return StreamingResponse(
        pdf_buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename_base}.pdf"'},
    )


@router.get(
    "/dataset-readiness",
    response_model=DatasetReadinessResponse,
    summary="Inspect current farm database readiness for future AI/ML model training",
)
def get_dataset_readiness(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)),
) -> DatasetReadinessResponse:
    pigs = db.query(PigMaster).all()
    breedings = db.query(BreedingRecord).all()
    farrowings = db.query(FarrowingRecord).all()
    health_logs = db.query(HealthTreatmentRecord).all()

    # 1. Breeding conception prediction readiness
    br_complete = sum(
        1
        for b in breedings
        if b.sow_id and b.breed_id and b.mating_date and b.pregnancy_confirmed is not None
    )
    br_pct = round((br_complete / len(breedings)) * 100.0, 1) if breedings else 0.0
    br_missing = []
    if any(b.pregnancy_confirmed is None for b in breedings):
        br_missing.append("pregnancy_confirmed (unverified checks)")
    if any(b.boar_id is None for b in breedings):
        br_missing.append("boar_id (AI/unknown sire)")
    if any(b.sow and b.sow.current_weight_kg is None for b in breedings):
        br_missing.append("sow current_weight_kg")

    # 2. Litter-size prediction readiness
    f_complete = sum(
        1 for f in farrowings if f.total_born is not None and f.born_alive is not None and f.breeding_record_id
    )
    f_pct = round((f_complete / len(farrowings)) * 100.0, 1) if farrowings else 0.0
    f_missing = []
    if any(f.avg_birth_weight_kg is None for f in farrowings):
        f_missing.append("avg_birth_weight_kg")
    if any(f.male_piglets is None or f.female_piglets is None for f in farrowings):
        f_missing.append("male_piglets / female_piglets")

    # 3. Farrowing-date modelling readiness
    fd_complete = sum(
        1
        for f in farrowings
        if f.actual_farrowing_date and f.breeding_record and f.breeding_record.mating_date
    )
    fd_pct = round((fd_complete / len(farrowings)) * 100.0, 1) if farrowings else 0.0

    # 4. Health analytics readiness
    h_complete = sum(
        1 for h in health_logs if h.pig_id and h.record_date and (h.symptoms or h.diagnosis)
    )
    h_pct = round((h_complete / len(health_logs)) * 100.0, 1) if health_logs else 0.0
    h_missing = []
    if any(h.body_temperature_c is None for h in health_logs):
        h_missing.append("body_temperature_c")
    if any(h.diagnosis is None for h in health_logs):
        h_missing.append("veterinary diagnosis")

    domains = [
        DatasetDomainReadiness(
            domain="Conception & Breeding Prediction (XGBoost / LSTM)",
            source_table="breeding_records + pig_master",
            available_records=len(breedings),
            recommended_minimum=200,
            sufficient_for_training=br_complete >= 200,
            usable_fields=["sow_id", "boar_id", "breed_id", "mating_date", "mating_type", "cycle_number", "pregnancy_confirmed"],
            missing_or_inconsistent_fields=br_missing or (["No records yet"] if not breedings else []),
            completeness_pct=br_pct,
            assessment_note=(
                "Insufficient local farm history; public dataset supplementation or synthetic development data required."
                if br_complete < 200
                else "Sufficient historical records available for baseline training."
            ),
        ),
        DatasetDomainReadiness(
            domain="Litter-Size Prediction",
            source_table="farrowing_records + breeding_records",
            available_records=len(farrowings),
            recommended_minimum=150,
            sufficient_for_training=f_complete >= 150,
            usable_fields=["sow_id", "breeding_record_id", "total_born", "born_alive", "stillborn", "mummified"],
            missing_or_inconsistent_fields=f_missing or (["No records yet"] if not farrowings else []),
            completeness_pct=f_pct,
            assessment_note=(
                "Insufficient farrowing records for standalone farm training."
                if f_complete < 150
                else "Sufficient litter records available."
            ),
        ),
        DatasetDomainReadiness(
            domain="Expected Farrowing-Date Modelling",
            source_table="breeding_records + farrowing_records",
            available_records=fd_complete,
            recommended_minimum=100,
            sufficient_for_training=fd_complete >= 100,
            usable_fields=["mating_date", "breed_id", "actual_farrowing_date"],
            missing_or_inconsistent_fields=[] if fd_complete > 0 else ["paired mating_date & actual_farrowing_date"],
            completeness_pct=fd_pct,
            assessment_note=(
                "Use 114-day gestation baseline until >=100 paired mating-farrowing cycles are recorded."
                if fd_complete < 100
                else "Sufficient paired gestation cycles available."
            ),
        ),
        DatasetDomainReadiness(
            domain="Health & Biosecurity Analytics",
            source_table="health_treatment_records + biosecurity_events",
            available_records=len(health_logs),
            recommended_minimum=250,
            sufficient_for_training=h_complete >= 250,
            usable_fields=["pig_id", "record_date", "event_type", "symptoms", "severity", "outcome_status"],
            missing_or_inconsistent_fields=h_missing or (["No records yet"] if not health_logs else []),
            completeness_pct=h_pct,
            assessment_note=(
                f"Currently {len(pigs)} pig(s) and {len(health_logs)} health log(s); insufficient volume for predictive health ML."
                if h_complete < 250
                else "Sufficient clinical records available."
            ),
        ),
    ]

    overall_ready = all(d.sufficient_for_training for d in domains)
    return DatasetReadinessResponse(
        generated_at_utc=datetime.now(timezone.utc),
        overall_training_ready=overall_ready,
        summary_note=(
            "Current farm database records do NOT yet meet minimum sample thresholds for standalone ML training; "
            "clearly labelled public/synthetic datasets should be used in the next stage."
            if not overall_ready
            else "All domains meet baseline training sample thresholds."
        ),
        privacy_and_export_notes=[
            "Passwords, JWT tokens, and user credentials are never included in dataset exports.",
            "Visitor phone numbers and supplier financial records are restricted by RBAC.",
            "Exported training sets must anonymize user identifiers before external ML experiments.",
        ],
        domains=domains,
    )


@router.get(
    "/archive",
    response_model=list[ReportArchiveItem],
    summary="List previously exported reports from reports_archive",
)
def list_report_archive(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)),
) -> list[ReportsArchive]:
    return (
        db.query(ReportsArchive)
        .order_by(ReportsArchive.created_at.desc(), ReportsArchive.id.desc())
        .limit(30)
        .all()
    )
