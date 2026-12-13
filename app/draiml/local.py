# SPDX-License-Identifier: MIT
"""Models on the person's own computer: find them, say exactly what is missing, and give Ollama room for the sources."""
from __future__ import annotations

import asyncio
import re
import sys
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from . import engines, net

GUIDE = "https://github.com/AIMLdr/drAIML/blob/main/docs/OLLAMA.md"
ONLINE = "https://pythai-draiml.static.hf.space"
READY, EMPTY, BLOCKED, OFF = "ready", "empty", "blocked", "off"
WAIT = 30                          # the browser may be asking the person for permission meanwhile; a closed port answers at once
BLOCKS_PAGES = ("Ollama", "LM Studio", "")   # the other two allow any page, so something else is on their port


@dataclass
class Server:
    name: str
    url: str
    state: str
    models: list[engines.Model] = field(default_factory=list)


def is_local(url: str) -> bool:
    return urlsplit(url).hostname in ("localhost", "127.0.0.1", "::1")


async def look(name: str, url: str, key: str | None = None) -> Server:
    try:
        models = await asyncio.wait_for(engines.find_models(engines.ENDPOINTS["custom"], key, url), WAIT)
        return Server(name, url, READY if models else EMPTY, models)
    except Exception:  # noqa: BLE001: a page is not told why, so ask in the one way that needs no permission from the server
        answers = name in BLOCKS_PAGES and await net.answers(url.removesuffix("/v1") + "/")
        return Server(name, url, BLOCKED if answers else OFF)


async def find(address: str = "", key: str | None = None) -> list[Server]:
    """The usual servers, and the person's own address if it is another one. The key goes only to that address."""
    mine = address.replace("127.0.0.1", "localhost").rstrip("/")
    places = list(engines.LOCAL_SERVERS)
    if mine and mine not in [u for _, u in places]:
        places.insert(0, ("", address.rstrip("/")))
    return list(await asyncio.gather(*(look(n, u, key if u in (mine, address.rstrip("/")) else None) for n, u in places)))


def system() -> tuple[str, float | None]:
    """(linux | mac | windows | phone | safari | "", memory in GB as far as the browser says)."""
    if not net.IN_BROWSER:
        return {"linux": "linux", "darwin": "mac", "win32": "windows"}.get(sys.platform, ""), None
    from js import navigator  # type: ignore
    return _system(str(navigator.userAgent)), getattr(navigator, "deviceMemory", None)


def _system(agent: str) -> str:
    if re.search(r"Android|iPhone|iPad|Mobile", agent):
        return "phone"
    if "Safari/" in agent and not re.search(r"Chrom|Edg", agent):
        return "safari"
    return next((k for w, k in (("Windows", "windows"), ("Mac OS", "mac"), ("Linux", "linux")) if w in agent), "")


def best(models: list[engines.Model], memory: float | None = None) -> str:
    """The model to start with: on this computer, large enough to write, and likely to fit. Never one that sends the question away."""
    here = [m for m in models if not m.cloud]
    room = memory * .7 if memory and memory < 8 else 10      # browsers say 8 for anything larger
    fit = [m for m in here if (m.gigabytes or 0) <= room] or here[:1]
    return max(fit, key=lambda m: m.billions or 0).id if fit else ""


def allow(origin: str, on: str) -> str:
    """How to let this page use Ollama, on this kind of computer."""
    if on == "mac":
        return f"1. In Terminal, run:\n```\nlaunchctl setenv OLLAMA_ORIGINS \"{origin}\"\n```\n2. Quit Ollama and open it again.\n"
    if on == "windows":
        return ("1. Quit Ollama from the taskbar.\n2. In Settings, search for *environment variables* and choose **Edit environment variables for your account**.\n"
                f"3. Add `OLLAMA_ORIGINS` with this value:\n```\n{origin}\n```\n4. Start Ollama again.\n")
    return (f"1. In a terminal, run `sudo systemctl edit ollama.service`, add these lines and save:\n```\n[Service]\nEnvironment=\"OLLAMA_ORIGINS={origin}\"\n```\n"
            "2. Run `sudo systemctl restart ollama`.\n")


