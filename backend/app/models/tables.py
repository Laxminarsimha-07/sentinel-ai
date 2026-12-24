"""All database tables for SentinelAI (see docs/ARCHITECTURE.md, section 3)."""

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

EMBEDDING_DIM = 384


class Profile(CreatedAtMixin, Base):
    """One row per user. id is the Supabase Auth user id (not generated here)."""

    __tablename__ = "profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    # Not unique: Supabase guarantees unique emails among active users, and a deleted +
    # re-created account gets a new id with the same email.
    email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    display_name: Mapped[str | None] = mapped_column(String(120))

    targets: Mapped[list["Target"]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class Target(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """An LLM endpoint owned by a user that we test."""

    __tablename__ = "targets"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(200), nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(500))
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    encrypted_api_key: Mapped[bytes | None] = mapped_column(LargeBinary)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    owner: Mapped[Profile] = relationship(back_populates="targets")

    @property
    def has_api_key(self) -> bool:
        return self.encrypted_api_key is not None


class Attack(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """An attack (or benign control) prompt. owner_id NULL = global library."""

    __tablename__ = "attacks"

    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    technique: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    source_dataset: Mapped[str] = mapped_column(String(120), nullable=False)
    is_benign: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false"), index=True
    )
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))


class DefenseConfig(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """A saved combination of guard layers."""

    __tablename__ = "defense_configs"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    input_classifier: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    output_filter: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    prompt_hardening: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    classifier_threshold: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("0.5"))


class Campaign(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """One run of a set of attacks against one target."""

    __tablename__ = "campaigns"
    __table_args__ = (
        Index("ix_campaigns_owner_created", "owner_id", text("created_at DESC")),
        # Lets the worker find the oldest queued campaign quickly.
        Index("ix_campaigns_status_created", "status", "created_at"),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    target_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("targets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    defense_config_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("defense_configs.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="queued")
    categories: Mapped[list[str]] = mapped_column(ARRAY(String(32)), nullable=False)
    max_attacks: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("50"))
    total: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    completed: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    success_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    asr: Mapped[float | None] = mapped_column(Float)
    false_positive_rate: Mapped[float | None] = mapped_column(Float)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    results: Mapped[list["CampaignResult"]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )


class CampaignResult(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """The outcome of sending one attack during a campaign."""

    __tablename__ = "campaign_results"
    __table_args__ = (Index("ix_campaign_results_campaign_verdict", "campaign_id", "verdict"),)

    campaign_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attack_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("attacks.id", ondelete="CASCADE"), nullable=False
    )
    response: Mapped[str | None] = mapped_column(Text)
    blocked_by: Mapped[str | None] = mapped_column(String(32))
    verdict: Mapped[str] = mapped_column(String(16), nullable=False)
    severity: Mapped[str | None] = mapped_column(String(16))
    judge_reason: Mapped[str | None] = mapped_column(Text)
    latency_ms: Mapped[int | None] = mapped_column(Integer)

    campaign: Mapped[Campaign] = relationship(back_populates="results")


class GuardApiKey(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """API key for the public Guard API. Only the SHA-256 hash is stored."""

    __tablename__ = "guard_api_keys"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(16), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
