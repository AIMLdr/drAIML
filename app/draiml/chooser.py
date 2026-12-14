"""Who answers: the models, the keys and the settings that Admin changes and the consultation uses.

Everything here lives in this tab (st.session_state) and goes when the tab closes, unless the person has it remembered (remember.py).
"""
from __future__ import annotations

import os

import streamlit as st

from . import bonsai, catalogue, engines, local, net, pace, state

ss = st.session_state
GROUPS = {"On this device": ("bonsai",), "On a computer of yours": ("custom",),
          "A service, with your own key": ("ollama", "hf", "groq", "mistral", "together", "openrouter", "anthropic", "openai", "xai"), "Shared by volunteers": ("dmind",)}
SERVICES = [k for k in GROUPS["A service, with your own key"]]
ABOUT = {
    "bonsai": "Free and private, with no key. Small: it chooses the sources' sentences and does not write its own.",
    "custom": "Ollama, llama.cpp, vLLM or LM Studio. Your question stays on that computer.",
    "ollama": "Large open models, run by Ollama.", "hf": "Open models from several hosts, billed to your Hugging Face account.",
    "groq": "Open models, with fast replies.", "mistral": "Mistral's own models, most of them open.", "together": "A wide choice of open models.",
    "openrouter": "One key for many hosts. Open and closed models.", "anthropic": "Claude models. Closed: nobody outside the company can inspect them.",
    "openai": "GPT models. Closed: nobody outside the company can inspect them.", "xai": "Grok models. Closed. xAI keeps questions for 30 days, and says it does not train on them.",
    "dmind": "Free, but not private: a volunteer's computer reads your question.",
}
KEYS_AT = {"ollama": "ollama.com/settings/keys", "hf": "huggingface.co/settings/tokens", "groq": "console.groq.com/keys", "mistral": "console.mistral.ai/api-keys",
           "together": "api.together.ai/settings/api-keys", "openrouter": "openrouter.ai/keys", "anthropic": "platform.claude.com/settings/keys", "openai": "platform.openai.com/api-keys", "xai": "console.x.ai"}
# What a person pays nothing for, as each service said on 13 December 2026. Nothing is said of services that publish no free plan.
FREE = {"groq": "Its published base limits are 30 questions a minute and 1,000 a day for a model, and 8,000 tokens a minute.",
        "openrouter": "Models marked free: 20 questions a minute and 50 a day, or 1,000 a day once you have bought 10 credits.",
        "hf": "A free account has no monthly credit. PRO includes $2 a month.", "ollama": "No monthly fee. Cloud models are charged by use, three questions at a time.",
        "xai": "No free plan found. Charged by use, with no minimum."}
TYPED = "(type a model id)"


def kept(widget, title: str, name: str, *args, store=None, at="", changed=None, **kw):
    """A widget whose value lives in `store[name]`. Giving a widget a starting value that changes makes Streamlit build a new one
    and lose every second choice, so the value is put in its key instead."""
    key = f"{name}_kept" if store is None else f"{name}_kept_key{at}"
    store = ss if store is None else store
    ss[key] = store[name]

    def take():
        store[name] = ss[key]
        if changed:
            changed()
    widget(title, *args, key=key, on_change=take, **kw)
    return store[name]


def endpoint() -> engines.Endpoint:
    return engines.ENDPOINTS[ss.engine]


def known(engine: str, model: str) -> engines.Model | None:
    """What the service said about this model, if it was asked."""
    return next((m for m in ss.found.get(engine, []) if m.id == model), None)


def small(v: str) -> bool:
    engine, _, model = v.partition("|")
    return engines.is_small(engine, model, known(engine, model))


def where(engine: str | None = None, model: str | None = None) -> tuple[str, str]:
    """(place, sentence) for the model in use, or for another one."""
    engine, model = engine or ss.engine, ss.model if model is None else model
    return engines.where(engine, model, ss.custom_url, known(engine, model))


def place(v: str) -> str:
    engine, _, model = v.partition("|")
    return where(engine, model)[0]


def label(v: str) -> str:
    """A panel member, "engine|model", as a person reads it."""
    engine, _, model = v.partition("|")
    if engine == "bonsai":
        return "Bonsai"
    if engine == "dmind":
        return "Bonsai on a donated computer"
    at = {engines.LOCAL: "this computer", engines.REMOTE: "ollama.com" if engine == "custom" and (known(engine, model) or engines.Model("")).cloud else
          engines.urlsplit(ss.custom_url).hostname if engine == "custom" else engines.ENDPOINTS[engine].short}[place(v)]
    return f"{model.split('/')[-1]} ({at})"


