"""One user's morning briefing: run their read fruits, compose sections, save the result."""

from datetime import datetime, timezone

import logging

from pydantic import ValidationError

from .compose import Completer, compose, day_note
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
    open_tasks: list[str] | None = None,
) -> dict:
    report = await run_morning(manifests, handlers, user_id=user_id, max_chars=max_chars)
    sections = await compose(report, complete)
    note = await day_note(report, open_tasks or [], complete)
    doc = {
        "sections": [
            {"fruit": s.fruit, "text": s.text, "ai_written": s.ai_written, "note": s.note}
            for s in sections
        ],
        "skipped": [{"fruit": r.fruit, "reason": r.reason} for r in report.skipped],
        "refused": report.refused,
        "skip_note": report.skip_note(),
        "day_note": note,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    await store.save_briefing(user_id, day, doc)
    return doc


log = logging.getLogger("fruits")


async def gather_manifests(
    file_manifests: list[FruitManifest], store: FruitStore, default_user_id: str
) -> list[FruitManifest]:
    """The shipped manifests plus every user's saved fruits. A saved fruit replaces a shipped one
    of the same name for that user. A saved fruit that no longer validates is skipped and logged."""
    by_key = {(m.user_id, m.name): m for m in file_manifests}
    user_ids = {u["user_id"] for u in await store.list_users()} | {default_user_id}
    for user_id in sorted(user_ids):
        for cfg in await store.list_configs(user_id):
            try:
                m = FruitManifest.model_validate(cfg)
            except ValidationError:
                log.warning("saved fruit for %s no longer validates; skipped", user_id)
                continue
            if m.user_id == user_id:  # a row may never speak for a different user
                by_key[(user_id, m.name)] = m
    return list(by_key.values())
