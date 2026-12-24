"""Stage 7 Purchase Management, Livestock Integration, Payment Tracking, Invoice Uploads & Analytics APIs."""

from __future__ import annotations

import csv
import io
import uuid
from collections import defaultdict
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import asc, desc, func, or_
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.permissions import (
    ALL_ROLES,
    ROLE_ADMIN,
    ROLE_FARM_MANAGER,
    ROLE_STAFF,
    ROLE_VETERINARIAN,
    require_roles,
)
from backend.app.dependencies import get_db
from backend.app.schemas.common import MessageResponse, PaginatedResponse
from backend.app.schemas.purchase import (
    BUILTIN_PURCHASE_CATEGORIES,
    MonthlyPurchasePoint,
    PaymentBreakdownPoint,
    PurchaseAnalyticsResponse,
    PurchaseCategoryOption,
    PurchaseCategorySummary,
    PurchaseCreate,
    PurchasePaymentCreate,
    PurchasePaymentLedgerResponse,
    PurchasePaymentResponse,
    PurchaseResponse,
    PurchaseSummaryResponse,
    PurchaseUpdate,
    SupplierSpendPoint,
)
from backend.app.services.audit_service import record_audit_log
from database.models import (
    BreedMaster,
    FarmLocation,
    PigMaster,
    PigWeightLog,
    PurchasePayment,
    PurchaseRecord,
    Supplier,
    User,
)

router = APIRouter(prefix="/purchases", tags=["Purchase Management"])

ALLOWED_INVOICE_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}


def _effective_final(record: PurchaseRecord) -> float:
    val = record.final_amount if record.final_amount is not None else record.total_cost
    return round(float(val or 0.0), 2)


def _serialize_purchase(record: PurchaseRecord) -> PurchaseResponse:
    final_amt = _effective_final(record)
    paid = round(float(record.amount_paid or 0.0), 2)
    remaining = round(max(0.0, final_amt - paid), 2)
    item = PurchaseResponse.model_validate(record)
    item.final_amount = final_amt
    item.amount_paid = paid
    item.remaining_balance = remaining
    item.pig_code = record.pig.pig_code if record.pig else None
    item.has_invoice_attachment = bool(record.invoice_storage_key)
    return item


def _apply_purchase_filters(
    query,
    *,
    category: str | None = None,
    supplier_id: int | None = None,
    payment_status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = None,
    current_user: User | None = None,
):
    if current_user and current_user.role == ROLE_VETERINARIAN:
        query = query.filter(
            PurchaseRecord.category.in_(["livestock", "pig_livestock", "medicine", "vaccine"])
        )
    if category:
        query = query.filter(PurchaseRecord.category == category)
    if supplier_id is not None:
        query = query.filter(PurchaseRecord.supplier_id == supplier_id)
    if payment_status:
        query = query.filter(PurchaseRecord.payment_status == payment_status)
    if date_from:
        query = query.filter(PurchaseRecord.purchase_date >= date_from)
    if date_to:
        query = query.filter(PurchaseRecord.purchase_date <= date_to)
    if search:
        raw = search.strip()
        term = f"%{raw}%"
        conditions = [
            PurchaseRecord.purchase_code.ilike(term),
            PurchaseRecord.item_name.ilike(term),
            PurchaseRecord.supplier_name.ilike(term),
            PurchaseRecord.batch_or_invoice_no.ilike(term),
        ]
        if raw.isdigit():
            conditions.append(PurchaseRecord.id == int(raw))
        query = query.filter(or_(*conditions))
    return query


