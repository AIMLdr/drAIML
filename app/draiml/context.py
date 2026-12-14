"""clientside.context: a consultation that leaves this browser as a file, and can come back.

drAIML keeps a conversation in this tab's memory and nowhere else. When someone is finished, they can save it as a file on their own device,
remove everything from the browser, and reopen the file another day. Nothing here uses the network.

A passphrase is optional. With one, the file is encrypted by the browser itself (PBKDF2-SHA256, then AES-256-GCM), and nobody can recover it without
the passphrase. Keys, tokens, wallet addresses and the names of accounts are never written: only the fields in KEEP are.
"""
from __future__ import annotations

import base64
import json
import os
import re
import time

from .net import IN_BROWSER

FORMAT = "draiml.clientside.context/1"
NAME = "clientside.context"
ROUNDS = 600_000
MOST = 8_000_000        # bytes
MODES = ("general", "physiotherapy", "psychotherapy", "causes")

TEXT, NUMBER, FLAG, WORDS = str, (int, float), bool, [str]
HIT = {"rank": int, "text": TEXT, "title": TEXT, "url": TEXT, "cite": TEXT, "ref": TEXT, "licence": TEXT, "grade": TEXT, "date": TEXT, "section": TEXT, "source": TEXT}
WHY = {"text": TEXT, "why": TEXT}
MOVE = {"name": TEXT, "text": TEXT, "url": TEXT, "cite": TEXT, "ref": TEXT, "source": TEXT}
CAUSE = {"name": TEXT, "url": TEXT, "quotes": WORDS, "said": WORDS, "voices": WORDS, "doubts": WORDS, "urgent": FLAG, "danger": FLAG}
SAID = {"content": TEXT, "notice": TEXT, "hits": [HIT], "model": TEXT}
# what each kind of response needs to be drawn again
KEEP = {
    "user": {"content": TEXT},
    "answer": {**SAID, "receipt": TEXT, "removed": [WHY], "claims": NUMBER, "supported": NUMBER, "grade": TEXT, "quoted": FLAG},
    "evidence": SAID, "gap": SAID,
    "firstaid": {"content": TEXT, "notice": TEXT, "cards": WORDS},
    "emergency": {"content": TEXT, "cards": WORDS, "raised": WORDS},
    "causes": {**SAID, "voices": WORDS, "asks": WORDS, "errors": WORDS, "left": [WHY], "raise": WORDS, "causes": [CAUSE]},
}
EMPTY = {str: "", (int, float): 0, int: 0, bool: False}


class BadFile(ValueError):
    """Said to the person as it is."""


def _fit(value, shape):
    """The value in this shape: what is missing is empty, what is not asked for is left out, and what is wrong is refused."""
    if isinstance(shape, dict):
        if not isinstance(value, dict):
            raise BadFile("The file is damaged.")
        out = {k: _fit(value.get(k), s) for k, s in shape.items()}
        if out.get("url") and not re.fullmatch(r"https?://[^\s()<>\"'\\]+", out["url"]):      # it becomes a link
            out["url"] = ""
        return out
    if isinstance(shape, list):
        if value is None:
            return []
        if not isinstance(value, (list, tuple)) or len(value) > 500:
            raise BadFile("The file is damaged.")
        return [_fit(x, shape[0]) for x in value]
    if value is None:
        return EMPTY[shape]
    if not isinstance(value, shape) or (shape is not bool and isinstance(value, bool)):
        raise BadFile("The file is damaged.")
    return value.replace("![", "[") if isinstance(value, str) else value         # no pictures: loading one would tell its owner


def _fields(m: dict) -> dict:
    if not isinstance(m, dict) or m.get("role") not in ("user", "assistant"):
        raise BadFile("The file is damaged.")
    kind = "user" if m["role"] == "user" else m.get("kind")
    if kind not in KEEP:
        raise BadFile("The file holds something this version of drAIML does not know.")
    out = {"role": m["role"], **({} if kind == "user" else {"kind": kind}), **_fit(m, KEEP[kind])}
    if m.get("moves"):
        out["moves"] = _fit(m["moves"], {"areas": WORDS, "hurt": FLAG, "moves": [MOVE]})
    return out


