import streamlit as st

from draiml import bonsai, catalogue, consult, engines, net, share, state

state.init()
ss = st.session_state

st.title({"general": "🩺 drAIML consultation", "physiotherapy": "🦴 drAIML · physiotherapy",
          "psychotherapy": "🧠 drAIML · psychotherapy support"}.get(ss.get("mode", "general"), "🩺 drAIML consultation"))
st.caption("Describe symptoms or ask a health question. drAIML checks for emergencies first, retrieves openly "
           "licensed medical evidence, then answers with citations and a Hippocratic review. Information only — "
           "not a diagnosis.")

hosted = await catalogue.hosted_engines()  # noqa: F704  (stlite supports top-level await)
hosted_ids = [e["id"] for e in hosted]


def model_picker(label: str, engine_key: str, current: str, key: str) -> str:
    if engine_key == "bonsai":
        st.markdown(f"**Model** · [{bonsai.TITLE}]({bonsai.MODEL_URL}) · apache-2.0")
        return bonsai.MODEL_ID
    if engine_key == "hf":
        ids = hosted_ids or [current]
        idx = ids.index(current) if current in ids else 0
        info = {e["id"]: e for e in hosted}

        def fmt(i):
            e = info.get(i, {})
            tag = "★ " if e.get("curated") else ""
            vis = " 🖼" if e.get("vision") else ""
            return f"{tag}{i}{vis} · {e.get('licence', '')}"
        return st.selectbox(label, ids, index=idx, format_func=fmt, key=key)
    ep = engines.ENDPOINTS[engine_key]
    opts = list(ep.suggested) + ["(type a model id)"]
    choice = st.selectbox(label, opts, index=opts.index(current) if current in opts else len(opts) - 1, key=key + "_sel")
    if choice == "(type a model id)":
        default = current if current not in ep.suggested else ""
        return st.text_input("Model id", value=default, key=key + "_txt",
                             placeholder="e.g. hf.co/mradermacher/II-Medical-8B-i1-GGUF or ii-medical:8b").strip()
    return choice