@router.get(
    "/categories",
    response_model=list[PurchaseCategoryOption],
    summary="List built-in and custom purchase categories from database records",
)
def list_purchase_categories(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> list[PurchaseCategoryOption]:
    builtin_map = dict(BUILTIN_PURCHASE_CATEGORIES)
    options = [
        PurchaseCategoryOption(code=code, label=label, is_custom=False)
        for code, label in BUILTIN_PURCHASE_CATEGORIES
    ]
    db_cats = db.query(PurchaseRecord.category).distinct().all()
    for (cat_code,) in db_cats:
        if cat_code and cat_code not in builtin_map:
            options.append(
                PurchaseCategoryOption(
                    code=cat_code,
                    label=cat_code.replace("_", " ").title(),
                    is_custom=True,
                )
            )
    return options


@router.get(
    "",
    response_model=PaginatedResponse[PurchaseResponse],
    summary="List, search, filter, and sort farm purchases",
)
def list_purchases(
    category: str | None = Query(default=None),
    supplier_id: int | None = Query(default=None),
    payment_status: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str = Query(
        default="purchase_date",
        pattern="^(id|purchase_date|purchase_code|category|final_amount|total_cost|payment_status)$",
    ),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> PaginatedResponse[PurchaseResponse]:
    query = _apply_purchase_filters(
        db.query(PurchaseRecord),
        category=category,
        supplier_id=supplier_id,
        payment_status=payment_status,
        date_from=date_from,
        date_to=date_to,
        search=search,
        current_user=current_user,
    )

    sort_map = {
        "id": PurchaseRecord.id,
        "purchase_date": PurchaseRecord.purchase_date,
        "purchase_code": PurchaseRecord.purchase_code,
        "category": PurchaseRecord.category,
        "final_amount": func.coalesce(PurchaseRecord.final_amount, PurchaseRecord.total_cost),
        "total_cost": PurchaseRecord.total_cost,
        "payment_status": PurchaseRecord.payment_status,
    }
    order_col = sort_map.get(sort_by, PurchaseRecord.purchase_date)
    order_expr = asc(order_col) if sort_order == "asc" else desc(order_col)

    total = query.count()
    items = (
        query.order_by(order_expr, PurchaseRecord.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=[_serialize_purchase(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/summary",
    response_model=PurchaseSummaryResponse,
    summary="Aggregate purchase KPIs, payment status breakdown, and expenditure by category",
)
def get_purchase_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*ALL_ROLES)),
) -> PurchaseSummaryResponse:
    records = (
        db.query(PurchaseRecord)
        .order_by(PurchaseRecord.purchase_date.desc(), PurchaseRecord.id.desc())
        .all()
    )

    today = date.today()
    month_start = today.replace(day=1)

    cat_map: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {"record_count": 0, "total_quantity": 0.0, "total_spend": 0.0}
    )

    total_spend = 0.0
    this_month_count = 0
    this_month_spend = 0.0
    pending_count = 0
    pending_amount = 0.0
    paid_count = 0
    paid_amount = 0.0
    partially_paid_count = 0
    partially_paid_amount = 0.0
    overdue_count = 0
    overdue_amount = 0.0

    for rec in records:
        final_amt = _effective_final(rec)
        paid = round(float(rec.amount_paid or 0.0), 2)
        outstanding = round(max(0.0, final_amt - paid), 2)

        total_spend += final_amt
        cat_map[rec.category]["record_count"] += 1
        cat_map[rec.category]["total_quantity"] += float(rec.quantity or 0.0)
        cat_map[rec.category]["total_spend"] += final_amt

        if rec.purchase_date >= month_start:
            this_month_count += 1
            this_month_spend += final_amt

        if rec.payment_status == "paid":
            paid_count += 1
            paid_amount += final_amt
        elif rec.payment_status == "partially_paid":
            partially_paid_count += 1
            partially_paid_amount += outstanding
        elif rec.payment_status == "overdue":
            overdue_count += 1
            overdue_amount += outstanding
        else:
            pending_count += 1
            pending_amount += outstanding

    by_category = [
        PurchaseCategorySummary(
            category=cat,
            record_count=int(vals["record_count"]),
            total_quantity=round(float(vals["total_quantity"]), 2),
            total_spend=round(float(vals["total_spend"]), 2),
        )
        for cat, vals in sorted(cat_map.items())
    ]

    return PurchaseSummaryResponse(
        total_records=len(records),
        total_spend=round(total_spend, 2),
        this_month_count=this_month_count,
        this_month_spend=round(this_month_spend, 2),
        pending_count=pending_count,
        pending_amount=round(pending_amount, 2),
        paid_count=paid_count,
        paid_amount=round(paid_amount, 2),
        partially_paid_count=partially_paid_count,
        partially_paid_amount=round(partially_paid_amount, 2),
        overdue_count=overdue_count,
        overdue_amount=round(overdue_amount, 2),
        by_category=by_category,
        recent_purchases=[_serialize_purchase(r) for r in records[:6]],
    )


@router.get(
    "/analytics",
    response_model=PurchaseAnalyticsResponse,
    summary="Generate purchase analytics by month, category, supplier, and payment status",
)
def get_purchase_analytics(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category: str | None = Query(default=None),
    supplier_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)),
) -> PurchaseAnalyticsResponse:
    query = _apply_purchase_filters(
        db.query(PurchaseRecord),
        date_from=date_from,
        date_to=date_to,
        category=category,
        supplier_id=supplier_id,
    )
    records = query.order_by(PurchaseRecord.purchase_date.asc()).all()

    monthly_map: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {"record_count": 0, "total_spend": 0.0}
    )
    cat_map: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {"record_count": 0, "total_quantity": 0.0, "total_spend": 0.0}
    )
    sup_map: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {"record_count": 0, "total_spend": 0.0}
    )
    pay_map: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {"count": 0, "total_amount": 0.0, "outstanding_amount": 0.0}
    )

    for rec in records:
        final_amt = _effective_final(rec)
        paid = round(float(rec.amount_paid or 0.0), 2)
        outstanding = round(max(0.0, final_amt - paid), 2)
        m_key = rec.purchase_date.strftime("%Y-%m")
        sup_label = rec.supplier.supplier_name if rec.supplier else (rec.supplier_name or "Unassigned")

        monthly_map[m_key]["record_count"] += 1
        monthly_map[m_key]["total_spend"] += final_amt

        cat_map[rec.category]["record_count"] += 1
        cat_map[rec.category]["total_quantity"] += float(rec.quantity or 0.0)
        cat_map[rec.category]["total_spend"] += final_amt

        sup_map[sup_label]["record_count"] += 1
        sup_map[sup_label]["total_spend"] += final_amt

        pay_map[rec.payment_status]["count"] += 1
        pay_map[rec.payment_status]["total_amount"] += final_amt
        pay_map[rec.payment_status]["outstanding_amount"] += outstanding

    return PurchaseAnalyticsResponse(
        monthly_expenditure=[
            MonthlyPurchasePoint(
                month=m,
                record_count=int(v["record_count"]),
                total_spend=round(float(v["total_spend"]), 2),
            )
            for m, v in sorted(monthly_map.items())
        ],
        by_category=[
            PurchaseCategorySummary(
                category=c,
                record_count=int(v["record_count"]),
                total_quantity=round(float(v["total_quantity"]), 2),
                total_spend=round(float(v["total_spend"]), 2),
            )
            for c, v in sorted(cat_map.items(), key=lambda kv: kv[1]["total_spend"], reverse=True)
        ],
        by_supplier=[
            SupplierSpendPoint(
                supplier_name=s,
                record_count=int(v["record_count"]),
                total_spend=round(float(v["total_spend"]), 2),
            )
            for s, v in sorted(sup_map.items(), key=lambda kv: kv[1]["total_spend"], reverse=True)
        ],
        payment_breakdown=[
            PaymentBreakdownPoint(
                status=st,
                count=int(v["count"]),
                total_amount=round(float(v["total_amount"]), 2),
                outstanding_amount=round(float(v["outstanding_amount"]), 2),
            )
            for st, v in sorted(pay_map.items())
        ],
    )


