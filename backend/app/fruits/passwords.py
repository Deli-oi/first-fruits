"""Password hashing and the rules for choosing a password.

Argon2id with OWASP's minimum parameters (19 MiB, 2 passes, 1 lane). The stored string carries its own
parameters, so raising them later is a one-line change and every account moves up the next time that
person signs in (see `needs_rehash`).

Rules follow NIST SP 800-63B-4: at least 15 characters when the password is the only factor, room for
at least 64, no composition rules and no forced changes. A blocklist of breached passwords is checked
where the password is set (see breach.py).
"""

import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_LENGTH = 15
MAX_LENGTH = 200  # well over NIST's 64, and short enough that a huge input cannot be used to waste time

_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)  # OWASP minimum for Argon2id


class WeakPassword(ValueError):
    pass


def normalize(password: str) -> str:
    """NFC, so the same password typed on a different keyboard or device is the same password."""
    return unicodedata.normalize("NFC", password)


def check_length(password: str) -> None:
    n = len(normalize(password))
    if n < MIN_LENGTH:
        raise WeakPassword(f"use at least {MIN_LENGTH} characters; a few ordinary words in a row works well")
    if n > MAX_LENGTH:
        raise WeakPassword(f"use at most {MAX_LENGTH} characters")


def hash_password(password: str) -> str:
    return _hasher.hash(normalize(password))


def verify_password(password: str, stored: str) -> bool:
    try:
        return _hasher.verify(stored, normalize(password)[:MAX_LENGTH])
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(stored: str) -> bool:
    """True when the stored hash was made with weaker settings than today's."""
    try:
        return _hasher.check_needs_rehash(stored)
    except InvalidHashError:
        return True


_DUMMY: str | None = None


def burn_time(password: str) -> None:
    """Do the same work as a real check, so an unknown email takes as long as a wrong password."""
    global _DUMMY
    if _DUMMY is None:
        _DUMMY = _hasher.hash("not a real password")
    verify_password(password, _DUMMY)
