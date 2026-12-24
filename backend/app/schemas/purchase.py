"""Pydantic schemas for Stage 7 Purchase, Livestock Purchase, Payment, and Analytics APIs."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

BUILTIN_PURCHASE_CATEGORIES: list[tuple[str, str]] = [
    ("livestock", "Pig / Livestock Purchase"),
    ("feed", "Animal Feed"),
    ("medicine", "Medicines & Veterinary Supplies"),
    ("vaccine", "Vaccines"),
    ("breeding_supply", "Breeding Supplies"),
    ("equipment", "Farm Equipment"),
    ("biosecurity_supply", "Cleaning & Biosecurity Supplies"),
    ("other", "Other Farm Expenses"),
]

PaymentStatus = Literal["paid", "pending", "partially_paid", "overdue"]
PaymentMethod = Literal[
    "cash", "bank_transfer", "upi", "cheque", "card", "credit", "other"
]
ReceiptStatus = Literal["pending", "partial", "received"]

CATEGORY_SLUG_RE = re.compile(r"^[a-z][a-z0-9_]{1,39}$")


class LivestockNewPigInput(BaseModel):
    pig_code: str = Field(min_length=2, max_length=50)
    name_or_tag: str | None = Field(default=None, max_length=100)
    breed_id: int = Field(gt=0)
    current_location_id: int | None = Field(default=None, gt=0)
    gender: Literal["female", "male"]
    pig_category: Literal["sow", "gilt", "boar", "piglet", "grower", "finisher"] = "grower"
    date_of_birth: date | None = None
    current_weight_kg: float | None = Field(default=None, gt=0, le=1000)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_dob(self) -> "LivestockNewPigInput":
        if self.date_of_birth and self.date_of_birth > date.today():
            raise ValueError("Pig date_of_birth cannot be in the future.")
        return self


class PurchaseCreate(BaseModel):
    purchase_code: str | None = Field(default=None, min_length=2, max_length=50)
    purchase_date: date
    supplier_id: int | None = Field(default=None, gt=0)
    supplier_name: str | None = Field(default=None, max_length=150)
    category: str = Field(min_length=2, max_length=40)
    item_name: str = Field(min_length=2, max_length=150)
    description: str | None = None
    quantity: float = Field(ge=0, le=1_000_000)
    unit: str = Field(default="kg", min_length=1, max_length=30)
    unit_cost: float = Field(ge=0, le=10_000_000)
    total_cost: float | None = Field(default=None, ge=0, le=100_000_000)
    tax_amount: float = Field(default=0.0, ge=0, le=100_000_000)
    discount_amount: float = Field(default=0.0, ge=0, le=100_000_000)
    final_amount: float | None = Field(default=None, ge=0, le=100_000_000)
    payment_status: PaymentStatus = "pending"
    payment_method: PaymentMethod | None = None
    initial_amount_paid: float | None = Field(default=None, ge=0, le=100_000_000)
    initial_payment_date: date | None = None
    payment_transaction_ref: str | None = Field(default=None, max_length=100)
    payment_due_date: date | None = None
    batch_or_invoice_no: str | None = Field(default=None, max_length=80)
    expiry_date: date | None = None
    remaining_stock: float | None = Field(default=None, ge=0, le=1_000_000)
    received_quantity: float | None = Field(default=None, ge=0, le=1_000_000)
    receipt_status: ReceiptStatus = "pending"
    received_by: str | None = Field(default=None, max_length=100)
    notes: str | None = None

    pig_id: int | None = Field(default=None, gt=0)
    new_pig: LivestockNewPigInput | None = None

    @field_validator("category")
    @classmethod
    def normalize_category(cls, value: str) -> str:
        slug = value.strip().lower().replace(" ", "_").replace("-", "_")
        if not CATEGORY_SLUG_RE.match(slug):
            raise ValueError(
                "Category must be 2–40 lowercase letters, numbers, or underscores."
            )
        return slug

    @model_validator(mode="after")
    def validate_purchase(self) -> "PurchaseCreate":
        today = date.today()
        if self.purchase_date > today:
            raise ValueError("purchase_date cannot be in the future.")
        if self.expiry_date and self.expiry_date < self.purchase_date:
            raise ValueError("expiry_date cannot be earlier than purchase_date.")
        if self.initial_payment_date and self.initial_payment_date > today:
            raise ValueError("initial_payment_date cannot be in the future.")

        computed_subtotal = round(self.quantity * self.unit_cost, 2)
        if self.total_cost is None:
            self.total_cost = computed_subtotal
        elif abs(self.total_cost - computed_subtotal) > 0.01:
            raise ValueError(
                f"total_cost ({self.total_cost}) must equal quantity * unit_cost ({computed_subtotal})."
            )

        computed_final = round(computed_subtotal + self.tax_amount - self.discount_amount, 2)
        if computed_final < 0:
            raise ValueError("final_amount (subtotal + tax - discount) cannot be negative.")
        if self.final_amount is not None and abs(self.final_amount - computed_final) > 0.01:
            raise ValueError(
                f"final_amount ({self.final_amount}) must equal subtotal + tax - discount ({computed_final})."
            )
        self.final_amount = computed_final

        if self.remaining_stock is None:
            self.remaining_stock = (
                self.received_quantity if self.received_quantity is not None else self.quantity
            )
        elif self.remaining_stock > self.quantity:
            raise ValueError("remaining_stock cannot exceed purchased quantity.")

        if self.received_quantity is not None and self.received_quantity > self.quantity:
            raise ValueError("received_quantity cannot exceed ordered quantity.")

        if self.pig_id is not None and self.new_pig is not None:
            raise ValueError("Specify either an existing pig_id OR new_pig details, not both.")

        is_livestock = self.category in ("livestock", "pig_livestock")
        if not is_livestock and (self.pig_id is not None or self.new_pig is not None):
            raise ValueError(
                "Pig linkage or registration is only allowed for Pig / Livestock purchases."
            )

        paid = self.initial_amount_paid
        if paid is not None and paid > computed_final + 0.01:
            raise ValueError("initial_amount_paid cannot exceed final_amount.")
        if self.payment_status == "paid" and paid is None:
            self.initial_amount_paid = computed_final
        return self


class PurchaseUpdate(BaseModel):
    purchase_date: date | None = None
    supplier_id: int | None = Field(default=None, gt=0)
    supplier_name: str | None = Field(default=None, max_length=150)
    category: str | None = Field(default=None, min_length=2, max_length=40)
    item_name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = None
    quantity: float | None = Field(default=None, ge=0, le=1_000_000)
    unit: str | None = Field(default=None, min_length=1, max_length=30)
    unit_cost: float | None = Field(default=None, ge=0, le=10_000_000)
    total_cost: float | None = Field(default=None, ge=0, le=100_000_000)
    tax_amount: float | None = Field(default=None, ge=0, le=100_000_000)
    discount_amount: float | None = Field(default=None, ge=0, le=100_000_000)
    final_amount: float | None = Field(default=None, ge=0, le=100_000_000)
    payment_status: PaymentStatus | None = None
    payment_method: PaymentMethod | None = None
    payment_due_date: date | None = None
    batch_or_invoice_no: str | None = Field(default=None, max_length=80)
    expiry_date: date | None = None
    remaining_stock: float | None = Field(default=None, ge=0, le=1_000_000)
    received_quantity: float | None = Field(default=None, ge=0, le=1_000_000)
    receipt_status: ReceiptStatus | None = None
    received_by: str | None = Field(default=None, max_length=100)
    pig_id: int | None = Field(default=None, gt=0)
    notes: str | None = None


class PurchasePaymentCreate(BaseModel):
    payment_date: date
    amount_paid: float = Field(gt=0, le=100_000_000)
    payment_method: PaymentMethod = "bank_transfer"
    transaction_reference: str | None = Field(default=None, max_length=100)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_payment_date(self) -> "PurchasePaymentCreate":
        if self.payment_date > date.today():
            raise ValueError("payment_date cannot be in the future.")
        return self


class PurchasePaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    purchase_id: int
    recorded_by_user_id: int | None
    payment_date: date
    amount_paid: float
    payment_method: str
    transaction_reference: str | None
    notes: str | None
    created_at: datetime


class PurchaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recorded_by_user_id: int | None
    supplier_id: int | None = None
    pig_id: int | None = None
    pig_code: str | None = None
    purchase_code: str
    purchase_date: date
    category: str
    item_name: str
    description: str | None = None
    supplier_name: str | None
    quantity: float
    unit: str
    unit_cost: float
    total_cost: float
    tax_amount: float = 0.0
    discount_amount: float = 0.0
    final_amount: float = 0.0
    payment_status: str = "pending"
    payment_method: str | None = None
    amount_paid: float = 0.0
    remaining_balance: float = 0.0
    payment_due_date: date | None = None
    batch_or_invoice_no: str | None
    invoice_file_name: str | None = None
    has_invoice_attachment: bool = False
    expiry_date: date | None
    remaining_stock: float | None
    received_quantity: float | None = None
    receipt_status: str = "pending"
    received_by: str | None = None
    notes: str | None
    created_at: datetime
    updated_at: datetime | None = None


class PurchasePaymentLedgerResponse(BaseModel):
    purchase_id: int
    purchase_code: str
    final_amount: float
    amount_paid: float
    remaining_balance: float
    payment_status: str
    payments: list[PurchasePaymentResponse]


class PurchaseCategorySummary(BaseModel):
    category: str
    record_count: int
    total_quantity: float
    total_spend: float


class PurchaseSummaryResponse(BaseModel):
    total_records: int
    total_spend: float
    this_month_count: int = 0
    this_month_spend: float = 0.0
    pending_count: int = 0
    pending_amount: float = 0.0
    paid_count: int = 0
    paid_amount: float = 0.0
    partially_paid_count: int = 0
    partially_paid_amount: float = 0.0
    overdue_count: int = 0
    overdue_amount: float = 0.0
    by_category: list[PurchaseCategorySummary]
    recent_purchases: list[PurchaseResponse] = []


class MonthlyPurchasePoint(BaseModel):
    month: str
    record_count: int
    total_spend: float


class SupplierSpendPoint(BaseModel):
    supplier_name: str
    record_count: int
    total_spend: float


class PaymentBreakdownPoint(BaseModel):
    status: str
    count: int
    total_amount: float
    outstanding_amount: float


class PurchaseAnalyticsResponse(BaseModel):
    monthly_expenditure: list[MonthlyPurchasePoint]
    by_category: list[PurchaseCategorySummary]
    by_supplier: list[SupplierSpendPoint]
    payment_breakdown: list[PaymentBreakdownPoint]


class PurchaseCategoryOption(BaseModel):
    code: str
    label: str
    is_custom: bool = False
