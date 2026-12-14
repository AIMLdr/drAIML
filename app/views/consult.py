import asyncio
import os
import re

import streamlit as st

from draiml import __version__, bonsai, catalogue, chooser, consult, context, council, crew, engines, exercises, firstaid, gaps, hub, ingest, library, panel, rag, safety, share, shelf, state, ui

state.init()
ss = st.session_state
ss.setdefault("mode", "general")
ss.setdefault("audience", "patient")
ss.setdefault("gap", None)      # {"question", "terms"}: a question waiting for a decision about searching
ss.setdefault("queue", None)    # work a button asked for: {"question", "not_now"?, "terms"?}

if not ss.history and not ss.queue:
    st.title("What do you want to look up?" if ss.audience == "clinician" else "What do you want to know about your health?")
    st.markdown("drAIML looks it up in openly licensed medicine and shows you where every sentence comes from.")
first = st.container()      # the question box, until there is a conversation; then it moves to the bottom of the page
controls = st.container()


# ── who answers: chosen in Admin ──
ep = chooser.endpoint()
known, small, place, label, failure = chooser.known, chooser.small, chooser.place, chooser.label, chooser.failure
hosted = await chooser.hosted_if(ss.mode == "causes" and chooser.has_key("hf"))  # noqa: F704


def admin() -> None:
    ss.drawer = "model"
    ss.to_admin = True


if ss.pop("to_admin", False):
    st.switch_page("views/admin.py")
with controls:
    m1, m2 = st.columns([5, 2], vertical_alignment="center")
    st.button("Add models in Admin" if ss.mode == "causes" else f"Answered by {chooser.name()}", key="who", on_click=admin, help="Change the model, keys and settings")
    at, sentence = chooser.where()
    if ss.mode != "causes" and at in (engines.REMOTE, engines.VISITOR):
        st.caption(sentence)
if ss.history:
    with controls.container(key="keep", width="content").popover("Save, or finish and remove"):
        st.markdown("**1. Save it on this device, if you want to come back to it**")
        lockable = context.can_lock()
        phrase = st.text_input("Passphrase (optional)", type="password", key="ctx_phrase", autocomplete="new-password",
                               help="The file is then encrypted before it is saved. Nobody can open it without the passphrase, and nobody can reset it.") if lockable else ""
        file = context.pack(ss.history, ss.mode, ss.audience, __version__)
        if phrase:
            file = await context.lock(file, phrase)  # noqa: F704
        st.download_button(f"Save {context.NAME}", file, context.NAME, "application/json", key="ctx_save", on_click="ignore")
        st.caption("Encrypted. Keep the passphrase: it cannot be recovered." if phrase else "Not encrypted: anyone who opens the file can read your questions.")
        st.download_button("Save as text, to read or print", consult.transcript_markdown(ss.history), "draiml.md", "text/markdown", on_click="ignore")
        st.markdown("**2. Remove everything from this browser**")
        st.caption("This removes the conversation, your keys and your library, and starts drAIML again. It does not remove files you saved, Bonsai, your settings or a sign-in. "
                   "Nor can it recall what you sent to a hosted model.")
        sure = st.checkbox("I have saved what I want to keep", key="ctx_sure")
        if st.button("Finish and remove", type="primary", disabled=not sure, key="ctx_finish"):
            bonsai.start_fresh()
            for k in list(ss):
                del ss[k]
            st.rerun()

# ── mode and reader: visible on a phone too ──
def choose(name: str) -> None:
    if ss[f"{name}_pick"] is None:  # a second tap clears the choice; keep it instead
        ss[f"{name}_pick"] = ss[name]
    if name == "audience" and ss[name] != ss.audience_pick:
        ss.offer = True                 # a new reader gets that reader's questions, even in the middle of a conversation
    ss[name] = ss[f"{name}_pick"]


for col, name, text, options, show in ((m1, "mode", "Kind of question", list(consult.MODES), lambda k: consult.MODES[k]["label"]),
                                       (m2, "audience", "Written for", ["patient", "clinician"], str.capitalize)):
    ss.setdefault(f"{name}_pick", ss[name])
    col.segmented_control(text, options, format_func=show, key=f"{name}_pick", on_change=choose, args=(name,), label_visibility="collapsed")


