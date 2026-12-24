"""Encryption of stored secrets."""

import pytest
from cryptography.fernet import Fernet

from app.core import crypto
from app.core.crypto import DecryptionError, decrypt_secret, encrypt_secret


def test_round_trip():
    secret = "gsk_live_example_key_123"
    encrypted = encrypt_secret(secret)
    assert secret.encode() not in encrypted
    assert decrypt_secret(encrypted) == secret


def test_same_secret_encrypts_differently_each_time():
    assert encrypt_secret("abc") != encrypt_secret("abc")


def test_wrong_key_cannot_decrypt(monkeypatch):
    encrypted = encrypt_secret("abc")
    monkeypatch.setattr(crypto, "_fernet", lambda: Fernet(Fernet.generate_key()))
    with pytest.raises(DecryptionError):
        decrypt_secret(encrypted)
