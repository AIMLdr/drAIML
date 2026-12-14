"""Every way to run a model: what it lists, where a question goes, how it fails, and the relay to Ollama cloud."""
import asyncio
import http.client
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from draiml import council, engines, local, net

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import serve  # noqa: E402

HOSTED = [k for k, e in engines.ENDPOINTS.items() if k != "bonsai"]
OPENAI_STYLE = [k for k in HOSTED if k != "anthropic"]


def sse(*events, seen=None, wait=0.0):
    async def post(url, payload, headers=None):
        if seen is not None:
            seen.update(url=url, payload=payload, headers=headers)
        for e in events:
            if isinstance(e, Exception):
                raise e
            await asyncio.sleep(wait)
            yield e if isinstance(e, str) else json.dumps(e)
    return post


def says(text, finish=None):
    return {"choices": [{"delta": {"content": text}, "finish_reason": finish}]}


def ask(key, model="m"):
    return asyncio.run(engines.complete(engines.ENDPOINTS[key], model, [{"role": "user", "content": "q"}], key="k", base_url="http://x/v1"))[1]


@pytest.mark.parametrize("key", OPENAI_STYLE)
def test_each_provider_answers_and_sends_the_key(monkeypatch, key):
    seen = {}
    monkeypatch.setattr(net, "post_sse", sse(says("Hel"), says("lo"), "[DONE]", seen=seen))
    assert ask(key) == "Hello"
    assert seen["headers"]["Authorization"] == "Bearer k" and seen["url"] == "http://x/v1/chat/completions"
    assert ("max_completion_tokens" in seen["payload"]) == (key in ("openai", "xai")) and ("temperature" in seen["payload"]) == (key not in ("openai", "xai"))


@pytest.mark.parametrize("key", HOSTED)
@pytest.mark.parametrize("status", [401, 402, 429, 503])
def test_each_provider_reports_a_refusal(monkeypatch, key, status):
    monkeypatch.setattr(net, "post_sse", sse(net.HTTPError(status, "no more requests per day" if status == 429 else "no", "http://x")))
    with pytest.raises(net.HTTPError):
        ask(key)


@pytest.mark.parametrize("key", HOSTED)
def test_a_reply_that_is_cut_off_is_not_an_answer(monkeypatch, key):
    monkeypatch.setattr(net, "post_sse", sse(says("Take this medicine with")))
    with pytest.raises(engines.Stalled):
        ask(key)


def test_a_finish_reason_is_enough(monkeypatch):
    monkeypatch.setattr(net, "post_sse", sse(says("Done", "stop")))
    assert ask("custom") == "Done"


def test_a_silent_model_is_given_up_on(monkeypatch):
    monkeypatch.setattr(net, "post_sse", sse(says("x"), "[DONE]", wait=1))
    monkeypatch.setitem(engines.PATIENCE, engines.REMOTE, 0.05)
    with pytest.raises(engines.Stalled):
        ask("groq")


def listed(monkeypatch, key, answers):
    async def get(url, headers=None):
        for end, a in answers.items():
            if url.endswith(end):
                return a
        raise net.HTTPError(404, "", url)
    monkeypatch.setattr(net, "get_json", get)
    return {m.id: m for m in asyncio.run(engines.find_models(engines.ENDPOINTS[key], "k", "http://localhost:1/v1" if key == "custom" else None))}


def test_ollama_tells_which_models_leave_the_computer(monkeypatch):
    got = listed(monkeypatch, "custom", {"/api/tags": {"models": [
        {"name": "qwen3:0.6b", "details": {"family": "qwen3", "parameter_size": "751.63M"}},
        {"name": "renamed", "remote_host": "https://ollama.com:443", "details": {"parameter_size": "116.8B"}},
        {"name": "bge-m3:latest", "details": {"family": "bert"}}]}})
    assert set(got) == {"qwen3:0.6b", "renamed"}
    here = "http://localhost:11434/v1"
    assert engines.where("custom", "qwen3:0.6b", here, got["qwen3:0.6b"])[0] == engines.LOCAL
    assert engines.where("custom", "renamed", here, got["renamed"])[0] == engines.REMOTE
    assert engines.is_small("custom", "qwen3:0.6b", got["qwen3:0.6b"]) and not engines.is_small("custom", "renamed", got["renamed"])


