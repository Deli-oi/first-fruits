"""Counts failed sign-ins so a password cannot be guessed at speed. In memory, so it resets on a
restart and is per server process; the app runs one process, which is enough at this size."""

import time
from collections import defaultdict
from collections.abc import Callable


class FailureLimiter:
    def __init__(
        self, max_failures: int = 5, window: float = 900, clock: Callable[[], float] = time.monotonic,
        limits: dict[str, int] | None = None,
    ):
        # `limits` gives a key prefix its own ceiling, so one address can be allowed more tries than
        # one account (a household shares an address; an account is one person's password).
        self.max, self.window, self.clock, self.limits = max_failures, window, clock, limits or {}
        self._fails: dict[str, list[float]] = defaultdict(list)

    def _recent(self, key: str) -> list[float]:
        cutoff = self.clock() - self.window
        self._fails[key] = [t for t in self._fails[key] if t > cutoff]
        if not self._fails[key]:
            del self._fails[key]
            return []
        return self._fails[key]

    def blocked(self, *keys: str) -> bool:
        return any(len(self._recent(k)) >= self.limits.get(k.split(':', 1)[0], self.max) for k in keys)

    def fail(self, *keys: str) -> None:
        for k in keys:
            self._fails[k].append(self.clock())

    def clear(self, *keys: str) -> None:
        for k in keys:
            self._fails.pop(k, None)
