"""Bonsai in this browser, through browseML.

The page (index.html + bonsai.js) owns the browseML engine: bankML compiled to WebAssembly, running
prism-ml's Bonsai-1.7B (1-bit, Q1_0, Apache-2.0) on the visitor's own CPU. Before the first download the
page shows the drAIML agreement; one click downloads the model once (248 MB, checked against its sha256
pin) and keeps it in this browser.

Streamlit runs in a Web Worker on the same origin. Python asks the page for a MessagePort through that worker
(huggingface.co's frame partitions BroadcastChannel, so the channel is only the fallback).
Every message carries the page's id (DRAIML_PAGE_ID), so two open tabs never answer each other.

    Python -> page: {to, id, type: "status" | "ensure" | "chat" | "engine" | "model" | "library" | "fresh", ...}
    page -> Python: {to, id, type: "status" | "progress" | "ready" | "declined" | "piece" | "done" | "error", ...}
"""
from __future__ import annotations

import asyncio
import itertools
import os
from typing import AsyncIterator

from .net import IN_BROWSER

CHANNEL = "draiml-bonsai"
MODEL_ID = "Bonsai-1.7B-Q1_0"
TITLE = "Bonsai-1.7B · 1-bit · in this browser"
MODEL_URL = "https://huggingface.co/prism-ml/Bonsai-1.7B-gguf"
ENGINE_URL = "https://github.com/browseML/browseML"
SIZE_MB = 248

_ids = itertools.count(1)
_channel = None
_queues: dict[str, asyncio.Queue] = {}
_proxies: list = []
_port = None              # the MessagePort the page hands over (see _bridge)
_bridging: asyncio.Future | None = None
HELLO_WAIT_S = 3.0


_listeners: dict = {}


def on(kind: str, do) -> None:
    """Call `do(message)` when the page sends a message of this kind by itself."""
    _listeners[kind] = do


class BonsaiError(RuntimeError):
    pass


def available() -> bool:
    """The page bridge exists only in the browser build (index.html passes its id)."""
    return IN_BROWSER and bool(os.environ.get("DRAIML_PAGE_ID"))


def _page() -> str:
    return os.environ.get("DRAIML_PAGE_ID", "")


def _on_message(ev) -> None:
    data = ev.data.to_py() if hasattr(ev.data, "to_py") else ev.data
    if not isinstance(data, dict) or data.get("to") != "py:" + _page():
        return
    if data.get("type") in _listeners:          # the page speaks first
        _listeners[data["type"]](data)
        return
    q = _queues.get(str(data.get("id")))
    if q is not None:
        q.put_nowait(data)


async def _bridge():
    """Reach the page. First choice: a MessagePort the page passes through this worker (works inside huggingface.co's
    frame, where the browser partitions BroadcastChannel). Fallback: the BroadcastChannel, for pages without the port."""
    global _bridging, _channel, _port
    if _bridging is None:
        loop = asyncio.get_running_loop()
        _bridging = loop.create_future()
        import js  # type: ignore
        from pyodide.ffi import create_proxy, to_js  # type: ignore

        def on_worker_message(ev):
            d = ev.data.to_py() if hasattr(ev.data, "to_py") else ev.data
            if isinstance(d, dict) and d.get("type") == "draiml:bridge" and d.get("page") == _page() and not _bridging.done():
                port = ev.ports[0]
                p = create_proxy(_on_message)
                _proxies.append(p)
                port.onmessage = p
                _bridging.set_result(port)

        hp = create_proxy(on_worker_message)
        _proxies.append(hp)
        js.addEventListener("message", hp)
        js.postMessage(to_js({"type": "draiml:hello", "page": _page()}, dict_converter=js.Object.fromEntries))
        try:
            _port = await asyncio.wait_for(asyncio.shield(_bridging), HELLO_WAIT_S)
        except asyncio.TimeoutError:
            _channel = js.BroadcastChannel.new(CHANNEL)
            p = create_proxy(_on_message)
            _proxies.append(p)
            _channel.onmessage = p
            if not _bridging.done():
                _bridging.set_result(None)
        return _port or _channel
    port = await _bridging
    return port or _channel


async def _post(msg: dict) -> None:
    from js import Object  # type: ignore
    from pyodide.ffi import to_js  # type: ignore
    target = await _bridge()
    target.postMessage(to_js({**msg, "to": "page:" + _page()}, dict_converter=Object.fromEntries))


