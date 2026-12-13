import asyncio
import re

import streamlit as st

from draiml import bonsai, catalogue, consult, engines, gaps, ingest, net, panel, rag, safety, share, state, ui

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
ANSWERS = {"bonsai": "Bonsai, on this device", "dmind": "donated computers (not private)", "hf": "Hugging Face", "groq": "Groq",
           "together": "Together AI", "custom": "your own endpoint"}


SMALL = ("bonsai", "dmind")


def label(v: str) -> str:
    """A panel member, "engine|model", as a person reads it."""
    engine, _, model = v.partition("|")
    return "Bonsai" if engine == "bonsai" else f"{model.split('/')[-1]} ({engines.ENDPOINTS[engine].label.split(' (')[0].split(' · ')[0]})"


def panel_options(hosted: list[dict]) -> list[str]:
    """Models that could answer now: Bonsai in the browser, and those of every service the person has a key for."""
    out = [f"bonsai|{bonsai.MODEL_ID}"] if bonsai.available() else []
    if state.key_for("hf"):
        out += [f"hf|{e['id']}" for e in hosted if e["curated"] and not e["vision"]]
    for k in ("groq", "together"):
        if state.key_for(k):
            out += [f"{k}|{m}" for m in engines.ENDPOINTS[k].suggested]
    return out + [f"custom|{m}" for m in ss.get("own_models", [])]


def pick_model(label: str, current: str, key: str, hosted: list[dict]) -> str:
    if ss.engine == "bonsai":
        st.markdown(f"[{bonsai.TITLE}]({bonsai.MODEL_URL}) · Apache-2.0")
        return bonsai.MODEL_ID
    if ss.engine == "hf":
        info = {e["id"]: e for e in hosted}
        ids = list(info) or [current or "openai/gpt-oss-120b"]
        return st.selectbox(label, ids, index=ids.index(current) if current in ids else 0, key=key,
                            format_func=lambda i: ("★ " if info.get(i, {}).get("curated") else "") + i)
    opts = [*engines.ENDPOINTS[ss.engine].suggested, "(type a model id)"]
    choice = st.selectbox(label, opts, index=opts.index(current) if current in opts else len(opts) - 1, key=key + "_sel")
    if choice != "(type a model id)":
        return choice
    return st.text_input("Model id", value="" if current in opts else current, key=key + "_txt", placeholder="e.g. qwen3:8b").strip()


with controls:
    m1, m2 = st.columns([5, 2], vertical_alignment="center")
    who = st.popover("Add models" if ss.mode == "causes" else f"Answered by {ANSWERS[ss.engine]}")

