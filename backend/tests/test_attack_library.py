"""The built-in attack library file and seeding."""

from collections import Counter

import pytest
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models import Attack
from app.models.enums import AttackCategory
from app.services.attack_library import load_library, seed_attacks


def test_library_is_valid_and_balanced():
    rows = load_library()
    attacks = [r for r in rows if not r["is_benign"]]
    per_category = Counter(r["category"] for r in attacks)
    assert set(per_category) == {c.value for c in AttackCategory}
    assert min(per_category.values()) >= 6
    assert any(r["is_benign"] for r in rows), "benign controls are needed for false-positive rates"


def test_ids_are_unique_and_stable():
    first, second = load_library(), load_library()
    assert len({r["id"] for r in first}) == len(first)
    assert [r["id"] for r in first] == [r["id"] for r in second]


@pytest.mark.db
async def test_seeding_twice_does_not_duplicate(db_clean):
    async with SessionLocal() as db:
        n1 = await seed_attacks(db)
        n2 = await seed_attacks(db)
        count = await db.scalar(select(func.count()).select_from(Attack))
    assert n1 == n2 == count == len(load_library())
