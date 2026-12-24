"""Get a Supabase access token for testing the API before the frontend exists.

Usage (from the backend folder, with the venv active):
    python scripts/get_token.py

It asks for the email and password of a user you created in
Supabase -> Authentication -> Users -> Add user, logs in through Supabase,
and prints the access token. Paste that token into the "Authorize" button
at http://localhost:8000/docs.

The password is typed hidden and is sent only to your Supabase project.
"""

import getpass
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402


def main() -> int:
    settings = get_settings()
    if not settings.supabase_publishable_key:
        print("Set SUPABASE_PUBLISHABLE_KEY in backend/.env first.")
        return 1

    email = input("Email: ").strip()
    password = getpass.getpass("Password (hidden): ")

    response = httpx.post(
        f"{settings.supabase_issuer}/token",
        params={"grant_type": "password"},
        headers={"apikey": settings.supabase_publishable_key},
        json={"email": email, "password": password},
        timeout=20,
    )
    if response.status_code != 200:
        print(f"Login failed ({response.status_code}): {response.text}")
        return 1

    data = response.json()
    print("\nAccess token (valid for about", data.get("expires_in", "?"), "seconds):\n")
    print(data["access_token"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
