"""Several models on one question. No page code here: the app and tests/evaluate.py run the same steps.

A model that fails is named and the others go on. What they say is checked in panel.py and verify.py, never taken on trust.
"""
from __future__ import annotations

import asyncio
from contextlib import nullcontext
from dataclasses import dataclass, field
from typing import Callable

from . import engines, panel, safety
from .rag import EvidenceIndex


@dataclass(frozen=True)
class Member:
    engine: str
    model: str
    label: str
    key: str | None = None
    base: str | None = None
    small: bool = False           # chooses, never writes, never judges the others

    @property
    def terse(self) -> bool:
        return engines.ENDPOINTS[self.engine].terse

    async def say(self, messages: list[dict], limit: int, warmth: float = 0.2) -> str:
        """The whole reply, without its reasoning."""
        return (await engines.complete(engines.ENDPOINTS[self.engine], self.model, messages, key=self.key, base_url=self.base,
                                       max_tokens=limit, temperature=warmth))[1]


@dataclass
class Report:
    raised: list[str] = field(default_factory=list)       # who said it could be an emergency
    causes: list[panel.Cause] = field(default_factory=list)
    left: list[dict] = field(default_factory=list)
    voices: list[panel.Voice] = field(default_factory=list)
    errors: list[tuple[str, Exception]] = field(default_factory=list)


async def everyone(members: list[Member], messages: Callable, limit: Callable, warmth: float = 0.2) -> list:
    """Ask every member at once. One that fails returns its error."""
    out = await asyncio.gather(*(m.say(messages(m), limit(m), warmth) for m in members), return_exceptions=True)
    for x in out:
        if isinstance(x, asyncio.CancelledError):
            raise x
    return out


async def alarm(text: str, members: list[Member]) -> tuple[list[str], list[tuple[str, Exception]]]:
    """Which members say this could be an emergency, and which could not be asked. The fixed rules have run already."""
    said = await everyone(members, lambda m: safety.reader_messages(text, m.terse), lambda m: safety.reader_room(m.terse), 0.0)
    said = [x if isinstance(x, Exception) or x.strip() else engines.Stalled("it gave no answer") for x in said]      # silence is not "no emergency"
    return ([m.label for m, x in zip(members, said) if isinstance(x, str) and safety.reader_alarm(x)],
            [(m.label, x) for m, x in zip(members, said) if isinstance(x, Exception)])


async def causes(index: EvidenceIndex, text: str, members: list[Member], step: Callable = lambda words: nullcontext()) -> Report:
    """Suggestions from the search and from every member, apart; then each larger member's doubts about the joint list."""
    r, wanted = Report(), panel.symptoms(text)
    r.voices = [panel.Voice(panel.SOURCES, panel.suggest(index, wanted))]
    if members and wanted:
        with step(f"Asking {', '.join(m.label for m in members)}…"):
            for m, x in zip(members, await everyone(members, lambda m: panel.messages(text, m.terse), lambda m: 220 if m.terse else 2500)):
                if isinstance(x, Exception):
                    r.errors.append((m.label, x))
                else:
                    r.voices.append(panel.read(m.label, x))
    r.causes, r.left = panel.combine(index, text, r.voices)
    judges = [m for m in members if not m.small and m.label in [v.name for v in r.voices]]      # a small one doubts at random
    if judges and len(r.causes) > 1:
        with step("Each model is reviewing the others' suggestions…"):
            for m, x in zip(judges, await everyone(judges, lambda m: panel.doubt_messages(text, r.causes), lambda m: 2500)):
                names = panel.doubts(x, r.causes) if isinstance(x, str) else []
                for c in r.causes:
                    if c.name in names and m.label not in c.voices:     # doubting its own suggestion says nothing
                        c.doubts.append(m.label)
    return r
