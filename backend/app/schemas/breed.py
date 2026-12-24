"""Pydantic schemas for Breed Management."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class BreedBase(BaseModel):
    breed_code: str = Field(min_length=2, max_length=40)
    breed_name: str = Field(min_length=2, max_length=120)
    species: str = Field(default="pig", max_length=30)
    data_origin: str = Field(default="farm_verified", max_length=40)
    origin_region: str | None = Field(default=None, max_length=120)
    avg_gestation_days: int = Field(default=114, gt=0, le=200)
    avg_litter_size: float | None = Field(default=None, ge=0, le=40)
    target_weaning_days: int | None = Field(default=28, gt=0, le=120)
    is_active: bool = True
    notes: str | None = None


class BreedCreate(BreedBase):
    pass


class BreedUpdate(BaseModel):
    breed_code: str | None = Field(default=None, min_length=2, max_length=40)
    breed_name: str | None = Field(default=None, min_length=2, max_length=120)
    species: str | None = Field(default=None, max_length=30)
    data_origin: str | None = Field(default=None, max_length=40)
    origin_region: str | None = Field(default=None, max_length=120)
    avg_gestation_days: int | None = Field(default=None, gt=0, le=200)
    avg_litter_size: float | None = Field(default=None, ge=0, le=40)
    target_weaning_days: int | None = Field(default=None, gt=0, le=120)
    is_active: bool | None = None
    notes: str | None = None


class BreedResponse(BreedBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class BreedPerformanceResponse(BaseModel):
    breed_id: int
    breed_code: str
    breed_name: str
    data_origin: str
    total_pigs: int
    active_pigs: int
    total_breedings: int
    confirmed_pregnancies: int
    conception_rate_pct: float | None
    total_farrowings: int
    avg_total_born: float | None
    avg_born_alive: float | None
    avg_weaned_count: float | None


class BreedDetailSummaryResponse(BaseModel):
    breed: BreedResponse
    total_pigs: int
    active_pigs: int
    male_count: int
    female_count: int
    health_status_distribution: dict[str, int]