@router.get(
    "/export.csv",
    summary="Export filtered purchase history as CSV",
)
def export_purchases_csv(
    category: str | None = Query(default=None),
    supplier_id: int | None = Query(default=None),
    payment_status: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
):
    query = _apply_purchase_filters(
        db.query(PurchaseRecord),
        category=category,
        supplier_id=supplier_id,
        payment_status=payment_status,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    rows = query.order_by(PurchaseRecord.purchase_date.desc(), PurchaseRecord.id.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Purchase ID",
            "Purchase Date",
            "Category",
            "Item Name",
            "Supplier",
            "Quantity",
            "Unit",
            "Unit Cost",
            "Subtotal",
            "Tax",
            "Discount",
            "Final Amount",
            "Amount Paid",
            "Remaining Balance",
            "Payment Status",
            "Invoice No",
            "Receipt Status",
            "Received By",
        ]
    )
    for r in rows:
        final_amt = _effective_final(r)
        paid = round(float(r.amount_paid or 0.0), 2)
        balance = round(max(0.0, final_amt - paid), 2)
        writer.writerow(
            [
                r.purchase_code,
                r.purchase_date.isoformat(),
                r.category,
                r.item_name,
                r.supplier.supplier_name if r.supplier else (r.supplier_name or ""),
                r.quantity,
                r.unit,
                r.unit_cost,
                r.total_cost,
                r.tax_amount,
                r.discount_amount,
                final_amt,
                paid,
                balance,
                r.payment_status,
                r.batch_or_invoice_no or "",
                r.receipt_status,
                r.received_by or "",
            ]
        )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="export_csv",
        entity_type="purchase_records",
        entity_id="filtered_export",
        details={"row_count": len(rows)},
    )
    db.commit()

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="farm_purchases_export.csv"'},
    )


