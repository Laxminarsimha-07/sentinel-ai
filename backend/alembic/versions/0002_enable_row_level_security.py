"""enable row level security on all tables

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-24 12:40:00

Why: Supabase automatically exposes tables in the `public` schema through its REST API,
reachable with the public (publishable/anon) key. With RLS enabled and NO policies,
that public API can read and write nothing.

Our FastAPI backend connects as the table owner, which is not affected by RLS,
so the app keeps full access while outsiders get none.
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = [
    "profiles",
    "targets",
    "attacks",
    "defense_configs",
    "campaigns",
    "campaign_results",
    "guard_api_keys",
    "alembic_version",
]


def upgrade() -> None:
    for table in TABLES:
        op.execute(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    for table in TABLES:
        op.execute(f'ALTER TABLE public."{table}" DISABLE ROW LEVEL SECURITY')