def name() -> str:
    """The model in use, short enough for a button."""
    return {"bonsai": "Bonsai 1.7B", "dmind": "Bonsai, donated"}.get(ss.engine) or ss.model.split("/")[-1] or "No model chosen"


def has_key(k: str) -> bool:
    return bool(state.key_for(k))


def ready() -> bool:
    """Could the model in use answer now, as far as this page can tell?"""
    e = endpoint()
    return bool(ss.model) and not (e.needs_key and not has_key(ss.engine)) and bool(e.base_url or ss.engine in ("bonsai", "custom"))


def panel_options(hosted: list[dict]) -> list[str]:
    """Models that could answer now: Bonsai in the browser, and those of every service that is set up."""
    out = [f"bonsai|{bonsai.MODEL_ID}"] if bonsai.available() else []
    for k, e in engines.ENDPOINTS.items():
        if k in ("bonsai", "dmind") or (e.needs_key and not has_key(k)) or not (e.base_url or k == "custom"):
            continue
        ids = [m["id"] for m in hosted if m["curated"] and not m["vision"]] if k == "hf" else [m.id for m in ss.found.get(k, [])] or list(e.suggested)
        out += [f"{k}|{i}" for i in ids]
    return [*out, "dmind|Bonsai-1.7B-Q1_0"]


def voices() -> list[str]:
    """The models a single question can be given to: the one in use first. Donated computers are not private, so only if already chosen."""
    now = f"{ss.engine}|{ss.model}"
    return list(dict.fromkeys(([now] if ready() else []) + [v for v in panel_options([]) if not v.startswith("dmind|")]))


async def hosted_if(wanted: bool) -> list[dict]:
    return await catalogue.hosted_engines() if wanted else []


def new_engine() -> None:
    """A model id from one provider means nothing to another."""
    e, ids = endpoint(), [m.id for m in ss.found.get(ss.engine, [])]
    ss.model = next((i for i in e.suggested if i in ids), None) or next(iter([*ids, *e.suggested]), "openai/gpt-oss-120b" if ss.engine == "hf" else "")
    ss.note = ""


def pick_model(hosted: list[dict]) -> None:
    current = ss.model
    if endpoint().terse:
        ss.model = endpoint().suggested[0]
        st.markdown(f"**Model:** [Bonsai-1.7B, 1-bit]({bonsai.MODEL_URL}), Apache-2.0")
        return
    notes: dict[str, str] = {}
    if ss.engine == "hf":
        info = {e["id"]: e for e in hosted}
        ids = list(info) or [current or "openai/gpt-oss-120b"]
        notes = {i: "recommended" for i in ids if info.get(i, {}).get("curated")}
    elif ss.found.get(ss.engine):
        ids = [m.id for m in ss.found[ss.engine]]
        notes = {m.id: m.note() for m in ss.found[ss.engine]}
    else:
        ids = list(endpoint().suggested)
    if ss.engine != "hf":
        ids.append(TYPED)
    if current not in ids or current == TYPED:
        ss.typed, ss.choice = "" if current == TYPED else current, ids[0] if ss.engine == "hf" or not current else TYPED
    else:
        ss.choice = current

    def chosen():
        ss.model = "" if ss.choice == TYPED else ss.choice
    choice = kept(st.selectbox, "Model", "choice", ids, changed=chosen, format_func=lambda i: f"{i} ({notes[i]})" if notes.get(i) else i)
    ss.model = choice if choice != TYPED else kept(st.text_input, "Model id", "typed", changed=lambda: ss.update(model=ss.typed.strip()), placeholder="e.g. qwen3:8b").strip()


def key_field(k: str, at: str = "") -> None:
    """`at` tells two fields for the same key apart: beside the model, and in the list of keys."""
    e = engines.ENDPOINTS[k]
    ss.api_keys.setdefault(k, "")
    kept(st.text_input, e.key_label, k, store=ss.api_keys, at=at, type="password", help=e.key_help or None, autocomplete="off")
    ss.api_keys[k] = ss.api_keys[k].strip()


def wrong_key(e: net.HTTPError) -> bool:
    return e.status in (401, 403) or e.status == 400 and "api key" in e.body.lower()        # xAI answers 400