def pack(history: list[dict], mode: str = "general", audience: str = "patient", version: str = "") -> bytes:
    """The conversation as a file anyone can read."""
    return json.dumps({"format": FORMAT, "drAIML": version, "saved": time.strftime("%Y-%m-%d %H:%M"), "mode": mode, "audience": audience,
                       "history": [_fields(m) for m in history]}, ensure_ascii=False, indent=1).encode()


def _read(data: bytes) -> dict:
    if len(data) > MOST:
        raise BadFile("The file is too large to be a saved conversation.")
    try:
        d = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        raise BadFile("This is not a file saved by drAIML.") from None
    if not isinstance(d, dict) or d.get("format") != FORMAT:
        raise BadFile("This is not a file saved by drAIML.")
    return d


def locked(data: bytes) -> bool:
    return bool(_read(data).get("locked"))


def unpack(data: bytes, cards=()) -> dict:
    """{history, mode, audience, saved}. The file may have been changed by anyone, so nothing in it is taken on trust. cards: the first aid cards there are."""
    d = _read(data)
    if d.get("locked"):
        raise BadFile("This file needs its passphrase.")
    rows = d.get("history")
    if not isinstance(rows, list) or not rows or len(rows) > 1000:
        raise BadFile("The file holds no conversation.")
    history = [_fields(m) for m in rows]
    for m in history:
        if "cards" in m:
            m["cards"] = [c for c in m["cards"] if c in cards]
            if m["kind"] == "firstaid" and not m["cards"]:        # the card has gone since: its text is still in the file
                m.update(_fit({"content": m["content"], "notice": m["notice"]}, KEEP["evidence"]), kind="evidence")
                del m["cards"]
        m["reopened"] = True
        m["id"] = os.urandom(4).hex()
    return {"history": history, "mode": d["mode"] if d.get("mode") in MODES else "general", "audience": "clinician" if d.get("audience") == "clinician" else "patient",
            "saved": re.sub(r"[^\d :-]", "", str(d.get("saved", "")))[:16]}


# ── the passphrase: the browser's own encryption ──
def can_lock() -> bool:
    if not IN_BROWSER:
        return False
    import js  # type: ignore
    return bool(getattr(js.crypto, "subtle", None))


async def _key(passphrase: str, salt: bytes, rounds: int, use: str):
    import js  # type: ignore
    from pyodide.ffi import to_js  # type: ignore
    obj = lambda d: to_js(d, dict_converter=js.Object.fromEntries)  # noqa: E731
    raw = await js.crypto.subtle.importKey("raw", to_js(passphrase.encode()), "PBKDF2", False, to_js(["deriveKey"]))
    return await js.crypto.subtle.deriveKey(obj({"name": "PBKDF2", "salt": salt, "iterations": rounds, "hash": "SHA-256"}), raw, obj({"name": "AES-GCM", "length": 256}), False, to_js([use])), obj


async def lock(data: bytes, passphrase: str) -> bytes:
    import js  # type: ignore
    from pyodide.ffi import to_js  # type: ignore
    salt, iv = os.urandom(16), os.urandom(12)
    key, obj = await _key(passphrase, salt, ROUNDS, "encrypt")
    sealed = (await js.crypto.subtle.encrypt(obj({"name": "AES-GCM", "iv": iv}), key, to_js(data))).to_bytes()
    b = lambda x: base64.b64encode(x).decode()  # noqa: E731
    return json.dumps({"format": FORMAT, "locked": True, "how": "PBKDF2-SHA256, AES-256-GCM", "rounds": ROUNDS, "salt": b(salt), "iv": b(iv), "data": b(sealed)}, indent=1).encode()


async def unlock(data: bytes, passphrase: str) -> bytes:
    import js  # type: ignore
    from pyodide.ffi import to_js  # type: ignore
    d = _read(data)
    try:
        salt, iv, sealed, rounds = *(base64.b64decode(d[k], validate=True) for k in ("salt", "iv", "data")), int(d["rounds"])
        if not (8 <= len(salt) <= 64 and len(iv) == 12 and 1000 <= rounds <= 5_000_000):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise BadFile("The file is damaged.") from None
    key, obj = await _key(passphrase, salt, rounds, "decrypt")
    try:
        return (await js.crypto.subtle.decrypt(obj({"name": "AES-GCM", "iv": iv}), key, to_js(sealed))).to_bytes()
    except Exception:  # noqa: BLE001 — the browser does not say whether the passphrase or the file is wrong
        raise BadFile("The passphrase is wrong, or the file was changed.") from None