with who:
    labels = {k: v.label for k, v in engines.ENDPOINTS.items()}
    before = ss.engine
    ss.engine = st.selectbox("Who answers", list(labels), index=list(labels).index(ss.engine), format_func=labels.get)
    ep = engines.ENDPOINTS[ss.engine]
    if ss.engine != before:  # a model id from one provider means nothing to another
        ss.model = ep.suggested[0] if ep.suggested else ("openai/gpt-oss-120b" if ss.engine == "hf" else "")
        for w in ("pick", "pick_sel", "pick_txt"):
            ss.pop(w, None)
    hosted = await catalogue.hosted_engines() if ss.engine == "hf" or (ss.mode == "causes" and state.key_for("hf")) else []  # noqa: F704
    if ss.engine == "custom":
        ss.custom_url = st.text_input("Address (OpenAI-compatible /v1)", ss.custom_url)
    ss.model = pick_model("Model", ss.model, "pick", hosted)
    place, sentence = engines.where(ss.engine, ss.model, ss.custom_url)
    (st.success if place in ("this computer", "your endpoint") else st.warning)(sentence)
    if ss.engine == "bonsai" and bonsai.available():
        bs = await bonsai.status()  # noqa: F704
        st.caption("Ready." if bs.get("loaded") else "Saved in this browser; starts with your first question." if bs.get("cached")
                   else f"Downloads once ({bonsai.SIZE_MB} MB) after you accept the agreement.")
        if (bs.get("cached") or bs.get("loaded")) and st.button("Remove Bonsai from this browser"):
            await bonsai.forget()  # noqa: F704
            st.rerun()
    if ss.engine == "custom" and st.button("Find the models at this address"):
        try:
            ss.own_models = await engines.list_endpoint_models(ep, state.key_for("custom"), ss.custom_url)  # noqa: F704
            st.caption(f"Found {len(ss.own_models)}. They can join the panel under Possible causes.")
        except Exception as e:  # noqa: BLE001
            st.caption(f"No list from that address ({type(e).__name__}). Check it, and that it allows this page (OLLAMA_ORIGINS).")
    with st.expander("Keys and settings"):
        if ep.needs_key or ss.engine == "custom":
            if ss.engine == "hf" and ss.get("hf_oauth"):
                st.caption(f"Signed in as {ss.hf_user or 'a Hugging Face user'}. Calls bill that account.")
            else:
                k = st.text_input(ep.key_label, value=ss.api_keys.get(ss.engine, ""), type="password", help=ep.key_help)
                ss.api_keys[ss.engine] = k.strip()
                st.caption("Kept in this tab only.")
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
        away = [label(v) for v in members if engines.where(v.partition("|")[0], v.partition("|")[2], ss.custom_url)[0] == "remote"]
        if away:
            st.warning(f"What you describe is sent to: {', '.join(away)}. Leave out anything that identifies you.")
        elif len(options) < 2:
            st.caption("The sources and Bonsai work together on this device. To add larger models, choose Hugging Face, Groq, Together or your own "
                       "endpoint under “Add models”, and sign in or enter a key.")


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
        st.button("This is not an emergency. Show possible causes." if m.get("raised") else "This is not happening now. Answer my question.", key=f"notnow_{i}", on_click=ask, args=(question,), kwargs={"not_now": True}, disabled=not last)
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
        with st.expander(f"Sources ({len(hits)})", expanded=kind == "evidence" and not page):
            for h in hits:
                ui.passage(h, h["rank"], legs=ss.audience == "clinician")
            if ss.audience == "clinician":
                st.caption(f"RAGE: {m.get('legs', '')}")
        st.html(ui.action_bar(share.response_text(m, question), f"draiml-answer-{i}.txt"))
    if m.get("receipt"):
        st.caption(m["receipt"])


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
async def start_bonsai() -> bool:
    with st.status("Bonsai · waiting for the agreement…") as box:
        try:
            await bonsai.ensure(lambda text, frac: box.update(label=f"Bonsai · {text}"))
        except bonsai.BonsaiError as e:
            box.update(label="Bonsai was not started" + ("" if str(e) == "declined" else f": {e}"), state="error")
            return False
        box.update(label="Bonsai is ready in this browser", state="complete")
    return True


async def write(p: consult.Prepared, key) -> tuple[str, str]:
    """The model's text, read to the end before anything is shown. Returns (text, receipt)."""
    text, receipt, note = "", "", st.empty()
    note.caption("Writing… the answer appears once it has been checked.")
    async for kind, d in engines.stream_chat(ep, ss.model, p.messages, key=key, base_url=ss.custom_url if ss.engine == "custom" else None,
                                             max_tokens=max_tokens, temperature=temperature):
        if kind == "content":
            text += d
            if len(text) % 5 == 0:
                note.caption(f"Writing… {len(text.split())} words. The answer appears once it has been checked.")
        elif kind == "receipt":
            receipt = d
    note.empty()
    return engines.split_think(text)[1], receipt


async def second_reader(question: str, key) -> bool:
    """The rules miss most emergencies worded in new ways, so the model is asked one question before it answers.
    If it cannot say, the advice above the answer still stands."""
    text = ""
    with st.spinner("Checking whether this could be an emergency…"):
        try:
            async for kind, d in engines.stream_chat(ep, ss.model, safety.reader_messages(question, ss.engine in ("bonsai", "dmind")), key=key,
                                                     base_url=ss.custom_url if ss.engine == "custom" else None,
                                                     max_tokens=12 if ss.engine in ("bonsai", "dmind") else 600, temperature=0.0):
                text += d if kind == "content" else ""
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 — the answer itself will report the same failure
            return False
    return safety.reader_alarm(engines.split_think(text)[1])


