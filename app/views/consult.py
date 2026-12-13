import asyncio

import streamlit as st

from draiml import bonsai, catalogue, consult, engines, gaps, ingest, net, rag, safety, share, state, ui

state.init()
ss = st.session_state
ss.setdefault("mode", "general")
ss.setdefault("audience", "patient")
ss.setdefault("gap", None)      # {"question", "terms"}: a question waiting for a decision about searching
ss.setdefault("queue", None)    # work a button asked for: {"question", "not_now"?, "terms"?}

st.title("🩺 drAIML")
st.markdown("Ask a health question. drAIML answers from openly licensed medicine, and shows its sources.")


# ── engine (sidebar) ──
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


with st.sidebar:
    labels = {k: v.label for k, v in engines.ENDPOINTS.items()}
    before = ss.engine
    ss.engine = st.selectbox("Who answers", list(labels), index=list(labels).index(ss.engine), format_func=labels.get)
    ep = engines.ENDPOINTS[ss.engine]
    if ss.engine != before:  # a model id from one provider means nothing to another
        ss.model = ep.suggested[0] if ep.suggested else ("openai/gpt-oss-120b" if ss.engine == "hf" else "")
        for w in ("pick", "pick_sel", "pick_txt"):
            ss.pop(w, None)
    hosted = await catalogue.hosted_engines() if ss.engine == "hf" else []  # noqa: F704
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
m1, m2 = st.columns([3, 2])
ss.mode = m1.radio("Mode", list(consult.MODES), index=list(consult.MODES).index(ss.mode), horizontal=True,
                   format_func=lambda k: consult.MODES[k]["label"], label_visibility="collapsed")
ss.audience = m2.radio("I am a", ["patient", "clinician"], index=["patient", "clinician"].index(ss.audience), horizontal=True, label_visibility="collapsed")


def ask(question: str, **kw) -> None:
    ss.queue = {"question": question, **kw}


# ── drawing one answer ──
def draw(m: dict, i: int, question: str) -> None:
    kind = m.get("kind", "answer")
    if kind == "emergency":
        st.error(m["content"], icon="🚨")
        st.button("This is not happening now. Answer my question.", key=f"notnow_{i}", on_click=ask, args=(question,),
                  kwargs={"not_now": True}, disabled=i != len(ss.history) - 1)
        return
    if m.get("notice"):
        st.warning(m["notice"], icon="⚠️")
    if kind == "answer":
        share.actions_row(m, question, str(i))
    st.markdown(m["content"])
    if kind == "answer":
        if m.get("quoted"):
            st.caption("These are the sources' own words. The small model only helped choose them. Doses are left out: read them in the sources below, "
                       "or ask a pharmacist.")
        bits = [f"Strongest source cited: **{m['grade']}**"] if m.get("grade") else ["No source cited"]
        bits.append(f"{m['supported']} of {m['claims']} sentences cite a source")
        st.caption(" · ".join(bits) + " · Checked against its sources, not by a clinician")
        if m["removed"]:
            with st.expander(f"Removed before you saw it: {len(m['removed'])}"):
                for r in m["removed"]:
                    st.markdown(f"- ~~{ui.esc(r['text'])}~~  \n  {r['why']}")
    if m.get("hits"):
        with st.expander(f"Sources ({len(m['hits'])})", expanded=kind == "evidence"):
            for h in m["hits"]:
                ui.passage(h, h["rank"])
            st.caption(f"RAGE: {m.get('legs', '')}")
    if m.get("receipt"):
        st.caption(f"🌱 {m['receipt']}")


last_q = ""
for i, m in enumerate(ss.history):
    if m["role"] == "user":
        last_q = m["content"]
    with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "⚕️"):
        st.markdown(m["content"]) if m["role"] == "user" else draw(m, i, last_q)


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


async def turn(question: str, *, not_now: bool = False, terms: str = "", new: bool = True) -> None:
    past = ss.history if new else ss.history[:-1]
    if new:
        ss.history.append({"role": "user", "content": question})
        past = ss.history[:-1]
        with st.chat_message("user", avatar="🧑"):
            st.markdown(question)
    small = ss.engine in ("bonsai", "dmind")
    with st.chat_message("assistant", avatar="⚕️"):
        # triage needs nothing downloaded, so it comes before the corpus
        t = consult.triage(question)
        if t.emergency and not not_now:
            ss.history.append({"role": "assistant", "kind": "emergency", "content": t.banner()})
            ss.gap = None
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

if not ss.history:
    st.caption("For example")
    for col, ex in zip(st.columns(3), consult.MODES[ss.mode]["examples"]):
        col.button(ex, use_container_width=True, on_click=ask, args=(ex,))

if prompt := st.chat_input("Describe a problem or ask a health question"):
    await turn(prompt)  # noqa: F704
    st.rerun()
