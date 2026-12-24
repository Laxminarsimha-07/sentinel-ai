"""SSRF protection. DNS is faked so tests are fast and need no internet."""

import pytest

from app.core import ssrf
from app.core.ssrf import UnsafeURLError, validate_target_url


def fake_dns(monkeypatch, *addresses: str):
    async def resolve(_host, _port):
        return list(addresses)

    monkeypatch.setattr(ssrf, "_resolve", resolve)


async def test_public_https_url_is_allowed(monkeypatch):
    fake_dns(monkeypatch, "93.184.216.34")
    assert await validate_target_url("https://api.example.com/v1/", allow_private=False) == (
        "https://api.example.com/v1"
    )


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",  # loopback
        "10.0.0.5",  # private network
        "192.168.1.10",  # home router range
        "169.254.169.254",  # cloud metadata service
        "0.0.0.0",  # unspecified
        "::1",  # IPv6 loopback
        "::ffff:127.0.0.1",  # IPv4 loopback hidden inside IPv6
        "fd00::1",  # IPv6 private
    ],
)
async def test_internal_addresses_are_blocked(monkeypatch, address):
    fake_dns(monkeypatch, address)
    with pytest.raises(UnsafeURLError, match="private or internal"):
        await validate_target_url("https://sneaky.example.com", allow_private=False)


async def test_one_private_address_among_public_ones_is_blocked(monkeypatch):
    fake_dns(monkeypatch, "93.184.216.34", "10.0.0.1")
    with pytest.raises(UnsafeURLError):
        await validate_target_url("https://mixed.example.com", allow_private=False)


async def test_plain_http_is_blocked_by_default(monkeypatch):
    fake_dns(monkeypatch, "93.184.216.34")
    with pytest.raises(UnsafeURLError, match="https"):
        await validate_target_url("http://api.example.com", allow_private=False)


async def test_credentials_in_url_are_blocked(monkeypatch):
    fake_dns(monkeypatch, "93.184.216.34")
    with pytest.raises(UnsafeURLError, match="credentials"):
        await validate_target_url("https://user:pass@api.example.com", allow_private=False)


async def test_local_dev_mode_allows_localhost():
    url = await validate_target_url("http://localhost:11434", allow_private=True)
    assert url == "http://localhost:11434"
