"""Asking services at a sensible pace, so a free plan or a new key lasts and is not refused.

`casual`, the start, sends one question at a time to each service and stays under the smallest allowance we know of. `steady` is for a paid plan.
A service that says "too many" is asked again once or twice, after the time it names. Models on this device and this computer are never held back.
"""
from __future__ import annotations

import asyncio
import math
import re
import time
from collections import deque

MODES = {"casual": "Casual: free plans and new keys", "steady": "Steady: paid plans"}
mode = "casual"
# requests a minute, tokens a minute (0: none known). Read 2026-12-13: Groq 30 and 8,000; OpenRouter's free models 20; the others publish more, or nothing.
CASUAL = {"groq": (20, 7500), "openrouter": (15, 0), "mistral": (20, 0), "hf": (20, 0), "ollama": (20, 0), "together": (20, 0)}
OTHERS = (30, 0)
AT_ONCE = {"casual": 1, "steady": 4}
LONGEST = 65             # a wait beyond this is a daily allowance: the person is told instead

_sent: dict[str, deque] = {}
_busy: dict[tuple, asyncio.Semaphore] = {}


def fresh() -> None:
    """A new run of the page: whoever held a place has gone."""
    _busy.clear()


def place(engine: str) -> asyncio.Semaphore:
    return _busy.setdefault((engine, mode), asyncio.Semaphore(AT_ONCE[mode]))


def size(messages: list[dict], room: int) -> int:
    """Tokens this will count for: services add the longest answer allowed to what is sent."""
    return int(sum(len(m["content"]) for m in messages) / 3.5) + room


def wait(engine: str, tokens: int, now: float | None = None) -> float:
    """Seconds until this may be sent."""
    if mode != "casual":
        return 0
    now, sent, (most, room) = time.monotonic() if now is None else now, _sent.setdefault(engine, deque()), CASUAL.get(engine, OTHERS)
    while sent and sent[0][0] <= now - 60:
        sent.popleft()
    if len(sent) >= most:
        return sent[-most][0] + 60 - now
    used = sum(t for _, t in sent)
    if room and used and used + tokens > room:          # one question larger than the allowance is still tried, alone
        for at, t in sent:
            used -= t
            if not used or used + tokens <= room:
                return at + 60 - now
    return 0


def note(engine: str, tokens: int, now: float | None = None) -> None:
    _sent.setdefault(engine, deque()).append((time.monotonic() if now is None else now, tokens))


_AGAIN = re.compile(r"(?:try again|retry)[^.\d]{0,20}(?:(\d+)h)?(?:(\d+)m(?!s))?(?:(\d+(?:\.\d+)?)\s*(ms|s))?", re.I)


def again(e) -> float | None:
    """Seconds to wait after "too many requests", or None if waiting will not help soon."""
    if e.status != 429 or re.search(r"per day|\bTPD\b|\bRPD\b|daily|insufficient_quota|credit", e.body, re.I):
        return None
    after = getattr(e, "after", None)
    if after is None and (m := _AGAIN.search(e.body)) and any(m.groups()[:3]):
        after = int(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + float(m[3] or 0) / (1000 if m[4] == "ms" else 1)
    after = 15 if after is None else after
    return math.ceil(after) + 1 if after <= LONGEST else None
