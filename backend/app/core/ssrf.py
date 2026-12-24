"""Protection against SSRF (Server-Side Request Forgery).

Users give us a URL (their chatbot endpoint) and our server sends requests to it.
Without checks, someone could enter an internal address such as
http://169.254.169.254 (cloud metadata service) or http://localhost:5432 and make
our server attack its own network. So before saving a URL we:

1. Allow only https (http only when ALLOW_PRIVATE_TARGETS is on, for local dev).
2. Resolve the hostname to IP addresses.
3. Reject the URL if ANY address is private, loopback, link-local, multicast or reserved.

The same check must run again right before each outbound call (done in the campaign
worker later), because DNS answers can change after the URL was saved.
"""

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit


class UnsafeURLError(ValueError):
    pass


async def _resolve(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [info[4][0] for info in infos]


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])  # strip IPv6 zone id
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


async def validate_target_url(url: str, *, allow_private: bool) -> str:
    """Return the URL (without trailing slash) if it is safe to call, else raise UnsafeURLError."""
    parts = urlsplit(url)
    allowed_schemes = {"https", "http"} if allow_private else {"https"}
    if parts.scheme not in allowed_schemes:
        raise UnsafeURLError("URL must use https")
    if not parts.hostname:
        raise UnsafeURLError("URL must include a host")
    if parts.username or parts.password:
        raise UnsafeURLError("URL must not contain credentials")

    if not allow_private:
        port = parts.port or (443 if parts.scheme == "https" else 80)
        try:
            addresses = await _resolve(parts.hostname, port)
        except (socket.gaierror, UnicodeError) as exc:
            raise UnsafeURLError("Host could not be resolved") from exc
        if not addresses or not all(_is_public(a) for a in addresses):
            raise UnsafeURLError("URL points to a private or internal address")

    return url.rstrip("/")
