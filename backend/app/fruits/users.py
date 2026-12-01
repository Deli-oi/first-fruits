"""Accounts: a person gets a user id and one secret token. Only the token's hash is stored."""

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

from .passwords import burn_time, check_strength, hash_password, verify_password
from .schema import SNAKE
from .store import FruitStore

_ID = re.compile(SNAKE)


def new_token() -> str:
    return "ff_" + secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    # The token is 256 random bits, so a plain SHA-256 is enough; there is nothing to brute-force.
    return hashlib.sha256(token.encode()).hexdigest()


class UserError(ValueError):
    pass


async def create_user(store: FruitStore, user_id: str, name: str) -> str:
    """Returns the token. It is shown once and cannot be read back."""
    if not _ID.match(user_id):
        raise UserError("user id must be lowercase letters, digits and underscores, starting with a letter")
    if await store.get_user(user_id) is not None:
        raise UserError("that user already exists")
    token = new_token()
    await store.put_user(
        user_id,
        {
            "name": name[:80],
            "token_hash": hash_token(token),
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    )
    return token


async def rotate_token(store: FruitStore, user_id: str) -> str:
    user = await store.get_user(user_id)
    if user is None:
        raise UserError("no such user")
    token = new_token()
    await store.put_user(user_id, {**user, "token_hash": hash_token(token)})
    return token


_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$")


def normalize_email(email: str) -> str:
    e = email.strip().lower()
    if not _EMAIL.match(e):
        raise UserError("that does not look like an email address")
    return e


async def set_credentials(
    store: FruitStore, user_id: str, email: str, password: str, *, is_admin: bool | None = None, name: str | None = None
) -> None:
    """Give a person an email and password. Creates the account row if the person has none yet."""
    e = normalize_email(email)
    try:
        check_strength(password)
    except ValueError as exc:
        raise UserError(str(exc)) from exc
    other = await store.find_user_by_email(e)
    if other and other["user_id"] != user_id:
        raise UserError("that email is already in use")
    row = await store.get_user(user_id) or {
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    row = {**row, "email": e, "password_hash": hash_password(password)}
    if name is not None:
        row["name"] = name[:80]
    if is_admin is not None:
        row["is_admin"] = is_admin
    await store.put_user(user_id, row)
    await store.delete_user_sessions(user_id)  # a new password ends every older sign-in


async def authenticate(store: FruitStore, email: str, password: str) -> dict | None:
    """The account for this email and password, or None. A wrong email costs the same time as a wrong password."""
    try:
        e = normalize_email(email)
    except UserError:
        burn_time(password)
        return None
    row = await store.find_user_by_email(e)
    if not row or not row.get("password_hash"):
        burn_time(password)
        return None
    return row if verify_password(password, row["password_hash"]) else None


async def start_session(store: FruitStore, user_id: str, days: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    await store.put_session(
        hash_token(token), {"user_id": user_id, "created_at": now, "expires_at": now + timedelta(days=days)}
    )
    return token


async def session_user(store: FruitStore, token: str) -> dict | None:
    """The account behind a session cookie, or None if it is unknown, expired, or the account is gone."""
    if not token:
        return None
    h = hash_token(token)
    sess = await store.get_session(h)
    if not sess:
        return None
    expires = sess["expires_at"]
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        await store.delete_session(h)
        return None
    row = await store.get_user(sess["user_id"])
    if row is None:
        await store.delete_session(h)
    return row


async def bootstrap_owner(store: FruitStore, user_id: str, email: str, password: str, name: str = "") -> str:
    """Make the owner's sign-in match the OWNER_EMAIL and OWNER_PASSWORD variables on the server.

    Runs at every start. It changes nothing when they already match, so a restart does not sign the
    owner out, and it applies a new value when a variable is changed. A bad value is reported, not
    raised, so a typo in a variable can never stop the app starting. Returns a short status for the log.
    The password is never logged.
    """
    if not email and not password:
        return "owner sign-in not configured"
    if not (email and password):
        return "owner sign-in needs both OWNER_EMAIL and OWNER_PASSWORD"
    try:
        e = normalize_email(email)
    except UserError as exc:
        return f"OWNER_EMAIL not used: {exc}"
    row = await store.get_user(user_id)
    if (
        row and row.get("email") == e and row.get("is_admin") is True
        and row.get("password_hash") and verify_password(password, row["password_hash"])
    ):
        return "owner sign-in already up to date"
    try:
        await set_credentials(store, user_id, e, password, is_admin=True, name=name or None)
    except UserError as exc:
        return f"OWNER_PASSWORD not used: {exc}"
    return "owner sign-in set from the variables"
