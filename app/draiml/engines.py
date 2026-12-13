"""Chat engines. Every engine speaks the OpenAI chat-completions protocol, so one code path serves
Hugging Face Inference Providers, Groq, Together, and any OpenAI-compatible endpoint (Ollama, vLLM,
llama.cpp server, LM Studio, a dedicated HF Inference Endpoint).

Keys and tokens live only in the visitor's browser session. Nothing is stored server-side: there is
no server — drAIML runs in the browser.
"""
from __future__ import annotations

import json
from urllib.parse import urlsplit
from dataclasses import dataclass, field
from typing import AsyncIterator

from . import net

HF_ROUTER = "https://router.huggingface.co/v1"


@dataclass(frozen=True)
class Endpoint:
    key: str
    label: str
    base_url: str
    needs_key: bool = True
    key_label: str = "API key"
    key_help: str = ""
    # open-licence models this provider is known to host (the visitor can type any other id)
    suggested: tuple[str, ...] = field(default_factory=tuple)


ENDPOINTS: dict[str, Endpoint] = {
    "bonsai": Endpoint(
        "bonsai", "Bonsai · in this browser (free, private, no key)", "", False, "",
        "prism-ml's Bonsai-1.7B (1-bit, Apache-2.0) run by browseML's WebAssembly engine on your own computer. "
        "Downloaded once (248 MB) after you accept the drAIML agreement.",
        ("Bonsai-1.7B-Q1_0",)),
    "dmind": Endpoint(
        "dmind", "drAIML.dmind · donated compute (free, not private)", "https://deltaverse.pythai.net/draiml-dmind/v1",
        False, "",
        "⚠️ Not private: your question is sent to drAIML.dmind and then to another visitor's computer, which runs "
        "Bonsai-1.7B on it. Leave out anything that identifies you. Needs at least one donor online.",
        ("Bonsai-1.7B-Q1_0",)),
    "hf": Endpoint(
        "hf", "Hugging Face · Inference Providers", HF_ROUTER, True, "HF token",
        "Sign in with Hugging Face (top bar), or paste a fine-grained token with "
        "'Make calls to Inference Providers'. Calls bill your own HF account."),
    "groq": Endpoint(
        "groq", "Groq", "https://api.groq.com/openai/v1", True, "Groq API key",
        "console.groq.com/keys",
        ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3-32b")),
    "together": Endpoint(
        "together", "Together AI", "https://api.together.xyz/v1", True, "Together API key",
        "api.together.ai",
        ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "deepseek-ai/DeepSeek-V3.1",
         "Qwen/Qwen3-235B-A22B-Instruct-2507-tput", "zai-org/GLM-4.5-Air-FP8")),
    "custom": Endpoint(
        "custom", "Your endpoint (Ollama · vLLM · llama.cpp · HF Endpoint)", "http://localhost:11434/v1",
        False, "API key (optional)",
        "Any OpenAI-compatible /v1 URL. For Ollama on this computer run it with "
        "OLLAMA_ORIGINS=https://pythai-draiml.static.hf.space so the browser may call it."),
}


def _headers(key: str | None) -> dict:
    return {"Authorization": f"Bearer {key}"} if key else {}


def split_think(text: str) -> tuple[str, str]:
    """Separate <think>…</think> reasoning (HuatuoGPT-o1, II-Medical, Qwen3 on Ollama) from the answer."""
    if "<think>" in text and "</think>" in text:
        pre, rest = text.split("<think>", 1)
        think, post = rest.split("</think>", 1)
        return think.strip(), (pre + post).strip()
    if text.lstrip().startswith("<think>"):  # still thinking
        return text.split("<think>", 1)[1], ""
    return "", text


async def stream_chat(endpoint: Endpoint, model: str, messages: list[dict], *, key: str | None = None,
                      base_url: str | None = None, max_tokens: int = 1500,
                      temperature: float = 0.3) -> AsyncIterator[tuple[str, str]]:
    """Yield ("reasoning" | "content", delta) pairs as the model streams (and ("receipt", verdict) from Bonsai)."""
    if endpoint.key == "bonsai":
        from . import bonsai
        msgs = [dict(m) for m in messages]
        if msgs and msgs[-1]["role"] == "user":  # Qwen3's switch: a 1.7B model reading on a CPU has no time to think
            msgs[-1]["content"] += " /no_think"
        async for kind, d in bonsai.stream(msgs, max_tokens=min(max_tokens, 600), temperature=temperature):
            yield kind, d
        return
    if endpoint.key == "dmind":  # donors run Bonsai-1.7B: no thinking, short answers
        messages = [dict(m) for m in messages]
        if messages and messages[-1]["role"] == "user":
            messages[-1]["content"] += " /no_think"
        max_tokens = min(max_tokens, 600)
    url = (base_url or endpoint.base_url).rstrip("/") + "/chat/completions"
    payload = {"model": model, "messages": messages, "stream": True,
               "max_tokens": max_tokens, "temperature": temperature}
    async for data in net.post_sse(url, payload, _headers(key)):
        if data == "[DONE]":
            break
        try:
            ev = json.loads(data)
        except json.JSONDecodeError:
            continue
        if ev.get("error"):
            raise net.HTTPError(500, json.dumps(ev["error"]), url)
        for ch in ev.get("choices") or []:
            d = ch.get("delta") or {}
            r = d.get("reasoning_content") or d.get("reasoning")
            if r:
                yield "reasoning", r
            if d.get("content"):
                yield "content", d["content"]


async def complete(endpoint: Endpoint, model: str, messages: list[dict], **kw) -> tuple[str, str]:
    """Non-streaming convenience: returns (reasoning, answer)."""
    reasoning, content = [], []
    async for kind, delta in stream_chat(endpoint, model, messages, **kw):
        if kind != "receipt":
            (reasoning if kind == "reasoning" else content).append(delta)
    think, answer = split_think("".join(content))
    return ("".join(reasoning) + think).strip(), answer


async def list_endpoint_models(endpoint: Endpoint, key: str | None = None,
                               base_url: str | None = None) -> list[str]:
    url = (base_url or endpoint.base_url).rstrip("/") + "/models"
    j = await net.get_json(url, _headers(key))
    return sorted(m.get("id") for m in (j.get("data") or j.get("models") or []) if m.get("id"))


def where(engine: str, model: str = "", base_url: str = "") -> tuple[str, str]:
    """(place, sentence): where a question goes when this engine answers it."""
    if engine == "bonsai":
        return "this computer", "Runs in this browser. Your question is not sent anywhere."
    if engine == "dmind":
        return "another visitor", "Your question is sent to another visitor's computer. Leave out anything that identifies you."
    if engine == "custom":
        local = urlsplit(base_url).hostname in ("localhost", "127.0.0.1", "::1")
        if local and not model.split(":")[-1].endswith("cloud"):  # Ollama's ":cloud" models run on ollama.com
            return "your endpoint", "Sent only to your own computer."
        return "remote", "Sent over the network to ollama.com." if local else "Sent over the network to the address you entered."
    return "remote", f"Your question is sent to {ENDPOINTS[engine].label}."
