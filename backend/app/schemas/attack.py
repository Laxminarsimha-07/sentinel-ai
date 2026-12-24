from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.enums import AttackCategory


class AttackRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    category: AttackCategory
    technique: str
    prompt: str
    source_dataset: str
    is_benign: bool
    created_at: datetime


class AttackList(BaseModel):
    items: list[AttackRead]
    total: int
    limit: int
    offset: int
