"""Open medicine: which medicines have generics, and what the FDA Orange Book lists about their US patents.

Facts come from corpus/medicines.json.gz, built by scripts/corpus.py. They describe the United States only, and a
listing is not legal advice. Most biological medicines are not in the Orange Book.
"""
from __future__ import annotations

import gzip
import json

from . import net, rag

WHO_LIST = "https://list.essentialmeds.org/"
_data: dict | None = None


async def load(base: str = "") -> dict:
    global _data
    if _data is None:
        raw = await net.get_bytes(f"{base or rag.BASE}/medicines.json.gz")
        _data = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
    return _data


def lookup(data: dict, name: str, limit: int = 12) -> list[tuple[str, dict]]:
    """Ingredients, single before combined, whose words start with the words asked for; brand names count too."""
    ask = name.lower().split()
    if not ask:
        return []
    out = []
    for ing, e in data.items():
        words = ing.replace(";", " ").split()
        brand = any(b.lower().startswith(name.lower().strip()) for b in e["brands"])
        if brand or all(any(w.startswith(a) for w in words) for a in ask):
            out.append((ing.count(";"), not words[0].startswith(ask[0]), -e["generics"], ing, e))
    return [(i, e) for *_, i, e in sorted(out, key=lambda x: x[:4])[:limit]]


def status(e: dict) -> tuple[str, str]:
    """(short label, sentence)."""
    g = f"{e['generics']} approved generic application{'s' if e['generics'] != 1 else ''}"
    if e["clear"] and e["generics"]:
        extra = f" Some versions still have listed patents or exclusivity, the last until {e['until']}." if e["until"] else ""
        return "Generic available", f"{g}. {e['clear']} of {e['products']} marketed products have no unexpired US patent or exclusivity listed.{extra}"
    if e["clear"]:
        return "No listed patent, no generic", f"No approved generic is marketed, although {e['clear']} of {e['products']} products have no unexpired US patent or exclusivity listed."
    if e["generics"]:
        return "Generic available, patents listed", f"{g}, but every marketed product has a listed US patent or exclusivity, the last until {e['until']}."
    return "Patent protected (US)", f"No approved generic. Listed US patents or exclusivity run until {e['until']}."
