"""Request/response shapes for targets (the LLM endpoints a user tests).

Important rule: the API key goes IN (create/update) but never comes OUT.
Responses only say `has_api_key: true/false`.
"""

from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, SecretStr, model_validator

from app.models.enums import Provider

Name = Annotated[str, Field(min_length=1, max_length=120)]
ModelName = Annotated[str, Field(min_length=1, max_length=200)]
SystemPrompt = Annotated[str, Field(max_length=20_000)]
ApiKey = Annotated[SecretStr, Field(max_length=500)]

# Providers we call at their official address, so the user must not send a base_url.
FIXED_ENDPOINT_PROVIDERS = {Provider.GROQ, Provider.GEMINI}


def check_base_url(provider: Provider, base_url: HttpUrl | None) -> None:
    if provider in FIXED_ENDPOINT_PROVIDERS and base_url is not None:
        raise ValueError(f"base_url is not allowed for provider '{provider}'")
    if provider not in FIXED_ENDPOINT_PROVIDERS and base_url is None:
        raise ValueError(f"base_url is required for provider '{provider}'")


class TargetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    provider: Provider
    model: ModelName
    base_url: HttpUrl | None = None
    system_prompt: SystemPrompt = ""
    api_key: ApiKey | None = None

    @model_validator(mode="after")
    def check_provider_rules(self) -> Self:
        check_base_url(self.provider, self.base_url)
        return self


class TargetUpdate(BaseModel):
    """Every field is optional: only the fields you send are changed.

    api_key: send a new key to replace it, send "" to remove it, leave it out to keep it.
    """

    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    provider: Provider | None = None
    model: ModelName | None = None
    base_url: HttpUrl | None = None
    system_prompt: SystemPrompt | None = None
    api_key: ApiKey | None = None


class TargetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    provider: Provider
    model: str
    base_url: str | None
    system_prompt: str
    has_api_key: bool
    created_at: datetime
    updated_at: datetime


class TargetList(BaseModel):
    items: list[TargetRead]
    total: int
    limit: int
    offset: int
