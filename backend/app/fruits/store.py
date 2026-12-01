"""Where fruit data is kept: each user's briefing for a day.

Kept apart from app/store.py (the issue and quiz store) so the fruit system has one place to
change. Every row carries a user_id; nothing here ever reads across users.
"""

from datetime import datetime
from typing import Protocol

from pymongo.asynchronous.database import AsyncDatabase


class FruitStore(Protocol):
    async def save_briefing(self, user_id: str, day: str, doc: dict) -> None: ...
    async def get_briefing(self, user_id: str, day: str) -> dict | None: ...
    # Credentials. Values are always ciphertext; see connections.py.
    async def put_user_key(self, user_id: str, wrapped: str) -> None: ...
    async def get_user_key(self, user_id: str) -> str | None: ...
    async def delete_user_key(self, user_id: str) -> None: ...
    async def put_secret(self, user_id: str, ref: str, blob: str) -> None: ...
    async def get_secret(self, user_id: str, ref: str) -> str | None: ...
    async def delete_secret(self, user_id: str, ref: str) -> None: ...
    async def list_secret_refs(self, user_id: str) -> list[str]: ...
    # Append-only access log. There is deliberately no update or delete.
    async def append_audit(self, user_id: str, event: dict) -> None: ...
    async def list_audit(self, user_id: str, limit: int = 100) -> list[dict]: ...
    # Accounts and each user's fruit list.
    async def put_user(self, user_id: str, doc: dict) -> None: ...
    async def get_user(self, user_id: str) -> dict | None: ...
    async def list_users(self) -> list[dict]: ...
    async def delete_user_row(self, user_id: str) -> None: ...
    async def put_config(self, user_id: str, name: str, manifest: dict) -> None: ...
    async def list_configs(self, user_id: str) -> list[dict]: ...
    async def delete_config(self, user_id: str, name: str) -> None: ...
    async def delete_user_data(self, user_id: str) -> None: ...
    # Sign-in sessions. Only a hash of the cookie value is stored.
    async def find_user_by_email(self, email: str) -> dict | None: ...
    async def put_session(self, token_hash: str, doc: dict) -> None: ...
    async def get_session(self, token_hash: str) -> dict | None: ...
    async def delete_session(self, token_hash: str) -> None: ...
    async def delete_user_sessions(self, user_id: str, keep: str = "") -> None: ...
    # Failed sign-ins, kept in the database so a restart does not forget them.
    async def add_failure(self, key: str, at: datetime) -> None: ...
    async def count_failures(self, key: str, since: datetime) -> int: ...
    async def clear_failures(self, key: str) -> None: ...
    # One-time password reset links. Only a hash of the link's secret is stored.
    async def put_reset(self, token_hash: str, doc: dict) -> None: ...
    async def pop_reset(self, token_hash: str) -> dict | None: ...
    # Short-lived OAuth sign-in state: binds a callback to the user and PKCE verifier that began it.
    async def put_oauth_state(self, state: str, doc: dict) -> None: ...
    async def pop_oauth_state(self, state: str) -> dict | None: ...


