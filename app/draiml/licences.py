"""Licence gate: "open source or go away".

Models must carry an OSI-approved licence. Datasets may carry an OSI licence or an open-data licence
(CC-BY-x, CC0, ODC-By, PDDL). Everything else — `other`, `unknown`, NC/ND/SA variants with NC,
Llama/Gemma/RAIL community terms, or no licence at all — is rejected and never shown.
"""
from __future__ import annotations

OSI = {
    "mit", "apache-2.0", "bsd", "bsd-2-clause", "bsd-3-clause", "bsd-3-clause-clear", "isc", "0bsd",
    "mpl-2.0", "gpl", "gpl-2.0", "gpl-3.0", "lgpl", "lgpl-2.1", "lgpl-3.0", "lgpl-lr", "agpl-3.0",
    "epl-1.0", "epl-2.0", "ecl-2.0", "afl-3.0", "artistic-2.0", "bsl-1.0", "osl-3.0", "ms-pl",
    "zlib", "unlicense", "postgresql", "eupl-1.1", "eupl-1.2", "cdla-permissive-2.0",
}
OPEN_DATA = {
    "cc-by-2.0", "cc-by-2.5", "cc-by-3.0", "cc-by-4.0", "cc-by-sa-3.0", "cc-by-sa-4.0",
    "cc0-1.0", "odc-by", "pddl", "cdla-permissive-1.0", "cdla-permissive-2.0", "cdla-sharing-1.0",
    "odbl",
}


def normalise(lic) -> str | None:
    """Return a lower-case SPDX-ish id from a card value, a list, or `license:x` tags."""
    if lic is None:
        return None
    if isinstance(lic, (list, tuple)):
        vals = [normalise(x) for x in lic]
        vals = [v for v in vals if v]
        if len(vals) != 1:  # several licences on one repo: only accept if all are acceptable
            return "|".join(sorted(vals)) if vals else None
        return vals[0]
    s = str(lic).strip().lower()
    if s.startswith("license:"):
        s = s[len("license:"):]
    return s or None


def _ok(lic: str | None, allowed: set[str]) -> bool:
    if not lic:
        return False
    return all(part in allowed for part in lic.split("|"))


def licence_of(info) -> str | None:
    """Pull the licence from a huggingface_hub ModelInfo/DatasetInfo or a raw /api JSON dict."""
    if isinstance(info, dict):
        card = info.get("cardData") or {}
        tags = info.get("tags") or []
    else:
        cd = getattr(info, "card_data", None) or getattr(info, "cardData", None)
        card = cd.to_dict() if hasattr(cd, "to_dict") else (cd or {})
        tags = getattr(info, "tags", None) or []
    lic = normalise(card.get("license"))
    if not lic:
        lic = normalise([t for t in tags if str(t).startswith("license:")])
    return lic


def is_open_model(info) -> tuple[bool, str | None]:
    lic = licence_of(info)
    return _ok(lic, OSI), lic


def is_open_dataset(info) -> tuple[bool, str | None]:
    lic = licence_of(info)
    return _ok(lic, OSI | OPEN_DATA), lic


def is_open(lic: str | None, kind: str) -> bool:
    lic = normalise(lic)
    return _ok(lic, OSI if kind == "model" else OSI | OPEN_DATA)
