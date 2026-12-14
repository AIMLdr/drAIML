"""Keys and choices kept on this device, if the person asks for it, so they are there next time.

The page stores them (remember.js), encrypted with a key that this browser holds and will not hand out. They are read back once, when the app opens.
"""
from __future__ import annotations

import json

import streamlit as st

from . import bonsai, engines, pace, state

CHOICES = ("engine", "model", "custom_url", "pace", *state.SETTINGS)


def pack() -> dict:
    ss = st.session_state
    return {"v": 1, "keys": {k: v for k, v in ss.api_keys.items() if v}, "choices": {k: ss[k] for k in CHOICES if k in ss}}


def take(saved) -> bool:
    """Put what was kept back in place. Anything that is not as expected is left out."""
    ss = st.session_state
    if not isinstance(saved, dict) or saved.get("v") != 1:
        return False
    keys, choices = saved.get("keys") or {}, saved.get("choices") or {}
    for k, v in keys.items():
        if k in engines.ENDPOINTS and isinstance(v, str) and 0 < len(v) < 500:
            ss.api_keys.setdefault(k, v)
    for k in state.SETTINGS:
        if type(choices.get(k)) is type(state.SETTINGS[k]):
            ss[k] = choices[k]
    if choices.get("pace") in pace.MODES:
        ss["pace"] = choices["pace"]
    if isinstance(choices.get("custom_url"), str) and choices["custom_url"].startswith(("http://", "https://")):
        ss["custom_url"] = choices["custom_url"]
    if choices.get("engine") in engines.ENDPOINTS and isinstance(choices.get("model"), str):
        ss["engine"], ss["model"] = choices["engine"], choices["model"][:200]
    return True


async def restore() -> None:
    """Once for each visit."""
    ss = st.session_state
    if "remembering" in ss:
        return
    ss["remembering"], ss["kept_as"] = False, ""
    if not bonsai.available():
        return
    try:
        text = await bonsai.request("remember", op="read", wait=8)
        if text and take(json.loads(text)):
            ss["remembering"], ss["kept_as"] = True, json.dumps(pack(), sort_keys=True)
    except (bonsai.BonsaiError, ValueError, TypeError):
        pass            # private windows may refuse storage: the person enters the key again


async def keep() -> None:
    """Save again if something changed."""
    ss = st.session_state
    if not ss.get("remembering"):
        return
    now = json.dumps(pack(), sort_keys=True)
    if now != ss.get("kept_as"):
        await bonsai.request("remember", op="save", text=now)
        ss["kept_as"] = now


async def forget() -> None:
    st.session_state["remembering"], st.session_state["kept_as"] = False, ""
    if bonsai.available():
        await bonsai.request("remember", op="clear")
