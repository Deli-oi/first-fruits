"""Counts failed sign-ins so a password cannot be guessed at speed.

The counts live in the database, so a restart or a second server does not give an attacker a fresh
start. A key is a prefix and a value, such as `email:sam@example.com` or `ip:203.0.113.9`, and each prefix
can have its own ceiling: one account is one person's password, while one address can be a whole household.
"""

from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from .store import FruitStore


def _now() -> datetime:
    return datetime.now(timezone.utc)


class FailureLimiter:
    def __init__(
        self,
        store: FruitStore,
        max_failures: int = 5,
        window: timedelta = timedelta(minutes=15),
        limits: dict[str, int] | None = None,
        clock: Callable[[], datetime] = _now,
    ):
        self.store, self.max, self.window, self.limits, self.clock = store, max_failures, window, limits or {}, clock

    def _ceiling(self, key: str) -> int:
        return self.limits.get(key.split(":", 1)[0], self.max)

    async def count(self, key: str) -> int:
        return await self.store.count_failures(key, self.clock() - self.window)

    async def blocked(self, *keys: str) -> bool:
        for k in keys:
            if await self.count(k) >= self._ceiling(k):
                return True
        return False

    async def fail(self, *keys: str) -> None:
        for k in keys:
            await self.store.add_failure(k, self.clock())

    async def clear(self, *keys: str) -> None:
        for k in keys:
            await self.store.clear_failures(k)


def delay_after(failures: int) -> float:
    """Seconds to wait before answering a wrong password: 0, then 0.5, 1, 2, capped at 2. Slows guessing without
    locking anyone out for long."""
    return 0.0 if failures <= 1 else min(0.25 * 2 ** (failures - 1), 2.0)
