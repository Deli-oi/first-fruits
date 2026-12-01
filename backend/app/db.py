from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from .config import get_settings

COLLECTIONS = (
    "issues",
    "quiz_cards",
    "quiz_attempts",
    "tasks",
    "source_records",
    "devices",
    "summaries",
    "day_plans",
    "skips",
    "notes",
    "day_log",
    "readings",
    "runlog",
    "fruit_briefings",
    "fruit_user_keys",
    "fruit_secrets",
    "fruit_audit",
    "fruit_oauth_state",
    "fruit_users",
    "fruit_configs",
    "fruit_sessions",
    "fruit_login_failures",
    "fruit_resets",
)

_client: AsyncMongoClient | None = None


def get_client() -> AsyncMongoClient:
    global _client
    if _client is None:
        _client = AsyncMongoClient(get_settings().mongodb_uri)
    return _client


def get_db() -> AsyncDatabase:
    return get_client()[get_settings().mongodb_db]


async def ensure_indexes(db: AsyncDatabase) -> None:
    """Idempotent index setup, safe to run on every start."""
    await db.issues.create_index("date", unique=True)
    await db.quiz_cards.create_index("due")
    await db.quiz_attempts.create_index([("date", 1)])
    await db.tasks.create_index([("date", 1), ("status", 1)])
    await db.source_records.create_index([("source", 1), ("external_id", 1)], unique=True)
    await db.devices.create_index("token", unique=True)
    await db.day_plans.create_index("date", unique=True)
    await db.summaries.create_index("date", unique=True)
    await db.skips.create_index("date")
    await db.fruit_briefings.create_index([("user_id", 1), ("date", 1)], unique=True)
    await db.fruit_user_keys.create_index("user_id", unique=True)
    await db.fruit_secrets.create_index([("user_id", 1), ("ref", 1)], unique=True)
    await db.fruit_audit.create_index([("user_id", 1)])
    await db.fruit_users.create_index("user_id", unique=True)
    await db.fruit_users.create_index("token_hash", unique=True, sparse=True)
    await db.fruit_users.create_index("email", unique=True, sparse=True)
    await db.fruit_login_failures.create_index("key")
    await db.fruit_login_failures.create_index("at", expireAfterSeconds=3600)  # older than the window is useless
    await db.fruit_resets.create_index("token_hash", unique=True)
    await db.fruit_resets.create_index("expires_at", expireAfterSeconds=0)
    await db.fruit_sessions.create_index("token_hash", unique=True)
    await db.fruit_sessions.create_index("expires_at", expireAfterSeconds=0)
    await db.fruit_configs.create_index([("user_id", 1), ("name", 1)], unique=True)
    await db.fruit_oauth_state.create_index("state", unique=True)
    await db.fruit_oauth_state.create_index("expires_at", expireAfterSeconds=0)
    await db.notes.create_index([("date", 1), ("at", 1)])
    await db.day_log.create_index("date", unique=True)
    await db.readings.create_index("date", unique=True)


async def close_client() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None
