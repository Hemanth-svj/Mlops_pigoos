"""Supplier Management CRUD, search/filter, duplicate prevention, and purchase history APIs."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, func, or_
from sqlalchemy.orm import Session

from backend.app.core.permissions import (
    ROLE_ADMIN,
    ROLE_FARM_MANAGER,
    ROLE_VETERINARIAN,
    require_roles,
)
from backend.app.dependencies import get_db
from backend.app.schemas.common import MessageResponse, PaginatedResponse
from backend.app.schemas.supplier import (
    SupplierCreate,
    SupplierDetailResponse,
    SupplierPurchaseItem,
    SupplierResponse,
    SupplierUpdate,
)
from backend.app.services.audit_service import record_audit_log
from database.models import PurchaseRecord, Supplier, User

router = APIRouter(prefix="/suppliers", tags=["Supplier Management"])


def _serialize_supplier(db: Session, supplier: Supplier) -> SupplierResponse:
    agg = (
        db.query(
            func.count(PurchaseRecord.id),
            func.coalesce(
                func.sum(func.coalesce(PurchaseRecord.final_amount, PurchaseRecord.total_cost)),
                0.0,
            ),
        )
        .filter(PurchaseRecord.supplier_id == supplier.id)
        .first()
    )
    item = SupplierResponse.model_validate(supplier)
    item.purchase_count = int(agg[0] or 0) if agg else 0
    item.total_spend = round(float(agg[1] or 0.0), 2) if agg else 0.0
    return item


@router.get(
    "",
    response_model=PaginatedResponse[SupplierResponse],
    summary="List, search, and filter farm suppliers",
)
def list_suppliers(
    search: str | None = Query(default=None),
    supplier_type: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    sort_by: str = Query(default="supplier_name", pattern="^(id|supplier_name|supplier_code|supplier_type|created_at)$"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)),
) -> PaginatedResponse[SupplierResponse]:
    query = db.query(Supplier)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Supplier.supplier_name.ilike(term),
                Supplier.supplier_code.ilike(term),
                Supplier.contact_person.ilike(term),
                Supplier.phone.ilike(term),
                Supplier.gst_number.ilike(term),
            )
        )
    if supplier_type:
        query = query.filter(Supplier.supplier_type == supplier_type)
    if is_active is not None:
        query = query.filter(Supplier.is_active.is_(is_active))

    sort_map = {
        "id": Supplier.id,
        "supplier_name": Supplier.supplier_name,
        "supplier_code": Supplier.supplier_code,
        "supplier_type": Supplier.supplier_type,
        "created_at": Supplier.created_at,
    }
    order_col = sort_map.get(sort_by, Supplier.supplier_name)
    order_expr = asc(order_col) if sort_order == "asc" else desc(order_col)

    total = query.count()
    items = (
        query.order_by(order_expr, Supplier.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=[_serialize_supplier(db, s) for s in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=SupplierResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new farm supplier",
)
def create_supplier(
    payload: SupplierCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> SupplierResponse:
    code = (payload.supplier_code or f"SUP-{uuid.uuid4().hex[:6].upper()}").strip().upper()
    name_clean = payload.supplier_name.strip()
    gst_clean = payload.gst_number.strip().upper() if payload.gst_number else None

    if db.query(Supplier).filter(func.lower(Supplier.supplier_code) == code.lower()).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Supplier code '{code}' already exists.",
        )
    if (
        db.query(Supplier)
        .filter(func.lower(Supplier.supplier_name) == name_clean.lower())
        .first()
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Supplier '{name_clean}' already exists.",
        )
    if gst_clean and (
        db.query(Supplier).filter(func.upper(Supplier.gst_number) == gst_clean).first()
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A supplier with GST number '{gst_clean}' already exists.",
        )

    supplier = Supplier(
        supplier_code=code,
        supplier_name=name_clean,
        supplier_type=payload.supplier_type,
        contact_person=payload.contact_person.strip() if payload.contact_person else None,
        phone=payload.phone,
        email=payload.email,
        address=payload.address.strip() if payload.address else None,
        gst_number=gst_clean,
        notes=payload.notes,
        is_active=payload.is_active,
    )
    db.add(supplier)
    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="suppliers",
        entity_id=supplier.id,
        details={"supplier_code": supplier.supplier_code, "supplier_name": supplier.supplier_name},
    )
    db.commit()
    db.refresh(supplier)
    return _serialize_supplier(db, supplier)


@router.get(
    "/{supplier_id}",
    response_model=SupplierDetailResponse,
    summary="Get supplier details and purchase history",
)
def get_supplier_detail(
    supplier_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER, ROLE_VETERINARIAN)),
) -> SupplierDetailResponse:
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found.")

    rows = (
        db.query(PurchaseRecord)
        .filter(PurchaseRecord.supplier_id == supplier_id)
        .order_by(PurchaseRecord.purchase_date.desc(), PurchaseRecord.id.desc())
        .all()
    )
    purchases = [
        SupplierPurchaseItem(
            id=r.id,
            purchase_code=r.purchase_code,
            purchase_date=r.purchase_date,
            category=r.category,
            item_name=r.item_name,
            quantity=r.quantity,
            unit=r.unit,
            final_amount=round(r.final_amount if r.final_amount is not None else r.total_cost, 2),
            payment_status=r.payment_status,
            amount_paid=round(r.amount_paid or 0.0, 2),
            batch_or_invoice_no=r.batch_or_invoice_no,
        )
        for r in rows
    ]
    return SupplierDetailResponse(supplier=_serialize_supplier(db, supplier), purchases=purchases)


@router.put("/{supplier_id}", response_model=SupplierResponse, summary="Update supplier record")
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> SupplierResponse:
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "supplier_name" in updates and updates["supplier_name"]:
        clean_name = updates["supplier_name"].strip()
        dup_name = (
            db.query(Supplier)
            .filter(
                func.lower(Supplier.supplier_name) == clean_name.lower(),
                Supplier.id != supplier_id,
            )
            .first()
        )
        if dup_name:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another supplier named '{clean_name}' already exists.",
            )
        updates["supplier_name"] = clean_name

    if "gst_number" in updates and updates["gst_number"]:
        clean_gst = updates["gst_number"].strip().upper()
        dup_gst = (
            db.query(Supplier)
            .filter(
                func.upper(Supplier.gst_number) == clean_gst,
                Supplier.id != supplier_id,
            )
            .first()
        )
        if dup_gst:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another supplier with GST '{clean_gst}' already exists.",
            )
        updates["gst_number"] = clean_gst

    for key, value in updates.items():
        if isinstance(value, str) and key not in ("address", "notes"):
            value = value.strip() or None
        setattr(supplier, key, value)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="suppliers",
        entity_id=supplier.id,
        details=updates,
    )
    db.commit()
    db.refresh(supplier)
    return _serialize_supplier(db, supplier)


@router.delete(
    "/{supplier_id}",
    response_model=MessageResponse,
    summary="Delete an unlinked supplier or safely deactivate when purchases exist",
)
def delete_supplier(
    supplier_id: int,
    archive: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_FARM_MANAGER)),
) -> MessageResponse:
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found.")

    linked_count = (
        db.query(PurchaseRecord).filter(PurchaseRecord.supplier_id == supplier_id).count()
    )
    if archive:
        supplier.is_active = False
        record_audit_log(
            db,
            user_id=current_user.id,
            action="deactivate",
            entity_type="suppliers",
            entity_id=supplier.id,
            details={"supplier_code": supplier.supplier_code},
        )
        db.commit()
        return MessageResponse(message=f"Supplier '{supplier.supplier_name}' marked inactive.")

    if linked_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot delete supplier '{supplier.supplier_name}' because {linked_count} purchase "
                "record(s) reference it. Mark inactive instead (?archive=true)."
            ),
        )

    record_audit_log(
        db,
        user_id=current_user.id,
        action="delete",
        entity_type="suppliers",
        entity_id=supplier.id,
        details={"supplier_code": supplier.supplier_code},
    )
    db.delete(supplier)
    db.commit()
    return MessageResponse(message=f"Supplier '{supplier.supplier_name}' deleted.")
