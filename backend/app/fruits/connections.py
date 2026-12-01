"""Per-user encrypted credentials with an access log.

Envelope encryption: each user has their own data key. That key is encrypted by a master key
that lives only in the host's environment (TOKEN_ENC_KEY), and the user's secrets are encrypted
by the data key. Consequences, all tested:
- a database dump alone reveals nothing;
- one user's data key cannot open another user's secret;
- deleting a user destroys their data key, so a copy of their ciphertext (a backup) is unreadable.

Every read, save and delete is written to an append-only audit log. The log holds who, what and
why, never a secret value.
"""

import json
from datetime import datetime, timezone

from cryptography.fernet import Fernet, InvalidToken

from .store import FruitStore


class ConnectionError_(Exception):
    """A credential is missing, or cannot be opened with the keys we hold."""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class ConnectionVault:
    def __init__(self, master_key: str, store: FruitStore):
        if not master_key:
            raise ConnectionError_("TOKEN_ENC_KEY is not set")
        try:
            self._master = Fernet(master_key.encode())
        except ValueError as exc:
            raise ConnectionError_("TOKEN_ENC_KEY is not a valid Fernet key") from exc
        self._store = store

    async def _audit(self, user_id: str, action: str, ref: str, reason: str) -> None:
        await self._store.append_audit(
            user_id, {"at": _now(), "action": action, "ref": ref, "reason": reason[:200]}
        )

    async def _user_fernet(self, user_id: str, create: bool) -> Fernet:
        wrapped = await self._store.get_user_key(user_id)
        if wrapped is None:
            if not create:
                raise ConnectionError_("no credentials for this user")
            data_key = Fernet.generate_key()
            await self._store.put_user_key(user_id, self._master.encrypt(data_key).decode())
            return Fernet(data_key)
        try:
            return Fernet(self._master.decrypt(wrapped.encode()))
        except InvalidToken as exc:
            raise ConnectionError_("master key does not match the stored user key") from exc

    async def save(self, user_id: str, ref: str, secret: dict, *, reason: str = "connected") -> None:
        f = await self._user_fernet(user_id, create=True)
        await self._store.put_secret(user_id, ref, f.encrypt(json.dumps(secret).encode()).decode())
        await self._audit(user_id, "save", ref, reason)

    async def load(self, user_id: str, ref: str, *, reason: str) -> dict:
        blob = await self._store.get_secret(user_id, ref)
        if blob is None:
            raise ConnectionError_(f"{ref}: not connected")
        f = await self._user_fernet(user_id, create=False)
        try:
            secret = json.loads(f.decrypt(blob.encode()))
        except InvalidToken as exc:
            raise ConnectionError_(f"{ref}: cannot be opened") from exc
        await self._audit(user_id, "read", ref, reason)
        return secret

    async def revoke(self, user_id: str, ref: str, *, reason: str = "disconnected") -> None:
        await self._store.delete_secret(user_id, ref)
        await self._audit(user_id, "delete", ref, reason)

    async def delete_user(self, user_id: str) -> None:
        """Remove every secret, then the data key. The key going is what makes copies unreadable."""
        for ref in await self._store.list_secret_refs(user_id):
            await self._store.delete_secret(user_id, ref)
        await self._store.delete_user_key(user_id)
        await self._audit(user_id, "delete_user", "*", "account deleted")
