import asyncio
import os
import re

import streamlit as st

from draiml import bonsai, catalogue, consult, council, engines, firstaid, gaps, ingest, local, net, panel, rag, safety, share, state, ui

state.init()
ss = st.session_state
ss.setdefault("mode", "general")
ss.setdefault("audience", "patient")
ss.setdefault("gap", None)      # {"question", "terms"}: a question waiting for a decision about searching
ss.setdefault("queue", None)    # work a button asked for: {"question", "not_now"?, "terms"?}

if not ss.history and not ss.queue:
    st.title("What do you want to know about your health?")
    st.markdown("drAIML looks it up in openly licensed medicine and shows you where every sentence comes from.")
first = st.container()      # the question box, until there is a conversation; then it moves to the bottom of the page
controls = st.container()


# ── who answers ──
def kept(widget, title: str, name: str, *args, store=None, changed=None, **kw):
    """A widget whose value lives in `store[name]`. Giving a widget a starting value that changes makes Streamlit build a new one
    and lose every second choice, so the value is put in its key instead."""
    store = ss if store is None else store
    key = f"{name}_kept" if store is ss else f"{name}_kept_key"
    ss[key] = store[name]

    def take():
        store[name] = ss[key]
        if changed:
            changed()
    widget(title, *args, key=key, on_change=take, **kw)
    return store[name]


def known(engine: str, model: str) -> engines.Model | None:
    """What the service said about this model, if it was asked."""
    return next((m for m in ss.found.get(engine, []) if m.id == model), None)


def small(v: str) -> bool:
    engine, _, model = v.partition("|")
    return engines.is_small(engine, model, known(engine, model))


def place(v: str) -> str:
    engine, _, model = v.partition("|")
    return engines.where(engine, model, ss.custom_url, known(engine, model))[0]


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


def panel_options(hosted: list[dict]) -> list[str]:
    """Models that could answer now: Bonsai in the browser, and those of every service that is set up."""
    out = [f"bonsai|{bonsai.MODEL_ID}"] if bonsai.available() else []
    for k, e in engines.ENDPOINTS.items():
        if k in ("bonsai", "dmind") or (e.needs_key and not state.key_for(k)) or not (e.base_url or k == "custom"):
            continue
        ids = [m["id"] for m in hosted if m["curated"] and not m["vision"]] if k == "hf" else [m.id for m in ss.found.get(k, [])] or list(e.suggested)
        out += [f"{k}|{i}" for i in ids]
    return [*out, "dmind|Bonsai-1.7B-Q1_0"]


def pick_model(label: str, current: str, key: str, hosted: list[dict]) -> str:
    if ss.engine == "bonsai":
        st.markdown(f"[{bonsai.TITLE}]({bonsai.MODEL_URL}) · Apache-2.0")
        return bonsai.MODEL_ID
    notes: dict[str, str] = {}
    if ss.engine == "hf":
        info = {e["id"]: e for e in hosted}
        ids = list(info) or [current or "openai/gpt-oss-120b"]
        notes = {i: "recommended" for i in ids if info.get(i, {}).get("curated")}
    elif ss.found.get(ss.engine):
        ids = [m.id for m in ss.found[ss.engine]]
        notes = {m.id: m.note() for m in ss.found[ss.engine]}
    else:
        ids = list(engines.ENDPOINTS[ss.engine].suggested)
    typed = "(type a model id)"
    if ss.engine != "hf":
        ids.append(typed)
    if current not in ids or current == typed:
        ss.typed, ss.choice = "" if current == typed else current, ids[0] if ss.engine == "hf" or not current else typed
    else:
        ss.choice = current

    def chosen():
        ss.model = "" if ss.choice == typed else ss.choice
    choice = kept(st.selectbox, label, "choice", ids, changed=chosen, format_func=lambda i: f"{i} ({notes[i]})" if notes.get(i) else i)
    if choice != typed:
        return choice
    return kept(st.text_input, "Model id", "typed", changed=lambda: ss.update(model=ss.typed.strip()), placeholder="e.g. qwen3:8b").strip()


