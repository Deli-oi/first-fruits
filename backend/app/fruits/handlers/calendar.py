"""Calendar fruits: Google Calendar through the user's own sign-in, or a private iCal link.

Both are read-only and return the same text, so the issue writer does not care which one a user chose.
"""

from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import asyncio

import httpx

from .. import google_oauth
from ..connections import ConnectionError_, ConnectionVault
from ..runner import FruitOutput
from ..schema import FruitManifest
from ...sources.calendar_ics import Event, parse_day
from ..netguard import assert_public_https

EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"


async def _fetch_text(url: str) -> str:
    """The user's calendar link, public https only, and never followed to another address."""
    await asyncio.to_thread(assert_public_https, url)
    async with httpx.AsyncClient(timeout=20, follow_redirects=False) as c:
        r = await c.get(url)
        r.raise_for_status()
        return r.text


def events_to_text(events: list[Event]) -> str:
    if not events:
        return "No events today."
    lines = []
    for e in sorted(events, key=lambda e: (not e.all_day, e.start)):
        when = "All day" if e.all_day else f"{e.start} to {e.end}"
        extra = f" at {e.location}" if e.location else ""
        lines.append(f"{when}: {e.title}{extra}" + (" (overlaps another event)" if e.overlaps else ""))
    return "\n".join(lines)


def _parse_google_events(items: list[dict], zone: ZoneInfo) -> list[Event]:
    out: list[Event] = []
    for it in items:
        if it.get("status") == "cancelled":
            continue
        title = it.get("summary", "Untitled")
        loc = it.get("location", "")
        s, e = it.get("start", {}), it.get("end", {})
        if "dateTime" not in s:
            out.append(Event(start="", end="", title=title, location=loc, all_day=True))
            continue
        sd = datetime.fromisoformat(s["dateTime"]).astimezone(zone)
        ed = datetime.fromisoformat(e["dateTime"]).astimezone(zone)
        out.append(Event(start=sd.strftime("%H:%M"), end=ed.strftime("%H:%M"), title=title, location=loc))
    timed = [x for x in out if not x.all_day]
    for a in timed:
        a.overlaps = any(b is not a and a.start < b.end and b.start < a.end for b in timed)
    return out


class GoogleCalendarHandler:
    def __init__(
        self, vault: ConnectionVault | None, today: Callable[[], str], tz: str,
        client_id: str, client_secret: str, client: httpx.AsyncClient | None = None,
    ):
        self._vault, self._today, self._tz = vault, today, tz
        self._id, self._secret, self._client = client_id, client_secret, client

    async def preflight(self, manifest: FruitManifest) -> str | None:
        if self._vault is None:
            return "credential vault is not configured"
        if not (self._id and self._secret):
            return "Google sign-in is not configured on this server"
        if not manifest.auth.secret_ref:
            return "no connection set for this fruit"
        return None

    async def run(self, manifest: FruitManifest) -> FruitOutput:
        try:
            secret = await self._vault.load(
                manifest.user_id, manifest.auth.secret_ref, reason="morning briefing: calendar"
            )
        except ConnectionError_ as exc:
            raise RuntimeError(f"Google Calendar is not connected ({exc})") from exc
        token = await google_oauth.access_token(self._id, self._secret, secret["refresh_token"], self._client)
        zone = ZoneInfo(self._tz)
        day = date.fromisoformat(self._today())
        start = datetime.combine(day, time.min, tzinfo=zone)
        params = {
            "timeMin": start.isoformat(), "timeMax": (start + timedelta(days=1)).isoformat(),
            "singleEvents": "true", "orderBy": "startTime", "maxResults": "50",
        }
        owns = self._client is None
        client = self._client or httpx.AsyncClient(timeout=20)
        try:
            r = await client.get(EVENTS_URL, params=params, headers={"Authorization": f"Bearer {token}"})
            r.raise_for_status()
        finally:
            if owns:
                await client.aclose()
        events = _parse_google_events(r.json().get("items", []), zone)
        return FruitOutput(text=events_to_text(events), data={"count": len(events)})


class IcsCalendarHandler:
    """Calendar from a private iCal link the user copies from their calendar settings."""

    def __init__(self, vault: ConnectionVault | None, today: Callable[[], str], tz: str):
        self._vault, self._today, self._tz = vault, today, tz

    async def preflight(self, manifest: FruitManifest) -> str | None:
        if self._vault is None:
            return "credential vault is not configured"
        return None if manifest.auth.secret_ref else "no connection set for this fruit"

    async def run(self, manifest: FruitManifest) -> FruitOutput:
        secret = await self._vault.load(
            manifest.user_id, manifest.auth.secret_ref, reason="morning briefing: calendar link"
        )
        text = await _fetch_text(secret["url"])
        events = parse_day(text, date.fromisoformat(self._today()), self._tz)
        return FruitOutput(text=events_to_text(events), data={"count": len(events)})