def test_other_local_servers_use_the_openai_list(monkeypatch):
    assert set(listed(monkeypatch, "custom", {"/v1/models": {"data": [{"id": "mistral-7b"}, {"id": "nomic-embed-text"}]}})) == {"mistral-7b"}


def test_openrouter_says_what_is_open_and_what_it_costs(monkeypatch):
    row = {"architecture": {"output_modalities": ["text"]}, "pricing": {"prompt": "0.0000001", "completion": "0.0000004"}}
    got = listed(monkeypatch, "openrouter", {"/models": {"data": [{"id": "openai/gpt-oss-120b", "is_open_weight": True, **row}, {"id": "a/closed", "is_open_weight": False, **row},
                                                                  {"id": "~x/latest", **row}, {"id": "x/y:batch", **row}]}})
    assert list(got) == ["openai/gpt-oss-120b", "a/closed"]
    assert got["openai/gpt-oss-120b"].note() == "$0.50 per million tokens" and "not open" in got["a/closed"].note()


def think(*text):
    return {"type": "thinking", "thinking": [{"type": "text", "text": t} for t in text]}


def test_mistral_sends_a_list_while_it_thinks(monkeypatch):
    seen = {}
    monkeypatch.setattr(net, "post_sse", sse(says([think("h", "m")]), says([think("."), {"type": "text", "text": "Hel"}]), says("lo"), says("", "stop"), "[DONE]", seen=seen))
    mistral = engines.ENDPOINTS["mistral"]
    for model, effort in (("mistral-large-latest", "low"), ("mistral-small-latest", None), ("mistral-large-2512", None)):     # others refuse the setting
        assert asyncio.run(engines.complete(mistral, model, [], key="k")) == ("hm.", "Hello")
        assert seen["payload"].get("reasoning_effort") == effort and seen["url"] == "https://api.mistral.ai/v1/chat/completions"


@pytest.mark.parametrize("key", ["mistral", "together"])
def test_thinking_until_the_end_is_not_an_answer(monkeypatch, key):
    for end in ("length", "model_length"):
        monkeypatch.setattr(net, "post_sse", sse({"choices": [{"delta": {"reasoning": "hm"}}]}, says("", end), "[DONE]"))
        with pytest.raises(engines.Stalled, match="thinking"):
            ask(key)
    monkeypatch.setattr(net, "post_sse", sse(says("Take this"), says("", "error"), "[DONE]"))
    with pytest.raises(engines.Stalled):
        ask(key)


def test_a_model_that_says_nothing_has_not_ruled_out_an_emergency(monkeypatch):
    who = council.Member("mistral", "mistral-small-latest", "Mistral", "k")
    for reply, raised, failed in (("EMERGENCY", ["Mistral"], []), ("ROUTINE", [], []), ("", [], ["Mistral"]), ("<think>still going", [], ["Mistral"])):
        monkeypatch.setattr(net, "post_sse", sse(says(reply, "stop")))
        got = asyncio.run(council.alarm("my arm feels odd", [who]))
        assert got[0] == raised and [w for w, _ in got[1]] == failed


def test_mistral_lists_each_chat_model_once(monkeypatch):
    chat, other = {"completion_chat": True}, {"completion_chat": False}
    small = ["mistral-small-2603", "mistral-small-latest"]
    rows = [{"id": i, "type": "base", "capabilities": chat, "aliases": [a for a in small if a != i]} for i in small]
    rows += [{"id": "ministral-3b-2512", "type": "base", "capabilities": chat, "aliases": []}, {"id": "mistral-ocr-latest", "type": "base", "capabilities": other},
             {"id": "ft:mine", "type": "fine-tuned", "capabilities": chat}, {"id": "ft:old", "type": "fine-tuned", "capabilities": chat, "archived": True}]
    assert set(listed(monkeypatch, "mistral", {"/models": {"data": rows}})) == {"mistral-small-latest", "ministral-3b-2512", "ft:mine"}
    assert engines.is_small("mistral", "ministral-3b-2512") and not engines.is_small("mistral", "ministral-14b-latest")


