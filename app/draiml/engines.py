"""Chat engines. Almost every engine speaks the OpenAI chat-completions protocol, so one code path serves
Hugging Face Inference Providers, Groq, Mistral, Together, OpenAI, and any OpenAI-compatible endpoint (Ollama, vLLM,
llama.cpp server, LM Studio, a dedicated HF Inference Endpoint). Anthropic has its own protocol, in claude.py.

Keys and tokens live only in the visitor's browser session. Nothing is stored server-side: there is
no server — drAIML runs in the browser.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
from urllib.parse import urlsplit
from dataclasses import dataclass, field
from typing import AsyncIterator

from . import claude, net, pace

HF_ROUTER = "https://router.huggingface.co/v1"


RELAY = os.environ.get("DRAIML_RELAY", "")      # set by the page when serve.py runs it on this computer
BROWSER, LOCAL, VISITOR, REMOTE = "this computer", "your endpoint", "another visitor", "remote"


@dataclass(frozen=True)
class Endpoint:
    """One way to run a model, and everything the app needs to know about it."""
    key: str
    label: str                    # in the list of ways to run a model
    short: str                    # in a sentence: "Answered by …"
    base_url: str
    needs_key: bool = True
    key_label: str = "API key"
    key_help: str = ""
    suggested: tuple[str, ...] = field(default_factory=tuple)   # open models it is known to host; any other id can be typed
    place: str = REMOTE           # where a question goes
    terse: bool = False           # Bonsai: thinking is switched off, so the emergency check needs only one word back
    lists: bool = True            # it can say which models it has
    new_params: bool = False      # OpenAI's newer models refuse max_tokens and temperature
    closed: bool = False          # its models are closed: nobody outside the company can inspect them


ENDPOINTS: dict[str, Endpoint] = {
    "bonsai": Endpoint(
        "bonsai", "Bonsai, in this browser (free, private, no key)", "Bonsai, on this device", "", False,
        suggested=("Bonsai-1.7B-Q1_0",), place=BROWSER, terse=True, lists=False),
    "custom": Endpoint(
        "custom", "This computer, or your own address (Ollama, llama.cpp, vLLM, LM Studio)", "your own endpoint", "http://localhost:11434/v1",
        False, "API key (optional)", "Any address that speaks the OpenAI protocol and ends in /v1.", place=LOCAL),
    "ollama": Endpoint(
        "ollama", "Ollama cloud", "Ollama cloud", RELAY.rstrip("/") + "/v1" if RELAY else "", True, "Ollama API key", "ollama.com/settings/keys"),
    "hf": Endpoint(
        "hf", "Hugging Face Inference Providers", "Hugging Face", HF_ROUTER, True, "HF token",
        "Sign in with Hugging Face (top bar), or paste a fine-grained token with "
        "'Make calls to Inference Providers'. Calls bill your own HF account.", lists=False),
    "openrouter": Endpoint(
        "openrouter", "OpenRouter", "OpenRouter", "https://openrouter.ai/api/v1", True, "OpenRouter API key", "openrouter.ai/keys",
        ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "deepseek/deepseek-v3.2", "qwen/qwen3-next-80b-a3b-instruct")),
    "groq": Endpoint(
        "groq", "Groq", "Groq", "https://api.groq.com/openai/v1", True, "Groq API key", "console.groq.com/keys",
        ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3-32b")),
    "together": Endpoint(
        "together", "Together AI", "Together AI", "https://api.together.ai/v1", True, "Together API key", "api.together.ai/settings/api-keys",
        ("zai-org/GLM-5.3-Flash", "deepseek-ai/DeepSeek-V4.1-Flash", "thinkingmachines/Inkling-2-Small", "Qwen/Qwen3.5-9B")),
    "mistral": Endpoint(
        "mistral", "Mistral AI", "Mistral AI", "https://api.mistral.ai/v1", True, "Mistral API key", "console.mistral.ai/api-keys",
        ("mistral-small-latest", "mistral-large-latest", "ministral-14b-latest", "ministral-8b-latest")),
    "xai": Endpoint(
        "xai", "Grok, from xAI (closed models)", "xAI", "https://api.x.ai/v1", True, "xAI API key", "console.x.ai",
        ("grok-4.7", "grok-4.3"), new_params=True, closed=True),
    "openai": Endpoint(
        "openai", "OpenAI (closed models)", "OpenAI", "https://api.openai.com/v1", True, "OpenAI API key", "platform.openai.com/api-keys", new_params=True, closed=True),
    "anthropic": Endpoint(
        "anthropic", "Anthropic (Claude, closed models)", "Anthropic", claude.BASE, True, "Anthropic API key", "platform.claude.com/settings/keys",
        ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"), closed=True),
    "dmind": Endpoint(
        "dmind", "drAIML.dmind, donated compute (free, not private)", "donated computers (not private)", "https://deltaverse.pythai.net/draiml-dmind/v1",
        False, suggested=("Bonsai-1.7B-Q1_0",), place=VISITOR, terse=True, lists=False),
}


@dataclass(frozen=True)
class Model:
    """What a service says about one of its models."""
    id: str
    cloud: bool = False           # offered by a local Ollama, but run by ollama.com
    open: bool | None = None      # open weights; None when the service does not say
    billions: float | None = None
    price: float | None = None    # US dollars per million tokens, in and out together
    passed_on: bool = False       # the service sends the question to another company
    gigabytes: float | None = None   # what it takes on the person's own disk, and at least that in memory

    def note(self) -> str:
        return ", ".join(x for x in ("runs on ollama.com" if self.cloud else "", "not open" if self.open is False else "",
                                     "passed to another company" if self.passed_on else "",
                                     f"{self.gigabytes:.1f} GB" if self.gigabytes and not self.cloud else "",
                                     f"${self.price:.2f} per million tokens" if self.price else "free" if self.price == 0 else "") if x)


SMALL_BILLIONS = 4.0              # at or below this a model only chooses quotations
_SIZE = re.compile(r"(?<![a-z0-9.])(\d+(?:\.\d+)?)\s*([bm])(?![a-z0-9])", re.I)


def billions(text: str) -> float | None:
    """Size from a name or a size field: "qwen3:0.6b", "751.63M", "Llama-3.2-3B-Instruct"."""
    m = _SIZE.search(text.replace("_", "-"))
    return None if not m else float(m[1]) / (1000 if m[2].lower() == "m" else 1)


def is_small(engine: str, model: str, known: Model | None = None) -> bool:
    """A small model points at source sentences and never writes. One of unknown size on the person's own address counts as small."""
    if ENDPOINTS[engine].terse:
        return True
    size = (known.billions if known else None) or billions(model)
    return size <= SMALL_BILLIONS if size is not None else ENDPOINTS[engine].place == LOCAL and not (known and known.cloud) and not _cloud(model)