def failure(e: Exception) -> str:
    if isinstance(e, net.HTTPError):
        if "third_party_data_sharing_blocked" in e.body:
            return "Together AI passes this model's questions to another company, and your account does not allow that. Choose another model."
        hint = {401: "Check the key, or sign in again.", 402: "The provider account is out of credit.", 404: "The provider does not serve this model now.",
                429: "The provider is busy. Wait a minute.", 503: "It is overloaded, or nobody is donating compute right now."}.get(e.status, "")
        return f"The model did not answer ({e.message()}). {local.is_local(e.url) and local.hint(e) or hint}"
    if isinstance(e, bonsai.BonsaiError):
        return "You stopped Bonsai. It starts again with your next question." if str(e) == "stopped" else f"Bonsai stopped: {e}. Reload the page and try again."
    if isinstance(e, engines.Stalled):
        return f"The model stopped: {e}. Nothing it wrote is shown. Try again, or choose another model."
    return f"The model could not be reached ({type(e).__name__}). If it runs on your computer, check that it is running, then press “Find models on this computer” under “Answered by”."


async def find() -> None:
    """Ask the chosen service, or this computer, which models it has."""
    try:
        if ss.engine == "custom" and local.is_local(ss.custom_url):
            servers = await local.find(ss.custom_url, state.key_for("custom"))
            ready = [x for x in servers if x.models]
            on, memory = local.system()
            if not ready:
                ss.found["custom"], ss.model, ss.note = [], "", local.advice(servers, os.environ.get("DRAIML_ORIGIN", ""), on, bool(os.environ.get("DRAIML_FRAMED")))
                return
            mine = next((x for x in ready if x.url == ss.custom_url.replace("127.0.0.1", "localhost").rstrip("/")), ready[0])
            ss.custom_url, ss.found["custom"] = mine.url, mine.models
            ids, wanted = [m.id for m in mine.models], ss.model
            if wanted not in ids:
                ss.model = f"{wanted}:latest" if f"{wanted}:latest" in ids else local.best(mine.models, memory)
            here = sum(not m.cloud for m in mine.models)
            others = ", ".join(f"{x.name or 'another'} at {x.url}" for x in ready if x is not mine)
            ss.note = (f"{mine.name or 'Your server'} at {mine.url}: {here} on this computer" + (f", {len(mine.models) - here} on ollama.com" if here < len(mine.models) else "") + "."
                       + ("" if here else " None of these runs on this computer.") + (f" Also running: {others}." if others else ""))
            if wanted and wanted != ss.model and f"{wanted}:latest" != ss.model:
                ss.note = (f"**{wanted} is not on this computer yet.** " + (f"In a terminal, run:\n```\nollama pull {wanted}\n```\nThen press **Find models on this computer** and choose it." if mine.name == "Ollama" else "")
                           + (f" Until then, {ss.model} answers." if ss.model else ""))
            return
        ss.found[ss.engine] = await engines.find_models(ep, state.key_for(ss.engine), ss.custom_url if ss.engine == "custom" else None)
        ss.note = f"{len(ss.found[ss.engine])} models."
    except Exception as e:  # noqa: BLE001
        ss.note = failure(e)


with controls:
    m1, m2 = st.columns([5, 2], vertical_alignment="center")
    who = st.popover("Add models" if ss.mode == "causes" else f"Answered by {engines.ENDPOINTS[ss.engine].short}")