def failure(e: Exception) -> str:
    if isinstance(e, net.HTTPError):
        if "third_party_data_sharing_blocked" in e.body:
            return "Together AI passes this model's questions to another company, and your account does not allow that. Choose another model."
        hint = {401: "Check the key, or sign in again.", 402: "The provider account is out of credit.", 404: "The provider does not serve this model now.",
                429: "The provider is busy. Wait a minute.", 503: "It is overloaded, or nobody is donating compute right now.", 529: "It is overloaded. Wait a minute."}.get(e.status, "")
        if wrong_key(e):
            hint = "Check the key, or sign in again."
        if e.status == 429:
            hint = "Your allowance with this service may be used up for today. Choose another model, or try again later." if pace.again(e) is None else "The service is still busy. Wait a minute."
        return f"The model did not answer ({e.message()}). {local.is_local(e.url) and local.hint(e) or hint}"
    if isinstance(e, bonsai.BonsaiError):
        return "You stopped Bonsai. It starts again with your next question." if str(e) == "stopped" else f"Bonsai stopped: {e}. Reload the page and try again."
    if isinstance(e, engines.Stopped):
        return "You stopped this answer."
    if isinstance(e, engines.Stalled):
        return f"The model stopped: {e}. Nothing it wrote is shown. Try again, or choose another model."
    return f"The model could not be reached ({type(e).__name__}). If it runs on your computer, check that it is running, then press “Find models on this computer” in Admin."


def counted(n: int) -> str:
    return f"{n} model{'' if n == 1 else 's'}"


async def find() -> None:
    """Ask the chosen service, or this computer, which models it has."""
    try:
        if ss.engine == "custom" and local.is_local(ss.custom_url):
            servers = await local.find(ss.custom_url, state.key_for("custom"))
            up = [x for x in servers if x.models]
            on, memory = local.system()
            if not up:
                ss.found["custom"], ss.model, ss.note = [], "", local.advice(servers, os.environ.get("DRAIML_ORIGIN", ""), on, bool(os.environ.get("DRAIML_FRAMED")))
                return
            mine = next((x for x in up if x.url == ss.custom_url.replace("127.0.0.1", "localhost").rstrip("/")), up[0])
            ss.custom_url, ss.found["custom"] = mine.url, mine.models
            ids, wanted = [m.id for m in mine.models], ss.model
            if wanted not in ids:
                ss.model = f"{wanted}:latest" if f"{wanted}:latest" in ids else local.best(mine.models, memory)
            here = sum(not m.cloud for m in mine.models)
            others = ", ".join(f"{x.name or 'another'} at {x.url}" for x in up if x is not mine)
            ss.note = (f"{mine.name or 'Your server'} at {mine.url}: {here} on this computer" + (f", {len(mine.models) - here} on ollama.com" if here < len(mine.models) else "") + "."
                       + ("" if here else " None of these runs on this computer.") + (f" Also running: {others}." if others else ""))
            if wanted and wanted != ss.model and f"{wanted}:latest" != ss.model:
                ss.note = (f"**{wanted} is not on this computer yet.** " + (f"In a terminal, run:\n```\nollama pull {wanted}\n```\nThen press **Find models on this computer** and choose it." if mine.name == "Ollama" else "")
                           + (f" Until then, {ss.model} answers." if ss.model else ""))
            return
        ss.found[ss.engine] = await engines.find_models(endpoint(), state.key_for(ss.engine), ss.custom_url if ss.engine == "custom" else None)
        ss.note = f"{counted(len(ss.found[ss.engine]))} found."
    except Exception as e:  # noqa: BLE001
        ss.note = failure(e)


async def check(k: str) -> str:
    """Does this key work? Asking for the list of models costs nothing."""
    e = engines.ENDPOINTS[k]
    try:
        if k == "hf":
            who = await net.get_json("https://huggingface.co/api/whoami-v2", {"Authorization": f"Bearer {state.key_for(k)}"})
            return f"Hugging Face knows this token. It belongs to {who.get('name', 'one of its users')}."
        ss.found[k] = await engines.find_models(e, state.key_for(k))
        return f"The key works: {counted(len(ss.found[k]))} to choose from."
    except net.HTTPError as x:
        return "The key was refused. Check that it is complete and still active." if wrong_key(x) else f"{e.short} did not accept the request ({x.message()})."
    except Exception as x:  # noqa: BLE001
        return f"{e.short} could not be reached ({type(x).__name__}). Check your connection."


async def start_bonsai() -> bool:
    with st.status("Getting Bonsai ready…") as box:
        try:
            await bonsai.ensure(lambda text, frac: box.update(label=f"Bonsai: {text}"))
        except bonsai.BonsaiError as e:
            box.update(label="Bonsai was not started" + ("" if str(e) == "declined" else f": {e}"), state="error")
            return False
        box.update(label="Bonsai is ready in this browser", state="complete")
    return True


def announce() -> None:
    """Tell the page which model is in use, for the button in its header."""
    at, sentence = where()
    bonsai.tell("model", name=name(), engine=ss.engine, ready=ready(), away=at in (engines.REMOTE, engines.VISITOR), where=sentence,
                voices=[{"v": v, "label": label(v) + (", not private" if v.startswith("dmind|") else "")} for v in voices()])