def same(v: str) -> str:
    """One name for a model however it is reached: "groq|openai/gpt-oss-120b" and "custom|gpt-oss:120b-cloud" are the same voice."""
    name = v.partition("|")[2].split("/")[-1].lower()
    return re.sub(r"[^a-z0-9]", "", re.sub(r"[:-]?cloud$|[:-]latest$|-tput$|-fp8$|-fast$|-spot$|:free$|:tee$|^zai-", "", name))


# Together sends these to their maker, under the maker's own data policy (docs.together.ai/docs/serverless/models, read 2026-12-13).
_PASSED_ON = re.compile(r"^Qwen/Qwen[\d.]+-(Plus|Max|Flash)\b", re.I)
# On Mistral these always think, and at full effort unless told otherwise (docs.mistral.ai, Reasoning).
_THINKS = re.compile(r"^(mistral-large(-4.*|-latest)?|zai-glm-5-3.*)$")


def passed_on(engine: str, model: str) -> bool:
    return engine == "together" and bool(_PASSED_ON.match(model))


def parts(content) -> list[tuple[str, str]]:
    """The pieces of a reply. Mistral's models send a list while they think, and plain text after that."""
    if isinstance(content, str):
        return [("content", content)] if content else []
    out = []
    for c in content or []:
        if c.get("type") == "thinking":
            t = c.get("thinking") or ""
            out.append(("reasoning", t if isinstance(t, str) else "".join(x.get("text") or "" for x in t)))
        elif c.get("type") == "text":
            out.append(("content", c.get("text") or ""))
    return [(k, t) for k, t in out if t]


