"""campaign queue: max_attacks column and status index; non-unique profile email

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-24 14:00:00

The campaign worker uses the campaigns table itself as a job queue:
it picks the oldest row with status='queued' using SELECT ... FOR UPDATE SKIP LOCKED.
The (status, created_at) index makes that lookup fast.

Also: profiles.email is no longer unique. A Supabase user that is deleted and re-created
gets a new id with the same email, which made their first login fail.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "campaigns",
        sa.Column("max_attacks", sa.Integer(), server_default=sa.text("50"), nullable=False),
    )
    op.create_index("ix_campaigns_status_created", "campaigns", ["status", "created_at"], unique=False)
    op.drop_constraint("uq_profiles_email", "profiles", type_="unique")
    op.create_index("ix_profiles_email", "profiles", ["email"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_profiles_email", table_name="profiles")
    op.create_unique_constraint("uq_profiles_email", "profiles", ["email"])
    op.drop_index("ix_campaigns_status_created", table_name="campaigns")
    op.drop_column("campaigns", "max_attacks")