@router.post(
    "",
    response_model=PurchaseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a farm purchase with server-verified totals and optional transactional livestock pig registration",
)
def create_purchase(
    payload: PurchaseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> PurchaseResponse:
    code = (payload.purchase_code or f"PUR-{uuid.uuid4().hex[:8].upper()}").strip().upper()
    if db.query(PurchaseRecord).filter(PurchaseRecord.purchase_code == code).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Purchase code '{code}' already exists.",
        )

    resolved_supplier_name = payload.supplier_name.strip() if payload.supplier_name else None
    if payload.supplier_id is not None:
        sup = db.query(Supplier).filter(Supplier.id == payload.supplier_id).first()
        if not sup:
            raise HTTPException(status_code=404, detail="Referenced supplier not found.")
        resolved_supplier_name = resolved_supplier_name or sup.supplier_name

    try:
        linked_pig_id = payload.pig_id
        if linked_pig_id is not None:
            existing_pig = db.query(PigMaster).filter(PigMaster.id == linked_pig_id).first()
            if not existing_pig:
                raise HTTPException(status_code=404, detail="Referenced pig not found.")
            existing_pig.acquisition_source = "purchased"
            if existing_pig.acquisition_date is None:
                existing_pig.acquisition_date = payload.purchase_date

        elif payload.new_pig is not None:
            np = payload.new_pig
            pig_code = np.pig_code.strip()
            if db.query(PigMaster).filter(PigMaster.pig_code == pig_code).first():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Pig ID '{pig_code}' already exists.",
                )
            if not db.query(BreedMaster).filter(BreedMaster.id == np.breed_id).first():
                raise HTTPException(status_code=404, detail="Referenced breed not found.")
            if np.current_location_id is not None and not (
                db.query(FarmLocation).filter(FarmLocation.id == np.current_location_id).first()
            ):
                raise HTTPException(status_code=404, detail="Referenced farm location not found.")

            if np.date_of_birth and payload.purchase_date < np.date_of_birth:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="purchase_date cannot be earlier than pig date_of_birth.",
                )

            created_pig = PigMaster(
                pig_code=pig_code,
                name_or_tag=np.name_or_tag.strip() if np.name_or_tag else None,
                breed_id=np.breed_id,
                current_location_id=np.current_location_id,
                gender=np.gender,
                pig_category=np.pig_category,
                date_of_birth=np.date_of_birth,
                acquisition_date=payload.purchase_date,
                acquisition_source="purchased",
                current_weight_kg=np.current_weight_kg,
                health_status="healthy",
                reproductive_status="open",
                notes=np.notes or f"Registered via livestock purchase {code}",
            )
            db.add(created_pig)
            db.flush()

            if np.current_weight_kg is not None:
                db.add(
                    PigWeightLog(
                        pig_id=created_pig.id,
                        measured_date=payload.purchase_date,
                        weight_kg=np.current_weight_kg,
                        measurement_method="scale",
                        notes=f"Weight recorded at purchase {code}",
                    )
                )
            record_audit_log(
                db,
                user_id=current_user.id,
                action="create",
                entity_type="pig_master",
                entity_id=created_pig.id,
                details={"pig_code": created_pig.pig_code, "via_purchase_code": code},
            )
            linked_pig_id = created_pig.id

        final_amt = float(payload.final_amount or payload.total_cost or 0.0)
        init_paid = round(float(payload.initial_amount_paid or 0.0), 2)
        if init_paid > final_amt + 0.01:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="initial_amount_paid cannot exceed final_amount.",
            )

        derived_pay_status = payload.payment_status
        if init_paid > 0:
            derived_pay_status = "paid" if abs(final_amt - init_paid) <= 0.01 else "partially_paid"

        record = PurchaseRecord(
            recorded_by_user_id=current_user.id,
            supplier_id=payload.supplier_id,
            pig_id=linked_pig_id,
            purchase_code=code,
            purchase_date=payload.purchase_date,
            category=payload.category,
            item_name=payload.item_name.strip(),
            description=payload.description,
            supplier_name=resolved_supplier_name,
            quantity=payload.quantity,
            unit=payload.unit.strip(),
            unit_cost=payload.unit_cost,
            total_cost=float(payload.total_cost or 0.0),
            tax_amount=payload.tax_amount,
            discount_amount=payload.discount_amount,
            final_amount=final_amt,
            payment_status=derived_pay_status,
            payment_method=payload.payment_method,
            amount_paid=init_paid,
            payment_due_date=payload.payment_due_date,
            batch_or_invoice_no=(
                payload.batch_or_invoice_no.strip() if payload.batch_or_invoice_no else None
            ),
            expiry_date=payload.expiry_date,
            remaining_stock=payload.remaining_stock,
            received_quantity=payload.received_quantity,
            receipt_status=payload.receipt_status,
            received_by=payload.received_by.strip() if payload.received_by else None,
            notes=payload.notes,
        )
        db.add(record)
        db.flush()

        if init_paid > 0:
            pay_row = PurchasePayment(
                purchase_id=record.id,
                recorded_by_user_id=current_user.id,
                payment_date=payload.initial_payment_date or payload.purchase_date,
                amount_paid=init_paid,
                payment_method=payload.payment_method or "cash",
                transaction_reference=payload.payment_transaction_ref,
                notes="Initial payment logged at purchase entry",
            )
            db.add(pay_row)

        record_audit_log(
            db,
            user_id=current_user.id,
            action="create",
            entity_type="purchase_records",
            entity_id=record.id,
            details={
                "purchase_code": record.purchase_code,
                "category": record.category,
                "final_amount": final_amt,
                "pig_id": linked_pig_id,
            },
        )
        db.commit()
        db.refresh(record)
        return _serialize_purchase(record)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


