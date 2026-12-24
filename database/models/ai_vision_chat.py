"""AI predictions, ML model run ledger, computer vision analyses, and chatbot ORM models."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base
from database.models.core import utc_now


class AIPrediction(Base):
    """Table 12: AI Predictions — stores XGBoost & LSTM decision-support outputs with data source."""

    __tablename__ = "ai_predictions"
    __table_args__ = (
        Index("ix_ai_pred_model_task", "model_family", "task_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pig_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="SET NULL"), nullable=True, index=True
    )
    breeding_record_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("breeding_records.id", ondelete="SET NULL"), nullable=True, index=True
    )
    requested_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    model_family: Mapped[str] = mapped_column(String(30), nullable=False)
    task_name: Mapped[str] = mapped_column(String(60), nullable=False)
    model_version: Mapped[str] = mapped_column(String(60), nullable=False)
    data_source_label: Mapped[str] = mapped_column(String(50), nullable=False)
    input_features: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    predicted_output: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    confidence_or_interval: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    disclaimer_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Decision-support estimate only; does not replace veterinary or farm-manager judgment.",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    pig: Mapped[Optional["PigMaster"]] = relationship("PigMaster", back_populates="ai_predictions")
    breeding_record: Mapped[Optional["BreedingRecord"]] = relationship(
        "BreedingRecord", back_populates="ai_predictions"
    )


class MLModelRun(Base):
    """Table 13: ML Model Runs — local artifact and evaluation ledger (no MLOps infrastructure)."""

    __tablename__ = "ml_model_runs"
    __table_args__ = (
        CheckConstraint("train_samples >= 0", name="ml_run_train_samples_non_negative"),
        CheckConstraint("val_samples >= 0", name="ml_run_val_samples_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_family: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    version_tag: Mapped[str] = mapped_column(String(60), nullable=False)
    dataset_source: Mapped[str] = mapped_column(String(50), nullable=False)
    train_samples: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    val_samples: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    artifact_path: Mapped[str] = mapped_column(String(300), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class VisionAnalysis(Base):
    """Table 14: Vision Analyses — mobile RGB image/video detection & behaviour records."""

    __tablename__ = "vision_analyses"
    __table_args__ = (
        CheckConstraint(
            "detected_pig_count IS NULL OR detected_pig_count >= 0",
            name="vision_pig_count_non_negative",
        ),
        CheckConstraint(
            "processing_time_ms IS NULL OR processing_time_ms >= 0",
            name="vision_processing_time_non_negative",
        ),
        CheckConstraint("media_type IN ('image', 'video')", name="vision_valid_media_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    location_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farm_locations.id", ondelete="SET NULL"), nullable=True
    )
    pig_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("pig_master.id", ondelete="SET NULL"), nullable=True
    )
    uploaded_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    media_type: Mapped[str] = mapped_column(String(20), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(350), nullable=False)
    annotated_output_path: Mapped[Optional[str]] = mapped_column(String(350), nullable=True)
    detected_pig_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    behaviour_summary: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    approx_weight_estimate_kg: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    model_used: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    processing_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    warnings: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    pig: Mapped[Optional["PigMaster"]] = relationship("PigMaster", back_populates="vision_analyses")
    location: Mapped[Optional["FarmLocation"]] = relationship("FarmLocation")


class ChatSession(Base):
    """Table 15: Chat Sessions — conversational threads for the Farming Assistant Chatbot."""

    __tablename__ = "chat_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False, default="Farming Assistant Chat")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    messages: Mapped[list["ChatMessage"]] = relationship(
        "ChatMessage", back_populates="session", cascade="all, delete-orphan"
    )


class ChatMessage(Base):
    """Table 16: Chat Messages — individual turns inside a Farming Assistant chat session."""

    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant', 'system')", name="chat_valid_role"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    session: Mapped["ChatSession"] = relationship("ChatSession", back_populates="messages")
