"""Several questions at once. Each has its own response window, its own place in the conversation and its own model.

While an answer is being written, the question field can send another: from any window ("Ask from here"), with any model that is set up, or with
each of them. All of them run side by side. Bonsai is one small model on one computer, so questions to it wait for each other (engines.py).
"""
from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from . import bonsai, engines

MOST = 4                 # working at the same time; more wait
MARK = "⁣"          # an invisible character: the field puts {"about", "who"} between two of them, before the question


@dataclass
class Job:
    question: str
    who: str = ""        # "engine|model"; empty for the model chosen in Admin
    about: str = ""      # the id of the window it was asked from
    new: bool = True     # False: it answers the question before it again
    how: dict = field(default_factory=dict)
    answer: dict | None = None
    gap: dict | None = None


def read(text: str) -> tuple[str, str, str]:
    """(question, who, about) from what the field sent."""
    m = re.match(f"{MARK}([^{MARK}]{{0,400}}){MARK}(.*)", text, re.S)
    if not m:
        return text, "", ""
    try:
        d = json.loads(m[1])
        return m[2], str(d.get("who") or ""), str(d.get("about") or "")
    except (ValueError, AttributeError):
        return m[2], "", ""


def jobs(question: str, who: str, about: str, voices: list[str]) -> list[Job]:
    """One job, or one for each model. A model that is not set up here is never asked."""
    if who == "*":
        return [Job(question, v, about) for v in voices[:MOST]] or [Job(question, "", about)]
    return [Job(question, who if who in voices else "", about)]


def settled(work: list[Job]) -> list[dict]:
    """The part of the conversation these jobs make, in the order they were asked. One without an answer yet keeps its question."""
    out = []
    for j in work:
        out += [{"role": "user", "content": j.question}] if j.new else []
        out += [j.answer] if j.answer else []
    return out


async def run(first: list[Job], do: Callable[[Job, list[Job]], Awaitable[None]], changed: Callable[[list[Job]], None], voices: list[str]) -> list[Job]:
    """Do these, and whatever else is asked before they are finished. `do` gets the job and those asked before it."""
    work, tasks, inbox, turns = [], {}, asyncio.Queue(), asyncio.Semaphore(MOST)

    def heard(m: dict) -> None:
        question = str(m.get("q", "")).strip()[:4000]
        if question:
            for j in jobs(question, str(m.get("who", "")), str(m.get("about", "")), voices):
                inbox.put_nowait(j)
        bonsai.tell("spawned", n=m.get("n"))

    async def one(j: Job, before: list[Job]) -> None:
        async with turns:
            try:
                await do(j, before)
            except Exception as e:  # noqa: BLE001 — one that fails must not take the others with it
                j.answer = j.answer or {"role": "assistant", "kind": "evidence", "hits": [], "content": f"**This question could not be finished** ({type(e).__name__}). Ask it again."}

    def start(j: Job) -> None:
        tasks[asyncio.ensure_future(one(j, list(work)))] = j
        work.append(j)
        changed(work)

    engines.fresh()
    bonsai.on("spawn", heard)
    bonsai.on("halt", lambda m: engines.halt())
    bonsai.tell("crew", on=True)
    arriving = None
    try:
        for j in first:
            start(j)
        while tasks or arriving and arriving.done() or not inbox.empty():
            arriving = arriving or asyncio.ensure_future(inbox.get())
            await asyncio.wait({*tasks, arriving}, return_when=asyncio.FIRST_COMPLETED)
            if arriving.done():
                start(arriving.result())
                arriving = None
            for t in [t for t in tasks if t.done()]:
                del tasks[t]
                t.result()            # Streamlit ends a script with an exception of its own: let it through
                changed(work)
        return work
    finally:
        bonsai.on("spawn", lambda m: None)
        for t in (*tasks, *([arriving] if arriving else [])):
            t.cancel()
        bonsai.tell("crew", on=False)
