"""Grok, keys kept on the device, a casual pace with services, and open datasets as part of the corpus."""
import asyncio
import json
import re
from pathlib import Path

import pytest

from draiml import chooser, engines, hub, ingest, net, pace, rag, remember, shelf

ROOT = Path(__file__).resolve().parent.parent
TALK = [{"role": "user", "content": "hello"}]


def said(monkeypatch, *replies, engine="xai", model="grok-4.7", slept=None):
    """Run one question; each reply is a list of events or an error."""
    asked, left = [], list(replies)

    async def post(url, payload, headers=None):
        asked.append((url, payload, headers))
        r = left.pop(0)
        if isinstance(r, Exception):
            raise r
        for x in r:
            yield json.dumps(x)

    async def sleep(s):
        (slept if slept is not None else []).append(s)
    monkeypatch.setattr(net, "post_sse", post)
    monkeypatch.setattr(engines.asyncio, "sleep", sleep)

    async def go():
        return [x async for x in engines.stream_chat(engines.ENDPOINTS[engine], model, TALK, key="k", max_tokens=100)]
    return asyncio.run(go()), asked


OK = [{"choices": [{"delta": {"content": "Rest."}, "finish_reason": "stop"}]}]


def test_grok_is_asked_the_way_xai_wants(monkeypatch):
    got, asked = said(monkeypatch, OK)
    url, body, head = asked[0]
    assert ("content", "Rest.") in got and url == "https://api.x.ai/v1/chat/completions" and head["Authorization"] == "Bearer k"
    assert body["max_completion_tokens"] == 100 and "max_tokens" not in body and body["reasoning_effort"] == "low"
    assert not {"stop", "presence_penalty", "frequency_penalty"} & set(body)
    assert "reasoning_effort" not in said(monkeypatch, OK, model="grok-4.20-0309-non-reasoning")[1][0][1]


def test_grok_is_closed_never_first_and_not_groq():
    e = engines.ENDPOINTS["xai"]
    assert e.closed and "closed" in e.label and "Closed" in chooser.ABOUT["xai"] and chooser.KEYS_AT["xai"] == "console.x.ai"
    assert engines.ENDPOINTS["groq"].base_url != e.base_url


def test_a_wrong_xai_key_is_called_a_wrong_key():
    bad = net.HTTPError(400, '{"code":"invalid-argument","error":"Incorrect API key provided."}', "u")
    assert chooser.wrong_key(bad) and "Check the key" in chooser.failure(bad)
    assert not chooser.wrong_key(net.HTTPError(400, '{"error":"model not found"}', "u"))


def test_too_many_requests_is_asked_again_after_the_time_named(monkeypatch):
    slept = []
    busy = net.HTTPError(429, '{"error":{"message":"Rate limit reached. Please try again in 7.5s."}}', "u")
    got, asked = said(monkeypatch, busy, OK, slept=slept)
    assert len(asked) == 2 and slept == [9] and ("wait", "9") in got and got[-1] == ("content", "Rest.")


@pytest.mark.parametrize("body,after,want", [
    ("Please try again in 1m2s", None, 63), ("try again in 350ms", None, 2), ("slow down", None, 16), ("slow down", "20", 21),
    ("Please try again in 7m12s", None, None), ("Limit 1000 requests per day. Please try again in 5s", None, None), ("insufficient_quota", None, None), ("x", "86400", None)])
def test_how_long_to_wait(body, after, want):
    assert pace.again(net.HTTPError(429, body, "u", after)) == want


def test_a_used_up_day_is_not_asked_again_and_says_so(monkeypatch):
    spent = net.HTTPError(429, "Limit reached: free-models-per-day", "u")
    spent.body = "Rate limit exceeded: 50 requests per day"
    with pytest.raises(net.HTTPError):
        said(monkeypatch, spent)
    assert "used up for today" in chooser.failure(spent)
    assert pace.again(net.HTTPError(401, "try again in 2s", "u")) is None


def test_an_error_after_the_first_words_is_not_asked_again(monkeypatch):
    with pytest.raises(net.HTTPError):
        said(monkeypatch, [{"choices": [{"delta": {"content": "Take"}}]}, {"error": {"message": "x"}}], OK)