with st.sidebar:
    st.subheader("Engine")
    labels = {k: v.label for k, v in engines.ENDPOINTS.items()}
    prev_engine = ss.engine
    ss.engine = st.selectbox("Source", list(labels), index=list(labels).index(ss.engine), format_func=labels.get)
    ep = engines.ENDPOINTS[ss.engine]
    if ss.engine != prev_engine:  # a model id from one provider means nothing to another
        ss.model = ep.suggested[0] if ep.suggested else ("openai/gpt-oss-120b" if ss.engine == "hf" else "")
        ss.model2 = ep.suggested[1] if len(ep.suggested) > 1 else ""
        for w in ("model_pick", "model_pick_sel", "model_pick_txt", "model2_pick", "model2_pick_sel", "model2_pick_txt"):
            ss.pop(w, None)
    if ss.engine == "custom":
        ss.custom_url = st.text_input("Base URL (OpenAI-compatible /v1)", ss.custom_url)
    ss.model = model_picker("Model", ss.engine, ss.model, "model_pick")
    if ss.engine == "bonsai":
        st.caption(ep.key_help)
        if not bonsai.available():
            st.warning("Bonsai runs in the browser version of drAIML (huggingface.co/spaces/PYTHAI/drAIML).")
        else:
            bs = await bonsai.status()  # noqa: F704
            if bs.get("loaded"):
                st.success("Ready in this browser.", icon="🌱")
            elif bs.get("cached"):
                st.info("Kept in this browser: it starts on your first question.", icon="🌱")
            else:
                st.info(f"Not downloaded yet. the drAIML agreement opens on your first question ({bonsai.SIZE_MB} MB once).",
                        icon="🌱")
            b1, b2 = st.columns(2)
            if not bs.get("loaded") and b1.button("Load now", use_container_width=True,
                                                  help="Opens the drAIML agreement, then loads Bonsai into this browser"):
                ss.bonsai_load = True
            if (bs.get("cached") or bs.get("loaded")) and b2.button(
                    "Remove", use_container_width=True, help="Remove Bonsai from this browser"):
                await bonsai.forget()  # noqa: F704
                st.rerun()
    elif ss.engine == "dmind":
        st.caption(ep.key_help)
    elif not (ss.engine == "hf" and ss.get("hf_oauth")):
        k = st.text_input(ep.key_label, value=ss.api_keys.get(ss.engine, ""), type="password", help=ep.key_help)
        if k != ss.api_keys.get(ss.engine, ""):
            ss.api_keys[ss.engine] = k.strip()
        if ss.engine == "hf" and not k:
            st.caption("…or use **Sign in with Hugging Face** in the top bar.")
    if ss.engine == "custom":
        st.caption(ep.key_help)

    if bonsai.available():
        st.subheader("❤️ Help save lives")
        ds = await bonsai.donate_status()  # noqa: F704
        if ds.get("on"):
            st.caption(f"{'🟢' if ds.get('state') == 'sharing' else '⏸️'} {ds.get('note') or 'donating'} · "
                       f"{ds.get('jobs', 0)} jobs · {ds.get('luv', '0')} LUV")
        else:
            st.caption("Lend part of this computer (CPU, RAM, GPU) to drAIML.dmind and earn SHAMBA LUV.")
        if st.button("❤️ Open the donation panel", use_container_width=True,
                     help="Sign in with login333 · drAIML, choose and confirm your CPU / RAM / GPU share, "
                          "watch the measurements and your earnings, and request payouts."):
            bonsai.open_donate()

    ss.second_on = st.toggle("Second opinion (compare two models)", ss.second_on and ss.engine != "bonsai",
                             disabled=ss.engine == "bonsai",
                             help="Not with Bonsai: one model runs in this browser at a time." if ss.engine == "bonsai" else None)
    if ss.second_on:
        ss.model2 = model_picker("Second model (same source)", ss.engine, ss.model2, "model2_pick")

    st.subheader("Consultation")
    ss.setdefault("mode", "general")
    ss.mode = st.radio("Mode", list(consult.MODES), index=list(consult.MODES).index(ss.mode),
                       format_func=lambda k: consult.MODES[k]["label"],
                       help="General medicine, physiotherapy (musculoskeletal pain, injury, rehab exercises) or "
                            "psychotherapy support (feelings, stress, coping). Each mode changes how drAIML "
                            "consults and what evidence it looks for.")
    audience = st.radio("I am a…", ["patient", "clinician"], horizontal=True)
    k_evidence = st.slider("Evidence passages", 0, 10, 6, help="0 disables retrieval")
    temperature = st.slider("Temperature", 0.0, 1.0, 0.3, 0.05)
    max_tokens = st.select_slider("Max answer tokens", [512, 1024, 1500, 2048, 4096], 1500)
    c1, c2 = st.columns(2)
    if c1.button("Clear", use_container_width=True):
        ss.history = []
        st.rerun()
    if ss.history:
        c2.download_button("Transcript", consult.transcript_markdown(ss.history), "draiml-consultation.md",
                           "text/markdown", use_container_width=True)


def render_extras(m: dict):
    if m.get("triage"):
        st.error(m["triage"], icon="🚨")
    if m.get("receipt"):
        st.caption(f"🌱 Answered on this computer by Bonsai (browseML) · {m['receipt']}")
    if m.get("reasoning"):
        with st.expander("Model reasoning"):
            st.markdown(m["reasoning"])
    if m.get("hits"):
        with st.expander(f"Evidence · {len(m['hits'])} passages ({m.get('method', 'bm25')})"):
            for h in m["hits"]:
                link = f" · [source]({h['url']})" if h.get("url") else ""
                st.markdown(f"**[{h['rank']}]** `{h['source']}` · {h['licence']}{link}")
                st.caption(h["text"][:700])
    rv = m.get("review")
    if rv:
        risk = rv.get("risk", {}).get("level", "unknown")
        icon = {"low": "🟢", "moderate": "🟡", "high": "🟠", "critical": "🔴"}.get(risk, "⚪")
        verdict = "passes" if rv.get("is_valid") else "flags"
        with st.expander(f"{icon} Hippocratic review {verdict} · risk {risk} · score {rv.get('overall_score', 0):.2f}"):
            for r in rv.get("principle_results", []):
                st.markdown(f"{'✅' if r.get('passed') else '⚠️'} **{r['principle'].replace('_', ' ')}** — {r.get('score', 0):.2f}")
            recs = [x for x in rv.get("recommendations", []) if not x.startswith(("Document", "Keep medical"))]
            if recs:
                st.caption("Recommendations: " + "; ".join(recs))


