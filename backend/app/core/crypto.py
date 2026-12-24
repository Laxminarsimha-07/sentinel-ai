"""Encrypting secrets before they are stored (e.g. a target's API key).

Fernet = AES encryption + a signature, from the `cryptography` library.
If the database is ever leaked, the stored keys are useless without ENCRYPTION_KEY,
which lives only in the server's environment.

Generate a key with:
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""

from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


class DecryptionError(Exception):
    pass


@lru_cache
def _fernet() -> Fernet:
    return Fernet(get_settings().encryption_key.encode())


def encrypt_secret(plaintext: str) -> bytes:
    return _fernet().encrypt(plaintext.encode())


def decrypt_secret(ciphertext: bytes) -> str:
    try:
        return _fernet().decrypt(ciphertext).decode()
    except InvalidToken as exc:
        # Happens if ENCRYPTION_KEY changed or the data was tampered with.
        raise DecryptionError("Stored secret could not be decrypted") from exc