def test_casual_stays_under_the_allowance():
    most, room = pace.CASUAL["groq"]
    for i in range(most):
        assert pace.wait("groq", 10, now=100 + i) == 0
        pace.note("groq", 10, now=100 + i)
    assert pace.wait("groq", 10, now=130) == 30 and pace.wait("groq", 10, now=161) == 0
    assert pace.wait("mistral", 10, now=130) == 0          # each service has its own
    pace._sent.clear()
    assert pace.wait("groq", room * 2, now=0) == 0          # one large question is still tried
    pace.note("groq", room - 100, now=0)
    assert pace.wait("groq", 200, now=10) == 50
    pace.mode = "steady"
    assert pace.wait("groq", 200, now=10) == 0


def test_casual_sends_one_question_at_a_time(monkeypatch):
    now, most = [0], [0]

    async def slow(ep, model, messages, **kw):
        now[0] += 1
        most[0] = max(most[0], now[0])
        await asyncio.sleep(0.01)
        yield "content", "x"
        now[0] -= 1
    monkeypatch.setattr(engines, "_stream", slow)

    async def ask(engine):
        return [x async for x in engines.stream_chat(engines.ENDPOINTS[engine], "m", TALK, key="k")]

    async def go(*who):
        most[0] = 0
        engines.fresh()
        await asyncio.gather(*(ask(w) for w in who))
        return most[0]
    assert asyncio.run(go("groq", "groq", "groq")) == 1
    assert asyncio.run(go("groq", "xai")) == 2
    pace.mode = "steady"
    assert asyncio.run(go("groq", "groq", "groq")) == 3


# ── kept on the device ──

@pytest.fixture
def tab(monkeypatch):
    ss = {"api_keys": {"xai": "xai-1", "groq": ""}, "engine": "xai", "model": "grok-4.7", "custom_url": "http://localhost:11434/v1", "pace": "casual",
          "passages": 6, "temperature": 0.2, "longest": 1500, "auto": False, "history": [{"content": "my secret question"}], "hf_token": "hf_signed_in"}

    class State(dict):
        __getattr__ = dict.__getitem__
        __setattr__ = dict.__setitem__
    s = State(ss)
    monkeypatch.setattr(remember.st, "session_state", s)
    return s


def test_only_keys_and_settings_are_kept(tab):
    kept = json.dumps(remember.pack())
    assert "xai-1" in kept and "secret question" not in kept and "hf_signed_in" not in kept
    assert remember.pack()["keys"] == {"xai": "xai-1"}


def test_what_was_kept_comes_back_and_anything_odd_does_not(tab):
    saved = remember.pack()
    saved["keys"] |= {"nobody": "x", "openai": 5, "mistral": "m" * 900}
    saved["choices"] |= {"temperature": "hot", "passages": 9, "pace": "reckless", "custom_url": "javascript:1", "history": ["x"]}
    tab["api_keys"], tab["engine"], tab["model"] = {}, "bonsai", "Bonsai-1.7B-Q1_0"
    assert remember.take(saved)
    assert tab["api_keys"] == {"xai": "xai-1"} and (tab["engine"], tab["model"]) == ("xai", "grok-4.7")
    assert tab["passages"] == 9 and tab["temperature"] == 0.2 and tab["pace"] == "casual" and tab["custom_url"].startswith("http://")
    assert len(tab["history"]) == 1 and not remember.take(["x"]) and not remember.take({"v": 2})


def test_nothing_is_saved_unless_it_was_asked_for(tab, monkeypatch):
    sent = []

    async def request(kind, **kw):
        sent.append((kind, kw["op"]))
        return ""
    monkeypatch.setattr(remember.bonsai, "request", request)
    monkeypatch.setattr(remember.bonsai, "available", lambda: True)
    asyncio.run(remember.restore()), asyncio.run(remember.keep())
    assert sent == [("remember", "read")] and tab["remembering"] is False
    tab["remembering"] = True
    asyncio.run(remember.keep()), asyncio.run(remember.keep())
    assert sent[1:] == [("remember", "save")]               # once, until something changes
    asyncio.run(remember.forget())
    assert sent[-1] == ("remember", "clear") and not tab["remembering"]


