"""Core swine farm entities: Breed Master, Pig Master, Breeding, Farrowing, and Weight Logs."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (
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


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class BreedMaster(Base):
    """Table 1: Breed Master — configurable breed catalog and lineage benchmarks."""

    __tablename__ = "breed_master"
    __table_args__ = (
        CheckConstraint("avg_gestation_days > 0", name="breed_gestation_positive"),
        CheckConstraint(
            "avg_litter_size IS NULL OR avg_litter_size >= 0",
            name="breed_avg_litter_non_negative",
        ),
        CheckConstraint(
            "target_weaning_days IS NULL OR target_weaning_days > 0",
            name="breed_weaning_days_positive",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    breed_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    breed_name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    species: Mapped[str] = mapped_column(String(30), nullable=False, default="pig")
    data_origin: Mapped[str] = mapped_column(
        String(40), nullable=False, default="configurable_placeholder"
    )
    origin_region: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    avg_gestation_days: Mapped[int] = mapped_column(Integer, nullable=False, default=114)
    avg_litter_size: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target_weaning_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=28)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    pigs: Mapped[list["PigMaster"]] = relationship("PigMaster", back_populates="breed")
    breeding_records: Mapped[list["BreedingRecord"]] = relationship(
        "BreedingRecord", back_populates="breed"
    )


class PigMaster(Base):
    """Table 2: Pig Master — core individual animal registry with unique Pig ID."""

    __tablename__ = "pig_master"
    __table_args__ = (
        CheckConstraint(
            "current_weight_kg IS NULL OR current_weight_kg > 0",
            name="pig_weight_positive",
        ),
        CheckConstraint("parity_count >= 0", name="pig_parity_non_negative"),
        CheckConstraint(
            "gender IN ('female', 'male')",
            name="pig_valid_gender",
        ),
        CheckConstraint(
            "acquisition_date IS NULL OR date_of_birth IS NULL OR acquisition_date >= date_of_birth",
            name="pig_acquisition_after_dob",
        ),
        CheckConstraint("sire_id IS NULL OR sire_id != id", name="pig_sire_not_self"),
        CheckConstraint("dam_id IS NULL OR dam_id != id", name="pig_dam_not_self"),
        Index("ix_pig_master_status_location", "health_status", "current_location_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pig_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name_or_tag: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    breed_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("breed_master.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    sire_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="SET NULL"), nullable=True
    )
    dam_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="SET NULL"), nullable=True
    )
    current_location_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farm_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )

    gender: Mapped[str] = mapped_column(String(15), nullable=False)
    pig_category: Mapped[str] = mapped_column(String(30), nullable=False, default="grower")
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    acquisition_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    acquisition_source: Mapped[str] = mapped_column(
        String(30), nullable=False, default="born_on_farm"
    )
    current_weight_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    health_status: Mapped[str] = mapped_column(String(30), nullable=False, default="healthy")
    reproductive_status: Mapped[str] = mapped_column(String(30), nullable=False, default="open")
    parity_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    breed: Mapped["BreedMaster"] = relationship("BreedMaster", back_populates="pigs")
    current_location: Mapped[Optional["FarmLocation"]] = relationship(
        "FarmLocation", back_populates="pigs"
    )
    sire: Mapped[Optional["PigMaster"]] = relationship(
        "PigMaster", remote_side=[id], foreign_keys=[sire_id]
    )
    dam: Mapped[Optional["PigMaster"]] = relationship(
        "PigMaster", remote_side=[id], foreign_keys=[dam_id]
    )
    sow_breeding_records: Mapped[list["BreedingRecord"]] = relationship(
        "BreedingRecord",
        back_populates="sow",
        foreign_keys="BreedingRecord.sow_id",
        cascade="all, delete-orphan",
    )
    boar_breeding_records: Mapped[list["BreedingRecord"]] = relationship(
        "BreedingRecord",
        back_populates="boar",
        foreign_keys="BreedingRecord.boar_id",
    )
    farrowing_records: Mapped[list["FarrowingRecord"]] = relationship(
        "FarrowingRecord", back_populates="sow", cascade="all, delete-orphan"
    )
    vaccination_records: Mapped[list["VaccinationRecord"]] = relationship(
        "VaccinationRecord", back_populates="pig", cascade="all, delete-orphan"
    )
    health_treatment_records: Mapped[list["HealthTreatmentRecord"]] = relationship(
        "HealthTreatmentRecord", back_populates="pig", cascade="all, delete-orphan"
    )
    weight_logs: Mapped[list["PigWeightLog"]] = relationship(
        "PigWeightLog", back_populates="pig", cascade="all, delete-orphan"
    )
    biosecurity_events: Mapped[list["BiosecurityEvent"]] = relationship(
        "BiosecurityEvent", back_populates="pig"
    )
    purchase_records: Mapped[list["PurchaseRecord"]] = relationship(
        "PurchaseRecord", back_populates="pig"
    )
    ai_predictions: Mapped[list["AIPrediction"]] = relationship(
        "AIPrediction", back_populates="pig"
    )
    vision_analyses: Mapped[list["VisionAnalysis"]] = relationship(
        "VisionAnalysis", back_populates="pig"
    )


class BreedingRecord(Base):
    """Table 3: Breeding Records — Heat -> Mating -> Pregnancy -> Farrowing -> Weaning -> Next Breeding."""

    __tablename__ = "breeding_records"
    __table_args__ = (
        CheckConstraint("cycle_number >= 1", name="breeding_cycle_positive"),
        CheckConstraint("boar_id IS NULL OR sow_id != boar_id", name="breeding_sow_not_boar"),
        CheckConstraint(
            "mating_date IS NULL OR heat_detected_date IS NULL OR mating_date >= heat_detected_date",
            name="breeding_mating_after_heat",
        ),
        CheckConstraint(
            "pregnancy_check_date IS NULL OR mating_date IS NULL OR pregnancy_check_date >= mating_date",
            name="breeding_preg_check_after_mating",
        ),
        CheckConstraint(
            "expected_farrowing_date IS NULL OR mating_date IS NULL OR expected_farrowing_date >= mating_date",
            name="breeding_expected_farrow_after_mating",
        ),
        Index("ix_breeding_sow_cycle", "sow_id", "cycle_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sow_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    boar_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="SET NULL"), nullable=True, index=True
    )
    breed_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("breed_master.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    cycle_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    lifecycle_stage: Mapped[str] = mapped_column(String(30), nullable=False, default="heat", index=True)
    heat_detected_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    mating_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    mating_type: Mapped[str] = mapped_column(String(30), nullable=False, default="natural")
    sire_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    pregnancy_check_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    pregnancy_confirmed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    expected_farrowing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    conception_success: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    weaning_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    next_recommended_breeding_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    sow: Mapped["PigMaster"] = relationship(
        "PigMaster", back_populates="sow_breeding_records", foreign_keys=[sow_id]
    )
    boar: Mapped[Optional["PigMaster"]] = relationship(
        "PigMaster", back_populates="boar_breeding_records", foreign_keys=[boar_id]
    )
    breed: Mapped["BreedMaster"] = relationship("BreedMaster", back_populates="breeding_records")
    farrowing_record: Mapped[Optional["FarrowingRecord"]] = relationship(
        "FarrowingRecord", back_populates="breeding_record", uselist=False, cascade="all, delete-orphan"
    )
    ai_predictions: Mapped[list["AIPrediction"]] = relationship(
        "AIPrediction", back_populates="breeding_record"
    )


class FarrowingRecord(Base):
    """Table 4: Farrowing Records — birth, litter size, and weaning outcomes."""

    __tablename__ = "farrowing_records"
    __table_args__ = (
        CheckConstraint("total_born >= 0", name="farrowing_total_born_non_negative"),
        CheckConstraint("born_alive >= 0", name="farrowing_born_alive_non_negative"),
        CheckConstraint("stillborn >= 0", name="farrowing_stillborn_non_negative"),
        CheckConstraint("mummified >= 0", name="farrowing_mummified_non_negative"),
        CheckConstraint(
            "male_piglets IS NULL OR male_piglets >= 0",
            name="farrowing_male_non_negative",
        ),
        CheckConstraint(
            "female_piglets IS NULL OR female_piglets >= 0",
            name="farrowing_female_non_negative",
        ),
        CheckConstraint(
            "(male_piglets IS NULL AND female_piglets IS NULL) OR "
            "(COALESCE(male_piglets, 0) + COALESCE(female_piglets, 0)) <= born_alive",
            name="farrowing_sex_within_alive",
        ),
        CheckConstraint(
            "(born_alive + stillborn + mummified) <= total_born",
            name="farrowing_counts_within_total",
        ),
        CheckConstraint(
            "weaned_count IS NULL OR (weaned_count >= 0 AND weaned_count <= born_alive)",
            name="farrowing_weaned_within_alive",
        ),
        CheckConstraint(
            "avg_birth_weight_kg IS NULL OR avg_birth_weight_kg > 0",
            name="farrowing_birth_weight_positive",
        ),
        CheckConstraint(
            "avg_weaning_weight_kg IS NULL OR avg_weaning_weight_kg > 0",
            name="farrowing_weaning_weight_positive",
        ),
        CheckConstraint(
            "weaning_date IS NULL OR weaning_date >= actual_farrowing_date",
            name="farrowing_weaning_after_birth",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    breeding_record_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("breeding_records.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    sow_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    farrowing_pen_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farm_locations.id", ondelete="SET NULL"), nullable=True
    )
    recorded_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    actual_farrowing_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    total_born: Mapped[int] = mapped_column(Integer, nullable=False)
    born_alive: Mapped[int] = mapped_column(Integer, nullable=False)
    stillborn: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mummified: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    male_piglets: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    female_piglets: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    avg_birth_weight_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    weaning_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    weaned_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    avg_weaning_weight_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    post_farrowing_sow_condition: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    assistance_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, default=utc_now, onupdate=utc_now
    )

    breeding_record: Mapped["BreedingRecord"] = relationship(
        "BreedingRecord", back_populates="farrowing_record"
    )
    sow: Mapped["PigMaster"] = relationship("PigMaster", back_populates="farrowing_records")
    farrowing_pen: Mapped[Optional["FarmLocation"]] = relationship("FarmLocation")


class PigWeightLog(Base):
    """Table 11: Pig Weight Logs — longitudinal weight tracking per individual pig."""

    __tablename__ = "pig_weight_logs"
    __table_args__ = (
        CheckConstraint("weight_kg > 0", name="weight_log_positive"),
        Index("ix_weight_logs_pig_date", "pig_id", "measured_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pig_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="CASCADE"), nullable=False, index=True
    )
    measured_date: Mapped[date] = mapped_column(Date, nullable=False)
    weight_kg: Mapped[float] = mapped_column(Float, nullable=False)
    measurement_method: Mapped[str] = mapped_column(String(30), nullable=False, default="scale")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    pig: Mapped["PigMaster"] = relationship("PigMaster", back_populates="weight_logs")
