"""Anthropic's Messages API, called from the page with the person's own key.

It differs from the OpenAI protocol in the address, the headers, where the instructions go, and the events that come back. The official SDK
is not used: this runs in Pyodide, where requests go through the browser's fetch (net.py).
Read 2026-12-13: platform.claude.com/docs/en/build-with-claude/streaming, .../refusals-and-fallback, .../api/versioning.
"""
from __future__ import annotations

import re

BASE = "https://api.anthropic.com/v1"
VERSION = "2026-10-21"                      # this version refuses temperature, top_p and top_k on every model
# These models can decline a question by mistake. The API then asks the model Anthropic recommends instead, in the same request.
_FALLBACK = re.compile(r"^claude-(fable-5|mythos-5|opus-5|sonnet-5-5)")
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# Models that think before they write, and take an effort setting. Older ones refuse the setting.
_EFFORT = re.compile(r"^claude-(fable|mythos|opus|sonnet|haiku)-(5|4-[678])(-|$)")
THINKING_ROOM = 4000                        # thinking counts towards max_tokens, so it gets room of its own


def headers(key: str | None, model: str = "") -> dict:
    """The browser one is Anthropic's switch for calls made straight from a web page, where the key belongs to the person using it."""
    out = {"x-api-key": key or "", "anthropic-version": VERSION, "anthropic-dangerous-direct-browser-access": "true"}
    return out | ({"anthropic-beta": FALLBACK_BETA} if _FALLBACK.match(model) else {})


def payload(model: str, messages: list[dict], max_tokens: int) -> dict:
    talk = [{"role": m["role"], "content": m["content"]} for m in messages if m["role"] != "system"]
    while talk and talk[0]["role"] != "user":       # a shortened history can start in the middle
        talk.pop(0)
    out = {"model": model, "max_tokens": max_tokens, "messages": talk, "stream": True}
    if system := "\n\n".join(m["content"] for m in messages if m["role"] == "system"):
        out["system"] = system
    if _EFFORT.match(model):
        out |= {"max_tokens": max_tokens + THINKING_ROOM, "output_config": {"effort": "low"}}
    if _FALLBACK.match(model):
        out["fallbacks"] = "default"
    return out


class Reader:
    """Turns the events of one reply into the pieces the rest of drAIML knows."""

    def __init__(self, model: str) -> None:
        self.asked, self.end = model, ""

    def _other(self, model: str) -> list[tuple[str, str]]:
        """A different model answered: say so beside the answer."""
        return [("receipt", f"{self.asked} declined this question, so {model} answered it.")] if model and not re.fullmatch(re.escape(self.asked) + r"(-\d{8})?", model) else []

    def read(self, ev: dict) -> list[tuple[str, str]]:
        kind = ev.get("type")
        if kind == "message_start":
            return self._other((ev.get("message") or {}).get("model") or "")
        if kind == "content_block_start" and (ev.get("content_block") or {}).get("type") == "fallback":
            return self._other((ev["content_block"].get("to") or {}).get("model") or "")
        if kind == "content_block_delta":
            d = ev.get("delta") or {}
            if d.get("type") == "text_delta" and d.get("text"):
                return [("content", d["text"])]
            if d.get("type") == "thinking_delta":       # its text is left out, but it says that the model is thinking
                return [("reasoning", d.get("thinking") or "")]
        if kind == "message_delta":
            self.end = (ev.get("delta") or {}).get("stop_reason") or self.end
        return []                                        # pings, signatures, and events added later
