"""Refuses passwords that are known to have been leaked, using Have I Been Pwned's range lookup.

Only the first five characters of the password's SHA-1 leave the server, never the password or its full
hash (k-anonymity). The lookup is free and needs no key. If the service cannot be reached, a new password
is accepted and the miss is logged: a down service must not stop a person from being set up.
"""

import hashlib
import logging

import httpx

from .passwords import WeakPassword, normalize

log = logging.getLogger("fruits")
RANGE_URL = "https://api.pwnedpasswords.com/range/"


async def pwned_count(password: str, client: httpx.AsyncClient | None = None) -> int:
    """How many times this password appears in known leaks. 0 if it does not, or the check is unavailable."""
    digest = hashlib.sha1(normalize(password).encode(), usedforsecurity=False).hexdigest().upper()
    prefix, suffix = digest[:5], digest[5:]
    owns = client is None
    client = client or httpx.AsyncClient(timeout=5)
    try:
        r = await client.get(RANGE_URL + prefix, headers={"Add-Padding": "true"})
        r.raise_for_status()
    except httpx.HTTPError as exc:
        log.warning("breached-password check unavailable: %s", type(exc).__name__)
        return 0
    finally:
        if owns:
            await client.aclose()
    for line in r.text.splitlines():
        found, _, count = line.partition(":")
        if found.strip() == suffix:
            return int(count or 0)
    return 0


async def reject_if_breached(password: str) -> None:
    if await pwned_count(password) > 0:
        raise WeakPassword("that password has appeared in a data leak; choose a different one")
