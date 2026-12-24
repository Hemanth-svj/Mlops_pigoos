"""Pydantic request and response schemas for AI/ML Prediction Centre APIs."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class ReproductivePredictionRequest(BaseModel):
    sow_id: int = Field(..., ge=1)
    boar_id: Optional[int] = Field(default=None, ge=1)
    breed_id: Optional[int] = Field(default=None, ge=1)
    cycle_number: Optional[int] = Field(default=None, ge=1, le=25)
    mating_type: Literal["natural", "artificial_insemination"] = "natural"
    mating_date: Optional[date] = None


class FarrowingDatePredictionRequest(BaseModel):
    mating_date: date
    breed_id: Optional[int] = Field(default=None, ge=1)
    sow_id: Optional[int] = Field(default=None, ge=1)
    breeding_record_id: Optional[int] = Field(default=None, ge=1)
    cycle_number: Optional[int] = Field(default=None, ge=1, le=25)
    mating_type: Literal["natural", "artificial_insemination"] = "natural"


class SequentialAnalysisRequest(BaseModel):
    sow_id: int = Field(..., ge=1)


class HeatStressBehaviorRequest(BaseModel):
    pig_id: Optional[int] = Field(default=None, ge=1)
    mean_feed_g_per_min: float = Field(default=1.5, ge=0.0, le=500.0)
    mean_standing_pct: float = Field(..., ge=0.0, le=100.0)
    mean_seating_pct: float = Field(..., ge=0.0, le=100.0)
    mean_lying_pct: float = Field(..., ge=0.0, le=100.0)
    mean_eating_pct: float = Field(..., ge=0.0, le=100.0)
    mean_drinking_pct: float = Field(..., ge=0.0, le=100.0)
    mean_cuddling_pct: float = Field(..., ge=0.0, le=100.0)
    mean_curious_pct: float = Field(..., ge=0.0, le=100.0)
    idle_rate: float = Field(..., ge=0.0, le=1.0)
    active_rate: float = Field(..., ge=0.0, le=1.0)
    is_day_share: float = Field(..., ge=0.0, le=1.0)


class PredictionHistoryItem(BaseModel):
    id: int
    pig_id: Optional[int] = None
    model_family: str
    task_name: str
    model_version: str
    data_source_label: str
    input_features: dict[str, Any]
    predicted_output: dict[str, Any]
    confidence_or_interval: Optional[dict[str, Any]] = None
    disclaimer_text: str
    created_at: datetime