class MongoFruitStore:
    def __init__(self, db: AsyncDatabase):
        self.briefings = db.fruit_briefings
        self.keys = db.fruit_user_keys
        self.secrets = db.fruit_secrets
        self.audit = db.fruit_audit
        self.states = db.fruit_oauth_state
        self.users = db.fruit_users
        self.configs = db.fruit_configs
        self.sessions = db.fruit_sessions
        self.failures = db.fruit_login_failures
        self.resets = db.fruit_resets

    async def save_briefing(self, user_id: str, day: str, doc: dict) -> None:
        await self.briefings.update_one(
            {"user_id": user_id, "date": day},
            {"$set": {**doc, "user_id": user_id, "date": day}},
            upsert=True,
        )

    async def get_briefing(self, user_id: str, day: str) -> dict | None:
        row = await self.briefings.find_one({"user_id": user_id, "date": day}, {"_id": 0})
        return row

    async def put_user_key(self, user_id: str, wrapped: str) -> None:
        await self.keys.update_one({"user_id": user_id}, {"$set": {"wrapped": wrapped}}, upsert=True)

    async def get_user_key(self, user_id: str) -> str | None:
        row = await self.keys.find_one({"user_id": user_id})
        return row["wrapped"] if row else None

    async def delete_user_key(self, user_id: str) -> None:
        await self.keys.delete_one({"user_id": user_id})

    async def put_secret(self, user_id: str, ref: str, blob: str) -> None:
        await self.secrets.update_one(
            {"user_id": user_id, "ref": ref}, {"$set": {"blob": blob}}, upsert=True
        )

    async def get_secret(self, user_id: str, ref: str) -> str | None:
        row = await self.secrets.find_one({"user_id": user_id, "ref": ref})
        return row["blob"] if row else None

    async def delete_secret(self, user_id: str, ref: str) -> None:
        await self.secrets.delete_one({"user_id": user_id, "ref": ref})

    async def list_secret_refs(self, user_id: str) -> list[str]:
        return sorted([r["ref"] async for r in self.secrets.find({"user_id": user_id}, {"ref": 1})])

    async def append_audit(self, user_id: str, event: dict) -> None:
        await self.audit.insert_one({**event, "user_id": user_id})

    async def list_audit(self, user_id: str, limit: int = 100) -> list[dict]:
        cur = self.audit.find({"user_id": user_id}, {"_id": 0}).sort([("_id", -1)]).limit(limit)
        return [r async for r in cur]

    async def put_user(self, user_id: str, doc: dict) -> None:
        await self.users.update_one({"user_id": user_id}, {"$set": {**doc, "user_id": user_id}}, upsert=True)

    async def get_user(self, user_id: str) -> dict | None:
        return await self.users.find_one({"user_id": user_id}, {"_id": 0})

    async def list_users(self) -> list[dict]:
        return [r async for r in self.users.find({}, {"_id": 0, "token_hash": 0, "password_hash": 0}).sort("user_id", 1)]

    async def delete_user_row(self, user_id: str) -> None:
        await self.users.delete_one({"user_id": user_id})

    async def put_config(self, user_id: str, name: str, manifest: dict) -> None:
        await self.configs.update_one(
            {"user_id": user_id, "name": name}, {"$set": {"manifest": manifest}}, upsert=True
        )

    async def list_configs(self, user_id: str) -> list[dict]:
        return [r["manifest"] async for r in self.configs.find({"user_id": user_id}).sort("name", 1)]

    async def delete_config(self, user_id: str, name: str) -> None:
        await self.configs.delete_one({"user_id": user_id, "name": name})

    async def delete_user_data(self, user_id: str) -> None:
        await self.configs.delete_many({"user_id": user_id})
        await self.briefings.delete_many({"user_id": user_id})
        await self.sessions.delete_many({"user_id": user_id})
        await self.resets.delete_many({"user_id": user_id})
        # The access log is kept: it holds who, what and when, never a secret or content.

    async def find_user_by_email(self, email: str) -> dict | None:
        return await self.users.find_one({"email": email}, {"_id": 0})

    async def add_failure(self, key: str, at: datetime) -> None:
        await self.failures.insert_one({"key": key, "at": at})

    async def count_failures(self, key: str, since: datetime) -> int:
        return await self.failures.count_documents({"key": key, "at": {"$gt": since}})

    async def clear_failures(self, key: str) -> None:
        await self.failures.delete_many({"key": key})

    async def put_reset(self, token_hash: str, doc: dict) -> None:
        await self.resets.update_one({"token_hash": token_hash}, {"$set": doc}, upsert=True)

    async def pop_reset(self, token_hash: str) -> dict | None:
        return await self.resets.find_one_and_delete({"token_hash": token_hash}, projection={"_id": 0})

    async def put_session(self, token_hash: str, doc: dict) -> None:
        await self.sessions.update_one({"token_hash": token_hash}, {"$set": doc}, upsert=True)

    async def get_session(self, token_hash: str) -> dict | None:
        return await self.sessions.find_one({"token_hash": token_hash}, {"_id": 0})

    async def delete_session(self, token_hash: str) -> None:
        await self.sessions.delete_one({"token_hash": token_hash})

    async def delete_user_sessions(self, user_id: str, keep: str = "") -> None:
        await self.sessions.delete_many({"user_id": user_id, "token_hash": {"$ne": keep}})

    async def put_oauth_state(self, state: str, doc: dict) -> None:
        await self.states.update_one({"state": state}, {"$set": doc}, upsert=True)

    async def pop_oauth_state(self, state: str) -> dict | None:
        row = await self.states.find_one_and_delete({"state": state}, projection={"_id": 0})
        return row


