"""Authorized, read-only SQLAlchemy query tools for the Farming Assistant Chatbot.

Strictly enforces existing backend RBAC rules per role and never exposes
passwords, tokens, private user PII, visitor phone numbers, or unauthorized financials.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.permissions import (
    ROLE_ADMIN,
    ROLE_FARM_MANAGER,
    ROLE_STAFF,
    ROLE_VETERINARIAN,
)
from database.models import (
    BiosecurityEvent,
    BreedMaster,
    BreedingRecord,
    CleaningTask,
    FarmLocation,
    FarrowingRecord,
    HealthTreatmentRecord,
    PigMaster,
    PurchaseRecord,
    Supplier,
    User,
    VaccinationRecord,
    VisitorLog,
)

MEDICAL_PURCHASE_CATEGORIES = ("livestock", "pig_livestock", "medicine", "vaccine")


@dataclass
class DatabaseQueryResult:
    triggered: bool = False
    facts_lines: list[str] = field(default_factory=list)
    modules_queried: list[str] = field(default_factory=list)
    restricted_notices: list[str] = field(default_factory=list)
    citations: list[dict[str, Any]] = field(default_factory=list)

    @property
    def facts_markdown(self) -> str | None:
        if not self.facts_lines:
            return None
        return "\n".join(self.facts_lines)


def get_role_capabilities(role: str) -> dict[str, list[str]]:
    """Describe permitted and restricted database query areas for a role."""
    base_allowed = [
        "Pig registry & herd status",
        "Breed catalog & performance",
        "Breeding cycles & expected farrowing dates",
        "Farrowing records & litter counts",
        "Vaccination schedules & reminders",
        "Health observations, treatments & quarantine",
        "Biosecurity locations, cleaning tasks & incidents",
    ]
    if role == ROLE_ADMIN:
        return {
            "allowed": base_allowed + ["Full purchase & supplier analytics", "System audit summary counts"],
            "restricted": ["Other users' private chat histories", "Plaintext passwords or tokens"],
        }
    if role == ROLE_FARM_MANAGER:
        return {
            "allowed": base_allowed + ["Full purchase & supplier analytics", "Operational audit summary counts"],
            "restricted": ["User account credentials & role administration", "Other users' private chat histories"],
        }
    if role == ROLE_VETERINARIAN:
        return {
            "allowed": base_allowed + ["Veterinary/vaccine/livestock purchase summaries"],
            "restricted": [
                "General farm feed/equipment purchase financials & supplier spend",
                "User accounts & system audit logs",
                "Other users' private chat histories",
            ],
        }
    return {
        "allowed": base_allowed,
        "restricted": [
            "Purchase records, supplier financials & expenditure analytics",
            "User accounts & system audit logs",
            "Visitor personal phone numbers & other users' chat histories",
        ],
    }


PIG_ID_PATTERN = re.compile(
    r"\b(?:pig[-_][a-z0-9-]+|pig\s*#\s*[a-z0-9-]+|pig\s+\d+[a-z0-9-]*|[a-z]{1,6}-(?:sow|boar|pig|hog)-\d+[a-z0-9-]*)\b",
    re.IGNORECASE,
)


def _extract_pig_codes(query: str) -> list[str]:
    matches = PIG_ID_PATTERN.findall(query)
    cleaned: list[str] = []
    for m in matches:
        code = m.replace("#", "").strip().upper().replace(" ", "-")
        if code and code not in ("PIG", "PIGS", "PIGLET", "PIGLETS") and any(ch.isdigit() for ch in code):
            cleaned.append(code)
    return cleaned


def _detect_intents(query: str) -> dict[str, bool]:
    q = query.lower()
    db_markers = (
        "our ", "my ", "current", "currently", "registered", "database", "portal",
        "farm", "how many", "list", "show", "upcoming", "overdue", "due", "recent",
        "summary", "status", "total", "which pig", "which sow", "who",
    )
    mentions_specific_pig = bool(_extract_pig_codes(query))

    wants_pigs = any(w in q for w in ("how many pig", "registered pig", "total pig", "herd", "pig count", "pigs we have", "pigs are"))
    wants_breeds = any(w in q for w in ("our breed", "registered breed", "breeds in", "breed list", "breed count", "how many breed"))
    wants_vacc = any(w in q for w in ("upcoming vaccin", "due vaccin", "overdue vaccin", "vaccination record", "vaccinations due", "vaccine schedule in", "need vaccination", "have vaccination", "have upcoming vaccin"))
    wants_breeding = any(w in q for w in ("breeding record", "pregnant sow", "farrowing date", "upcoming farrow", "expected farrow", "farrowing record", "sow", "mating record", "active breeding"))
    wants_health = any(w in q for w in ("health record", "treatment record", "sick pig", "quarantined", "quarantine", "under treatment", "recent health"))
    wants_bio = (
        bool(re.search(r"\b(biosecurity|cleaning task|cleaning tasks|visitor|visitors|farm location|farm locations|pen|pens)\b", q))
        and any(m in q for m in db_markers)
    )
    wants_purchases = any(w in q for w in ("purchase", "expenditure", "spending", "spend", "expense", "supplier", "invoice", "payment", "cost", "spent"))
    wants_sensitive = any(w in q for w in ("password", "secret key", "jwt", "token", "audit log", "all users", "user list", "other user", "chat history of", "phone number", "contact number"))

    # Catch broad DB questions like "show our farm summary" or "give me a herd overview"
    broad_farm_overview = any(
        phrase in q
        for phrase in ("farm summary", "farm overview", "dashboard summary", "herd overview", "farm status")
    )

    return {
        "specific_pig": mentions_specific_pig,
        "pigs": wants_pigs or broad_farm_overview,
        "breeds": wants_breeds,
        "vaccinations": wants_vacc or broad_farm_overview,
        "breeding": wants_breeding or broad_farm_overview,
        "health": wants_health or broad_farm_overview,
        "biosecurity": wants_bio,
        "purchases": wants_purchases,
        "sensitive": wants_sensitive,
    }


def query_authorized_farm_data(query: str, db: Session, current_user: User) -> DatabaseQueryResult:
    """Execute only DB queries permitted for current_user.role and return grounded facts."""
    intents = _detect_intents(query)
    res = DatabaseQueryResult()

    if not any(intents.values()):
        return res

    res.triggered = True
    today = date.today()
    role = current_user.role

    # 1. Sensitive credentials / other user histories / raw audit / phone numbers
    if intents["sensitive"]:
        res.restricted_notices.append(
            "Privacy & Security Guard: Passwords, JWT tokens, visitor phone numbers, other users' chat sessions, and restricted user/audit tables cannot be exposed through the chatbot."
        )

    # 2. Financial / Purchase RBAC enforcement
    if intents["purchases"]:
        if role == ROLE_STAFF:
            res.restricted_notices.append(
                f"Access Denied ({role}): Your role is not authorized to view farm purchase records, supplier financials, or expenditure totals."
            )
        elif role == ROLE_VETERINARIAN:
            # Vet can only see medical / vaccine / livestock category totals (matching Stage 7/9 RBAC)
            rows = (
                db.query(PurchaseRecord)
                .filter(PurchaseRecord.category.in_(MEDICAL_PURCHASE_CATEGORIES))
                .all()
            )
            res.modules_queried.append("purchases_veterinary_subset")
            res.citations.append({"title": "Live Farm DB — Medical/Vaccine Purchases (Vet Scope)", "source": "purchase_records", "url": ""})
            if not rows:
                res.facts_lines.append("- **Medical / Vaccine / Livestock Purchases (Vet Scope):** 0 records logged.")
            else:
                total_amt = sum(float(r.final_amount or r.total_cost or 0.0) for r in rows)
                res.facts_lines.append(
                    f"- **Medical / Vaccine / Livestock Purchases (Vet Scope):** {len(rows)} records totaling ₹{total_amt:,.2f} (general feed/equipment financials are restricted for your role)."
                )
            res.restricted_notices.append(
                "Partial Financial Restriction (veterinarian): General farm equipment, feed spend, and full supplier financial analytics are restricted to Farm Managers and Administrators."
            )
        else:
            # Admin or Farm Manager: full summary
            total_purchases = db.query(func.count(PurchaseRecord.id)).scalar() or 0
            supplier_count = db.query(func.count(Supplier.id)).scalar() or 0
            all_rows = db.query(PurchaseRecord).all()
            total_spend = sum(float(r.final_amount or r.total_cost or 0.0) for r in all_rows)
            paid_amt = sum(float(r.amount_paid or 0.0) for r in all_rows)
            pending_cnt = sum(1 for r in all_rows if r.payment_status in ("pending", "partially_paid", "overdue"))
            res.modules_queried.append("purchases")
            res.citations.append({"title": "Live Farm DB — Purchases & Suppliers", "source": "purchase_records, suppliers", "url": ""})
            res.facts_lines.append(
                f"- **Purchases & Suppliers:** {total_purchases} purchase records across {supplier_count} suppliers; total value ₹{total_spend:,.2f}, paid ₹{paid_amt:,.2f}, unpaid/partial orders: {pending_cnt}."
            )

    # 3. Specific Pig Lookup by Code
    if intents["specific_pig"]:
        codes = _extract_pig_codes(query)
        matched_any = False
        for raw_code in codes[:3]:
            norm = raw_code.upper().replace(" ", "")
            pig = (
                db.query(PigMaster)
                .filter(func.upper(PigMaster.pig_code) == norm)
                .first()
            )
            if pig:
                matched_any = True
                breed_name = pig.breed.breed_name if pig.breed else "Unassigned"
                loc_name = pig.current_location.name if pig.current_location else "Unassigned"
                vacc_cnt = db.query(func.count(VaccinationRecord.id)).filter(VaccinationRecord.pig_id == pig.id).scalar() or 0
                health_cnt = db.query(func.count(HealthTreatmentRecord.id)).filter(HealthTreatmentRecord.pig_id == pig.id).scalar() or 0
                res.facts_lines.append(
                    f"- **Pig `{pig.pig_code}`** ({pig.name_or_tag or 'No tag'}): Gender `{pig.gender}`, Breed `{breed_name}`, Location `{loc_name}`, Health `{pig.health_status}`, Reproductive `{pig.reproductive_status}`, Weight `{pig.current_weight_kg or 'N/A'} kg`, Vaccinations: `{vacc_cnt}`, Health logs: `{health_cnt}`."
                )
        if not matched_any and codes:
            res.facts_lines.append(
                f"- **Pig Lookup:** No registered pig matched identifier(s) `{', '.join(c.upper() for c in codes[:3])}` in `pig_master`."
            )
        res.modules_queried.append("pig_lookup")
        res.citations.append({"title": "Live Farm DB — Individual Pig Profile", "source": "pig_master", "url": ""})

    # 4. Herd Overview
    if intents["pigs"]:
        total_pigs = db.query(func.count(PigMaster.id)).scalar() or 0
        active_pigs = db.query(func.count(PigMaster.id)).filter(PigMaster.is_active == True).scalar() or 0  # noqa: E712
        status_rows = (
            db.query(PigMaster.health_status, func.count(PigMaster.id))
            .filter(PigMaster.is_active == True)  # noqa: E712
            .group_by(PigMaster.health_status)
            .all()
        )
        gender_rows = (
            db.query(PigMaster.gender, func.count(PigMaster.id))
            .filter(PigMaster.is_active == True)  # noqa: E712
            .group_by(PigMaster.gender)
            .all()
        )
        res.modules_queried.append("pigs")
        res.citations.append({"title": "Live Farm DB — Pig Registry", "source": "pig_master", "url": ""})
        if total_pigs == 0:
            res.facts_lines.append("- **Registered Pigs:** `0` pigs are currently registered in the farm database.")
        else:
            st_txt = ", ".join(f"{k}: {v}" for k, v in status_rows) or "none"
            gd_txt = ", ".join(f"{k}: {v}" for k, v in gender_rows) or "none"
            res.facts_lines.append(
                f"- **Registered Pigs:** `{total_pigs}` total (`{active_pigs}` active). Gender breakdown: {gd_txt}. Health status: {st_txt}."
            )

    # 5. Breed Catalog
    if intents["breeds"]:
        breeds = db.query(BreedMaster).order_by(BreedMaster.id.asc()).all()
        res.modules_queried.append("breeds")
        res.citations.append({"title": "Live Farm DB — Breed Catalog", "source": "breed_master", "url": ""})
        if not breeds:
            res.facts_lines.append("- **Breed Catalog:** `0` breeds configured.")
        else:
            parts = []
            for b in breeds:
                cnt = db.query(func.count(PigMaster.id)).filter(PigMaster.breed_id == b.id, PigMaster.is_active == True).scalar() or 0  # noqa: E712
                parts.append(f"`{b.breed_code}` ({b.breed_name}, {cnt} pigs)")
            res.facts_lines.append(f"- **Configured Breeds ({len(breeds)}):** " + "; ".join(parts) + ".")

    # 6. Vaccination Schedule & Reminders
    if intents["vaccinations"]:
        total_v = db.query(func.count(VaccinationRecord.id)).scalar() or 0
        upcoming_rows = (
            db.query(VaccinationRecord, PigMaster.pig_code)
            .join(PigMaster, VaccinationRecord.pig_id == PigMaster.id)
            .filter(
                VaccinationRecord.status.in_(["scheduled", "overdue"]),
                VaccinationRecord.scheduled_date >= today,
            )
            .order_by(VaccinationRecord.scheduled_date.asc())
            .limit(8)
            .all()
        )
        overdue_cnt = (
            db.query(func.count(VaccinationRecord.id))
            .filter(
                VaccinationRecord.status != "completed",
                VaccinationRecord.scheduled_date < today,
            )
            .scalar()
            or 0
        )
        res.modules_queried.append("vaccinations")
        res.citations.append({"title": "Live Farm DB — Vaccination Records", "source": "vaccination_records", "url": ""})
        if total_v == 0:
            res.facts_lines.append("- **Vaccinations:** `0` vaccination records exist in the database.")
        else:
            res.facts_lines.append(
                f"- **Vaccinations Overview:** `{total_v}` total records, `{overdue_cnt}` overdue, `{len(upcoming_rows)}` upcoming scheduled listed below:"
            )
            for vrec, pcode in upcoming_rows:
                res.facts_lines.append(
                    f"  - Pig `{pcode}`: `{vrec.vaccine_name}` ({vrec.disease_target}) scheduled `{vrec.scheduled_date}` [status: `{vrec.status}`]"
                )

    # 7. Breeding & Expected Farrowing Dates
    if intents["breeding"]:
        total_br = db.query(func.count(BreedingRecord.id)).scalar() or 0
        pregnant_rows = (
            db.query(BreedingRecord, PigMaster.pig_code)
            .join(PigMaster, BreedingRecord.sow_id == PigMaster.id)
            .filter(BreedingRecord.pregnancy_confirmed == True)  # noqa: E712
            .order_by(BreedingRecord.expected_farrowing_date.asc())
            .limit(8)
            .all()
        )
        recent_br = (
            db.query(BreedingRecord, PigMaster.pig_code)
            .join(PigMaster, BreedingRecord.sow_id == PigMaster.id)
            .order_by(BreedingRecord.id.desc())
            .limit(5)
            .all()
        )
        total_far = db.query(func.count(FarrowingRecord.id)).scalar() or 0
        res.modules_queried.append("breeding_farrowing")
        res.citations.append({"title": "Live Farm DB — Breeding & Farrowing", "source": "breeding_records, farrowing_records", "url": ""})
        if total_br == 0 and total_far == 0:
            res.facts_lines.append("- **Breeding & Farrowing:** `0` breeding records and `0` farrowing records exist in the database.")
        else:
            res.facts_lines.append(
                f"- **Breeding & Farrowing:** `{total_br}` breeding records, `{len(pregnant_rows)}` confirmed pregnancy record(s), `{total_far}` completed farrowing record(s)."
            )
            for br, sow_code in pregnant_rows:
                res.facts_lines.append(
                    f"  - Confirmed Pregnant Sow `{sow_code}` (Cycle #{br.cycle_number}): Stage `{br.lifecycle_stage}`, Est. Farrowing `{br.expected_farrowing_date}`"
                )
            if not pregnant_rows and recent_br:
                for br, sow_code in recent_br:
                    res.facts_lines.append(
                        f"  - Sow `{sow_code}` (Cycle #{br.cycle_number}): Stage `{br.lifecycle_stage}`, Mating `{br.mating_date or 'pending'}`"
                    )

    # 8. Health, Treatments & Quarantine
    if intents["health"]:
        total_hl = db.query(func.count(HealthTreatmentRecord.id)).scalar() or 0
        flagged_pigs = (
            db.query(PigMaster)
            .filter(
                PigMaster.is_active == True,  # noqa: E712
                PigMaster.health_status.in_(["sick", "under_treatment", "quarantined", "under_observation"]),
            )
            .limit(8)
            .all()
        )
        recent_hl = (
            db.query(HealthTreatmentRecord, PigMaster.pig_code)
            .join(PigMaster, HealthTreatmentRecord.pig_id == PigMaster.id)
            .order_by(HealthTreatmentRecord.record_date.desc(), HealthTreatmentRecord.id.desc())
            .limit(5)
            .all()
        )
        res.modules_queried.append("health_treatments")
        res.citations.append({"title": "Live Farm DB — Health & Treatment Records", "source": "health_treatment_records, pig_master", "url": ""})
        if total_hl == 0 and not flagged_pigs:
            res.facts_lines.append("- **Health & Treatments:** `0` health/treatment records logged and `0` sick/quarantined pigs flagged.")
        else:
            res.facts_lines.append(
                f"- **Health & Quarantine:** `{total_hl}` health/treatment log(s); `{len(flagged_pigs)}` active pig(s) currently flagged (`sick`/`under_treatment`/`quarantined`/`under_observation`)."
            )
            for p in flagged_pigs:
                res.facts_lines.append(f"  - Flagged Pig `{p.pig_code}`: status `{p.health_status}`")
            for hrec, pcode in recent_hl:
                res.facts_lines.append(
                    f"  - `{hrec.record_date}` Pig `{pcode}` ({hrec.event_type}): status `{hrec.outcome_status}`, obs: {(hrec.symptoms or hrec.notes or 'logged')[:80]}"
                )

    # 9. Biosecurity, Locations, Cleaning, Visitors (no phone numbers!)
    if intents["biosecurity"]:
        loc_cnt = db.query(func.count(FarmLocation.id)).scalar() or 0
        open_incidents = (
            db.query(func.count(BiosecurityEvent.id))
            .filter(BiosecurityEvent.resolved == False)  # noqa: E712
            .scalar()
            or 0
        )
        pending_clean = (
            db.query(func.count(CleaningTask.id))
            .filter(CleaningTask.status != "completed")
            .scalar()
            or 0
        )
        present_visitors = (
            db.query(func.count(VisitorLog.id))
            .filter(VisitorLog.exit_time.is_(None))
            .scalar()
            or 0
        )
        res.modules_queried.append("biosecurity")
        res.citations.append({"title": "Live Farm DB — Biosecurity & Locations", "source": "farm_locations, biosecurity_events, cleaning_tasks", "url": ""})
        res.facts_lines.append(
            f"- **Biosecurity & Housing:** `{loc_cnt}` registered farm locations, `{open_incidents}` unresolved biosecurity event(s), `{pending_clean}` pending/overdue cleaning task(s), `{present_visitors}` visitor(s) currently checked in (personal contact numbers omitted for privacy)."
        )

    return res