def _cloud(model: str) -> bool:
    return model.split(":")[-1].endswith("cloud")


def _headers(key: str | None, engine: str = "", model: str = "") -> dict:
    if engine == "anthropic":
        return claude.headers(key, model)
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


_stop: asyncio.Event | None = None
_bonsai: asyncio.Lock | None = None


def fresh() -> None:
    """New questions begin: an earlier Stop no longer counts."""
    global _stop, _bonsai
    pace.fresh()
    _stop, _bonsai = asyncio.Event(), asyncio.Lock()


def halt() -> None:
    """The person pressed Stop: no model says another word, or is asked anything more, until the next question."""
    if _stop:
        _stop.set()


def waiting(endpoint: Endpoint) -> bool:
    """It is answering as many questions as it may at once, so this one is next."""
    return _bonsai is not None and _bonsai.locked() if endpoint.key == "bonsai" else endpoint.place == REMOTE and pace.place(endpoint.key).locked()


async def or_stop(work):
    """The result of this work, unless the person stops it."""
    if _stop is None:
        return await work
    a, b = asyncio.ensure_future(work), asyncio.ensure_future(_stop.wait())
    try:
        if not _stop.is_set():
            await asyncio.wait({a, b}, return_when=asyncio.FIRST_COMPLETED)
        if a.done():
            return a.result()
        raise Stopped("you stopped it")
    finally:
        b.cancel()
        if not a.done():
            a.cancel()
            await asyncio.wait({a})


async def stream_chat(endpoint: Endpoint, model: str, messages: list[dict], **kw) -> AsyncIterator[tuple[str, str]]:
    """What the model says, as it says it, until it has finished or the person stops it."""
    paced = endpoint.place == REMOTE
    async with _bonsai if endpoint.key == "bonsai" and _bonsai else pace.place(endpoint.key) if paced else contextlib.nullcontext():
        for tried in range(3):
            if paced:
                tokens = pace.size(messages, kw.get("max_tokens", 1500))
                while (s := pace.wait(endpoint.key, tokens)) > 0:
                    yield "wait", str(int(s) + 1)
                    await or_stop(asyncio.sleep(s))
                pace.note(endpoint.key, tokens)
            begun = False
            try:
                async with contextlib.aclosing(_stream(endpoint, model, messages, **kw)) as said:
                    while True:
                        try:
                            piece = await or_stop(anext(said))
                        except StopAsyncIteration:
                            return
                        begun = True
                        yield piece
            except net.HTTPError as e:
                s = pace.again(e) if paced and not begun and tried < 2 else None
                if s is None:
                    raise
            yield "wait", str(s)
            await or_stop(asyncio.sleep(s))