def test_together_says_which_models_go_to_another_company(monkeypatch):
    got = listed(monkeypatch, "together", {"/models": [{"id": "zai-org/GLM-5.3-Flash", "type": "chat", "pricing": {"input": 0.15, "output": 0.5}},
                                                       {"id": "Qwen/Qwen4-Max", "type": "chat"}, {"id": "Qwen/Qwen-Image", "type": "image"}]})
    assert set(got) == {"zai-org/GLM-5.3-Flash", "Qwen/Qwen4-Max"} and got["zai-org/GLM-5.3-Flash"].note() == "$0.65 per million tokens"
    assert "another company" in got["Qwen/Qwen4-Max"].note() and "company that makes" in engines.where("together", "Qwen/Qwen4-Max")[1]
    assert not any(engines.passed_on("together", m) for m in engines.ENDPOINTS["together"].suggested)


def test_a_refusal_is_readable():
    assert net.HTTPError(401, '{"detail":"Invalid API Key"}', "u").message() == "HTTP 401: Invalid API Key"


def test_openai_models_are_marked_not_open(monkeypatch):
    got = listed(monkeypatch, "openai", {"/models": {"data": [{"id": "gpt-x"}, {"id": "text-embedding-3"}, {"id": "gpt-x-transcribe"}]}})
    assert list(got) == ["gpt-x"] and got["gpt-x"].open is False


@pytest.mark.parametrize("engine,model,small", [
    ("bonsai", "Bonsai-1.7B-Q1_0", True), ("dmind", "anything", True), ("custom", "qwen3:0.6b", True), ("custom", "qwen3:8b", False),
    ("custom", "mystery", True), ("custom", "gpt-oss:120b-cloud", False), ("groq", "openai/gpt-oss-20b", False), ("hf", "meta/Llama-3.2-3B-Instruct", True),
    ("openrouter", "deepseek/deepseek-v3.2", False)])
def test_small_or_unknown_local_models_only_quote(engine, model, small):
    assert engines.is_small(engine, model) is small


def test_one_model_by_two_routes_is_one_voice():
    assert engines.same("groq|openai/gpt-oss-120b") == engines.same("custom|gpt-oss:120b-cloud")
    assert engines.same("bonsai|Bonsai-1.7B-Q1_0") == engines.same("dmind|Bonsai-1.7B-Q1_0")
    assert engines.same("together|zai-org/GLM-5.3-Flash") == engines.same("mistral|zai-glm-5-3-flash")
    assert engines.same("groq|openai/gpt-oss-120b") != engines.same("groq|openai/gpt-oss-20b")


def test_only_the_browser_and_this_computer_are_private():
    places = {k: engines.where(k, "m", "https://example.org/v1")[0] for k in engines.ENDPOINTS}
    assert places.pop("bonsai") == engines.BROWSER and places.pop("dmind") == engines.VISITOR and set(places.values()) == {engines.REMOTE}


