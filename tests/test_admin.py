"""Anthropic's own protocol, and what Admin relies on."""
import asyncio
import json
import re
from pathlib import Path

import pytest

from draiml import claude, engines, library, net, state
from test_providers import sse

ROOT = Path(__file__).resolve().parents[1]
TALK = [{"role": "system", "content": "Use the sources."}, {"role": "assistant", "content": "cut off from an earlier turn"},
        {"role": "user", "content": "gout?"}, {"role": "assistant", "content": "Yes."}, {"role": "user", "content": "and diet?"}]


def start(model="claude-opus-5-5"):
    return {"type": "message_start", "message": {"model": model, "content": []}}


def delta(text, kind="text"):
    return {"type": "content_block_delta", "index": 0, "delta": {"type": f"{kind}_delta", kind: text}}


def end(why):
    return [{"type": "message_delta", "delta": {"stop_reason": why}}, {"type": "message_stop"}]


def run(monkeypatch, *events, model="claude-opus-5-5", **kw):
    seen = {}
    monkeypatch.setattr(net, "post_sse", sse(*events, seen=seen))

    async def go():
        return [x async for x in engines.stream_chat(engines.ENDPOINTS["anthropic"], model, TALK, key="k", **kw)]
    return asyncio.run(go()), seen


def test_claude_is_asked_in_its_own_format(monkeypatch):
    got, seen = run(monkeypatch, start(), {"type": "ping"}, delta("", "thinking"), delta("Less "), delta("beer."), {"type": "something_new"}, *end("end_turn"), max_tokens=1000)
    assert "".join(t for k, t in got if k == "content") == "Less beer." and not [t for k, t in got if k == "receipt"]
    body, head = seen["payload"], seen["headers"]
    assert seen["url"] == "https://api.anthropic.com/v1/messages"
    assert head["x-api-key"] == "k" and "Authorization" not in head and head["anthropic-dangerous-direct-browser-access"] == "true"
    assert body["system"] == "Use the sources." and [m["role"] for m in body["messages"]] == ["user", "assistant", "user"]
    assert not {"temperature", "top_p", "top_k", "thinking", "max_completion_tokens"} & set(body)     # refused by this version or these models
    assert body["output_config"] == {"effort": "low"} and body["max_tokens"] == 1000 + claude.THINKING_ROOM


@pytest.mark.parametrize("model,effort,fallback", [("claude-opus-5-5", True, True), ("claude-sonnet-5-5", True, True), ("claude-haiku-5-5", True, False),
                                                  ("claude-sonnet-4-6", True, False), ("claude-haiku-4-5", False, False), ("claude-opus-4-5-20251101", False, False)])
def test_a_model_is_sent_only_what_it_accepts(model, effort, fallback):
    body, head = claude.payload(model, TALK, 500), claude.headers("k", model)
    assert ("output_config" in body) == effort and ("fallbacks" in body) == fallback == ("anthropic-beta" in head)


def test_a_question_claude_declines_is_not_answered_with_the_part_it_wrote(monkeypatch):
    with pytest.raises(engines.Stalled, match="safety filter"):
        run(monkeypatch, start(), delta("Take thirty"), *end("refusal"))


def test_the_answer_says_when_another_claude_model_wrote_it(monkeypatch):
    for events in ([start("claude-opus-4-8"), delta("Rest."), *end("end_turn")],
                   [start(), {"type": "content_block_start", "index": 0, "content_block": {"type": "fallback", "from": {"model": "claude-opus-5-5"}, "to": {"model": "claude-opus-4-8"}}}, delta("Rest."), *end("end_turn")]):
        got, _ = run(monkeypatch, *events)
        assert [t for k, t in got if k == "receipt"] == ["claude-opus-5-5 declined this question, so claude-opus-4-8 answered it."]
    got, _ = run(monkeypatch, start("claude-haiku-4-5-20251001"), delta("Rest."), *end("end_turn"), model="claude-haiku-4-5")
    assert not [t for k, t in got if k == "receipt"]        # a dated name is the same model


def test_claude_cut_off_out_of_room_or_overloaded(monkeypatch):
    with pytest.raises(engines.Stalled, match="cut off"):
        run(monkeypatch, start(), delta("Take this medicine with"))
    with pytest.raises(engines.Stalled, match="length thinking"):
        run(monkeypatch, start(), delta("", "thinking"), *end("max_tokens"))
    with pytest.raises(net.HTTPError, match="Overloaded"):
        run(monkeypatch, start(), {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}})


