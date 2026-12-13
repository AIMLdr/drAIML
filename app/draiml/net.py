"""Async HTTP that runs in the browser (stlite/Pyodide, via fetch) and in CPython (tests, scripts).

Only what drAIML needs: JSON GET/POST, raw bytes GET, and Server-Sent-Events streaming for
OpenAI-compatible chat completions.
"""
from __future__ import annotations

import asyncio
import json
import sys
from typing import Any, AsyncIterator

IN_BROWSER = sys.platform == "emscripten"


class HTTPError(Exception):
    def __init__(self, status: int, body: str, url: str):
        self.status, self.body, self.url = status, body, url
        super().__init__(f"HTTP {status} from {url}: {body[:300]}")

    def message(self) -> str:
        try:
            j = json.loads(self.body)
            err = j.get("error", j)
            if isinstance(err, dict):
                err = err.get("message") or json.dumps(err)
            return f"HTTP {self.status}: {err}"
        except Exception:
            return f"HTTP {self.status}: {self.body[:300]}"


if IN_BROWSER:
    from pyodide.http import pyfetch  # type: ignore

    async def _fetch(url, method="GET", headers=None, body=None):
        kw: dict[str, Any] = {"method": method, "headers": headers or {}}
        if body is not None:
            kw["body"] = body
        resp = await pyfetch(url, **kw)
        if not resp.ok:
            raise HTTPError(resp.status, await resp.string(), url)
        return resp

    async def get_bytes(url: str, headers: dict | None = None) -> bytes:
        return await (await _fetch(url, headers=headers)).bytes()

    async def get_json(url: str, headers: dict | None = None) -> Any:
        return json.loads(await (await _fetch(url, headers=headers)).string())

    async def post_json(url: str, payload: dict, headers: dict | None = None) -> Any:
        h = {"Content-Type": "application/json", **(headers or {})}
        return json.loads(await (await _fetch(url, "POST", h, json.dumps(payload))).string())

    async def post_sse(url: str, payload: dict, headers: dict | None = None) -> AsyncIterator[str]:
        """Yield the `data:` payloads of an SSE response as they arrive."""
        h = {"Content-Type": "application/json", "Accept": "text/event-stream", **(headers or {})}
        resp = await _fetch(url, "POST", h, json.dumps(payload))
        reader = resp.js_response.body.getReader()
        buf = ""
        while True:
            chunk = await reader.read()
            if chunk.done:
                break
            buf += bytes(chunk.value.to_py()).decode("utf-8", "replace")
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                line = line.strip()
                if line.startswith("data:"):
                    yield line[5:].strip()
        if buf.strip().startswith("data:"):
            yield buf.strip()[5:].strip()

else:
    import urllib.error
    import urllib.request

    def _open(url, method="GET", headers=None, body=None, timeout=120):
        req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
        req.add_header("User-Agent", "drAIML/2.0")
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            raise HTTPError(e.code, e.read().decode("utf-8", "replace"), url) from None

    async def get_bytes(url: str, headers: dict | None = None) -> bytes:
        return await asyncio.to_thread(lambda: _open(url, headers=headers).read())

    async def get_json(url: str, headers: dict | None = None) -> Any:
        return json.loads(await get_bytes(url, headers))

    async def post_json(url: str, payload: dict, headers: dict | None = None) -> Any:
        h = {"Content-Type": "application/json", **(headers or {})}
        raw = await asyncio.to_thread(lambda: _open(url, "POST", h, json.dumps(payload).encode()).read())
        return json.loads(raw)

    async def post_sse(url: str, payload: dict, headers: dict | None = None) -> AsyncIterator[str]:
        h = {"Content-Type": "application/json", "Accept": "text/event-stream", **(headers or {})}
        resp = await asyncio.to_thread(lambda: _open(url, "POST", h, json.dumps(payload).encode()))
        while True:
            line = await asyncio.to_thread(resp.readline)
            if not line:
                break
            line = line.decode("utf-8", "replace").strip()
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