with who:
    labels = {k: v.label for k, v in engines.ENDPOINTS.items()}

    def new_engine():   # a model id from one provider means nothing to another
        e = engines.ENDPOINTS[ss.engine]
        first = ss.found[ss.engine][0].id if ss.found.get(ss.engine) else e.suggested[0] if e.suggested else "openai/gpt-oss-120b" if ss.engine == "hf" else ""
        ss.model, ss.note = first, ""
    kept(st.selectbox, "Who answers", "engine", list(labels), changed=new_engine, format_func=labels.get)
    ep = engines.ENDPOINTS[ss.engine]
    def note() -> None:
        if ss.get("note"):
            (st.info if "**" in ss.note else st.caption)(ss.note)      # steps to follow, or a plain count

    def key_field() -> None:
        ss.api_keys.setdefault(ss.engine, "")
        kept(st.text_input, ep.key_label, ss.engine, store=ss.api_keys, type="password", help=ep.key_help)
        ss.api_keys[ss.engine] = ss.api_keys[ss.engine].strip()
        st.caption("The key stays in this tab and is sent only to " + ("the address above." if ss.engine == "custom" else f"{ep.short}."))
    if ep.needs_key:
        if ss.engine == "hf" and ss.get("hf_oauth"):
            st.caption(f"Signed in as {ss.hf_user or 'a Hugging Face user'}. Calls bill that account.")
        elif ep.base_url:
            key_field()
    hosted = await catalogue.hosted_engines() if ss.engine == "hf" or (ss.mode == "causes" and state.key_for("hf")) else []  # noqa: F704
    if ss.engine == "custom":
        if not ss.get("looked") and local.is_local(ss.custom_url):      # choosing "this computer" is the request to look on it
            ss.looked = True
            with st.spinner("Looking for models on this computer…"):
                await find()  # noqa: F704
            st.rerun()
        note()
    ss.model = pick_model("Model", ss.model, "pick", hosted)
    if ss.engine == "ollama" and not ep.base_url:
        st.info("Ollama cloud does not accept questions from a web page. Two ways to use it: run drAIML on your computer (`python3 serve.py`), or sign in with "
                "`ollama signin` and choose **This computer** here. Your own Ollama then lists its cloud models too.")
    where_to, sentence = engines.where(ss.engine, ss.model, ss.custom_url, known(ss.engine, ss.model))
    (st.success if where_to in (engines.BROWSER, engines.LOCAL) else st.warning)(sentence)
    if known(ss.engine, ss.model) and known(ss.engine, ss.model).open is False:
        st.caption("This model is not open. Nobody outside the company that makes it can inspect it.")
    if ss.model and not ep.terse and engines.is_small(ss.engine, ss.model, known(ss.engine, ss.model)):
        st.caption("A small model, or one of unknown size: it chooses the sources' sentences and does not write its own.")
    if ep.lists and ep.base_url and st.button("Find models on this computer" if ss.engine == "custom" else f"List {ep.short}'s models", disabled=ep.needs_key and not state.key_for(ss.engine)):
        await find()  # noqa: F704
        st.rerun()
    if ss.engine == "custom":
        with st.expander("Address and key", expanded=not local.is_local(ss.custom_url)):
            kept(st.text_input, "Address (OpenAI-compatible, ends in /v1)", "custom_url")
            key_field()
    else:
        note()
    if ss.engine == "bonsai" and bonsai.available():
        bs = await bonsai.status()  # noqa: F704
        st.caption("Ready." if bs.get("loaded") else "Saved in this browser; starts with your first question." if bs.get("cached")
                   else f"Downloads once ({bonsai.SIZE_MB} MB) after you accept the agreement.")
        if st.button("What Bonsai uses on this computer", help="Processor cores, graphics card, memory, and removing it."):
            bonsai.open_controls()
    with st.expander("Settings"):
        k_evidence = st.slider("Passages to read", 3, 10, 6)
        temperature = st.slider("Temperature", 0.0, 1.0, 0.2, 0.05)
        max_tokens = st.select_slider("Longest answer (tokens)", [512, 1024, 1500, 2048, 4096], 1500)
        auto = st.toggle("Search open sources without asking", False,
                         help="When the corpus has no good evidence, send the search words to Europe PMC and openFDA at once.")
    if ss.history:
        a, b = st.columns(2)
        if a.button("Clear", use_container_width=True):
            ss.history, ss.gap, ss.queue = [], None, None
            st.rerun()
        b.download_button("Save", consult.transcript_markdown(ss.history), "draiml.md", "text/markdown", use_container_width=True)

# ── mode and reader: visible on a phone too ──
def choose(name: str) -> None:
    if ss[f"{name}_pick"] is None:  # a second tap clears the choice; keep it instead
        ss[f"{name}_pick"] = ss[name]
    ss[name] = ss[f"{name}_pick"]


for col, name, text, options, show in ((m1, "mode", "Kind of question", list(consult.MODES), lambda k: consult.MODES[k]["label"]),
                                       (m2, "audience", "Written for", ["patient", "clinician"], str.capitalize)):
    ss.setdefault(f"{name}_pick", ss[name])
    col.segmented_control(text, options, format_func=show, key=f"{name}_pick", on_change=choose, args=(name,), label_visibility="collapsed")


