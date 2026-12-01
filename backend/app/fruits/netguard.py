"""Refuses addresses a server should never fetch on a user's say-so.

A user can paste a calendar link, and the server then fetches it every morning. Without this, that
link could point at the server's own network (cloud metadata, the database host, localhost).
Only public https addresses pass.
"""

import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeUrl(ValueError):
    pass


def _blocked(ip: ipaddress._BaseAddress) -> bool:
    return (
        ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast
        or ip.is_reserved or ip.is_unspecified
    )


def assert_public_https(url: str, resolve=socket.getaddrinfo) -> None:
    parts = urlparse(url)
    if parts.scheme != "https":
        raise UnsafeUrl("the address must start with https://")
    host = parts.hostname
    if not host:
        raise UnsafeUrl("the address has no host")
    if parts.username or parts.password:
        raise UnsafeUrl("the address must not contain a login")
    try:
        infos = resolve(host, parts.port or 443, proto=socket.IPPROTO_TCP)
    except OSError as exc:
        raise UnsafeUrl("the address could not be found") from exc
    for info in infos:
        if _blocked(ipaddress.ip_address(info[4][0].split("%")[0])):
            raise UnsafeUrl("the address points at a private network")
