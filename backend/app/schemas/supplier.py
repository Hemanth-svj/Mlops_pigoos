"""Pydantic schemas for Supplier Management."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SupplierType = Literal[
    "livestock", "feed", "veterinary", "vaccine", "equipment", "biosecurity", "general"
]

PHONE_REGEX = re.compile(r"^[+\d\s().-]{7,25}$")
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SupplierCreate(BaseModel):
    supplier_code: str | None = Field(default=None, min_length=2, max_length=40)
    supplier_name: str = Field(min_length=2, max_length=150)
    supplier_type: SupplierType = "general"
    contact_person: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=150)
    address: str | None = None
    gst_number: str | None = Field(default=None, max_length=40)
    notes: str | None = None
    is_active: bool = True

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if not PHONE_REGEX.match(cleaned):
            raise ValueError("Enter a valid phone number (7 to 25 digits/symbols).")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Enter a valid email address.")
        return cleaned


class SupplierUpdate(BaseModel):
    supplier_name: str | None = Field(default=None, min_length=2, max_length=150)
    supplier_type: SupplierType | None = None
    contact_person: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=150)
    address: str | None = None
    gst_number: str | None = Field(default=None, max_length=40)
    notes: str | None = None
    is_active: bool | None = None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if not PHONE_REGEX.match(cleaned):
            raise ValueError("Enter a valid phone number (7 to 25 digits/symbols).")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Enter a valid email address.")
        return cleaned


class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_code: str
    supplier_name: str
    supplier_type: str
    contact_person: str | None
    phone: str | None
    email: str | None
    address: str | None
    gst_number: str | None
    notes: str | None
    is_active: bool
    purchase_count: int = 0
    total_spend: float = 0.0
    created_at: datetime
    updated_at: datetime | None = None


class SupplierPurchaseItem(BaseModel):
    id: int
    purchase_code: str
    purchase_date: date
    category: str
    item_name: str
    quantity: float
    unit: str
    final_amount: float
    payment_status: str
    amount_paid: float
    batch_or_invoice_no: str | None = None


class SupplierDetailResponse(BaseModel):
    supplier: SupplierResponse
    purchases: list[SupplierPurchaseItem]
