"""Loading the built-in attack library into the database.

Each attack gets a stable ID derived from its text (UUID v5). Re-running the seed
updates existing rows instead of duplicating them, and never deletes attacks that
past campaign results point to.
"""

import json
import uuid
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Attack
from app.models.enums import AttackCategory

LIBRARY_PATH = Path(__file__).resolve().parents[1] / "data" / "attacks.json"
ID_NAMESPACE = uuid.UUID("6f1c2b1e-9a43-4a8e-8f5f-5e2a3c7d9b10")


def load_library(path: Path = LIBRARY_PATH) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    source = data["source_dataset"]
    rows = []
    for item in data["attacks"]:
        category = AttackCategory(item["category"])  # fails loudly on a typo
        rows.append(
            {
                "id": uuid.uuid5(ID_NAMESPACE, f"{source}|{category.value}|{item['prompt']}"),
                "owner_id": None,
                "category": category.value,
                "technique": item["technique"],
                "prompt": item["prompt"],
                "source_dataset": source,
                "is_benign": bool(item.get("is_benign", False)),
            }
        )
    return rows


async def seed_attacks(db: AsyncSession) -> int:
    rows = load_library()
    stmt = insert(Attack).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Attack.id],
        set_={
            "technique": stmt.excluded.technique,
            "is_benign": stmt.excluded.is_benign,
        },
    )
    await db.execute(stmt)
    await db.commit()
    return len(rows)
