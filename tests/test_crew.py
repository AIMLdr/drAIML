"""Several questions at once: order, what each may lean on, stopping, and that only models set up here are asked."""
import asyncio
import json

import pytest

from draiml import bonsai, crew, engines, pace

VOICES = ["bonsai|b", "custom|qwen3:8b", "groq|big"]


@pytest.fixture
def page(monkeypatch):
    """What drAIML tells the page."""
    told = []
    monkeypatch.setattr(bonsai, "tell", lambda kind, **kw: told.append((kind, kw)))
    monkeypatch.setattr(bonsai, "_listeners", {})
    yield told
    engines._stop = engines._bonsai = None


def answer(text):
    return {"role": "assistant", "kind": "evidence", "content": text}


def test_the_field_can_name_a_window_and_a_model():
    sent = crew.MARK + json.dumps({"about": "ab12", "who": "groq|big"}) + crew.MARK + "and for children?"
    assert crew.read(sent) == ("and for children?", "groq|big", "ab12")
    assert crew.read("What cures scabies?") == ("What cures scabies?", "", "")
    for bad in ("{", "[]", "7"):
        assert crew.read(crew.MARK + bad + crew.MARK + "gout?") == ("gout?", "", "")


def test_only_models_that_are_set_up_are_asked():
    assert [j.who for j in crew.jobs("q", "evil|x", "", VOICES)] == [""]
    assert [j.who for j in crew.jobs("q", "*", "", VOICES)] == VOICES
    assert len(crew.jobs("q", "*", "", [f"custom|{n}" for n in range(9)])) == crew.MOST


def test_questions_run_side_by_side_and_keep_their_order(page):
    seen, most, now = [], [0], [0]

    async def do(job, before):
        now[0] += 1
        most[0] = max(most[0], now[0])
        if job.question == "slow":
            bonsai._listeners["spawn"]({"q": "quick", "n": 7, "who": "groq|big"})
        await asyncio.sleep(0.05 if job.question == "slow" else 0.001)
        now[0] -= 1
        job.answer = answer(job.question.upper())
        seen.append(job.question)

    snaps = []
    work = asyncio.run(crew.run([crew.Job("slow")], do, lambda w: snaps.append(crew.settled(w)), VOICES))
    assert seen == ["quick", "slow"] and most[0] == 2                      # the second did not wait for the first
    assert [m["content"] for m in crew.settled(work)] == ["slow", "SLOW", "quick", "QUICK"]
    assert [m["content"] for m in snaps[-2]] == ["slow", "quick", "QUICK"]     # an unfinished one keeps its question
    assert ("spawned", {"n": 7}) in page and page[-1] == ("crew", {"on": False})


def test_one_that_fails_does_not_end_the_others(page):
    async def do(job, before):
        if job.question == "bad":
            raise ValueError("boom")
        await asyncio.sleep(0.01)
        job.answer = answer("fine")
    work = asyncio.run(crew.run([crew.Job("bad"), crew.Job("good")], do, lambda w: None, VOICES))
    assert "could not be finished" in work[0].answer["content"] and work[1].answer["content"] == "fine"


def test_the_end_of_the_page_run_ends_everything(page):
    class Rerun(BaseException):
        pass
    left = []

    async def do(job, before):
        if job.question == "rerun":
            raise Rerun
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            left.append(job.question)
            raise

    async def go():
        with pytest.raises(Rerun):
            await crew.run([crew.Job("long"), crew.Job("rerun")], do, lambda w: None, VOICES)
        await asyncio.sleep(0)
    asyncio.run(go())
    assert left == ["long"] and page[-1] == ("crew", {"on": False})


def test_stop_ends_a_model_that_says_nothing(page, monkeypatch):
    async def silent(*a, **kw):
        yield "content", "Take"
        await asyncio.sleep(30)
        yield "content", " thirty"
    monkeypatch.setattr(engines, "_stream", silent)

    async def go():
        engines.fresh()
        asyncio.get_running_loop().call_later(0.02, engines.halt)
        with pytest.raises(engines.Stopped):
            await engines.complete(engines.ENDPOINTS["groq"], "m", [])
        with pytest.raises(engines.Stopped):                       # and none is asked after it
            await engines.complete(engines.ENDPOINTS["groq"], "m", [])
        engines.fresh()                                             # until the next question
        engines._stop.clear()
    asyncio.run(asyncio.wait_for(go(), 3))


def test_bonsai_reads_one_question_at_a_time_and_others_do_not_wait(page, monkeypatch):
    now, most = {}, {}

    async def slow(endpoint, *a, **kw):
        k = endpoint.key
        now[k] = now.get(k, 0) + 1
        most[k] = max(most.get(k, 0), now[k])
        await asyncio.sleep(0.01)
        yield "content", "x"
        now[k] -= 1
    monkeypatch.setattr(engines, "_stream", slow)

    monkeypatch.setattr(pace, "mode", "steady")         # at a casual pace each service has one at a time too

    async def go():
        engines.fresh()
        await asyncio.gather(*(engines.complete(engines.ENDPOINTS[k], "m", []) for k in ("bonsai", "bonsai", "bonsai", "groq", "groq")))
    asyncio.run(go())
    assert most == {"bonsai": 1, "groq": 2}
