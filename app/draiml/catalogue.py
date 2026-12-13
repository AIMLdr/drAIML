"""Model and dataset catalogue: curated core (verified at build time) + live Hub data, all licence-gated.

Results are cached in module globals, which persist across Streamlit reruns inside the stlite worker.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
from pathlib import Path

from . import net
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
    return [r for r in rows if all(w in f"{r['id']} {r['task']}".lower() for w in ask) and (not task or r["task"] == task) and (r["named"] or not named)]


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


async def hub_search(kind: str, query: str = "", tag: str = "medical", limit: int = 60) -> list[dict]:
    """Live Hub search for open medical models/datasets. Closed or gated results are dropped."""
    key = f"search:{kind}:{tag}:{query}:{limit}"
    cached = _get(key)
    if cached is not None:
        return cached
    params = {"sort": "downloads", "limit": str(limit), "full": "false"}
    if tag:
        params["filter"] = tag
    if query:
        params["search"] = query
    url = f"{HUB}/{'models' if kind == 'model' else 'datasets'}?{urllib.parse.urlencode(params)}"
    url += "&expand[]=cardData&expand[]=tags&expand[]=downloads&expand[]=likes&expand[]=gated"
    url += "&expand[]=pipeline_tag" if kind == "model" else ""
    rows = await net.get_json(url)
    out = []
    for r in rows:
        lic = licence_of(r)
        if r.get("gated") or not is_open(lic, kind):
            continue
        if kind == "model" and ("gguf" in (r.get("tags") or []) or UNSUITED.search(r["id"])):
            continue
        out.append({"id": r["id"], "licence": lic, "downloads": r.get("downloads", 0), "likes": r.get("likes", 0),
                    "pipeline": r.get("pipeline_tag")})
    return _put(key, out)


async def dataset_preview(repo: str, n: int = 5) -> dict:
    """First rows via the datasets-server API (public, CORS-enabled)."""
    key = f"preview:{repo}:{n}"
    cached = _get(key)
    if cached is not None:
        return cached
    splits = await net.get_json(f"https://datasets-server.huggingface.co/splits?dataset={urllib.parse.quote(repo)}")
    s = splits["splits"][0]
    q = urllib.parse.urlencode({"dataset": repo, "config": s["config"], "split": s["split"], "offset": 0, "length": n})
    rows = await net.get_json(f"https://datasets-server.huggingface.co/rows?{q}")
    return _put(key, {"config": s["config"], "split": s["split"], "rows": [r["row"] for r in rows.get("rows", [])],
                      "num_rows": rows.get("num_rows_total")})


def ollama_command(gguf: str | None) -> str | None:
    return f"ollama pull hf.co/{gguf}" if gguf else None