@router.get("/{purchase_id}", response_model=PurchaseResponse, summary="Get purchase record by ID")
def get_purchase(
    purchase_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
) -> PurchaseResponse:
    record = db.query(PurchaseRecord).filter(PurchaseRecord.id == purchase_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Purchase record not found.")
    if current_user.role == ROLE_VETERINARIAN and record.category not in (
        "livestock",
        "pig_livestock",
        "medicine",
        "vaccine",
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Veterinarians may only inspect livestock or veterinary purchase records.",
        )
    return _serialize_purchase(record)


@router.put("/{purchase_id}", response_model=PurchaseResponse, summary="Update purchase record")
def update_purchase(
    purchase_id: int,
    payload: PurchaseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> PurchaseResponse:
    record = db.query(PurchaseRecord).filter(PurchaseRecord.id == purchase_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Purchase record not found.")

    updates = payload.model_dump(exclude_unset=True)
    p_date = updates.get("purchase_date", record.purchase_date)
    exp_date = updates.get("expiry_date", record.expiry_date)
    if p_date > date.today():
        raise HTTPException(status_code=422, detail="purchase_date cannot be in the future.")
    if exp_date and exp_date < p_date:
        raise HTTPException(
            status_code=422, detail="expiry_date cannot be earlier than purchase_date."
        )

    if "supplier_id" in updates and updates["supplier_id"] is not None:
        sup = db.query(Supplier).filter(Supplier.id == updates["supplier_id"]).first()
        if not sup:
            raise HTTPException(status_code=404, detail="Referenced supplier not found.")
        if "supplier_name" not in updates:
            updates["supplier_name"] = sup.supplier_name

    new_qty = updates.get("quantity", record.quantity)
    new_unit_cost = updates.get("unit_cost", record.unit_cost)
    computed_total = round(new_qty * new_unit_cost, 2)
    if "total_cost" in updates and updates["total_cost"] is not None:
        if abs(updates["total_cost"] - computed_total) > 0.01:
            raise HTTPException(
                status_code=422,
                detail=f"total_cost ({updates['total_cost']}) must equal quantity * unit_cost ({computed_total}).",
            )
    elif "quantity" in updates or "unit_cost" in updates:
        updates["total_cost"] = computed_total

    new_tax = updates.get("tax_amount", record.tax_amount or 0.0)
    new_disc = updates.get("discount_amount", record.discount_amount or 0.0)
    computed_final = round(computed_total + new_tax - new_disc, 2)
    if computed_final < 0:
        raise HTTPException(status_code=422, detail="final_amount cannot be negative.")
    if "final_amount" in updates and updates["final_amount"] is not None:
        if abs(updates["final_amount"] - computed_final) > 0.01:
            raise HTTPException(
                status_code=422,
                detail=f"final_amount must equal subtotal + tax - discount ({computed_final}).",
            )
    updates["final_amount"] = computed_final

    new_received = updates.get("received_quantity", record.received_quantity)
    if new_received is not None and new_received > new_qty:
        raise HTTPException(status_code=422, detail="received_quantity cannot exceed quantity.")

    if "pig_id" in updates and updates["pig_id"] is not None:
        eff_cat = updates.get("category", record.category)
        if eff_cat not in ("livestock", "pig_livestock"):
            raise HTTPException(
                status_code=422,
                detail="Pig linkage is only allowed for livestock purchases.",
            )
        if not db.query(PigMaster).filter(PigMaster.id == updates["pig_id"]).first():
            raise HTTPException(status_code=404, detail="Referenced pig not found.")

    for key, value in updates.items():
        setattr(record, key, value)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="purchase_records",
        entity_id=record.id,
        details=updates,
    )
    db.commit()
    db.refresh(record)
    return _serialize_purchase(record)


@router.get(
    "/{purchase_id}/payments",
    response_model=PurchasePaymentLedgerResponse,
    summary="List payment history and remaining balance for a purchase",
)
def get_purchase_payments(
    purchase_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)),
) -> PurchasePaymentLedgerResponse:
    record = db.query(PurchaseRecord).filter(PurchaseRecord.id == purchase_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Purchase record not found.")

    payments = (
        db.query(PurchasePayment)
        .filter(PurchasePayment.purchase_id == purchase_id)
        .order_by(PurchasePayment.payment_date.desc(), PurchasePayment.id.desc())
        .all()
    )
    final_amt = _effective_final(record)
    paid = round(float(record.amount_paid or 0.0), 2)
    remaining = round(max(0.0, final_amt - paid), 2)

    return PurchasePaymentLedgerResponse(
        purchase_id=record.id,
        purchase_code=record.purchase_code,
        final_amount=final_amt,
        amount_paid=paid,
        remaining_balance=remaining,
        payment_status=record.payment_status,
        payments=[PurchasePaymentResponse.model_validate(p) for p in payments],
    )


@router.post(
    "/{purchase_id}/payments",
    response_model=PurchasePaymentLedgerResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a partial or full payment against a purchase",
)
def add_purchase_payment(
    purchase_id: int,
    payload: PurchasePaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> PurchasePaymentLedgerResponse:
    record = db.query(PurchaseRecord).filter(PurchaseRecord.id == purchase_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Purchase record not found.")

    final_amt = _effective_final(record)
    current_paid = round(float(record.amount_paid or 0.0), 2)
    remaining = round(max(0.0, final_amt - current_paid), 2)

    if remaining <= 0.005:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This purchase is already fully paid.",
        )
    if payload.amount_paid > remaining + 0.01:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Payment amount ({payload.amount_paid}) exceeds remaining balance ({remaining}).",
        )

    payment = PurchasePayment(
        purchase_id=record.id,
        recorded_by_user_id=current_user.id,
        payment_date=payload.payment_date,
        amount_paid=round(payload.amount_paid, 2),
        payment_method=payload.payment_method,
        transaction_reference=(
            payload.transaction_reference.strip() if payload.transaction_reference else None
        ),
        notes=payload.notes,
    )
    db.add(payment)

    new_paid = round(current_paid + payment.amount_paid, 2)
    new_remaining = round(max(0.0, final_amt - new_paid), 2)
    record.amount_paid = new_paid
    record.payment_method = payload.payment_method
    record.payment_status = "paid" if new_remaining <= 0.005 else "partially_paid"

    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="payment",
        entity_type="purchase_records",
        entity_id=record.id,
        details={
            "payment_id": payment.id,
            "amount_paid": payment.amount_paid,
            "payment_date": payment.payment_date,
            "remaining_balance": new_remaining,
            "payment_status": record.payment_status,
        },
    )
    db.commit()
    db.refresh(record)
    return get_purchase_payments(purchase_id, db=db, _user=current_user)