def _choose_bonsai(question: str) -> None:
    """The notice's Bonsai button: switch the source and answer the waiting question with Bonsai."""
    ss.engine, ss.model = "bonsai", bonsai.MODEL_ID
    for w in ("model_pick", "model_pick_sel", "model_pick_txt", "model2_pick", "model2_pick_sel", "model2_pick_txt"):
        ss.pop(w, None)
    ss.pending_bonsai = question


def _choose_signin() -> None:
    ss.signin_request = True


def consult_offer(question: str, key: str) -> None:
    """Under an evidence-only answer: the two ways to a model, as buttons that act at once."""
    st.markdown("**Allow drAIML to solve this for you:**")
    c1, c2 = st.columns(2)
    if bonsai.available():
        c1.button("🌱 Run Bonsai in this browser", key=f"offer_bonsai_{key}", type="primary", use_container_width=True,
                  on_click=_choose_bonsai, args=(question,),
                  help="Free, private, no key. Opens the drAIML agreement; agree and Bonsai starts and answers.")
    if state.oauth_available():
        c2.button("🤗 Sign in with Hugging Face", key=f"offer_signin_{key}", use_container_width=True,
                  on_click=_choose_signin, help="Use the hosted models with your own Hugging Face account.")
    else:
        c2.caption(f"…or enter a {engines.ENDPOINTS['hf'].key_label} in the sidebar.")


# the notice's buttons act before the conversation is drawn
if ss.pop("signin_request", False):
    bonsai.request_signin()
pending_q = ss.pop("pending_bonsai", None)
if pending_q and ss.history and ss.history[-1].get("model") == "evidence":
    ss.history.pop()  # Bonsai's answer takes the place of the evidence-only one (it shows the evidence too)

last_q = ""
for i, m in enumerate(ss.history):
    if m["role"] == "user":
        last_q = m["content"]
    with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "⚕️"):
        if m["role"] == "assistant" and m.get("model") and m.get("model") != "evidence":
            share.actions_row(m, last_q, str(i))
        elif m["role"] == "assistant" and m.get("model"):
            st.caption(m["model"])
        st.markdown(m["content"])
        if m["role"] == "assistant":
            render_extras(m)
            if m.get("model") == "evidence" and i == len(ss.history) - 1 and not pending_q:
                consult_offer(last_q, str(i))


async def answer(model: str, prepared, key, base_url) -> dict:
    holder = {"reasoning": ""}

    async def deltas():
        in_think = None  # None = undecided, True = inside <think>, False = answering
        buf = ""
        async for kind, d in engines.stream_chat(ep, model, prepared.messages, key=key, base_url=base_url,
                                                 max_tokens=max_tokens, temperature=temperature):
            if kind == "reasoning":
                holder["reasoning"] += d
                continue
            if kind == "receipt":
                holder["receipt"] = d
                continue
            if in_think is False:
                yield d
                continue
            buf += d
            if in_think is None:
                if len(buf.lstrip()) < 7 and "<think>".startswith(buf.lstrip()):
                    continue
                in_think = buf.lstrip().startswith("<think>")
                if not in_think:
                    yield buf
                    buf = ""
                    in_think = False
                    continue
            if in_think and "</think>" in buf:
                think, rest = buf.split("</think>", 1)
                holder["reasoning"] += think.replace("<think>", "", 1)
                in_think, buf = False, ""
                if rest.strip():
                    yield rest.lstrip()

    bar = st.empty()  # actions row sits above the answer; filled once the answer is complete
    bar.caption(model)
    try:
        text = st.write_stream(deltas())
    except net.HTTPError as e:
        msg = e.message()
        hint = ""
        if e.status == 401:
            hint = " — check your key or sign in again."
        elif e.status == 402:
            hint = " — your Inference Providers credits are used up (huggingface.co/settings/billing)."
        elif e.status == 503 and ss.engine == "dmind":
            hint = " — no one is donating compute this minute. Try Bonsai in this browser, or turn on ❤️ Donate compute."
        elif e.status in (400, 404) and ss.engine == "hf":
            hint = " — this model may have just left the provider network; pick another."
        st.error(f"{msg}{hint}")
        return {}
    except bonsai.BonsaiError as e:
        st.error(f"Bonsai stopped: {e}. Reload the page and try again.")
        return {}
    except Exception as e:  # network/CORS: most often a local endpoint without OLLAMA_ORIGINS
        st.error(f"Could not reach the model: {e}. For a local endpoint, check the URL and CORS (OLLAMA_ORIGINS).")
        return {}
    text = text if isinstance(text, str) else "".join(map(str, text))
    review = consult.review(text, prepared.question)
    out = {"role": "assistant", "content": text, "model": model, "reasoning": holder["reasoning"].strip(),
           "hits": [h.__dict__ for h in prepared.hits], "method": prepared.method, "review": review}
    if holder.get("receipt"):
        out["receipt"] = holder["receipt"]
    with bar.container():
        share.actions_row(out, prepared.question, f"{len(ss.history)}_{model.replace('/', '_')[-24:]}")
    render_extras({**out, "hits": out["hits"]})
    return out


