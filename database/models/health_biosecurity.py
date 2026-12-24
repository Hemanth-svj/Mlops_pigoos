"""Health, vaccination, purchase, reports, and biosecurity ORM models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base
from database.models.core import utc_now


class FarmLocation(Base):
    """Table 9: Farm Locations — pens, barns, quarantine rooms, and biosecurity zones."""

    __tablename__ = "farm_locations"
    __table_args__ = (
        CheckConstraint("capacity IS NULL OR capacity >= 0", name="location_capacity_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farm_id: Mapped[str] = mapped_column(String(40), nullable=False, default="SK-SWINE-01")
    location_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone_type: Mapped[str] = mapped_column(String(40), nullable=False, default="grower")
    biosecurity_level: Mapped[str] = mapped_column(
        String(30), nullable=False, default="controlled"
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    capacity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_sanitized_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")
    is_sample_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, default=utc_now, onupdate=utc_now
    )

    pigs: Mapped[list["PigMaster"]] = relationship("PigMaster", back_populates="current_location")
    biosecurity_events: Mapped[list["BiosecurityEvent"]] = relationship(
        "BiosecurityEvent", back_populates="location"
    )


class VaccinationRecord(Base):
    """Table 5: Vaccination Records — immunization schedule, compliance, and due alerts."""

    __tablename__ = "vaccination_records"
    __table_args__ = (
        CheckConstraint("dose_number >= 1", name="vaccine_dose_positive"),
        CheckConstraint("dosage_ml IS NULL OR dosage_ml > 0", name="vaccine_dosage_positive"),
        CheckConstraint(
            "next_due_date IS NULL OR administered_date IS NULL OR next_due_date >= administered_date",
            name="vaccine_next_due_after_admin",
        ),
        Index("ix_vaccination_status_due", "status", "next_due_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pig_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farm_locations.id", ondelete="SET NULL"), nullable=True
    )
    administered_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    vaccine_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    vaccine_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    disease_target: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    dose_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    dosage_ml: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    administration_method: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    batch_number: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    scheduled_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    administered_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    next_due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="scheduled")
    administered_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, default=utc_now, onupdate=utc_now
    )

    pig: Mapped["PigMaster"] = relationship("PigMaster", back_populates="vaccination_records")
    location: Mapped[Optional["FarmLocation"]] = relationship("FarmLocation")


class HealthTreatmentRecord(Base):
    """Table 6: Health & Treatment — clinical notes, treatments, and quarantine outcomes."""

    __tablename__ = "health_treatment_records"
    __table_args__ = (
        CheckConstraint("withdrawal_days >= 0", name="health_withdrawal_non_negative"),
        CheckConstraint(
            "observed_weight_kg IS NULL OR observed_weight_kg > 0",
            name="health_weight_positive",
        ),
        CheckConstraint(
            "body_temperature_c IS NULL OR (body_temperature_c >= 30.0 AND body_temperature_c <= 45.0)",
            name="health_temp_valid_range",
        ),
        CheckConstraint(
            "treatment_end_date IS NULL OR treatment_end_date >= record_date",
            name="health_treatment_end_after_start",
        ),
        CheckConstraint(
            "quarantine_release_date IS NULL OR quarantine_release_date >= record_date",
            name="health_quarantine_release_after_start",
        ),
        Index("ix_health_pig_date", "pig_id", "record_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pig_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farm_locations.id", ondelete="SET NULL"), nullable=True
    )
    recorded_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    related_health_record_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("health_treatment_records.id", ondelete="SET NULL"), nullable=True, index=True
    )

    record_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, default="clinical_observation")
    symptoms: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    suspected_condition: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    diagnosis: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    severity: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    health_status_recorded: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    treatment_given: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    medication_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    dosage: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    withdrawal_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    treatment_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    observed_weight_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    body_temperature_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    outcome_status: Mapped[str] = mapped_column(String(30), nullable=False, default="ongoing")
    veterinarian_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    administered_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    recorded_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    quarantine_reason: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    quarantine_release_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, default=utc_now, onupdate=utc_now
    )

    pig: Mapped["PigMaster"] = relationship("PigMaster", back_populates="health_treatment_records")
    location: Mapped[Optional["FarmLocation"]] = relationship("FarmLocation")


class Supplier(Base):
    """Table 19: Suppliers — verified feed, veterinary, livestock, and equipment vendors."""

    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    supplier_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    supplier_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    supplier_type: Mapped[str] = mapped_column(String(40), nullable=False, default="general")
    contact_person: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    gst_number: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, default=utc_now, onupdate=utc_now
    )

    purchases: Mapped[list["PurchaseRecord"]] = relationship(
        "PurchaseRecord", back_populates="supplier"
    )


class PurchaseRecord(Base):
    """Table 7: Purchase Records — feed, medicine, vaccine, livestock, equipment & supplies."""

    __tablename__ = "purchase_records"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="purchase_quantity_non_negative"),
        CheckConstraint("unit_cost >= 0", name="purchase_unit_cost_non_negative"),
        CheckConstraint("total_cost >= 0", name="purchase_total_cost_non_negative"),
        CheckConstraint("tax_amount >= 0", name="purchase_tax_non_negative"),
        CheckConstraint("discount_amount >= 0", name="purchase_discount_non_negative"),
        CheckConstraint(
            "final_amount IS NULL OR final_amount >= 0", name="purchase_final_amount_non_negative"
        ),
        CheckConstraint("amount_paid >= 0", name="purchase_amount_paid_non_negative"),
        CheckConstraint(
            "received_quantity IS NULL OR received_quantity >= 0",
            name="purchase_received_qty_non_negative",
        ),
        CheckConstraint(
            "remaining_stock IS NULL OR remaining_stock >= 0",
            name="purchase_stock_non_negative",
        ),
        CheckConstraint(
            "expiry_date IS NULL OR expiry_date >= purchase_date",
            name="purchase_expiry_after_purchase",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recorded_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    supplier_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    pig_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="SET NULL"), nullable=True, index=True
    )

    purchase_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    item_name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    supplier_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=False, default="kg")
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False)
    total_cost: Mapped[float] = mapped_column(Float, nullable=False)
    tax_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    discount_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    final_amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    payment_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    payment_method: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    amount_paid: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    payment_due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    batch_or_invoice_no: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    invoice_file_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    invoice_storage_key: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    remaining_stock: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    received_quantity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    receipt_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    received_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, default=utc_now, onupdate=utc_now
    )

    supplier: Mapped[Optional["Supplier"]] = relationship("Supplier", back_populates="purchases")
    pig: Mapped[Optional["PigMaster"]] = relationship("PigMaster", back_populates="purchase_records")
    payments: Mapped[list["PurchasePayment"]] = relationship(
        "PurchasePayment", back_populates="purchase", cascade="all, delete-orphan"
    )


class PurchasePayment(Base):
    """Table 20: Purchase Payments — partial/full payment installments against purchases."""

    __tablename__ = "purchase_payments"
    __table_args__ = (
        CheckConstraint("amount_paid > 0", name="purchase_payment_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    purchase_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("purchase_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recorded_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount_paid: Mapped[float] = mapped_column(Float, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(40), nullable=False, default="bank_transfer")
    transaction_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    purchase: Mapped["PurchaseRecord"] = relationship("PurchaseRecord", back_populates="payments")


class BiosecurityEvent(Base):
    """Table 10: Biosecurity Events — sanitation, movements, visitor logs & risk incidents."""

    __tablename__ = "biosecurity_events"
    __table_args__ = (
        Index("ix_biosecurity_date_severity", "event_date", "severity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    location_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farm_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    pig_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="SET NULL"), nullable=True, index=True
    )
    logged_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    event_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    event_category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="info")
    compliance_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    checklist_items: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    corrective_action: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reported_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    assigned_to: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    resolution_status: Mapped[str] = mapped_column(String(30), nullable=False, default="open")
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    follow_up_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    location: Mapped[Optional["FarmLocation"]] = relationship(
        "FarmLocation", back_populates="biosecurity_events"
    )
    pig: Mapped[Optional["PigMaster"]] = relationship(
        "PigMaster", back_populates="biosecurity_events"
    )


class VisitorLog(Base):
    """Table 21: Visitor Logs — farm entry/exit, biosecurity declarations, and PPE compliance."""

    __tablename__ = "visitor_logs"
    __table_args__ = (
        CheckConstraint("people_accompanying >= 0", name="visitor_accompanying_non_negative"),
        CheckConstraint(
            "exit_time IS NULL OR exit_time >= entry_time",
            name="visitor_exit_after_entry",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    visitor_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    visitor_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    organization: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    contact_number: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    purpose_of_visit: Mapped[str] = mapped_column(String(200), nullable=False)
    visit_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exit_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    destination_location_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farm_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    people_accompanying: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    biosecurity_declaration: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    protective_equipment_used: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    approved_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    logged_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    destination_location: Mapped[Optional["FarmLocation"]] = relationship("FarmLocation")


class CleaningTask(Base):
    """Table 22: Cleaning & Disinfection Tasks — scheduled and verified sanitation activities."""

    __tablename__ = "cleaning_tasks"
    __table_args__ = (
        CheckConstraint(
            "completion_date IS NULL OR completion_date >= scheduled_date",
            name="cleaning_completion_after_scheduled",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    location_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("farm_locations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cleaning_activity: Mapped[str] = mapped_column(String(180), nullable=False)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    completion_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    responsible_person: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", index=True)
    disinfectant_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    verified_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    logged_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, default=utc_now, onupdate=utc_now
    )

    location: Mapped["FarmLocation"] = relationship("FarmLocation")


class AnimalMovement(Base):
    """Table 23: Animal Movements — historical pen-to-pen relocation audit trail."""

    __tablename__ = "animal_movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    movement_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    pig_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_location_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farm_locations.id", ondelete="SET NULL"), nullable=True
    )
    destination_location_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("farm_locations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    movement_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    recorded_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    recorded_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    pig: Mapped["PigMaster"] = relationship("PigMaster")
    source_location: Mapped[Optional["FarmLocation"]] = relationship(
        "FarmLocation", foreign_keys=[source_location_id]
    )
    destination_location: Mapped["FarmLocation"] = relationship(
        "FarmLocation", foreign_keys=[destination_location_id]
    )


class ReportsArchive(Base):
    """Table 8: Reports Archive — generated farm, breeding, health & compliance summaries."""

    __tablename__ = "reports_archive"
    __table_args__ = (
        CheckConstraint(
            "date_to IS NULL OR date_from IS NULL OR date_to >= date_from",
            name="report_valid_date_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    generated_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    report_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    report_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    date_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    date_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    filter_params: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    summary_metrics: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    file_path: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
