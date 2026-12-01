"""Reading the whole issue aloud in the Fish voice, the same voice Jarvis uses.

The text is built on the server from the stored issue, never taken from the request, so nobody can
spend voice credits by sending their own text. The finished audio is kept in memory for the day, so
a second tap, or a second phone, costs nothing.
"""

import hashlib
import re
from collections import OrderedDict
from collections.abc import Callable, Iterator

from .config import get_settings
from .models import Issue

CHUNK = 1800  # characters per request to the voice service; long text is sent in pieces
KEEP = 3  # finished readings kept in memory (one per recent day is plenty)

_DOLLAR = "\x00"
_DISPLAY = re.compile(r"\$\$.+?\$\$", re.S)
_INLINE = re.compile(r"\$[^$\n]+?\$")


def spoken(text: str) -> str:
    """Maths is spoken as the word 'formula': read aloud, TeX is noise. An escaped dollar is a dollar."""
    t = str(text).replace("\\$", _DOLLAR)
    t = _DISPLAY.sub(" formula ", t)
    t = _INLINE.sub(" formula ", t)
    return re.sub(r"\s+", " ", t.replace(_DOLLAR, "$")).strip()


def issue_text(issue: Issue) -> str:
    out = [f"{issue.date}."]
    out += [f"{spoken(r.label)}, {spoken(r.reference)}. {spoken(r.text)}" for r in issue.readings]
    if issue.reflection:
        out.append(spoken(issue.reflection))
    for a in issue.articles:
        out.append(f"{spoken(a.title)}.")
        if a.terms:
            out.append("Terms first.")
            out += [f"{spoken(t.term)}: {spoken(t.short)}" for t in a.terms]
        out += [spoken(p) for p in re.split(r"\n\s*\n", a.body) if p.strip()]
    return "\n\n".join(p for p in out if p)


def chunks(text: str, size: int = CHUNK) -> list[str]:
    """Pieces no longer than `size`, split on sentence ends, so a pause lands where a reader would."""
    out: list[str] = []
    cur = ""
    for sentence in re.findall(r"[^.!?]+[.!?]*\s*", text):
        while len(sentence) > size:  # one enormous sentence: cut it on a space
            cut = sentence.rfind(" ", 0, size)
            if cut <= 0:  # no space to cut on: rfind says -1, and a cut at 0 would loop forever
                cut = size
            if cur:
                out.append(cur.strip())
                cur = ""
            out.append(sentence[:cut].strip())
            sentence = sentence[cut:]
        if cur and len(cur) + len(sentence) > size:
            out.append(cur.strip())
            cur = ""
        cur += sentence
    if cur.strip():
        out.append(cur.strip())
    return [c for c in out if c]


_cache: "OrderedDict[str, bytes]" = OrderedDict()


def _key(text: str) -> str:
    return get_settings().fish_voice_id + ":" + hashlib.sha256(text.encode()).hexdigest()


def read_aloud(text: str, speak: Callable[[str], Iterator[bytes]]) -> Iterator[bytes]:
    """Stream the audio, and keep the finished file so the next request is free."""
    key = _key(text)
    if key in _cache:
        _cache.move_to_end(key)
        yield _cache[key]
        return
    parts: list[bytes] = []
    for piece in chunks(text):
        for frame in speak(piece):
            parts.append(frame)
            yield frame
    _cache[key] = b"".join(parts)  # reached only if the whole reading played out
    while len(_cache) > KEEP:
        _cache.popitem(last=False)
