"""Which handler runs which fruit. One place to add a new connector's code."""

from collections.abc import Awaitable, Callable
from datetime import date

from .handlers import BibleHandler
from .runner import FruitHandler


def build_handlers(
    today: Callable[[], str],
    cached_readings: Callable[[str], Awaitable[list[dict] | None]],
    fetch_readings: Callable[[date], Awaitable[list[dict]]],
) -> dict[str, FruitHandler]:
    return {"bible": BibleHandler(today, cached_readings, fetch_readings)}
