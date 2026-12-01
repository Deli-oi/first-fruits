"""Which handler runs which fruit. One place to add a new connector's code.

A manifest's `handler` picks the code; the fruit's name is only a label. That is what lets two
users each have a fruit called "calendar" backed by different services.
"""

from collections.abc import Awaitable, Callable
from datetime import date

from .connections import ConnectionVault
from .handlers import BibleHandler, GmailImapHandler, GoogleCalendarHandler, IcsCalendarHandler
from .runner import FruitHandler


def build_handlers(
    today: Callable[[], str],
    cached_readings: Callable[[str], Awaitable[list[dict] | None]],
    fetch_readings: Callable[[date], Awaitable[list[dict]]],
    *,
    vault: ConnectionVault | None = None,
    tz: str = "America/New_York",
    google_client_id: str = "",
    google_client_secret: str = "",
) -> dict[str, FruitHandler]:
    """Handlers by kind. The runner looks a fruit's handler up by its manifest `handler` field."""
    return {
        "bible": BibleHandler(today, cached_readings, fetch_readings),
        "google-calendar": GoogleCalendarHandler(vault, today, tz, google_client_id, google_client_secret),
        "ics-calendar": IcsCalendarHandler(vault, today, tz),
        "gmail-imap": GmailImapHandler(vault),
    }
