"""clientside.context: what is written, what is refused, and that nothing about a conversation stays behind."""
import json
from pathlib import Path

import pytest

from draiml import context, firstaid

ROOT = Path(__file__).resolve().parents[1]
HIT = {"rank": 1, "score": 3.2, "text": "Drink less beer.", "source": "NHS website", "licence": "ogl-uk-3.0", "ref": "NHS page gout", "url": "https://www.nhs.uk/conditions/gout/", "title": "Gout",
       "grade": "reference", "date": "2026-12-14", "section": "Diet", "cite": "NHS", "ranks": {"bm25": 1}, "live": False, "aka": "podagra"}
TALK = [
    {"role": "user", "content": "How do I prevent gout?"},
    {"role": "assistant", "kind": "answer", "content": "- “Drink less beer.” [1]", "notice": "", "hits": [HIT], "legs": "bm25 1 in 2 ms", "moves": None, "model": "Bonsai", "receipt": "ok",
     "removed": [{"text": "x", "why": "y"}], "claims": 1, "supported": 1, "grade": "Patient reference", "quoted": True},
    {"role": "user", "content": "I burned my hand"},
    {"role": "assistant", "kind": "firstaid", "cards": [next(iter(firstaid.TOPICS))], "content": "Cool it.", "notice": "Get help if…"},
    {"role": "user", "content": "chest pain"},
    {"role": "assistant", "kind": "emergency", "content": "Call now.", "cards": []},
    {"role": "user", "content": "itchy rash"},
    {"role": "assistant", "kind": "causes", "content": "c", "voices": ["the sources", "Bonsai"], "asks": ["Since when?"], "notice": "n", "hits": [], "errors": [], "model": "Bonsai", "left": [], "raise": [],
     "causes": [{"name": "Scabies", "url": "https://medlineplus.gov/scabies.html", "quotes": ["Itching at night."], "said": ["itchy"], "voices": ["the sources"], "doubts": [], "urgent": False, "danger": False}]},
]


def changed(**kw):
    return json.dumps({**json.loads(context.pack(TALK)), **kw}).encode()


def test_a_conversation_comes_back_as_it_was():
    back = context.unpack(context.pack(TALK, "causes", "clinician", "4.0.0"), firstaid.TOPICS)
    assert (back["mode"], back["audience"]) == ("causes", "clinician") and len(back["history"]) == len(TALK)
    for old, new in zip(TALK, back["history"]):
        assert new["reopened"] and new["content"] == old["content"] and new.get("kind") == old.get("kind")
    assert back["history"][1]["hits"][0]["title"] == "Gout" and back["history"][7]["causes"][0]["name"] == "Scabies"


def test_no_key_account_or_wallet_is_ever_written():
    secret = "sk-never-write-this"
    talk = [{**m, "api_key": secret, "hf_token": secret, "wallet": secret, "hits": [{**HIT, "key": secret}] if m.get("hits") else m.get("hits")} for m in TALK]
    assert secret not in context.pack(talk).decode()


@pytest.mark.parametrize("data", [b"", b"hello", b"[]", b"{}", b"\xff\xfe", b"[" * 100_000, changed(format="other"), changed(history=[]), changed(history="x"), changed(history=[{"role": "system", "content": "x"}]),
                                  changed(history=[{"role": "user", "content": {"a": 1}}]), changed(history=[{"role": "assistant", "kind": "script", "content": "x"}]), b" " * (context.MOST + 1)],
                         ids=lambda d: repr(d[:24]))
def test_a_damaged_or_foreign_file_is_refused_in_plain_words(data):
    with pytest.raises(context.BadFile):
        context.unpack(data)


def test_a_changed_file_cannot_plant_a_link_a_picture_or_a_card():
    bad = [{"role": "assistant", "kind": "evidence", "content": "see ![x](https://tracker.example/p.png)", "hits": [{**HIT, "url": "javascript:alert(1)"}, {**HIT, "url": "https://a.example/) [x](https://b.example"}]},
           {"role": "assistant", "kind": "firstaid", "content": "text", "notice": "n", "cards": ["no-such-card"]}]
    a, b = context.unpack(changed(history=bad), firstaid.TOPICS)["history"]
    assert "![" not in a["content"] and [h["url"] for h in a["hits"]] == ["", ""]
    assert b["kind"] == "evidence" and b["hits"] == [] and "cards" not in b


def test_a_locked_file_says_it_needs_its_passphrase():
    sealed = json.dumps({"format": context.FORMAT, "locked": True, "data": ""}).encode()
    assert context.locked(sealed) and not context.locked(context.pack(TALK))
    with pytest.raises(context.BadFile, match="passphrase"):
        context.unpack(sealed)


def test_the_browser_is_told_not_to_cache_searches_about_health():
    code = (ROOT / "app/draiml/net.py").read_text()
    assert 'if "?" in url:' in code and 'kw["cache"] = "no-store"' in code


def test_finishing_empties_the_library_and_loads_the_page_again():
    js = (ROOT / "bonsai.js").read_text()
    part = js[js.index('type === "fresh"'):][:400]
    assert part.index("library.clear()") < part.index("location.reload()")


def test_no_page_script_stores_a_question():
    """What the page keeps in storage is listed here. A new entry needs a reason, and a line in docs/PRIVACY.md."""
    import re
    keys = set()
    for f in ("index.html", "bonsai.js", "dmind.js", "donate.js", "desk.js", "library.js", "admin.js", "field.js", "windows.js", "rage/rage.js", "rage/ragebar.js"):
        keys |= {(f, k) for k in re.findall(r"(?:localStorage|sessionStorage)\.setItem\(([^,]+),", (ROOT / f).read_text())}
    assert keys == {("index.html", "KEY"), ("bonsai.js", "AGREE_KEY"), ("dmind.js", "STORE"), ("donate.js", "LOGIN_KEY"), ("desk.js", "PREFS")}


def test_the_agreement_says_whose_data_it_is():
    import re
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    words = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", page[page.index('id="bonsai-agreement"'):page.index("data-decline")]))
    for said in ("Your health data belongs to you.", "Handle your personal health data responsibly.", "drAIML does not want to know your name.", "drAIML claims no right to it", "not a diagnosis", "call your local emergency number", "248 MB"):
        assert said in words