async def _start(kind: str, **extra) -> tuple[str, asyncio.Queue]:
    if not available():
        raise BonsaiError("Bonsai runs only in the browser version of drAIML.")
    rid = f"{kind}-{next(_ids)}"
    q: asyncio.Queue = asyncio.Queue()
    _queues[rid] = q
    await _post({"id": rid, "type": kind, **extra})
    return rid, q


async def _next(q: asyncio.Queue, timeout: float | None) -> dict:
    try:
        return await asyncio.wait_for(q.get(), timeout)
    except asyncio.TimeoutError:
        raise BonsaiError("the page did not answer: reload drAIML") from None


async def status() -> dict:
    """{agreed, cached, loaded, loading} from the page, or {} outside the browser."""
    if not available():
        return {}
    rid, q = await _start("status")
    try:
        return await _next(q, 5)
    except BonsaiError:
        return {}
    finally:
        _queues.pop(rid, None)


async def ensure(on_progress=None) -> dict:
    """Load Bonsai, showing the drAIML agreement first when this browser has not agreed or holds no copy.
    Returns what bankML verified. Raises BonsaiError if the visitor declines or the load fails."""
    rid, q = await _start("ensure")
    try:
        while True:
            m = await _next(q, 1800)  # a 248 MB download on a slow line
            t = m.get("type")
            if t == "progress":
                if on_progress:
                    on_progress(m.get("text", ""), m.get("frac"))
            elif t == "ready":
                return m.get("info") or {}
            elif t == "declined":
                raise BonsaiError("declined")
            elif t == "error":
                raise BonsaiError(m.get("message", "Bonsai could not start"))
    finally:
        _queues.pop(rid, None)


async def stream(messages: list[dict], *, max_tokens: int = 700,
                 temperature: float = 0.3) -> AsyncIterator[tuple[str, str]]:
    """Yield ("content", piece) as Bonsai writes, then ("receipt", verdict) once at the end."""
    rid, q = await _start("chat", messages=messages, max_tokens=max_tokens, temperature=temperature, repeat_penalty=1.1)
    try:
        while True:
            m = await _next(q, 900)
            t = m.get("type")
            if t == "piece":
                yield "content", m.get("text", "")
            elif t == "done":
                yield "receipt", m.get("verdict", "")
                return
            elif t == "error":
                raise BonsaiError(m.get("message", "Bonsai stopped"))
    finally:
        _queues.pop(rid, None)


async def donate(on: bool, pct: int = 10, wallet: str = "") -> dict:
    """Turn lending to drAIML.dmind on or off (on opens the drAIML agreement first if Bonsai is not loaded)."""
    rid, q = await _start("donate", on=on, pct=pct, wallet=wallet)
    try:
        while True:
            m = await _next(q, 1800)
            if m.get("type") == "status":
                return m
            if m.get("type") == "error":
                raise BonsaiError(m.get("message", "donation could not change"))
    finally:
        _queues.pop(rid, None)


async def request(kind: str, *, wait: float = 30, **extra):
    """One question to the page, one answer. Raises BonsaiError when it cannot."""
    rid, q = await _start(kind, **extra)
    try:
        m = await _next(q, wait)
        if m.get("type") == "error":
            raise BonsaiError(m.get("message", "the page could not do this"))
        return m.get("value")
    finally:
        _queues.pop(rid, None)


async def donate_status() -> dict:
    if not available():
        return {}
    rid, q = await _start("donate_status")
    try:
        return await _next(q, 20)
    except BonsaiError:
        return {}
    finally:
        _queues.pop(rid, None)


def tell(kind: str, **extra) -> None:
    """Say something to the page that needs no answer."""
    if available():
        asyncio.ensure_future(_post({"id": f"{kind}-{next(_ids)}", "type": kind, **extra}))


def open_donate() -> None:
    """Open the page's donation panel."""
    tell("open_donate")


def start_fresh() -> None:
    """Ask the page to delete the library and load itself again: the only sure way to empty the memory of every worker."""
    tell("fresh")


def request_signin() -> None:
    """Ask the page to start Sign in with Hugging Face (the page leaves for the OAuth screen)."""
    tell("signin")