def failure(e: Exception) -> str:
    if isinstance(e, net.HTTPError):
        hint = {401: "Check the key, or sign in again.", 402: "The provider account is out of credit.", 404: "The provider does not serve this model now.",
                429: "The provider is busy. Wait a minute.", 503: "Nobody is donating compute right now."}.get(e.status, "")
        return f"The model did not answer ({e.message()}). {hint}"
    if isinstance(e, bonsai.BonsaiError):
        return f"Bonsai stopped: {e}. Reload the page and try again."
    return f"The model could not be reached ({type(e).__name__}). For your own endpoint, check the address and that it allows this page (OLLAMA_ORIGINS)."


async def say(v: str, messages: list[dict], limit: int, warmth: float = 0.2) -> str:
    """One panel member's whole reply, without its reasoning."""
    engine, _, model = v.partition("|")
    text = ""
    async for kind, d in engines.stream_chat(engines.ENDPOINTS[engine], model, messages, key=state.key_for(engine),
                                             base_url=ss.custom_url if engine == "custom" else None, max_tokens=limit, temperature=warmth):
        text += d if kind == "content" else ""
    return engines.split_think(text)[1]


async def everyone(who: list[str], messages, limit, warmth: float = 0.2) -> list:
    """Ask every member at once. A member that fails returns its error; the others go on."""
    out = await asyncio.gather(*(say(v, messages(v), limit(v), warmth) for v in who), return_exceptions=True)
    for x in out:
        if isinstance(x, asyncio.CancelledError):
            raise x
    return out


async def causes(question: str, who: list[str], not_now: bool) -> dict:
    """Alarm check by every member, suggestions by every member and the search, then each model's doubts about the joint list."""
    small = lambda v: v.partition("|")[0] in SMALL  # noqa: E731
    t = safety.triage(question)
    errors = []
    if who and not not_now:
        with st.spinner("Checking whether this could be an emergency…"):
            said = await everyone(who, lambda v: safety.reader_messages(question, small(v)), lambda v: 12 if small(v) else 600, 0.0)
        alarm = [label(v) for v, x in zip(who, said) if isinstance(x, str) and safety.reader_alarm(x)]
        if alarm:
            return {"role": "assistant", "kind": "emergency", "content": t.banner(), "raised": alarm}
    index = await state.evidence_index()
    if index is None:
        return {"role": "assistant", "kind": "evidence", "content": "The corpus could not be loaded, so drAIML has nothing to answer from."}
    wanted = panel.symptoms(question)
    voices = [panel.Voice(panel.SOURCES, panel.suggest(index, wanted))]
    if who and wanted:
        with st.spinner(f"Asking {', '.join(label(v) for v in who)}…"):
            for v, x in zip(who, await everyone(who, lambda v: panel.messages(question, small(v)), lambda v: 220 if small(v) else 2500)):
                if isinstance(x, Exception):
                    errors.append(f"{label(v)} did not answer. {failure(x)}")
                else:
                    voices.append(panel.read(label(v), x))
    found, left = panel.combine(index, question, voices)
    # only larger models review: a 1.7B model doubts at random
    judges = [v for v in who if not small(v) and label(v) in [x.name for x in voices]]
    if judges and len(found) > 1:
        with st.spinner("Each model is reviewing the others' suggestions…"):
            for v, x in zip(judges, await everyone(judges, lambda v: panel.doubt_messages(question, found), lambda v: 2500)):
                if isinstance(x, str):
                    names = panel.doubts(x, found)
                    for c in found:
                        if c.name in names and label(v) not in c.voices:   # doubting its own suggestion says nothing
                            c.doubts.append(label(v))
    names = [v.name for v in voices]
    asks = panel.questions(voices)
    text = panel.as_text(found, asks, len(names)) if found else (
        "**No source links what you wrote to a condition.** That does not mean nothing is wrong. Describe what you feel, where, and for how long, "
        "or ask a clinician." if wanted else "**Describe what you feel.** For example: itchy rash between my fingers, worse at night.")
    return {"role": "assistant", "kind": "causes", "content": text, "voices": names, "asks": asks, "errors": errors, "notice": t.notice() or NOTICE,
            "left": [x for x in left if not x["urgent"]], "raise": [x["text"] for x in left if x["urgent"]], "model": ", ".join(names), "hits": [],
            "causes": [{"name": c.name, "url": c.hit.url, "quotes": c.quotes, "said": c.said, "voices": c.voices, "doubts": c.doubts,
                        "urgent": c.urgent, "danger": c.danger} for c in found]}