@router.post(
    "/{purchase_id}/invoice",
    response_model=PurchaseResponse,
    summary="Safely upload an invoice PDF or image attachment (restricted types & size)",
)
async def upload_purchase_invoice(
    purchase_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> PurchaseResponse:
    record = db.query(PurchaseRecord).filter(PurchaseRecord.id == purchase_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Purchase record not found.")

    original_name = Path(file.filename or "invoice").name
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_INVOICE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported file type '{ext}'. Allowed: PDF, PNG, JPG, JPEG, WEBP.",
        )

    raw_bytes = await file.read()
    max_bytes = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invoice file exceeds maximum size of {settings.MAX_IMAGE_SIZE_MB} MB.",
        )
    if len(raw_bytes) == 0:
        raise HTTPException(status_code=422, detail="Uploaded invoice file is empty.")

    invoices_dir = Path(settings.UPLOAD_DIR) / "invoices"
    invoices_dir.mkdir(parents=True, exist_ok=True)
    storage_key = f"{uuid.uuid4().hex}{ext}"
    (invoices_dir / storage_key).write_bytes(raw_bytes)

    record.invoice_file_name = original_name[:200]
    record.invoice_storage_key = storage_key

    record_audit_log(
        db,
        user_id=current_user.id,
        action="upload_invoice",
        entity_type="purchase_records",
        entity_id=record.id,
        details={"invoice_file_name": record.invoice_file_name},
    )
    db.commit()
    db.refresh(record)
    return _serialize_purchase(record)