async def _stream(endpoint: Endpoint, model: str, messages: list[dict], *, key: str | None = None,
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
    own = endpoint.key == "anthropic"
    url = (base_url or endpoint.base_url).rstrip("/") + ("/messages" if own else "/chat/completions")
    payload = {"model": model, "messages": messages, "stream": True}
    payload |= {"max_completion_tokens": max_tokens} if endpoint.new_params else {"max_tokens": max_tokens, "temperature": temperature}
    if endpoint.key == "mistral" and _THINKS.match(model):
        payload["reasoning_effort"] = "low"
    if endpoint.key == "xai" and re.match(r"grok-4\.([3-9]|\d\d)(?!\d)", model) and not model.startswith("grok-4.20"):
        payload["reasoning_effort"] = "low"        # it thinks at full length unless told otherwise
    if own:
        payload = claude.payload(model, messages, max_tokens)
    from . import local
    native = endpoint.place == LOCAL and await local.is_ollama(base_url or endpoint.base_url, key)
    if native:
        size = billions(model)
        url = url.removesuffix("/v1/chat/completions") + "/api/chat"
        payload = local.payload(model, messages, max_tokens, temperature, small=size is not None and size <= SMALL_BILLIONS, cloud=_cloud(model))
    events, whole, wrote = (net.post_lines if native else net.post_sse)(url, payload, _headers(key, endpoint.key, model)), False, False
    reader = claude.Reader(model)
    while True:
        try:    # the first word can take minutes on a person's own computer; a hosted model that is silent this long has stalled
            data = await asyncio.wait_for(anext(events), PATIENCE[endpoint.place])
        except StopAsyncIteration:
            break
        except asyncio.TimeoutError:
            raise Stalled(f"no reply for {PATIENCE[endpoint.place] // 60} minutes") from None
        if data == "[DONE]":
            whole = True
            break
        try:
            ev = json.loads(data)
        except json.JSONDecodeError:
            continue
        if ev.get("error"):
            raise net.HTTPError(500, json.dumps(ev["error"]), url)
        if own:
            for kind, text in reader.read(ev):
                wrote = wrote or kind == "content"
                yield kind, text
            if reader.end == "refusal":       # what it wrote before that is not an answer either
                raise Stalled("its maker's safety filter declined this question")
            if reader.end in ("max_tokens", "model_context_window_exceeded") and not wrote:
                raise Stalled(ALL_THINKING)
            whole = bool(reader.end)
            continue
        if native:
            d = ev.get("message") or {}
            if d.get("thinking"):
                yield "reasoning", d["thinking"]
            if d.get("content"):
                wrote = True
                yield "content", d["content"]
            whole = whole or bool(ev.get("done"))
            if ev.get("done_reason") == "length" and not wrote:
                raise Stalled(ALL_THINKING)
            continue
        for ch in ev.get("choices") or []:
            d = ch.get("delta") or {}
            r = d.get("reasoning_content") or d.get("reasoning")
            if r:
                yield "reasoning", r
            for kind, text in parts(d.get("content")):
                wrote = wrote or kind == "content"
                yield kind, text
            end = ch.get("finish_reason")
            if end == "error":
                raise Stalled("the service reported an error part of the way through")
            if end in ("length", "model_length") and not wrote:
                raise Stalled(ALL_THINKING)
            whole = whole or bool(end)
    if not whole:   # half a sentence about a medicine can say the opposite of the whole one
        raise Stalled("the reply was cut off")


ALL_THINKING = "it used its whole length thinking, before it wrote anything. Allow a longer answer in Admin, under Answers"
PATIENCE = {LOCAL: 600, VISITOR: 300, REMOTE: 120, BROWSER: 600}


class Stalled(Exception):
    """The model stopped before it had finished."""


class Stopped(Stalled):
    """The person stopped it."""


async def complete(endpoint: Endpoint, model: str, messages: list[dict], **kw) -> tuple[str, str]:
    """Non-streaming convenience: returns (reasoning, answer)."""
    reasoning, content = [], []
    async for kind, delta in stream_chat(endpoint, model, messages, **kw):
        if kind not in ("receipt", "wait"):
            (reasoning if kind == "reasoning" else content).append(delta)
    think, answer = split_think("".join(content))
    return ("".join(reasoning) + think).strip(), answer


def _floats(*xs) -> float | None:
    try:
        return round(sum(float(x) for x in xs) * 1e6, 4)
    except (TypeError, ValueError):
        return None


async def find_models(endpoint: Endpoint, key: str | None = None, base_url: str | None = None) -> list[Model]:
    """The chat models a service offers, with what it says about each."""
    base = (base_url or endpoint.base_url).rstrip("/")
    if endpoint.place == LOCAL:
        try:    # Ollama says which of its models really run on ollama.com; the OpenAI list does not
            tags = (await net.get_json(base.removesuffix("/v1") + "/api/tags", _headers(key)))["models"]
            return sorted((Model(m["name"], bool(m.get("remote_host")) or _cloud(m["name"]), None, billions((m.get("details") or {}).get("parameter_size") or ""),
                                 gigabytes=(m.get("size") or 0) / 1e9 or None)
                           for m in tags if "bert" not in (m.get("details") or {}).get("family", "") and not NOT_CHAT.search(m["name"])), key=lambda m: (m.cloud, m.id))
        except (net.HTTPError, KeyError, TypeError, ValueError):
            pass        # another server: it has the OpenAI list
    j = await net.get_json(base + "/models" + ("?limit=1000" if endpoint.key == "anthropic" else ""), _headers(key, endpoint.key))
    out, others = [], set()
    for m in (j if isinstance(j, list) else j.get("data") or j.get("models") or []):
        mid = m.get("id") or m.get("name") or ""
        if not mid or mid.startswith("~") or ":batch" in mid or NOT_CHAT.search(mid) or m.get("type", "chat") not in ("chat", "language", "model", "base", "fine-tuned"):
            continue
        if (m.get("capabilities") or {}).get("completion_chat") is False or m.get("archived") or mid in others:
            continue
        if endpoint.key == "mistral":       # it lists a model once under each of its names
            names = {mid, *(m.get("aliases") or [])}
            others |= names
            mid = next((s for s in endpoint.suggested if s in names), mid)
        if "text" not in (m.get("architecture") or {}).get("output_modalities", ["text"]):
            continue
        p = m.get("pricing") or {}
        price = None
        if endpoint.key == "openrouter":
            price = _floats(p.get("prompt"), p.get("completion"))
        elif endpoint.key == "together" and all(isinstance(p.get(x), (int, float)) for x in ("input", "output")):     # already per million
            price = round(p["input"] + p["output"], 4)
        out.append(Model(mid, open=False if endpoint.closed else m.get("is_open_weight"), billions=billions(mid), price=price,
                         passed_on=passed_on(endpoint.key, mid)))
    if endpoint.key == "anthropic":     # newest first, as it lists them
        return out
    return sorted(out, key=lambda m: (m.open is False, m.id.lower()))


NOT_CHAT = re.compile(r"embed|whisper|tts|speech|audio|image|dall-e|moderation|rerank|guard|realtime|transcribe|davinci|babbage|sora|minilm|bge-", re.I)
LOCAL_SERVERS = (("Ollama", "http://localhost:11434/v1"), ("llama.cpp", "http://localhost:8080/v1"), ("vLLM", "http://localhost:8000/v1"), ("LM Studio", "http://localhost:1234/v1"))


def where(engine: str, model: str = "", base_url: str = "", known: Model | None = None) -> tuple[str, str]:
    """(place, sentence): where a question goes when this engine answers it."""
    ep = ENDPOINTS[engine]
    if ep.place == BROWSER:
        return BROWSER, "Runs in this browser. Your question is not sent anywhere."
    if ep.place == VISITOR:
        return VISITOR, "Your question is sent to another visitor's computer. Leave out anything that identifies you."
    if engine == "custom":
        local = urlsplit(base_url).hostname in ("localhost", "127.0.0.1", "::1")
        if local and (_cloud(model) or (known and known.cloud)):
            return REMOTE, "Your Ollama passes your question to ollama.com. Leave out anything that identifies you."
        if local:
            return LOCAL, "Sent only to your own computer."
        return REMOTE, f"Your question is sent to {urlsplit(base_url).hostname or 'the address you entered'}. Leave out anything that identifies you."
    if passed_on(engine, model):
        return REMOTE, f"{ep.short} passes your question to the company that makes this model. Leave out anything that identifies you."
    return REMOTE, f"Your question is sent to {ep.short}{', through this computer' if engine == 'ollama' else ''}. Leave out anything that identifies you."