def test_closed_models_are_listed_as_not_open(monkeypatch):
    async def get(url, headers=None):
        assert url == "https://api.anthropic.com/v1/models?limit=1000" and headers["x-api-key"] == "k"
        return {"data": [{"type": "model", "id": "claude-sonnet-5-5"}, {"type": "model", "id": "claude-haiku-5-5"}]}
    monkeypatch.setattr(net, "get_json", get)
    got = asyncio.run(engines.find_models(engines.ENDPOINTS["anthropic"], "k"))
    assert [m.id for m in got] == ["claude-sonnet-5-5", "claude-haiku-5-5"] and all(m.open is False for m in got)
    assert {k for k, e in engines.ENDPOINTS.items() if e.closed} == {"anthropic", "openai", "xai"}
    assert "Anthropic" in engines.where("anthropic", "claude-opus-5-5")[1]


def test_admin_offers_every_way_to_run_a_model_once():
    src = (ROOT / "app/draiml/chooser.py").read_text()
    from draiml import chooser
    offered = [k for ks in chooser.GROUPS.values() for k in ks]
    assert sorted(offered) == sorted(engines.ENDPOINTS) and set(chooser.ABOUT) == set(engines.ENDPOINTS)
    assert "localStorage" not in src and "write_text" not in src      # keys leave this tab only through remember.py, when asked


def test_the_header_and_the_app_agree_on_how_admin_opens():
    page, js, app = (ROOT / "index.html").read_text(), (ROOT / "admin.js").read_text(), (ROOT / "app/app.py").read_text()
    for i in ("model-chip", "admin-open"):
        assert f'id="{i}"' in page and i in js
    assert 'key="open_admin"' in app and ".st-key-open_admin" in js and "bonsai-chip" not in page + js
    keys = set(re.findall(r'm\.(\w+)', js.split("export function showModel")[0])) | {"name", "engine", "ready", "away", "where"}
    assert keys <= set(re.findall(r"(\w+)=", (ROOT / "app/draiml/chooser.py").read_text()))


def test_settings_and_sizes():
    assert state.SETTINGS["auto"] is False        # nothing is searched outside without being asked
    assert [library.size(n) for n in (0, 900, 5e5, 248e6, 2e9)] == ["0 MB", "1 kB", "0.5 MB", "248 MB", "2.0 GB"]


def test_every_question_offered_to_a_clinician_is_answered_from_the_corpus():
    from draiml import consult, firstaid, panel, rag, safety
    index = rag.load_local(ROOT / "corpus")
    assert set(consult.CLINICIAN) == set(consult.MODES) and consult.examples("general", "patient") == consult.MODES["general"]["examples"]
    wanted = dict(zip(consult.CLINICIAN["causes"], ("Rheumatoid Arthritis", "Diabetes Type 1", "Hypothyroidism", "Hyperthyroidism"), strict=True))
    for mode, questions in consult.CLINICIAN.items():
        for q in questions:
            assert not safety.triage(q).emergency, q
            if mode == "causes":
                assert wanted[q] in panel.suggest(index, panel.symptoms(q))[:3], q
            else:
                assert rag.coverage(index, q, rag.search(index, q)[0]).ok, q
                assert not firstaid.match(q), q


def test_the_clinician_colours_can_be_read():
    css = (ROOT / "ui.css").read_text()

    def light(c):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
        return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]

    def contrast(a, b):
        a, b = sorted((light(a), light(b)))
        return (b + .05) / (a + .05)
    blocks = re.findall(r':root\[data-reader="clinician"\](?! #root)[^{]*\{([^{}]*)\}', css)
    assert len(blocks) == 3 and blocks[1].strip() == blocks[2].strip()
    for b in blocks:
        c = dict(re.findall(r"--([\w-]+): (#\w{6})", b))
        for ink, back in (("ink", "bg"), ("ink", "surface"), ("muted", "bg"), ("muted", "surface"), ("accent", "surface"), ("accent", "bg"), ("accent-ink", "accent"), ("frame-ink", "frame"), ("muted", "glass")):
            assert contrast(c[ink], c[back]) >= 4.5, (ink, back)


def test_a_sentence_that_cites_a_passage_about_something_else_is_removed():
    from draiml import rag, verify
    index = rag.load_local(ROOT / "corpus")
    hits = rag.search(index, "Type 2 diabetes treatment guideline")[0]
    v = verify.check("Drinking less alcohol, especially beer, can help prevent gout attacks [1]. Type 2 diabetes is treated with diet, activity and often medicine [1].", hits)
    assert "gout" not in v.text and "Type 2 diabetes is treated" in v.text
    assert v.removed[0]["why"] == "the cited passage is about something else"