# ── the panel: which models look at a description together ──
members: list[str] = []
if ss.mode == "causes":
    with controls:
        options = panel_options(hosted)
        ss.panel_pick = [v for v in ss.get("panel_pick", ss.get("panel", options[:1])) if v in options]  # its own key: a changing default loses picks
        members = st.multiselect("Models on the panel", options, key="panel_pick", max_selections=panel.MAX_VOICES, format_func=label,
                                 placeholder="No model yet: the sources answer alone",
                                 help="Each model suggests causes by itself, then says which of the others' suggestions do not fit. Only causes that a source backs are shown.")
        ss.panel = members
        twice = [v for n, v in enumerate(members) if engines.same(v) in [engines.same(x) for x in members[:n]]]
        if twice:   # one model asked twice would look like two that agree
            members = [v for v in members if v not in twice]
            st.caption(f"{', '.join(label(v) for v in twice)} is the same model as another on the panel, so it is left out.")
        away = [label(v) for v in members if place(v) in (engines.REMOTE, engines.VISITOR)]
        if away:
            st.warning(f"What you describe is sent to: {', '.join(away)}. Leave out anything that identifies you.")
        elif len(options) < 3:
            st.caption("The sources and Bonsai work together on this device. To add larger models, open “Add models” and "
                       "choose this computer, or a service you have a key for.")


def ask(question: str, **kw) -> None:
    ss.queue = {"question": question, **kw}


# ── drawing one answer ──
def draw(m: dict, i: int, question: str) -> None:
    kind = m.get("kind", "answer")
    last = i == len(ss.history) - 1
    who = {"causes": f"{len(m['voices'])} voices: the sources and {len(m['voices']) - 1} models" if len(m.get("voices", [])) > 2 else "from " + " and ".join(x for x in (", ".join(m.get("voices", [])[:-1]), (m.get("voices") or [""])[-1]) if x), "answer": ("chosen with " if m.get("quoted") else "written by ") + (m.get("model") or "a model").split("/")[-1]}.get(kind, "")
    st.html(ui.window_head(kind, who))
    if kind == "emergency":
        st.error(m["content"])
        if m.get("raised"):
            st.caption(f"Raised by {', '.join(m['raised'])}, not by drAIML's fixed emergency rules. Models can be wrong in both directions. If you are unsure, call.")
        if m.get("cards"):
            st.markdown("**While you wait for help**")
            st.html(firstaid.page(m["cards"]))
            licence()
        st.button("This is not an emergency. Show possible causes." if m.get("raised") else "This is not happening now. Answer my question.", key=f"notnow_{i}", on_click=ask, args=(question,), kwargs={"not_now": True}, disabled=not last)
        return
    if kind == "firstaid":
        draw_firstaid(m, i, question, last)
        return
    if m.get("notice"):
        st.warning(m["notice"])
    if kind == "causes":
        draw_causes(m, i, question, last)
        return
    hits = m.get("hits") or []
    page = ui.leaflet(m["content"], hits)
    if page:
        st.html(page)
    else:
        st.markdown(m["content"])
    used = {int(n) for n in re.findall(r"\[(\d{1,2})\]", m["content"])}
    if hits:
        st.html(ui.source_bar(hits, used))
    if kind == "answer":
        if m.get("quoted"):
            st.caption("The highlighted sentences are the sources' own words. Doses are left out: read them in the sources below, or ask a pharmacist.")
        grade = f"The strongest source here is: {m['grade'].lower() if m['grade'][1:2].islower() else m['grade']}." if m.get("grade") else "No source is cited."
        count = "" if m.get("quoted") else f" {m['supported']} of {m['claims']} sentences cite a source."
        st.caption(f"{grade}{count} Checked against its sources, not by a clinician.")
        if m["removed"]:
            with st.expander(f"Removed before you saw it: {len(m['removed'])}"):
                for x in m["removed"]:
                    st.markdown(f"- ~~{ui.esc(x['text'])}~~  \n  {x['why']}")
    if hits:
        with st.expander(f"Sources ({len(hits)})", expanded=False):
            for h in hits:
                ui.passage(h, h["rank"], legs=ss.audience == "clinician")
            if ss.audience == "clinician":
                st.caption(f"RAGE: {m.get('legs', '')}")
        st.html(ui.action_bar(share.response_text(m, question), f"draiml-answer-{i}.txt"))
    if m.get("receipt"):
        st.caption(m["receipt"])
    if last and kind == "evidence":
        more_detail(i, question)


