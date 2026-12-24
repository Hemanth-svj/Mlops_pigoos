"""Pydantic schemas for Computer Vision image and video analysis endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class VisionDetectionItem(BaseModel):
    box_xyxy: list[int]
    detection_confidence: float
    behavior: str
    behavior_confidence: float
    top_behaviors: dict[str, float] = Field(default_factory=dict)
    track_id: Optional[int] = None


class VisionAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    location_id: Optional[int] = None
    pig_id: Optional[int] = None
    uploaded_by_user_id: Optional[int] = None
    media_type: str
    original_filename: str
    status: str = "completed"
    detected_pig_count: Optional[int] = None
    behaviour_summary: Optional[dict[str, Any]] = None
    approx_weight_estimate_kg: Optional[dict[str, Any]] = None
    model_used: Optional[str] = None
    processing_time_ms: Optional[int] = None
    warnings: Optional[list[str]] = None
    has_annotated_output: bool = False
    has_preview_image: bool = False
    created_at: datetime


class VisionStatusResponse(BaseModel):
    detector_loaded: bool
    behavior_loaded: bool
    onnx_yolov8_present: bool
    active_detector_model: Optional[str] = None
    active_behavior_model: Optional[str] = None
    supported_behavior_classes: list[str]
    unsupported_classes_note: str
    detector_evaluation: Optional[dict[str, Any]] = None
    behavior_evaluation: Optional[dict[str, Any]] = None
    safety_warnings: list[str]
    max_image_size_mb: int
    max_video_size_mb: int