def advice(servers: list[Server], origin: str = "", on: str = "", framed: bool = False) -> str:
    """What to do next when no model was found. Names the one thing that is missing."""
    origin = origin or ONLINE
    state = {s.state: s for s in reversed(servers)}
    again = "\nThen press **Find models on this computer**."
    if s := state.get(EMPTY):
        if s.name != "Ollama":
            return f"**{s.name or s.url} is running, but has no model to chat with.** Load one in it.{again}"
        return f"**Ollama is running, but has no model to chat with.** In a terminal, run this (a 5.2 GB download):\n```\nollama pull qwen3:8b\n```{again} [More models]({GUIDE})"
    if s := state.get(BLOCKED):
        if s.name == "Ollama":
            return f"**Ollama is running, but does not allow this page yet.** You do this once:\n\n{allow(origin, on)}{again}"
        if s.name == "LM Studio":
            return f"**LM Studio is running, but does not allow this page yet.** Turn on CORS in its server settings.{again}"
        return f"**{s.url} answers, but does not allow this page.** Its server must accept requests from `{origin}`.{again}"
    if on == "phone":
        return f"**No model server on this phone.** To use one on your computer, open drAIML there. [How]({GUIDE})"
    if on == "safari" and origin.startswith("https"):
        return f"**Safari does not let a web page reach your own computer.** Use another browser, or run drAIML on your computer. [How]({GUIDE})"
    if framed:      # an ordinary failure here too, so the page cannot tell whether anything is running
        return (f"**Browsers do not let drAIML reach your computer from inside another site.** [Open drAIML in its own tab]({origin}/), choose **This computer** there, "
                f"and allow it if your browser asks. [Full guide]({GUIDE})")
    return ("**No model server answered on this computer.**\n\n"
            "If Ollama is already running, your browser may be blocking this page: allow it to reach devices on your network. Otherwise:\n\n"
            "1. Install [Ollama](https://ollama.com/download) and open it.\n2. In a terminal, run this (a 5.2 GB download):\n```\nollama pull qwen3:8b\n```\n"
            f"{again} [Full guide]({GUIDE})")


def hint(e: net.HTTPError) -> str:
    """What to do about an error from the person's own Ollama."""
    said = e.message()
    if e.status == 402:
        return "Ollama cloud needs credit: see [its plans](https://ollama.com/pricing), or choose a model without “cloud” in its name."
    if e.status in (401, 403):
        return "Run `ollama signin` for a cloud model, or check the key."
    if re.search(r"system memory|out of memory|requires more", said, re.I):
        return "Close other programs, or choose a smaller model."
    if e.status == 404 and (m := re.search(r"model ['\"]([\w./:-]+)['\"]", said)):
        return f"Get it first: `ollama pull {m[1]}`"
    return ""


# ── Ollama's own interface ──
# Its OpenAI-style one cannot say how much the model should read, and on most computers Ollama then reads 4,096 tokens and silently drops the rest.
_ollama: dict[str, bool] = {}


async def is_ollama(base: str, key: str | None = None) -> bool:
    root = base.rstrip("/").removesuffix("/v1")
    if root not in _ollama:
        try:
            v = await asyncio.wait_for(net.get_json(root + "/api/version", {"Authorization": f"Bearer {key}"} if key else {}), WAIT)
            _ollama[root] = isinstance(v, dict) and "version" in v
        except net.HTTPError:
            _ollama[root] = False          # another kind of server
        except Exception:  # noqa: BLE001: not reachable now; the question itself will say so
            return False
    return _ollama[root]


def room(messages: list[dict], max_tokens: int, small: bool) -> int:
    """Tokens to read and write. Few steps, because Ollama loads the model again whenever this changes."""
    need = sum(len(m["content"]) for m in messages) / 3 + max_tokens
    return next((n for n in (4096, 8192, 16384, 32768) if n >= need and (small or n > 4096)), 65536)


def payload(model: str, messages: list[dict], max_tokens: int, temperature: float, *, small: bool, cloud: bool) -> dict:
    options = {"num_predict": max_tokens, "temperature": temperature}
    if not cloud:                          # cloud models already read as much as they can
        options["num_ctx"] = room(messages, max_tokens, small)
    return {"model": model, "messages": messages, "stream": True, "options": options}
