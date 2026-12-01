"""Accounts: a person gets a user id and one secret token. Only the token's hash is stored."""

import hashlib
import secrets
from datetime import datetime, timezone

from .schema import SNAKE
from .store import FruitStore

import re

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