def licence() -> None:
    st.caption(f"{firstaid.UK}  \nInformation from the NHS website is licensed under the [Open Government Licence v3.0]({firstaid.OGL}). The NHS has not reviewed drAIML.")


def more_detail(i: int, question: str, example: str = "it started yesterday after a fall, and I can still walk") -> None:
    with st.form(f"more_{i}", border=False):
        more = st.text_input("Tell me more: what happened, when it started, and what else you feel", placeholder=f"for example: {example}")
        if st.form_submit_button("Look again") and more.strip():
            ask(f"{question.rstrip(' .?!')}. {more.strip()}")
            st.rerun()


def draw_firstaid(m: dict, i: int, question: str, last: bool) -> None:
    """The conclusion first, then the steps and warning signs in the source's words, then what drAIML needs to know."""
    found = m["cards"]
    asks = firstaid.asked(found)
    st.html(f'<p class="conclusion">{ui.esc(firstaid.TOPICS[found[0]].lead)}</p>')
    if asks:
        st.markdown(f"**{asks[0]}** The advice differs, so both are below.")
        if last:
            for col, (name, adds) in zip(st.columns(len(asks[1])), asks[1].items()):
                col.button(name, key=f"which_{i}_{name}", use_container_width=True, on_click=ask, args=(f"{question.rstrip(' .?!')}. {adds}",), kwargs={"chosen": True})
    st.warning(m["notice"])
    st.html(firstaid.page(found))
    st.caption("The summary at the top is drAIML's. The steps and warning signs are the source's own words. No model wrote any of this.")
    licence()
    st.html(ui.action_bar(firstaid.text(found), f"draiml-first-aid-{i}.txt"))
    if last:
        a, b = st.columns(2)
        a.button("A warning sign applies", key=f"warn_{i}", use_container_width=True, on_click=ask, args=(question,), kwargs={"warning": True})
        b.button("Look further in the sources", key=f"deeper_{i}", use_container_width=True, on_click=ask, args=(question,), kwargs={"deeper": True})
        more_detail(i, question)


def draw_causes(m: dict, i: int, question: str, last: bool) -> None:
    if m["causes"]:
        st.html(ui.causes_page(m))
    else:
        st.markdown(m["content"])
    if m["raise"]:
        st.warning(f"A model also named {', '.join(m['raise'])} as dangerous. The sources do not link it to what you wrote, so it has no quotation here. "
                   "Ask a clinician about it.")
    if m["asks"]:
        st.markdown("**A clinician may ask**\n" + "\n".join(f"- {ui.esc(q)}" for q in m["asks"]))
        st.caption("Written by the models, not taken from a source.")
    if m["left"]:
        with st.expander(f"Suggested but not shown as causes: {len(m['left'])}"):
            for x in m["left"]:
                st.markdown(f"- {ui.esc(x['text'])}: {x['why']}")
    for e in m["errors"]:
        st.caption(e)
    if m["causes"]:
        st.html(ui.action_bar(share.response_text(m, question), f"draiml-causes-{i}.txt"))
    if last:
        with st.form(f"more_{i}", border=False):
            more = st.text_input("Add or correct a detail", placeholder="for example: it started on Monday, and I have no fever")
            if st.form_submit_button("Look again") and more.strip():
                ask(f"{question.rstrip(' .')}. {more.strip()}")
                st.rerun()


def asked(question: str) -> None:
    st.html(f'<h2 class="asked">{ui.esc(question)}</h2>')


NOTICE = safety.triage("I feel unwell today and my body aches").notice()  # the standing advice above anything about a person
last_q = ""
for i, m in enumerate(ss.history):
    if m["role"] == "user":
        last_q = m["content"]
    if m["role"] == "user":
        asked(m["content"])
    else:
        with st.chat_message("assistant"):
            draw(m, i, last_q)


