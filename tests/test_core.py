import asyncio
import json
from pathlib import Path

import pytest

from draiml import catalogue, engines, licences, net

ROOT = Path(__file__).resolve().parents[1]


# ── licence gate ──
@pytest.mark.parametrize("lic,kind,ok", [
    ("apache-2.0", "model", True), ("mit", "model", True), ("gpl-3.0", "model", True),
    ("other", "model", False), ("llama3", "model", False), ("gemma", "model", False), (None, "model", False),
    ("cc-by-4.0", "model", False), ("cc-by-4.0", "dataset", True), ("cc0-1.0", "dataset", True),
    ("cc-by-nc-4.0", "dataset", False), ("cc", "dataset", False), ("unknown", "dataset", False),
])
def test_gate(lic, kind, ok):
    assert licences.is_open(lic, kind) is ok


def test_licence_of_tags_and_lists():
    assert licences.licence_of({"tags": ["license:MIT"]}) == "mit"
    assert licences.licence_of({"cardData": {"license": ["apache-2.0"]}}) == "apache-2.0"
    assert not licences.is_open(licences.licence_of({"cardData": {"license": ["mit", "other"]}}), "model")


def test_curated_catalogue_is_all_open():
    cat = json.loads((ROOT / "app/data/catalogue.json").read_text())
    ids = {m["id"] for m in cat["models"]}
    assert "google/medgemma-4b-it" not in ids and "aaditya/Llama3-OpenBioLLM-8B" not in ids
    assert "FreedomIntelligence/HuatuoGPT-o1-8B" not in ids  # apache card over a Llama-3.1 base
    for m in cat["models"]:
        assert licences.is_open(m["licence"], "model"), m["id"]
    for d in cat["datasets"]:
        assert licences.is_open(d["licence"], "dataset"), d["id"]
    for mid in cat["router_open"]:
        assert mid not in cat["router_closed"]


def test_unsuited_filter():
    assert catalogue.UNSUITED.search("Qwen/Qwen3-Coder-480B-A35B-Instruct")
    assert catalogue.UNSUITED.search("dphn/Dolphin-Mistral-24B-Venice-Edition")
    assert not catalogue.UNSUITED.search("openai/gpt-oss-120b")


# ── engines (mocked SSE) ──
def test_stream_chat_parses_reasoning_and_content(monkeypatch):
    events = [json.dumps({"choices": [{"delta": {"reasoning_content": "think "}}]}),
              json.dumps({"choices": [{"delta": {"content": "Hello"}}]}),
              json.dumps({"choices": [{"delta": {"content": " world"}}]}), "[DONE]"]

    async def fake_sse(url, payload, headers=None):
        assert url.endswith("/chat/completions") and payload["stream"] is True
        assert headers == {"Authorization": "Bearer k"}
        for e in events:
            yield e

    monkeypatch.setattr(net, "post_sse", fake_sse)
    r, a = asyncio.run(engines.complete(engines.ENDPOINTS["hf"], "openai/gpt-oss-120b", [], key="k"))
    assert (r, a) == ("think", "Hello world")


def test_split_think():
    assert engines.split_think("<think>hmm</think>Answer") == ("hmm", "Answer")
    assert engines.split_think("plain") == ("", "plain")


def test_http_error_message():
    e = net.HTTPError(402, '{"error":"Purchase pre-paid credits"}', "u")
    assert "pre-paid credits" in e.message()


# ── Bonsai in the browser (browseML) ──
def test_bonsai_engine_uses_the_page_bridge(monkeypatch):
    from draiml import bonsai
    seen = {}

    async def fake_stream(msgs, max_tokens, temperature):
        seen.update(last=msgs[-1]["content"], max_tokens=max_tokens)
        for kind, d in [("content", "<think>\n\n</think>"), ("content", "Rest"), ("content", " and fluids."),
                        ("receipt", "✓ bankML receipt")]:
            yield kind, d

    monkeypatch.setattr(bonsai, "stream", fake_stream)
    ep = engines.ENDPOINTS["bonsai"]
    assert not ep.needs_key
    r, a = asyncio.run(engines.complete(ep, bonsai.MODEL_ID, [{"role": "user", "content": "cold?"}], max_tokens=4096))
    assert a == "Rest and fluids." and seen["last"].endswith("/no_think") and seen["max_tokens"] == 600


def test_bonsai_unavailable_outside_browser():
    from draiml import bonsai
    assert not bonsai.available()
    assert asyncio.run(bonsai.status()) == {}
    with pytest.raises(bonsai.BonsaiError):
        asyncio.run(bonsai.ensure())


def test_window_markup_escapes_what_models_and_people_write():
    pytest.importorskip("streamlit")
    from draiml import ui
    evil = "ok </pre><img src=x onerror=alert(1)> & done"
    for out in (ui.action_bar(evil, evil), ui.window_head("answer", evil),
                ui.source_bar([{"rank": 1, "title": evil, "grade": "label"}], {1}),
                ui.causes_page({"voices": [evil], "causes": [{"name": evil, "url": "https://x.example/", "quotes": [evil], "said": [evil], "voices": [evil],
                                                              "doubts": [evil], "urgent": True, "danger": False}]})):
        assert "<img" not in out and "&lt;img" in out
