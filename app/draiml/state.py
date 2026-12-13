"""Shared session helpers for the views."""
from __future__ import annotations

import streamlit as st

import asyncio

from . import rag

# Module globals survive Streamlit reruns inside the stlite worker. The download starts in the background
# as soon as the app opens and is shielded, so a rerun (navigating, typing) never cancels it.
_index: rag.EvidenceIndex | None = None
_task: asyncio.Future | None = None


async def _load_with_retry():
    global _index
    last = None
    for attempt in range(3):
        try:
            _index = await rag.load()
            return _index
        except Exception as e:  # flaky network: back off and retry
            last = e
            await asyncio.sleep(2 * (attempt + 1))
    raise last


def start_loading():
    global _task
    if _index is None and (_task is None or (_task.done() and (_task.cancelled() or _task.exception() is not None))):
        _task = asyncio.ensure_future(_load_with_retry())


async def evidence_index() -> rag.EvidenceIndex | None:
    if _index is not None:
        return _index
    start_loading()
    with st.spinner("Loading the evidence index (≈15 MB, once per visit)…"):
        try:
            return await asyncio.shield(_task)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # offline, Hub hiccup — consultation still works without evidence
            st.warning(f"Evidence index unavailable ({type(e).__name__}: {e}); answering without citations.")
            return None


def init():
    ss = st.session_state
    ss.setdefault("history", [])
    ss.setdefault("engine", "hf")
    ss.setdefault("model", "openai/gpt-oss-120b")
    ss.setdefault("api_keys", {})
    ss.setdefault("custom_url", "http://localhost:11434/v1")
    ss.setdefault("second_on", False)
    ss.setdefault("model2", "Qwen/Qwen3-235B-A22B-Instruct-2507")


def key_for(engine: str) -> str | None:
    ss = st.session_state
    if engine == "hf":
        return ss.api_keys.get("hf") or ss.get("hf_token") or None
    return ss.api_keys.get(engine) or None


def oauth_available() -> bool:
    """Sign in with Hugging Face works here: the Space has OAuth and the page can be asked to start it."""
    import os
    from . import bonsai
    return os.environ.get("DRAIML_OAUTH") == "1" and bonsai.available()