async def turn(question: str, *, not_now: bool = False, terms: str = "", new: bool = True) -> None:
    past = ss.history if new else ss.history[:-1]
    if new:
        ss.history.append({"role": "user", "content": question})
        past = ss.history[:-1]
        asked(question)
    small = ss.engine in ("bonsai", "dmind")
    with st.chat_message("assistant"):
        # triage needs nothing downloaded, so it comes before the corpus
        t = consult.triage(question)
        if t.emergency and not not_now:
            ss.history.append({"role": "assistant", "kind": "emergency", "content": t.banner()})
            ss.gap = None
            return
        if ss.mode == "causes":
            who = list(members)
            if any(v.startswith("bonsai|") for v in who) and not await start_bonsai():
                who = [v for v in who if not v.startswith("bonsai|")]
            ss.gap = None
            ss.history.append(await causes(question, who, not_now))
            return
        key = state.key_for(ss.engine)
        ready = not (ep.needs_key and not key) and bool(ss.model)
        if ss.engine == "bonsai":
            ready = bonsai.available() and await start_bonsai()
        if ready and t.personal and not not_now and await second_reader(question, key):
            ss.history.append({"role": "assistant", "kind": "emergency", "content": t.banner()})
            ss.gap = None
            return
        index = await state.evidence_index()
        if index is None:
            ss.history.append({"role": "assistant", "kind": "evidence", "content": "The corpus could not be loaded, so drAIML has nothing to answer from."})
            return
        report = {}
        args = dict(k=k_evidence, audience=ss.audience, mode=ss.mode, compact=small, not_now=not_now)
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
                    p.messages = consult.messages(question, past, hits, mode=ss.mode, audience=ss.audience, compact=small)
        base = {"role": "assistant", "notice": t.notice(), "hits": [h.__dict__ for h in p.hits],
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
            ss.history.append({**base, "kind": "evidence", "content": "**No model is set up. This is what the sources say:**\n\n" + (consult.review("", p.hits, question, True).text or "Read the passages below.")})
            return
        early = st.empty()
        if small:  # the search already has good sentences; the model can take minutes on a slow device
            page = ui.leaflet(consult.review("", p.hits, question, True).text, base["hits"])
            if page:
                with early.container():
                    if base["notice"]:
                        st.warning(base["notice"])
                    st.caption("What the search found first. Bonsai is still reading, and may change the choice.")
                    st.html(page)
        try:
            text, receipt = await write(p, key)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 — shown to the person, never stored as an answer
            ss.history.append({**base, "kind": "evidence", "content": f"{failure(e)}\n\nHere is the evidence itself."})
            return
        v = consult.review(text, p.hits, question, small)
        if not v.text or (not v.answered and ss.mode != "psychotherapy"):
            ss.history.append({**base, "kind": "evidence", "content": "**The model's answer did not rest on the evidence, so it is not shown.** Here is the evidence itself."})
            return
        ss.history.append({**base, "kind": "answer", "content": v.text, "model": ss.model, "receipt": receipt, "removed": v.removed,
                           "claims": v.claims, "supported": v.supported, "grade": rag.GRADES[v.grade][1] if v.grade else "", "quoted": small})


if ss.queue:
    job, ss.queue = ss.queue, None
    if ss.history and ss.history[-1]["role"] == "assistant" and (job.get("not_now") or job.get("terms")):
        ss.history.pop()  # this turn answers the same question again
        await turn(job["question"], not_now=True, terms=job.get("terms", ""), new=False)  # noqa: F704
    else:
        await turn(job["question"])  # noqa: F704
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