# ── the panel: which models look at a description together ──
members: list[str] = []
if ss.mode == "causes":
    with controls:
        options = chooser.panel_options(hosted)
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
            st.caption("The sources and Bonsai work together on this device. To add larger models, open Admin and "
                       "choose this computer, or a service you have a key for.")


def ask(question: str, **kw) -> None:
    """kw: not_now, terms, warning, deeper, chosen; or who and about, from the question field."""
    ss.offer = False
    ss.queue = {"question": question, **kw}


# ── drawing one answer ──
def draw(m: dict, i: int | str, question: str, last: bool) -> None:
    """last: what is pressed here starts the next turn, so only the last window has those buttons, and none while others are being written."""
    kind = m.get("kind", "answer")
    who = {"causes": f"{len(m['voices'])} voices: the sources and {len(m['voices']) - 1} models" if len(m.get("voices", [])) > 2 else "from " + " and ".join(x for x in (", ".join(m.get("voices", [])[:-1]), (m.get("voices") or [""])[-1]) if x), "answer": ("chosen with " if m.get("quoted") else "written by ") + (m.get("model") or "a model").split("/")[-1]}.get(kind, f"asked of {m['model'].split('/')[-1]}" if m.get("model") else "")
    st.html(ui.window_head(kind, who, m.get("id", "")))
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
    if m.get("moves"):
        with st.expander(f"Exercises, step by step ({len(m['moves']['moves'])})", expanded=kind != "answer" or ss.mode == "physiotherapy"):
            st.markdown(exercises.lead(m["moves"]))
            st.warning(exercises.STOP)
            st.html(exercises.page(m["moves"]))
            st.caption("The steps are the source's own words. No model chose or wrote them.")
            licence()
            st.html(ui.action_bar(exercises.text(m["moves"]), f"draiml-exercises-{i}.txt"))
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
if any(m.get("reopened") for m in ss.history):
    st.info(f"Reopened from a file saved {ss.get('ctx_saved') or 'earlier'}. drAIML has not checked these answers again, and cannot tell whether the file was changed. Ask again for today's sources.")
for i, m in enumerate(ss.history):
    if m["role"] == "user":
        last_q = m["content"]
    if m["role"] == "user":
        asked(m["content"])
    else:
        with st.chat_message("assistant"):
            draw(m, i, last_q, i == len(ss.history) - 1)


# ── the turn ──
def goes_on(question: str, past: list, index: rag.EvidenceIndex) -> bool:
    """The same subject as the question before."""
    prev = next((m["content"] for m in reversed(past) if m["role"] == "user"), "")
    return bool(prev) and (consult.topic(question, past) != question or library.same(question, prev, index))


def no_answer(why: str, hits: list, question: str) -> str:
    """What to say when there is no checked answer: the sources' best sentences, or plainly that they do not answer it."""
    best = consult.review("", hits, question, True).text
    return f"{why} " + (f"This is what the sources say:\n\n{best}" if best else
                        "**The sources found do not answer this clearly.** Tell me more below, or ask a pharmacist, a nurse advice line or a clinician. What was found is under Sources.")


async def write(p: consult.Prepared, key, ep: engines.Endpoint, model: str) -> tuple[str, str]:
    """The model's text, read to the end before anything is shown. Returns (text, receipt)."""
    text, receipt, note = "", "", st.empty()
    mine = ep.key == "custom" and engines.where(ep.key, model, ss.custom_url, known(ep.key, model))[0] == engines.LOCAL
    note.caption(("Bonsai reads one question at a time. This one is next." if ep.key == "bonsai" else f"{ep.short} is answering another question. This one is next.") if engines.waiting(ep) else "Your computer is loading the model and reading the sources. The first answer takes longest." if mine else
                 "Writing… the answer appears once it has been checked.")
    thinking = False
    async for kind, d in engines.stream_chat(ep, model, p.messages, key=key, base_url=ss.custom_url if ep.key == "custom" else None,
                                             max_tokens=ss.longest, temperature=ss.temperature):
        if kind == "content":
            text += d
            if len(text) % 5 == 0:
                note.caption(f"Writing… {len(text.split())} words. The answer appears once it has been checked.")
        elif kind == "wait":
            note.caption(f"Waiting about {d} seconds, to stay within what {ep.short} allows. Stop ends it.")
        elif kind == "reasoning" and not thinking:
            thinking = True
            note.caption("Thinking… the answer appears once it has been checked.")
        elif kind == "receipt":
            receipt = d
    note.empty()
    return engines.split_think(text)[1], receipt


