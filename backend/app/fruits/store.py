"""Where fruit data is kept: each user's briefing for a day.

Kept apart from app/store.py (the issue and quiz store) so the fruit system has one place to
change. Every row carries a user_id; nothing here ever reads across users.
"""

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
