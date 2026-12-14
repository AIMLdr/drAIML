"""Model and dataset catalogue: curated core (verified at build time) + live Hub data, all licence-gated.

Results are cached in module globals, which persist across Streamlit reruns inside the stlite worker.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
from pathlib import Path

from . import hub, net
from .licences import is_open, licence_of

DATA = Path(__file__).resolve().parents[1] / "data" / "catalogue.json"
HUB = "https://huggingface.co/api"
ROUTER_MODELS = "https://router.huggingface.co/v1/models"
TTL = 6 * 3600

# open-licence models that are still the wrong tool for a medical consultation
UNSUITED = re.compile(r"coder|code-|ui-tars|magnum|dolphin|venice|safeguard|abliterat|uncensor|roleplay|rp-|guard-",
                      re.I)

_cache: dict[str, tuple[float, object]] = {}


def _get(key):
    v = _cache.get(key)
    return v[1] if v and time.time() - v[0] < TTL else None


def _put(key, val):
    _cache[key] = (time.time(), val)
    return val


async def directory() -> dict:
    """Every open medical repository found on the Hub (scripts/build_directory.py). About 0.5 MB, fetched on request."""
    import gzip
    from . import rag
    d = _get("directory")
    if d is None:
        raw = await net.get_bytes(f"{rag.BASE.rsplit('/', 1)[0] if '/' in rag.BASE else '.'}/directory/directory.json.gz")
        d = _put("directory", json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw))
    return d


def find(d: dict, kind: str, words: str = "", task: str = "", named: bool = True) -> list[dict]:
    ask = words.lower().split()
    rows = (dict(zip(d["fields"], r)) for r in d[kind])
    return [r for r in rows if all(w in f"{r['id']} {r['task']} {r.get('tags', '')}".lower() for w in ask) and (not task or r["task"] == task) and (r["named"] or not named)]


def curated() -> dict:
    c = _get("curated")
    return c if c is not None else _put("curated", json.loads(DATA.read_text()))


def curated_models(role: str | None = None) -> list[dict]:
    return [m for m in curated()["models"] if role is None or m["role"] == role]


def curated_datasets() -> list[dict]:
    return curated()["datasets"]


async def _model_licence_ok(mid: str) -> tuple[bool, str | None]:
    """Own licence + first-level base models (the build script walks the full chain)."""
    j = await net.get_json(f"{HUB}/models/{mid}?expand[]=cardData&expand[]=tags")
    lic = licence_of(j)
    if not is_open(lic, "model"):
        return False, lic
    bases = (j.get("cardData") or {}).get("base_model") or []
    bases = [bases] if isinstance(bases, str) else bases
    for b in bases[:3]:
        if b == mid:
            continue
        bj = await net.get_json(f"{HUB}/models/{b}?expand[]=cardData&expand[]=tags")
        if not is_open(licence_of(bj), "model"):
            return False, f"base {b}: {licence_of(bj)}"
    return True, lic


async def hosted_engines() -> list[dict]:
    """Chat models live on HF Inference Providers right now that pass the licence and suitability gates."""
    cached = _get("hosted")
    if cached is not None:
        return cached
    cat = curated()
    known_open, known_closed = cat.get("router_open", {}), cat.get("router_closed", {})
    try:
        live = (await net.get_json(ROUTER_MODELS))["data"]
    except Exception:
        live = [{"id": k, "providers": [{"provider": p, "status": "live"} for p in v["providers"]]}
                for k, v in known_open.items()]
    unknown = [m["id"] for m in live if m["id"] not in known_open and m["id"] not in known_closed]
    verdicts = dict(zip(unknown, await net.gather_limited([_model_licence_ok(i) for i in unknown]))) if unknown else {}
    notes = {m["id"]: m.get("note", "") for m in cat["models"]}
    out = []
    for m in live:
        mid = m["id"]
        if mid in known_closed:
            continue
        if mid in known_open:
            lic = known_open[mid]["licence"]
        else:
            v = verdicts.get(mid)
            if not isinstance(v, tuple) or not v[0]:
                continue
            lic = v[1]
        if UNSUITED.search(mid):
            continue
        provs = [p for p in m.get("providers", []) if p.get("status", "live") == "live"]
        price = min((p["pricing"]["input"] + p["pricing"]["output"] for p in provs if p.get("pricing")), default=None)
        out.append({"id": mid, "licence": lic, "providers": [p["provider"] for p in provs],
                    "vision": "image" in (m.get("architecture") or {}).get("input_modalities", []),
                    "ctx": max((p.get("context_length") or 0 for p in provs), default=0),
                    "price_per_m": price, "note": notes.get(mid, ""), "curated": mid in notes})
    out.sort(key=lambda e: (not e["curated"], e["id"].lower()))
    return _put("hosted", out)


async def datasets(refresh: bool = False) -> hub.Listing:
    """Every open medical dataset, up to date with the Hub. Asked again after six hours, or on request."""
    now = None if refresh else _get("listing")
    if now is None:
        now = hub.Listing(await directory())
        await now.refresh()
        if now.missed < len(hub.QUERIES):       # with no answer at all, the next visit asks again
            _put("listing", now)
    return now


def ollama_command(gguf: str | None) -> str | None:
    return f"ollama pull hf.co/{gguf}" if gguf else None
