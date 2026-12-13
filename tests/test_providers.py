"""Every way to run a model: what it lists, where a question goes, how it fails, and the relay to Ollama cloud."""
import asyncio
import http.client
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from draiml import engines, net

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import serve  # noqa: E402

HOSTED = [k for k, e in engines.ENDPOINTS.items() if k != "bonsai"]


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


@pytest.mark.parametrize("key", HOSTED)
def test_each_provider_answers_and_sends_the_key(monkeypatch, key):
    seen = {}
    monkeypatch.setattr(net, "post_sse", sse(says("Hel"), says("lo"), "[DONE]", seen=seen))
    assert ask(key) == "Hello"
    assert seen["headers"]["Authorization"] == "Bearer k" and seen["url"] == "http://x/v1/chat/completions"
    assert ("max_completion_tokens" in seen["payload"]) == (key == "openai") and ("temperature" in seen["payload"]) == (key != "openai")


@pytest.mark.parametrize("key", HOSTED)
@pytest.mark.parametrize("status", [401, 402, 429, 503])
def test_each_provider_reports_a_refusal(monkeypatch, key, status):
    monkeypatch.setattr(net, "post_sse", sse(net.HTTPError(status, "no", "http://x")))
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