def test_the_page_keeps_them_sealed_and_finish_removes_them():
    js, page = (ROOT / "remember.js").read_text(), (ROOT / "bonsai.js").read_text()
    assert re.search(r'generateKey\(\{ name: "AES-GCM", length: 256 \}, false', js) and "localStorage" not in js and "fetch(" not in js
    assert "remembered.clear()" in page.split('type === "fresh"')[1].split("} else if")[0]
    admin = (ROOT / "app/views/admin.py").read_text()
    assert admin.count("remember.forget()") == 3            # the switch, "Forget all keys" and "Clear this tab"
    assert "remember" not in (ROOT / "app/draiml/context.py").read_text()


# ── open datasets ──

NIH = {"question_id": "1-2", "question_focus": "Wilson disease", "question_type": "treatment", "document_url": "http://www.niddk.nih.gov/wilson",
       "answer": "Doctors treat Wilson disease with lifelong medicine that removes copper from the body, and a diet low in copper."}


def test_rows_become_graded_passages_with_their_own_address():
    rows = [NIH, {**NIH, "answer": "None"}, {**NIH, "answer": None}, {**NIH, "document_url": "javascript:1"}, {**NIH, "question_focus": "Gout"},
            {**NIH, "answer": "These resources address the diagnosis or management of Wilson disease: - Gene Review: Wilson Disease and more"}]
    got = shelf.passages("lavita/MedQuAD", rows, "wilson disease")
    assert len(got) == 1 and got[0]["url"] == "https://www.niddk.nih.gov/wilson" and got[0]["licence"] == "cc-by"
    wiki = shelf.passages("gamino/wiki_medical_terms", [{"page_title": "Wilson's disease", "page_text": "Copper builds up in the body. " * 120}], "wilson disease")
    assert wiki and all(p["grade"] == "encyclopedia" and p["licence"] == "cc-by-sa" for p in wiki) and "date unknown" in wiki[0]["cite"]
    for p in got + wiki:
        assert p["grade"] in rag.GRADES and p["licence"] in ingest.LICENCES.values() and set(rag.FIELDS) <= set(p) and p["url"].startswith("https://")


def test_an_article_on_pain_is_not_an_article_on_heel_pain():
    assert shelf.about("Heel Injuries and Disorders", "Heel problems can cause pain.", "heel pain")
    assert not shelf.about("Chronic Pain: outlook", "Some have pain in the heel.", "heel pain")
    assert shelf.about("Pain", "Pain is a feeling.", "pain")


def test_every_dataset_on_the_shelf_says_why_it_may_be_used():
    assert set(shelf.SHELF) == set(shelf.READ)
    for s in shelf.SHELF.values():
        assert len(s["basis"]) > 80 and s["licence"] in ingest.LICENCES.values() and s["grade"] in rag.GRADES


def live(monkeypatch, **kw):
    asked = []

    async def get(url, headers=None):
        asked.append(url)
        if "MedQuAD" in url:
            return {"rows": [{"row": NIH}]}
        if url.startswith(hub.VIEWER):
            raise net.HTTPError(404, "gone", url)
        return {}
    monkeypatch.setattr(net, "get_json", get)
    return asyncio.run(ingest.live("wilson disease", **kw)), asked


def test_a_question_without_an_answer_searches_datasets_too(monkeypatch):
    (found, report), asked = live(monkeypatch)
    assert report["open datasets"] == 1 and found[0]["title"] == "Wilson disease: treatment"      # one dataset failing does not stop the other
    assert len([u for u in asked if u.startswith(hub.VIEWER)]) == 2


def test_the_library_never_sends_words_to_hugging_face(monkeypatch):
    (found, report), asked = live(monkeypatch, datasets=False)
    assert not found and "open datasets" not in report and not [u for u in asked if "huggingface" in u]
    assert "datasets=False" in (ROOT / "app/draiml/library.py").read_text()


def test_other_datasets_are_named_but_never_read():
    src = (ROOT / "app/views/consult.py").read_text()
    assert "does not answer from them" in src
    assert "net." not in (ROOT / "app/draiml/shelf.py").read_text().split("def matches")[1]