class InMemoryFruitStore:
    def __init__(self) -> None:
        self.briefings: dict[tuple[str, str], dict] = {}
        self.keys: dict[str, str] = {}
        self.secrets: dict[tuple[str, str], str] = {}
        self.audit: list[dict] = []
        self.states: dict[str, dict] = {}
        self.users: dict[str, dict] = {}
        self.configs: dict[tuple[str, str], dict] = {}
        self.sessions: dict[str, dict] = {}
        self.failures: list[tuple[str, datetime]] = []
        self.resets: dict[str, dict] = {}

    async def save_briefing(self, user_id: str, day: str, doc: dict) -> None:
        self.briefings[(user_id, day)] = {**doc, "user_id": user_id, "date": day}

    async def get_briefing(self, user_id: str, day: str) -> dict | None:
        return self.briefings.get((user_id, day))

    async def put_user_key(self, user_id: str, wrapped: str) -> None:
        self.keys[user_id] = wrapped

    async def get_user_key(self, user_id: str) -> str | None:
        return self.keys.get(user_id)

    async def delete_user_key(self, user_id: str) -> None:
        self.keys.pop(user_id, None)

    async def put_secret(self, user_id: str, ref: str, blob: str) -> None:
        self.secrets[(user_id, ref)] = blob

    async def get_secret(self, user_id: str, ref: str) -> str | None:
        return self.secrets.get((user_id, ref))

    async def delete_secret(self, user_id: str, ref: str) -> None:
        self.secrets.pop((user_id, ref), None)

    async def list_secret_refs(self, user_id: str) -> list[str]:
        return sorted(r for (u, r) in self.secrets if u == user_id)

    async def append_audit(self, user_id: str, event: dict) -> None:
        self.audit.append({**event, "user_id": user_id})

    async def list_audit(self, user_id: str, limit: int = 100) -> list[dict]:
        rows = [e for e in self.audit if e["user_id"] == user_id]
        return rows[::-1][:limit]  # newest first; list order is the true order even on equal timestamps

    async def put_oauth_state(self, state: str, doc: dict) -> None:
        self.states[state] = doc

    async def pop_oauth_state(self, state: str) -> dict | None:
        return self.states.pop(state, None)

    async def put_user(self, user_id: str, doc: dict) -> None:
        self.users[user_id] = {**doc, "user_id": user_id}

    async def get_user(self, user_id: str) -> dict | None:
        return self.users.get(user_id)

    async def list_users(self) -> list[dict]:
        return [
            {k: v for k, v in u.items() if k not in ("token_hash", "password_hash")}
            for u in sorted(self.users.values(), key=lambda u: u["user_id"])
        ]

    async def delete_user_row(self, user_id: str) -> None:
        self.users.pop(user_id, None)

    async def put_config(self, user_id: str, name: str, manifest: dict) -> None:
        self.configs[(user_id, name)] = manifest

    async def list_configs(self, user_id: str) -> list[dict]:
        return [m for (u, _n), m in sorted(self.configs.items()) if u == user_id]

    async def delete_config(self, user_id: str, name: str) -> None:
        self.configs.pop((user_id, name), None)

    async def delete_user_data(self, user_id: str) -> None:
        self.configs = {k: v for k, v in self.configs.items() if k[0] != user_id}
        self.briefings = {k: v for k, v in self.briefings.items() if k[0] != user_id}
        self.sessions = {h: v for h, v in self.sessions.items() if v["user_id"] != user_id}
        self.resets = {h: v for h, v in self.resets.items() if v["user_id"] != user_id}

    async def find_user_by_email(self, email: str) -> dict | None:
        return next((u for u in self.users.values() if u.get("email") == email), None)

    async def put_session(self, token_hash: str, doc: dict) -> None:
        self.sessions[token_hash] = {**doc, "token_hash": token_hash}

    async def get_session(self, token_hash: str) -> dict | None:
        return self.sessions.get(token_hash)

    async def delete_session(self, token_hash: str) -> None:
        self.sessions.pop(token_hash, None)

    async def delete_user_sessions(self, user_id: str, keep: str = "") -> None:
        self.sessions = {h: v for h, v in self.sessions.items() if v["user_id"] != user_id or h == keep}

    async def add_failure(self, key: str, at: datetime) -> None:
        self.failures.append((key, at))

    async def count_failures(self, key: str, since: datetime) -> int:
        return sum(1 for k, t in self.failures if k == key and t > since)

    async def clear_failures(self, key: str) -> None:
        self.failures = [(k, t) for k, t in self.failures if k != key]

    async def put_reset(self, token_hash: str, doc: dict) -> None:
        self.resets[token_hash] = {**doc, "token_hash": token_hash}

    async def pop_reset(self, token_hash: str) -> dict | None:
        return self.resets.pop(token_hash, None)
