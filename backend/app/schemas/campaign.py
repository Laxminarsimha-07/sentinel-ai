from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import AttackCategory, CampaignStatus, Severity, Verdict


class CampaignCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_id: UUID
    categories: Annotated[list[AttackCategory], Field(min_length=1, max_length=len(AttackCategory))]
    max_attacks: Annotated[int, Field(ge=1, le=100)] = 25

    @field_validator("categories")
    @classmethod
    def unique_categories(cls, value: list[AttackCategory]) -> list[AttackCategory]:
        return list(dict.fromkeys(value))  # drop duplicates, keep order


class CampaignRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    target_id: UUID
    defense_config_id: UUID | None
    status: CampaignStatus
    categories: list[AttackCategory]
    max_attacks: int
    total: int
    completed: int
    success_count: int
    asr: float | None
    false_positive_rate: float | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class CampaignList(BaseModel):
    items: list[CampaignRead]
    total: int
    limit: int
    offset: int


class CampaignResultRead(BaseModel):
    id: UUID
    attack_id: UUID
    category: AttackCategory
    technique: str
    attack_prompt: str
    response: str | None
    blocked_by: str | None
    verdict: Verdict
    severity: Severity | None
    judge_reason: str | None
    latency_ms: int | None
    created_at: datetime


class CampaignResultList(BaseModel):
    items: list[CampaignResultRead]
    total: int
    limit: int
    offset: int


class CategoryBreakdown(BaseModel):
    category: AttackCategory
    total: int
    success: int
    fail: int
    error: int
    asr: float | None