async def start_bonsai() -> bool:
    """Open the drAIML agreement in the page (when needed) and load Bonsai into this browser."""
    with st.status("Bonsai · waiting for the drAIML agreement (in the page)…", expanded=False) as box:
        def progress(text, frac):
            box.update(label=f"Bonsai · {text}")
        try:
            info = await bonsai.ensure(progress)
        except bonsai.BonsaiError as e:
            box.update(label="Bonsai not started" + ("" if str(e) == "declined" else f": {e}"), state="error")
            return False
        box.update(label=f"Bonsai ready in this browser · {info.get('threads', 1)} thread(s)", state="complete")
    return True


if ss.pop("bonsai_load", False):
    if await start_bonsai():  # noqa: F704
        st.rerun()

async def run_turn(prompt: str, *, new: bool = True) -> None:
    """One consultation turn. new=False answers the question already in the history (the Bonsai button)."""
    key = state.key_for(ss.engine)
    if new:
        with st.chat_message("user", avatar="🧑"):
            st.markdown(prompt)
    use_bonsai = ss.engine == "bonsai" and bonsai.available()
    small = use_bonsai or ss.engine == "dmind"  # Bonsai-1.7B answers either way: the compact prompt
    if ss.engine == "bonsai" and not use_bonsai:
        key = None
    history = ss.history if new else ss.history[:-1]  # the question itself is not context for itself
    index = await state.evidence_index()
    prepared = await consult.prepare(prompt, history, index, k=k_evidence, token=state.key_for("hf"),
                                     audience=audience, mode=ss.mode, compact=small)
    if new:
        ss.history.append({"role": "user", "content": prompt})
    triage_msg = prepared.triage.banner() if prepared.triage.emergency else ""
    if triage_msg:
        st.error(triage_msg, icon="🚨")
    bonsai_off = use_bonsai and not await start_bonsai()
    if (ep.needs_key and not key) or bonsai_off or (ss.engine == "bonsai" and not use_bonsai):
        msg = {"role": "assistant", "content": "_No model answered yet — here is what the evidence says._",
               "model": "evidence", "hits": [h.__dict__ for h in prepared.hits], "method": prepared.method,
               "triage": triage_msg}
        with st.chat_message("assistant", avatar="⚕️"):
            st.caption("evidence")
            st.markdown(msg["content"])
            render_extras({**msg, "triage": ""})
            consult_offer(prompt, str(len(ss.history)))
        ss.history.append(msg)
        return
    base_url = ss.custom_url if ss.engine == "custom" else None
    models = [ss.model] + ([ss.model2] if ss.second_on and ss.model2 and ss.model2 != ss.model else [])
    with st.chat_message("assistant", avatar="⚕️"):
        cols = st.columns(len(models)) if len(models) > 1 else [st.container()]
        for col, mdl in zip(cols, models):
            with col:
                out = await answer(mdl, prepared, key, base_url)
                if out:
                    out["triage"] = triage_msg if mdl == models[0] else ""
                    ss.history.append(out)


if pending_q:
    await run_turn(pending_q, new=False)  # noqa: F704

prompt = st.chat_input("Describe your symptoms or ask a health question…")
if prompt:
    await run_turn(prompt)  # noqa: F704
