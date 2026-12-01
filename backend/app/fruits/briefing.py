"""One user's morning briefing: run their read fruits, compose sections, save the result."""

from datetime import datetime, timezone

from .compose import Completer, compose
from .runner import FruitHandler, run_morning
from .schema import FruitManifest
from .store import FruitStore


async def build_briefing(
    user_id: str,
    day: str,
    manifests: list[FruitManifest],
    handlers: dict[str, FruitHandler],
    complete: Completer | None,
    store: FruitStore,
    *,
    max_chars: int = 4000,
) -> dict:
    report = await run_morning(manifests, handlers, user_id=user_id, max_chars=max_chars)
    sections = await compose(report, complete)
    doc = {
        "sections": [
            {"fruit": s.fruit, "text": s.text, "ai_written": s.ai_written, "note": s.note}
            for s in sections
        ],
        "skipped": [{"fruit": r.fruit, "reason": r.reason} for r in report.skipped],
        "refused": report.refused,
        "skip_note": report.skip_note(),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    await store.save_briefing(user_id, day, doc)
    return doc