async def also(words: str) -> list[dict]:
    """Datasets of the saved map that are named for these words. Nothing is sent."""
    try:
        return shelf.matches(hub.Listing(await catalogue.directory()), words)
    except Exception:  # noqa: BLE001 — an extra, never worth an error
        return []


UNCHECKED = "The model could not check whether this is an emergency."


async def second_reader(question: str, key, ep: engines.Endpoint, model: str) -> bool | None:
    """The rules miss most emergencies worded in new ways, so the model is asked one question before it answers.
    None if it could not say: the page then says so, and the advice above the answer still stands."""
    text = ""
    with st.spinner("Checking whether this could be an emergency…"):
        try:
            async for kind, d in engines.stream_chat(ep, model, safety.reader_messages(question, ep.terse), key=key,
                                                     base_url=ss.custom_url if ep.key == "custom" else None,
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


async def turn(job: crew.Job, past: list[dict], *, not_now: bool = False, terms: str = "", deeper: bool = False, chosen: bool = False) -> dict:
    """One answer, for its window. deeper: the first aid card has been read, and the person wants the search and the model as well.
    chosen: a button said which first aid card it is."""
    question = job.question
    engine, _, model = (job.who or f"{ss.engine}|{ss.model}").partition("|")
    ep = engines.ENDPOINTS[engine]
    quotes = engines.is_small(engine, model, known(engine, model))
    # triage needs nothing downloaded, so it comes before the corpus
    t = consult.triage(question)
    if t.emergency and not not_now:
        return {"role": "assistant", "kind": "emergency", "content": t.banner(), "cards": firstaid.match(question, emergency=True)}
    aid = firstaid.match(question) if ss.mode in ("general", "physiotherapy") and not deeper else []
    card = {"role": "assistant", "kind": "firstaid", "cards": aid, "content": firstaid.text(aid), "notice": t.notice() or NOTICE}
    if aid and (chosen or not_now or not firstaid.long(question)):
        return card
    if ss.mode == "causes":
        who = [job.who] if job.who else list(members)
        if any(v.startswith("bonsai|") for v in who) and not await bonsai_starts():
            who = [v for v in who if not v.startswith("bonsai|")]
        return await causes(question, [member(v) for v in who], not_now)
    key = state.key_for(engine)
    ready = not (ep.needs_key and not key) and bool(model)
    early = st.empty()

    def show_early(p: consult.Prepared, note: str) -> None:
        page = ui.leaflet(consult.review("", p.hits, question, True).text, [h.__dict__ for h in p.hits]) if p.coverage and p.coverage.ok else ""
        if page:
            with early.container():
                if t.notice():
                    st.warning(t.notice())
                st.caption(note)
                st.html(page)
    if aid and engine == "bonsai":      # first aid does not wait for a download: without the model's check, the page says so
        ready = bonsai.available() and bool((await bonsai.status()).get("loaded"))
    elif engine == "bonsai":
        if bonsai.available() and not (await bonsai.status()).get("loaded") and (index := await state.evidence_index()):
            # nobody should wait for a download to read what the search already has
            show_early(consult.prepare(question, past, index, k=ss.passages, audience=ss.audience, mode=ss.mode, compact=True, not_now=not_now),
                       "What the search found first. Bonsai is getting ready, and may change the choice.")
        ready = bonsai.available() and await bonsai_starts()
    checked = await second_reader(question, key, ep, model) if ready and t.personal and not not_now else False
    if checked:
        return {"role": "assistant", "kind": "emergency", "content": t.banner()}
    if aid:
        return {**card, "notice": f"{UNCHECKED} {card['notice']}" if checked is None or not ready else card["notice"]}
    index = await state.evidence_index()
    if index is None:
        return {"role": "assistant", "kind": "evidence", "content": "The corpus could not be loaded, so drAIML has nothing to answer from."}
    report = {}
    if library.available():
        await library.bring(index, consult.topic(question, past))
        library.follow(consult.topic(question, past), index, going_on=deeper or goes_on(question, past, index))
    args = dict(k=ss.passages, audience=ss.audience, mode=ss.mode, compact=quotes, not_now=not_now)
    p = consult.prepare(question, past, index, **args)
    if not p.coverage.ok and (terms or ss.auto):
        terms = terms or gaps.suggest(p.coverage)
        with st.spinner(f"Searching Europe PMC, openFDA and open datasets for “{terms}”…"):
            found, report = await ingest.live(terms)
        index.add_live(found)
        if library.available():
            await library.keep(terms, found)
        p = consult.prepare(question, past, index, **args)
        if not p.coverage.ok and found:  # the person's own words for it may differ from the question's
            hits, env = rag.search(index, terms, ss.passages)
            cov = rag.coverage(index, terms, hits)
            if cov.ok:
                p.hits, p.envelope, p.coverage = hits, env, cov
                p.messages = consult.messages(question, past, hits, mode=ss.mode, audience=ss.audience, compact=quotes)
    base = {"role": "assistant", "model": model if ready else "", "notice": f"{UNCHECKED} {t.notice()}" if checked is None else t.notice(), "hits": [h.__dict__ for h in p.hits],
            "legs": ui.legs_line(p.envelope), "moves": exercises.match(question, index, ss.mode == "physiotherapy") if ss.mode != "psychotherapy" else None}
    if not p.coverage.ok and ss.mode != "psychotherapy":
        words = terms or gaps.suggest(p.coverage)
        tried = " · ".join(f"{k}: {v}" for k, v in report.items())
        if report:
            text = f"**No good evidence found.** drAIML searched its corpus and open sources for “{words}” ({tried}), and will not guess."
        else:
            text = "**The corpus does not cover this well.** drAIML will not guess."
        job.gap = {"question": question, "terms": words, "tried": bool(report), "datasets": await also(words) if report else []}
        return {**base, "kind": "gap", "content": text, "hits": []}
    if not ready:
        return {**base, "kind": "evidence", "content": ("**Bonsai is not running." if engine == "bonsai" else "**No model is set up.") + "** " + no_answer("", p.hits, question).strip()}
    if quotes or engine == "custom":  # the search already has good sentences; the model can take minutes on a slow device
        show_early(p, "What the search found first. The model is still reading, and " + ("may change the choice." if quotes else "its answer will replace this."))
    try:
        text, receipt = await write(p, key, ep, model)
    except asyncio.CancelledError:
        raise
    except Exception as e:  # noqa: BLE001 — shown to the person, never stored as an answer
        return {**base, "kind": "evidence", "content": no_answer(failure(e), p.hits, question)}
    v = consult.review(text, p.hits, question, quotes)
    if not v.text or (not v.answered and ss.mode != "psychotherapy"):
        return {**base, "kind": "evidence", "content": no_answer("The model's answer did not rest on the sources, so it is not shown.", p.hits, question)}
    return {**base, "kind": "answer", "content": v.text, "receipt": receipt, "removed": v.removed,
                       "claims": v.claims, "supported": v.supported, "grade": rag.GRADES[v.grade][1] if v.grade else "", "quoted": quotes}


declined = False


async def bonsai_starts() -> bool:
    """Ready to answer. Someone who said no is not asked again for the other questions of the same turn."""
    global declined
    if declined:
        return False
    try:
        declined = not await engines.or_stop(chooser.start_bonsai())
    except engines.Stopped:
        declined = True
    return not declined


def past_of(job: crew.Job, before: list[crew.Job], base: int) -> list[dict]:
    """What this question may lean on: the window it was asked from and what led to it, or everything asked before it."""
    if job.about:
        all_ = ss.history
        at = next((n for n, m in enumerate(all_) if m.get("id") == job.about), None)
        if at is not None:
            return all_[:at + 1]
    told = ss.history[:base] + crew.settled(before)
    if job.new:
        return told
    return told[:-2] if job.how.get("deeper") else told[:-1]


def next_question() -> str | None:
    return st.chat_input("Describe something else" if ss.mode == "causes" else "Ask another question", key="next_question")


async def work(first: list[crew.Job]) -> None:
    base = len(ss.history)
    next_question()          # there while the answers are written: the field beside it takes further questions, and Stop

    def changed(jobs: list[crew.Job]) -> None:
        ss.history[base:] = crew.settled(jobs)

    async def do(job: crew.Job, before: list[crew.Job]) -> None:
        past = list(past_of(job, before, base))
        with rooms[id(job)] if id(job) in rooms else windows.container():
            if job.new:
                asked(job.question)
            with st.chat_message("assistant"):
                slot = st.empty()
                with slot.container():
                    answer = await turn(job, past, **job.how)
                job.answer = {**answer, "id": os.urandom(4).hex()}
                with slot.container():
                    draw(job.answer, f"new{job.answer['id']}", job.question, False)
    windows, rooms = st.container(), {}
    with windows:
        for job in first:
            rooms[id(job)] = st.container()          # in the order they were asked, whichever is finished first
    done = await crew.run(first, do, changed, chooser.voices())
    ss.gap = done[-1].gap


if ss.queue:
    job, ss.queue = ss.queue, None
    question, how = job.pop("question"), job
    if ss.history and ss.history[-1]["role"] == "assistant" and (how.get("not_now") or how.get("terms")):
        ss.history.pop()  # this turn answers the same question again
        await work([crew.Job(question, new=False, how={"not_now": True, "terms": how.get("terms", "")})])  # noqa: F704
    elif how.get("warning"):
        t = safety.Triage(True)
        ss.history.append({"role": "assistant", "kind": "emergency", "content": t.banner(), "id": os.urandom(4).hex()})
    elif how.get("deeper"):
        await work([crew.Job(question, new=False, how={"deeper": True})])  # noqa: F704
    else:
        await work(crew.jobs(question, how.get("who", ""), how.get("about", ""), chooser.voices()) if not how.get("chosen") else [crew.Job(question, how={"chosen": True})])  # noqa: F704
    st.rerun()

if ss.gap and ss.history and ss.history[-1].get("kind") == "gap":
    if ss.gap.get("datasets"):
        st.caption("Open datasets named for this subject. Nobody has checked them for drAIML, so it does not answer from them: " +
                   " · ".join(f"[{d['id']}](https://huggingface.co/datasets/{d['id']}) ({d['licence'] or 'no licence stated'})" for d in ss.gap["datasets"]))
    with st.container(border=True):
        st.markdown("**Search open medical literature?**" if not ss.gap["tried"] else "**Try other words?**")
        words = st.text_input("Only these words are sent, to Europe PMC, openFDA and Hugging Face. Change them, and remove anything personal.", ss.gap["terms"])
        words = ingest.safe_terms(words)
        c1, c2 = st.columns(2)
        c1.button("Search", type="primary", use_container_width=True, disabled=not words, on_click=ask, args=(ss.gap["question"],), kwargs={"terms": words})
        c2.link_button("Report this gap (public)", gaps.report_url(words), use_container_width=True, help="Opens a GitHub issue holding only these words.")

def offer(title: str) -> None:
    with st.container(key="examples", gap=None):
        st.caption(title)
        for ex in consult.examples(ss.mode, ss.audience):
            st.button(ex, use_container_width=True, on_click=ask, args=(ex,))


if ss.history:
    if ss.get("offer"):
        offer("Questions a clinician might ask next" if ss.audience == "clinician" else "Or ask one of these")
    prompt = next_question()
else:
    prompt = first.chat_input("Describe what you feel, where, and for how long" if ss.mode == "causes" else "Type your question", key="first_question")
    offer("Questions clinicians ask" if ss.audience == "clinician" else "Or start with one of these")
    with st.expander("Reopen a conversation you saved"):
        st.caption(f"Choose the file {context.NAME} from this device. It is read in this browser and sent nowhere.")
        up = st.file_uploader(f"Your {context.NAME} file", key="ctx_file", label_visibility="collapsed")
        if up is not None:
            try:
                data = up.getvalue()
                if context.locked(data):
                    phrase = st.text_input("Its passphrase", type="password", key="ctx_open", autocomplete="off")
                    data = await context.unlock(data, phrase) if phrase and context.can_lock() else None  # noqa: F704
                if data:
                    back = context.unpack(data, firstaid.TOPICS)
                    ss.history, ss.ctx_saved, ss.mode, ss.audience = back["history"], back["saved"], back["mode"], back["audience"]
                    for k in ("mode_pick", "audience_pick", "ctx_open"):
                        ss.pop(k, None)
                    st.rerun()
            except context.BadFile as e:
                st.error(str(e))

if prompt:
    question, who, about = crew.read(prompt)
    ask(question, who=who, about=about)
    st.rerun()
