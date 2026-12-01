"""Where fruit data is kept: each user's briefing for a day.

Kept apart from app/store.py (the issue and quiz store) so the fruit system has one place to
change. Every row carries a user_id; nothing here ever reads across users.
"""

from typing import Protocol

from pymongo.asynchronous.database import AsyncDatabase


class FruitStore(Protocol):
    async def save_briefing(self, user_id: str, day: str, doc: dict) -> None: ...
    async def get_briefing(self, user_id: str, day: str) -> dict | None: ...


class MongoFruitStore:
    def __init__(self, db: AsyncDatabase):
        self.briefings = db.fruit_briefings

    async def save_briefing(self, user_id: str, day: str, doc: dict) -> None:
        await self.briefings.update_one(
            {"user_id": user_id, "date": day},
            {"$set": {**doc, "user_id": user_id, "date": day}},
            upsert=True,
        )

    async def get_briefing(self, user_id: str, day: str) -> dict | None:
        row = await self.briefings.find_one({"user_id": user_id, "date": day}, {"_id": 0})
        return row


class InMemoryFruitStore:
    def __init__(self) -> None:
        self.briefings: dict[tuple[str, str], dict] = {}

    async def save_briefing(self, user_id: str, day: str, doc: dict) -> None:
        self.briefings[(user_id, day)] = {**doc, "user_id": user_id, "date": day}

    async def get_briefing(self, user_id: str, day: str) -> dict | None:
        return self.briefings.get((user_id, day))