# ── the turn ──
def no_answer(why: str, hits: list, question: str) -> str:
    """What to say when there is no checked answer: the sources' best sentences, or plainly that they do not answer it."""
    best = consult.review("", hits, question, True).text
    return f"{why} " + (f"This is what the sources say:\n\n{best}" if best else
                        "**The sources found do not answer this clearly.** Tell me more below, or ask a pharmacist, a nurse advice line or a clinician. What was found is under Sources.")


async def start_bonsai() -> bool:
    with st.status("Getting Bonsai ready…") as box:
        try:
            await bonsai.ensure(lambda text, frac: box.update(label=f"Bonsai: {text}"))
        except bonsai.BonsaiError as e:
            box.update(label="Bonsai was not started" + ("" if str(e) == "declined" else f": {e}"), state="error")
            return False
        box.update(label="Bonsai is ready in this browser", state="complete")
    return True


async def write(p: consult.Prepared, key) -> tuple[str, str]:
    """The model's text, read to the end before anything is shown. Returns (text, receipt)."""
    text, receipt, note = "", "", st.empty()
    mine = ss.engine == "custom" and engines.where(ss.engine, ss.model, ss.custom_url, known(ss.engine, ss.model))[0] == engines.LOCAL
    note.caption("Your computer is loading the model and reading the sources. The first answer takes longest." if mine else
                 "Writing… the answer appears once it has been checked.")
    thinking = False
    async for kind, d in engines.stream_chat(ep, ss.model, p.messages, key=key, base_url=ss.custom_url if ss.engine == "custom" else None,
                                             max_tokens=max_tokens, temperature=temperature):
        if kind == "content":
            text += d
            if len(text) % 5 == 0:
                note.caption(f"Writing… {len(text.split())} words. The answer appears once it has been checked.")
        elif kind == "reasoning" and not thinking:
            thinking = True
            note.caption("Thinking… the answer appears once it has been checked.")
        elif kind == "receipt":
            receipt = d
    note.empty()
    return engines.split_think(text)[1], receipt


UNCHECKED = "The model could not check whether this is an emergency."


async def second_reader(question: str, key) -> bool | None:
    """The rules miss most emergencies worded in new ways, so the model is asked one question before it answers.
    None if it could not say: the page then says so, and the advice above the answer still stands."""
    text = ""
    with st.spinner("Checking whether this could be an emergency…"):
        try:
            async for kind, d in engines.stream_chat(ep, ss.model, safety.reader_messages(question, ep.terse), key=key,
                                                     base_url=ss.custom_url if ss.engine == "custom" else None,
                                                     max_tokens=safety.reader_room(ep.terse), temperature=0.0):
                text += d if kind == "content" else ""
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 — the answer itself will report the same failure
            return None
    said = engines.split_think(text)[1]
    return safety.reader_alarm(said) if said.strip() else None


def member(v: str) -> council.Member:
    engine, _, model = v.partition("|")
    return council.Member(engine, model, label(v), state.key_for(engine), ss.custom_url if engine == "custom" else None, small(v))


async def causes(question: str, who: list[council.Member], not_now: bool) -> dict:
    t, silent = safety.triage(question), []
    if who and not not_now:
        with st.spinner("Checking whether this could be an emergency…"):
            raised, silent = await council.alarm(question, who)
        if raised:
            return {"role": "assistant", "kind": "emergency", "content": t.banner(), "raised": raised}
    index = await state.evidence_index()
    if index is None:
        return {"role": "assistant", "kind": "evidence", "content": "The corpus could not be loaded, so drAIML has nothing to answer from."}
    r = await council.causes(index, question, who, st.spinner)
    names, asks = [v.name for v in r.voices], panel.questions(r.voices)
    text = panel.as_text(r.causes, asks, len(names)) if r.causes else (
        "**No source links what you wrote to a condition.** That does not mean nothing is wrong. Describe what you feel, where, and for how long, "
        "or ask a clinician." if panel.symptoms(question) else "**Describe what you feel.** For example: itchy rash between my fingers, worse at night.")
    return {"role": "assistant", "kind": "causes", "content": text, "voices": names, "asks": asks,
            "notice": (f"{', '.join(w for w, _ in silent)} could not check whether this is an emergency. " if silent else "") + (t.notice() or NOTICE), "hits": [],
            "errors": [f"{who} did not answer. {failure(e)}" for who, e in r.errors], "model": ", ".join(names),
            "left": [x for x in r.left if not x["urgent"]], "raise": [x["text"] for x in r.left if x["urgent"]],
            "causes": [{"name": c.name, "url": c.hit.url, "quotes": c.quotes, "said": c.said, "voices": c.voices, "doubts": c.doubts,
                        "urgent": c.urgent, "danger": c.danger} for c in r.causes]}