# ── the relay in serve.py ──
@pytest.fixture
def relay(monkeypatch):
    got = []

    class Cloud(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append((self.path, self.headers["Authorization"], self.rfile.read(int(self.headers["Content-Length"])), self.headers.get("Origin")))
            self.send_response(429 if b"busy" in got[-1][2] else 200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(b"data: [DONE]\n\n")

        def log_message(self, *a):
            pass

    class Quiet(serve.Handler):
        def log_message(self, *a):
            pass

    cloud, page = ThreadingHTTPServer(("127.0.0.1", 0), Cloud), ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    monkeypatch.setattr(serve, "UPSTREAM", f"http://127.0.0.1:{cloud.server_port}/v1/")
    for s in (cloud, page):
        threading.Thread(target=s.serve_forever, daemon=True).start()

    def call(path="/relay/ollama/v1/chat/completions", method="POST", body=b"{}", **h):
        c = http.client.HTTPConnection("127.0.0.1", page.server_port, timeout=10)
        c.request(method, path, body if method == "POST" else None, {"Authorization": "Bearer k", **{k.replace("_", "-"): v for k, v in h.items()}})
        r = c.getresponse()
        return r.status, r.read(), dict(r.getheaders())
    yield call, got, page.server_port
    for s in (cloud, page):
        s.shutdown()
        s.server_close()


def test_the_relay_passes_the_call_on_and_adds_nothing(relay):
    call, got, port = relay
    status, body, _ = call(Origin=f"http://127.0.0.1:{port}", body=b'{"q":1}')
    assert status == 200 and b"[DONE]" in body and got == [("/v1/chat/completions", "Bearer k", b'{"q":1}', None)]
    assert call(body=b"busy")[0] == 429


@pytest.mark.parametrize("bad", [{"Origin": "https://evil.example"}, {"Host": "evil.example"}, {"Host": "evil.example:8501"}, {"Sec_Fetch_Site": "cross-site"}, {"Origin": "null"}])
def test_the_relay_refuses_other_sites(relay, bad):
    call, got, _ = relay
    status, _, headers = call(**bad)
    assert status == 403 and not got and "Access-Control-Allow-Origin" not in headers


def test_the_relay_passes_on_nothing_else(relay):
    call, got, _ = relay
    for path in ("/relay/ollama/v1/files", "/relay/ollama/chat/completions", "/relay/ollama/v1/../api/delete", "/relay/ollama/v1/chat/completions/x"):
        assert call(path)[0] == 404
    assert call(Authorization="")[0] == 401 and call(method="GET", path="/relay/ollama/v1/chat/completions")[0] == 404 and not got


def test_the_relay_says_it_is_there(relay):
    assert json.loads(relay[0]("/relay/ollama/health", "GET")[1]) == {"relay": "ollama"}


# ── models on the person's own computer ──
def lines(*events, seen):
    async def post(url, payload, headers=None):
        seen.update(url=url, payload=payload)
        for e in events:
            yield json.dumps(e)
    return post


def own_ollama(monkeypatch, *events, model="qwen3:8b", text="q", **kw):
    seen = {}
    monkeypatch.setattr(local, "_ollama", {"http://localhost:11434": True})
    monkeypatch.setattr(net, "post_lines", lines(*events, seen=seen))
    said = asyncio.run(engines.complete(engines.ENDPOINTS["custom"], model, [{"role": "user", "content": text}], base_url="http://localhost:11434/v1", **kw))
    return said, seen


def test_ollama_is_given_room_for_all_the_sources(monkeypatch):
    done = {"message": {"content": "lo"}, "done": True, "done_reason": "stop"}
    said, seen = own_ollama(monkeypatch, {"message": {"thinking": "hm"}}, {"message": {"content": "Hel"}}, done, text="x" * 24000, max_tokens=1500)
    assert said == ("hm", "Hello") and seen["url"] == "http://localhost:11434/api/chat"
    assert seen["payload"]["options"]["num_ctx"] == 16384 and seen["payload"]["options"]["num_predict"] == 1500
    assert own_ollama(monkeypatch, done)[1]["payload"]["options"]["num_ctx"] == 8192                       # the same for short texts, so it is not loaded twice
    assert own_ollama(monkeypatch, done, model="qwen3:0.6b")[1]["payload"]["options"]["num_ctx"] == 4096
    assert "num_ctx" not in own_ollama(monkeypatch, done, model="gpt-oss:120b-cloud")[1]["payload"]["options"]


def test_ollama_replies_that_are_cut_off_or_fail(monkeypatch):
    with pytest.raises(engines.Stalled, match="cut off"):
        own_ollama(monkeypatch, {"message": {"content": "Take this"}})
    with pytest.raises(engines.Stalled, match="thinking"):
        own_ollama(monkeypatch, {"message": {"thinking": "hm"}}, {"message": {"content": ""}, "done": True, "done_reason": "length"})
    with pytest.raises(net.HTTPError) as e:
        own_ollama(monkeypatch, {"error": "model requires more system memory (9.1 GiB) than is available (2.0 GiB)"})
    assert "smaller model" in local.hint(e.value)
    assert "ollama pull qwen3:8b" in local.hint(net.HTTPError(404, '{"error":"model \'qwen3:8b\' not found"}', "http://localhost:11434/api/chat"))


def test_only_ollama_gets_its_own_interface(monkeypatch):
    async def get(url, headers=None):
        raise net.HTTPError(404, "", url)
    monkeypatch.setattr(net, "get_json", get)
    monkeypatch.setattr(local, "_ollama", {})
    assert asyncio.run(local.is_ollama("http://localhost:8080/v1")) is False


def found(monkeypatch, models=None, up=()):
    """Every server fails for this page, except those in models. Those in up still answer."""
    asked = []

    async def find_models(ep, key=None, url=None):
        asked.append((url, key))
        if url in (models or {}):
            return models[url]
        raise OSError("Failed to fetch")

    async def answers(url):
        return url in up
    monkeypatch.setattr(engines, "find_models", find_models)
    monkeypatch.setattr(net, "answers", answers)
    return asked


def test_each_local_problem_gets_its_own_advice(monkeypatch):
    def told(on="linux", origin="https://me.example", **kw):
        found(monkeypatch, **kw)
        return local.advice(asyncio.run(local.find()), origin, on)
    ollama = "http://localhost:11434"
    assert "No model server answered" in told() and "ollama.com/download" in told()
    assert "has no model" in told(models={ollama + "/v1": []}) and "ollama pull" in told(models={ollama + "/v1": []})
    for on, word in (("linux", "systemctl edit"), ("mac", "launchctl"), ("windows", "environment variables")):
        said = told(on=on, up=(ollama + "/",))
        assert "does not allow this page" in said and word in said and "https://me.example" in said
    assert "CORS" in told(up=("http://localhost:1234/",))
    assert "No model server answered" in told(up=("http://localhost:8080/", "http://localhost:8000/"))    # some other program
    inside = local.advice(asyncio.run(local.find()), "https://me.example", "linux", framed=True)
    assert "own tab" in inside and "(https://me.example/)" in inside
    assert "phone" in told(on="phone") and "Safari" in told(on="safari")


def test_the_key_goes_only_to_the_persons_own_address(monkeypatch):
    asked = found(monkeypatch)
    asyncio.run(local.find("http://127.0.0.1:9000/v1", "secret"))
    assert [u for u, k in asked if k] == ["http://127.0.0.1:9000/v1"] and len(asked) == 5


def test_the_first_choice_fits_and_stays_on_the_computer():
    M = engines.Model
    a, b, c = M("a:4b", billions=4, gigabytes=2.5), M("b:8b", billions=8, gigabytes=5.2), M("c:70b", billions=70, gigabytes=43)
    cloud = M("z-cloud", cloud=True, billions=120)
    assert local.best([cloud, a, b, c]) == "b:8b" and local.best([a, b], memory=4) == "a:4b" and local.best([cloud]) == "" and local.best([c]) == "c:70b"


def test_the_kind_of_computer_is_recognised():
    chrome = "Mozilla/5.0 ({}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 {}Safari/537.36"
    assert [local._system(chrome.format(p, m)) for p, m in (("X11; Linux x86_64", ""), ("Windows NT 10.0", ""), ("Macintosh; Intel Mac OS X 10_15", ""), ("Linux; Android 15", "Mobile "))] == ["linux", "windows", "mac", "phone"]
    assert local._system("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15) AppleWebKit/605.1 (KHTML, like Gecko) Version/19.0 Safari/605.1") == "safari"


def test_reading_a_real_stream_by_line():
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write('{"a":"é"}\n\ndata: x\nlast'.encode())

        def log_message(self, *a):
            pass
    s = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{s.server_address[1]}/"

    async def read(post):
        return [x async for x in post(url, {})]
    assert asyncio.run(read(net.post_lines)) == ['{"a":"é"}', "data: x", "last"] and asyncio.run(read(net.post_sse)) == ["x"]
    assert asyncio.run(net.answers(url)) and not asyncio.run(net.answers("http://127.0.0.1:9/"))
    s.shutdown()
