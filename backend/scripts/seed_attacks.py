"""Load the built-in attack library into the database (safe to run many times).

Usage (from the backend folder, with the venv active):
    python scripts/seed_attacks.py
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal, engine  # noqa: E402
from app.services.attack_library import seed_attacks  # noqa: E402


async def main() -> None:
    async with SessionLocal() as db:
        count = await seed_attacks(db)
    await engine.dispose()
    print(f"Attack library ready: {count} prompts loaded or updated.")


if __name__ == "__main__":
    asyncio.run(main())