async def turn(question: str, *, not_now: bool = False, terms: str = "", new: bool = True, deeper: bool = False, chosen: bool = False) -> None:
    """deeper: the first aid card has been read, and the person wants the search and the model as well.
    chosen: a button said which first aid card it is."""
    past = ss.history if new else ss.history[:-2] if deeper else ss.history[:-1]
    if new:
        ss.history.append({"role": "user", "content": question})
        past = ss.history[:-1]
        asked(question)
    quotes = engines.is_small(ss.engine, ss.model, known(ss.engine, ss.model))
    with st.chat_message("assistant"):
        # triage needs nothing downloaded, so it comes before the corpus
        t = consult.triage(question)
        if t.emergency and not not_now:
            ss.history.append({"role": "assistant", "kind": "emergency", "content": t.banner(), "cards": firstaid.match(question, emergency=True)})
            ss.gap = None
            return
        aid = firstaid.match(question) if ss.mode in ("general", "physiotherapy") and not deeper else []
        card = {"role": "assistant", "kind": "firstaid", "cards": aid, "content": firstaid.text(aid), "notice": t.notice() or NOTICE}
        if aid and (chosen or not_now or not firstaid.long(question)):
            ss.history.append(card)
            ss.gap = None
            return
        if ss.mode == "causes":
            who = list(members)
            if any(v.startswith("bonsai|") for v in who) and not await start_bonsai():
                who = [v for v in who if not v.startswith("bonsai|")]
            ss.gap = None
            ss.history.append(await causes(question, [member(v) for v in who], not_now))
            return
        key = state.key_for(ss.engine)
        ready = not (ep.needs_key and not key) and bool(ss.model)
        early = st.empty()

        def show_early(p: consult.Prepared, note: str) -> None:
            page = ui.leaflet(consult.review("", p.hits, question, True).text, [h.__dict__ for h in p.hits]) if p.coverage and p.coverage.ok else ""
            if page:
                with early.container():
                    if t.notice():
                        st.warning(t.notice())
                    st.caption(note)
                    st.html(page)
        if aid and ss.engine == "bonsai":      # first aid does not wait for a download: without the model's check, the page says so
            ready = bonsai.available() and bool((await bonsai.status()).get("loaded"))
        elif ss.engine == "bonsai":
            if bonsai.available() and not (await bonsai.status()).get("loaded") and (index := await state.evidence_index()):
                # nobody should wait for a download to read what the search already has
                show_early(consult.prepare(question, past, index, k=k_evidence, audience=ss.audience, mode=ss.mode, compact=True, not_now=not_now),
                           "What the search found first. Bonsai is getting ready, and may change the choice.")
            ready = bonsai.available() and await start_bonsai()
        checked = await second_reader(question, key) if ready and t.personal and not not_now else False
        if checked:
            ss.history.append({"role": "assistant", "kind": "emergency", "content": t.banner()})
            ss.gap = None
            return
        if aid:
            ss.history.append({**card, "notice": f"{UNCHECKED} {card['notice']}" if checked is None or not ready else card["notice"]})
            ss.gap = None
            return
        index = await state.evidence_index()
        if index is None:
            ss.history.append({"role": "assistant", "kind": "evidence", "content": "The corpus could not be loaded, so drAIML has nothing to answer from."})
            return
        report = {}
        args = dict(k=k_evidence, audience=ss.audience, mode=ss.mode, compact=quotes, not_now=not_now)
        p = consult.prepare(question, past, index, **args)
        if not p.coverage.ok and (terms or auto):
            terms = terms or gaps.suggest(p.coverage)
            with st.spinner(f"Searching Europe PMC and openFDA for “{terms}”…"):
                found, report = await ingest.live(terms)
            index.add_live(found)
            p = consult.prepare(question, past, index, **args)
            if not p.coverage.ok and found:  # the person's own words for it may differ from the question's
                hits, env = rag.search(index, terms, k_evidence)
                cov = rag.coverage(index, terms, hits)
                if cov.ok:
                    p.hits, p.envelope, p.coverage = hits, env, cov
                    p.messages = consult.messages(question, past, hits, mode=ss.mode, audience=ss.audience, compact=quotes)
        base = {"role": "assistant", "notice": f"{UNCHECKED} {t.notice()}" if checked is None else t.notice(), "hits": [h.__dict__ for h in p.hits],
                "legs": ui.legs_line(p.envelope)}
        if not p.coverage.ok and ss.mode != "psychotherapy":
            words = terms or gaps.suggest(p.coverage)
            tried = " · ".join(f"{k}: {v}" for k, v in report.items())
            if report:
                text = f"**No good evidence found.** drAIML searched its corpus and open sources for “{words}” ({tried}), and will not guess."
            else:
                text = "**The corpus does not cover this well.** drAIML will not guess."
            ss.gap = {"question": question, "terms": words, "tried": bool(report)}
            ss.history.append({**base, "kind": "gap", "content": text, "hits": []})
            return
        ss.gap = None
        if not ready:
            ss.history.append({**base, "kind": "evidence", "content": ("**Bonsai is not running." if ss.engine == "bonsai" else "**No model is set up.") + "** " + no_answer("", p.hits, question).strip()})
            return
        if quotes or ss.engine == "custom":  # the search already has good sentences; the model can take minutes on a slow device
            show_early(p, "What the search found first. The model is still reading, and " + ("may change the choice." if quotes else "its answer will replace this."))
        try:
            text, receipt = await write(p, key)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 — shown to the person, never stored as an answer
            ss.history.append({**base, "kind": "evidence", "content": no_answer(failure(e), p.hits, question)})
            return
        v = consult.review(text, p.hits, question, quotes)
        if not v.text or (not v.answered and ss.mode != "psychotherapy"):
            ss.history.append({**base, "kind": "evidence", "content": no_answer("The model's answer did not rest on the sources, so it is not shown.", p.hits, question)})
            return
        ss.history.append({**base, "kind": "answer", "content": v.text, "model": ss.model, "receipt": receipt, "removed": v.removed,
                           "claims": v.claims, "supported": v.supported, "grade": rag.GRADES[v.grade][1] if v.grade else "", "quoted": quotes})


