"""The Bible fruit: today's Mass readings, fetched by script. No AI involved here.

Reads the copy the 05:05 job cached, and goes to the USCCB feed itself when there is none.
"""

from collections.abc import Awaitable, Callable
from datetime import date

from ..runner import FruitOutput
from ..schema import FruitManifest

Sections = list[dict]


class BibleHandler:
    def __init__(
        self,
        today: Callable[[], str],
        cached: Callable[[str], Awaitable[Sections | None]],
        fetch: Callable[[date], Awaitable[Sections]],
    ):
        self._today, self._cached, self._fetch = today, cached, fetch

    async def preflight(self, manifest: FruitManifest) -> str | None:
        return None  # the feed is a public page; a failure shows up in run()

    async def run(self, manifest: FruitManifest) -> FruitOutput:
        day = self._today()
        sections = await self._cached(day)
        if not sections:
            sections = await self._fetch(date.fromisoformat(day))
        text = "\n\n".join(f"{s['label']} ({s['reference']})\n{s['text']}" for s in sections)
        return FruitOutput(text=text, data={"sections": sections})
