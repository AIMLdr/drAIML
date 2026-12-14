"""Async HTTP that runs in the browser (stlite/Pyodide, via fetch) and in CPython (tests, scripts).

Only what drAIML needs: JSON GET/POST, raw bytes GET, and Server-Sent-Events streaming for
OpenAI-compatible chat completions.
"""
from __future__ import annotations

import asyncio
import codecs
import contextlib
import json
import sys
from typing import Any, AsyncIterator

IN_BROWSER = sys.platform == "emscripten"


class HTTPError(Exception):
    def __init__(self, status: int, body: str, url: str, after: str | None = None):
        self.status, self.body, self.url = status, body, url
        self.after = float(after) if after and after.replace(".", "", 1).isdigit() else None      # Retry-After, in seconds
        super().__init__(f"HTTP {status} from {url}: {body[:300]}")

    def message(self) -> str:
        try:
            j = json.loads(self.body)
            err = j.get("error", j)
            if isinstance(err, dict):
                err = err.get("message") or err.get("detail") or json.dumps(err)      # Mistral says "detail"
            return f"HTTP {self.status}: {err}"
        except Exception:
            return f"HTTP {self.status}: {self.body[:300]}"


if IN_BROWSER:
    from pyodide.http import pyfetch  # type: ignore

    async def _fetch(url, method="GET", headers=None, body=None):
        kw: dict[str, Any] = {"method": method, "headers": headers or {}}
        if body is not None:
            kw["body"] = body
        if "?" in url:          # the address holds the words someone searched for: the browser is told not to keep it
            kw["cache"] = "no-store"
        resp = await pyfetch(url, **kw)
        if not resp.ok:
            raise HTTPError(resp.status, await resp.string(), url, resp.js_response.headers.get("retry-after"))
        return resp

    async def get_bytes(url: str, headers: dict | None = None) -> bytes:
        return await (await _fetch(url, headers=headers)).bytes()

    async def get_json(url: str, headers: dict | None = None) -> Any:
        return json.loads(await (await _fetch(url, headers=headers)).string())

    async def get_page(url: str) -> tuple[Any, str]:
        """One page of a list, and its Link header, which says where the next page is."""
        r = await _fetch(url)
        return json.loads(await r.string()), r.js_response.headers.get("link") or ""

    async def post_json(url: str, payload: dict, headers: dict | None = None) -> Any:
        h = {"Content-Type": "application/json", **(headers or {})}
        return json.loads(await (await _fetch(url, "POST", h, json.dumps(payload))).string())

    async def answers(url: str) -> bool:
        """Is anything there, even if it does not let this page read it?"""
        try:
            await asyncio.wait_for(pyfetch(url, mode="no-cors"), 6)
            return True
        except Exception:
            return False

    async def post_lines(url: str, payload: dict, headers: dict | None = None) -> AsyncIterator[str]:
        """Yield the lines of a response as they arrive. Leaving early ends the request, so the model stops working."""
        h = {"Content-Type": "application/json", **(headers or {})}
        resp = await _fetch(url, "POST", h, json.dumps(payload))
        reader = resp.js_response.body.getReader()
        text, buf = codecs.getincrementaldecoder("utf-8")("replace"), ""     # a chunk can end in the middle of a letter
        try:
            while not (chunk := await reader.read()).done:
                buf += text.decode(bytes(chunk.value.to_py()))
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    if line.strip():
                        yield line.strip()
            if buf.strip():
                yield buf.strip()
        finally:
            reader.cancel()

else:
    import urllib.error
    import urllib.request

    def _open(url, method="GET", headers=None, body=None, timeout=120):
        req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
        req.add_header("User-Agent", "drAIML/3.0")
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            raise HTTPError(e.code, e.read().decode("utf-8", "replace"), url, e.headers.get("Retry-After")) from None

    async def get_bytes(url: str, headers: dict | None = None) -> bytes:
        return await asyncio.to_thread(lambda: _open(url, headers=headers).read())

    async def get_json(url: str, headers: dict | None = None) -> Any:
        return json.loads(await get_bytes(url, headers))

    async def get_page(url: str) -> tuple[Any, str]:
        def go():
            with _open(url) as r:
                return json.loads(r.read()), r.headers.get("Link", "")
        return await asyncio.to_thread(go)

    async def post_json(url: str, payload: dict, headers: dict | None = None) -> Any:
        h = {"Content-Type": "application/json", **(headers or {})}
        raw = await asyncio.to_thread(lambda: _open(url, "POST", h, json.dumps(payload).encode()).read())
        return json.loads(raw)

    async def answers(url: str) -> bool:
        try:
            await asyncio.to_thread(lambda: _open(url, timeout=6).close())
            return True
        except HTTPError:
            return True
        except Exception:
            return False

    async def post_lines(url: str, payload: dict, headers: dict | None = None) -> AsyncIterator[str]:
        h = {"Content-Type": "application/json", **(headers or {})}
        resp = await asyncio.to_thread(lambda: _open(url, "POST", h, json.dumps(payload).encode(), timeout=600))
        with resp:
            while line := await asyncio.to_thread(resp.readline):
                if line.strip():
                    yield line.decode("utf-8", "replace").strip()


async def post_sse(url: str, payload: dict, headers: dict | None = None) -> AsyncIterator[str]:
    """Yield the `data:` payloads of an SSE response as they arrive."""
    async with contextlib.aclosing(post_lines(url, payload, {"Accept": "text/event-stream", **(headers or {})})) as lines:
        async for line in lines:
            if line.startswith("data:"):
                yield line[5:].strip()


async def gather_limited(coros, limit: int = 8):
    sem = asyncio.Semaphore(limit)

    async def run(c):
        async with sem:
            try:
                return await c
            except Exception as e:  # one failed lookup must not sink the batch
                return e

    return await asyncio.gather(*(run(c) for c in coros))