if ss.queue:
    job, ss.queue = ss.queue, None
    if ss.history and ss.history[-1]["role"] == "assistant" and (job.get("not_now") or job.get("terms")):
        ss.history.pop()  # this turn answers the same question again
        await turn(job["question"], not_now=True, terms=job.get("terms", ""), new=False)  # noqa: F704
    elif job.get("warning"):
        t = safety.Triage(True)
        ss.history.append({"role": "assistant", "kind": "emergency", "content": t.banner()})
    elif job.get("deeper"):
        await turn(job["question"], new=False, deeper=True)  # noqa: F704
    else:
        await turn(job["question"], chosen=job.get("chosen", False))  # noqa: F704
    st.rerun()

if ss.gap and ss.history and ss.history[-1].get("kind") == "gap":
    with st.container(border=True):
        st.markdown("**Search open medical literature?**" if not ss.gap["tried"] else "**Try other words?**")
        words = st.text_input("Only these words are sent, to Europe PMC and openFDA. Change them, and remove anything personal.", ss.gap["terms"])
        words = ingest.safe_terms(words)
        c1, c2 = st.columns(2)
        c1.button("Search", type="primary", use_container_width=True, disabled=not words, on_click=ask, args=(ss.gap["question"],), kwargs={"terms": words})
        c2.link_button("Report this gap (public)", gaps.report_url(words), use_container_width=True, help="Opens a GitHub issue holding only these words.")

if ss.history:
    prompt = st.chat_input("Describe something else" if ss.mode == "causes" else "Ask another question")
else:
    prompt = first.chat_input("Describe what you feel, where, and for how long" if ss.mode == "causes" else "Type your question", key="first_question")
    with st.container(key="examples", gap=None):
        st.caption("Or start with one of these")
        for ex in consult.MODES[ss.mode]["examples"]:
            st.button(ex, use_container_width=True, on_click=ask, args=(ex,))

if prompt:
    ask(prompt)
    st.rerun()