@router.get(
    "/{purchase_id}/invoice",
    summary="Download an attached purchase invoice file safely",
)
def download_purchase_invoice(
    purchase_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)),
):
    record = db.query(PurchaseRecord).filter(PurchaseRecord.id == purchase_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Purchase record not found.")
    if current_user.role == ROLE_VETERINARIAN and record.category not in (
        "livestock",
        "pig_livestock",
        "medicine",
        "vaccine",
    ):
        raise HTTPException(status_code=403, detail="Access denied for this invoice.")
    if not record.invoice_storage_key:
        raise HTTPException(status_code=404, detail="No invoice file attached to this purchase.")

    file_path = Path(settings.UPLOAD_DIR) / "invoices" / record.invoice_storage_key
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Stored invoice file could not be located.")

    return FileResponse(
        path=str(file_path),
        filename=record.invoice_file_name or record.invoice_storage_key,
    )


@router.delete("/{purchase_id}", response_model=MessageResponse, summary="Delete purchase record")
def delete_purchase(
    purchase_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> MessageResponse:
    record = db.query(PurchaseRecord).filter(PurchaseRecord.id == purchase_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Purchase record not found.")

    if (record.amount_paid or 0.0) > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a purchase record that already has recorded payments.",
        )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="delete",
        entity_type="purchase_records",
        entity_id=record.id,
        details={"purchase_code": record.purchase_code},
    )
    db.delete(record)
    db.commit()
    return MessageResponse(message=f"Purchase record '{record.purchase_code}' deleted.")
