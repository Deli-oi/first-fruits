"""Gemini text completion behind the same call shape as the rest of the backend: str in, str out.

Everything else takes a `Completer` (an async function from prompt to text), so swapping the
provider means writing one more function like this one and nothing else.

A free-tier key hit 429 after a handful of calls and the biggest model returned 503 under load
(tested 30 Nov 2026), so every call retries with backoff and then falls back to a second model.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from .config import get_settings

log = logging.getLogger("gemini")

RETRY_CODES = {429, 500, 503, 504}


class GeminiError(Exception):
    pass


def _code(exc: Exception) -> int | None:
    return getattr(exc, "code", None)


async def _one_model(client, model: str, prompt: str, system: str, retries: int, sleep) -> str:
    from google.genai import types

    cfg = types.GenerateContentConfig(system_instruction=system) if system else None
    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = await client.aio.models.generate_content(model=model, contents=prompt, config=cfg)
            text = (r.text or "").strip()
            if not text:
                raise GeminiError("empty reply")
            return text
        except GeminiError:
            raise
        except Exception as exc:
            last = exc
            if _code(exc) not in RETRY_CODES:
                raise GeminiError(f"{model}: {type(exc).__name__}") from exc
            await sleep(min(2**attempt, 8))
    raise GeminiError(f"{model}: gave up after {retries} tries ({type(last).__name__})")


async def gemini_complete(
    prompt: str,
    *,
    system: str = "",
    client=None,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> str:
    s = get_settings()
    if client is None:
        if not s.gemini_api_key:
            raise GeminiError("GEMINI_API_KEY is not set")
        from google import genai

        client = genai.Client(api_key=s.gemini_api_key)
    errors: list[str] = []
    for model in dict.fromkeys([s.gemini_model, s.gemini_fallback_model]):
        try:
            return await _one_model(client, model, prompt, system, s.gemini_retries, sleep)
        except GeminiError as exc:
            log.warning("gemini model failed: %s", exc)
            errors.append(str(exc))
    raise GeminiError("; ".join(errors))
