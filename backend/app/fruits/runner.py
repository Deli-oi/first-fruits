"""Runs a user's fruits for the morning issue.

Two rules shape this file:
- Morning runs are read-only. A write fruit is refused and logged loudly, and its handler is
  never called. The runner enforces this itself; nothing relies on a hint label.
- A failing fruit never stops the run. Every failure becomes a recorded skip with a reason.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from .schema import FruitManifest

log = logging.getLogger("fruits")

MAX_REASON = 200


class FruitOutput(BaseModel):
    text: str  # what the issue writer reads
    data: dict = Field(default_factory=dict)  # optional structured detail for the app


class FruitHandler(Protocol):
    """Code that fetches one fruit's data. One handler per fruit name."""

    async def preflight(self, manifest: FruitManifest) -> str | None:
        """Return a reason if the source cannot be reached right now, else None."""
        ...

    async def run(self, manifest: FruitManifest) -> FruitOutput: ...


@dataclass
class FruitResult:
    fruit: str
    status: Literal["ok", "skipped"]
    reason: str = ""
    ask: str = ""
    output: FruitOutput | None = None


@dataclass
class RunReport:
    user_id: str
    results: list[FruitResult] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)  # write fruits the guard turned away

    @property
    def ok(self) -> list[FruitResult]:
        return [r for r in self.results if r.status == "ok"]

    @property
    def skipped(self) -> list[FruitResult]:
        return [r for r in self.results if r.status == "skipped"]

    def skip_note(self) -> str:
        """One line for the issue footer, empty when nothing was skipped."""
        if not self.skipped:
            return ""
        return "Skipped this morning: " + "; ".join(f"{r.fruit} ({r.reason})" for r in self.skipped)


def _short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= MAX_REASON else text[: MAX_REASON - 1] + "…"


async def _run_one(
    manifest: FruitManifest, handler: FruitHandler | None, max_chars: int
) -> FruitResult:
    name, ask = manifest.name, manifest.ask
    if handler is None:
        return FruitResult(name, "skipped", "no handler registered", ask)
    try:
        async with asyncio.timeout(manifest.timeout_seconds):
            unavailable = await handler.preflight(manifest)
            if unavailable:
                return FruitResult(name, "skipped", _short(f"CONNECTOR UNAVAILABLE: {unavailable}"), ask)
            output = await handler.run(manifest)
    except TimeoutError:
        return FruitResult(name, "skipped", f"timed out after {manifest.timeout_seconds:g}s", ask)
    except Exception as exc:  # a fruit may fail in any way; none may stop the run
        log.warning("fruit %s failed: %s", name, type(exc).__name__)
        return FruitResult(name, "skipped", _short(f"{type(exc).__name__}: {exc}"), ask)
    if not isinstance(output, FruitOutput):
        return FruitResult(name, "skipped", "malformed output", ask)
    if len(output.text) > max_chars:
        output = output.model_copy(update={"text": output.text[:max_chars]})
    return FruitResult(name, "ok", "", ask, output)


async def run_morning(
    manifests: list[FruitManifest],
    handlers: dict[str, FruitHandler],
    *,
    user_id: str,
    max_chars: int = 4000,
) -> RunReport:
    """Run this user's enabled read fruits, all at once, and report what happened."""
    report = RunReport(user_id=user_id)
    runnable: list[FruitManifest] = []
    for m in manifests:
        if m.user_id != user_id or not m.enabled:
            continue
        if m.mode != "read":
            log.error("GUARD: refused write fruit %r in a morning run", m.name)
            report.refused.append(m.name)
            report.results.append(
                FruitResult(m.name, "skipped", "refused: write fruit in a morning run", m.ask)
            )
            continue
        runnable.append(m)
    done = await asyncio.gather(*(_run_one(m, handlers.get(m.handler or m.name), max_chars) for m in runnable))
    report.results.extend(done)
    return report
