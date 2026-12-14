"""Admin: who answers, the keys, what Bonsai may use on this computer, how answers are made, and what is kept here."""
from datetime import date

import pandas as pd
import streamlit as st

from draiml import bonsai, chooser, engines, library, local, pace, remember, state, ui

state.init()
ss = st.session_state
ss.setdefault("drawer", "model")
kept, G = chooser.kept, chooser.GROUPS
group = next(g for g, ks in G.items() if ss.engine in ks)
size = library.size


def drawer(key: str, title: str, reading: str):
    """One accordion: its name on the left, how it stands now on the right."""
    return st.expander(f"**{title}** {reading}", expanded=ss.drawer == key, key=f"drawer_{key}")


# What the page knows about this computer
wish = ss.pop("engine_wish", None)
mine, lib = {}, {}
if bonsai.available():
    try:
        mine = await bonsai.request("engine", op="set" if wish else "read", **(wish or {}))  # noqa: F704
    except bonsai.BonsaiError:
        mine = {}
    lib = await library.state(fresh=True)  # noqa: F704
keys = [k for k in chooser.SERVICES if chooser.has_key(k)]

a, b = st.columns([3, 1], vertical_alignment="center")
a.title("Admin")
if b.button("Back to your questions", type="primary", use_container_width=True):
    st.switch_page("views/consult.py")

# ── the board ──
at, sentence = chooser.where()
used = sum(lib["data"][k] for k in ("model", "page")) + library.worker_bytes() if lib else 0
st.html(ui.board([
    ("Answered by", chooser.name(), ("Running" if mine.get("loaded") else "Starts with your next question" if mine.get("cached") else f"Downloads {bonsai.SIZE_MB} MB after you agree") if ss.engine == "bonsai" else "Set up" if chooser.ready() else "Needs a key" if chooser.endpoint().needs_key else "Not set up",
     "on" if chooser.ready() else "off"),
    ("Question goes to", {engines.BROWSER: "Nowhere", engines.LOCAL: "Your computer", engines.VISITOR: "A volunteer"}.get(at, chooser.endpoint().short if ss.engine != "custom" else "Another address"),
     "It stays in this browser" if at == engines.BROWSER else "It stays with you" if at == engines.LOCAL else "Leave out anything that identifies you", "on" if at in (engines.BROWSER, engines.LOCAL) else "away"),
    ("Keys", str(len(keys)), "remembered on this device" if ss.remembering else "kept in this tab only", "on" if keys else "off"),
    ("Data this visit", size(used) if lib else "Not measured", f"{size(lib['usage'])} kept in this browser" if lib else "", "on" if lib else "off"),
]))

# ── model ──
with drawer("model", "Model", f"{chooser.name()}, {engines.ENDPOINTS[ss.engine].short if ss.engine not in ('bonsai', 'dmind') else group.lower()}"):
    def moved() -> None:
        ks = G[ss.group]
        ss.engine = ss.get("service") if ss.get("service") in ks else next((k for k in ks if chooser.has_key(k)), ks[0])
        ss.drawer = "model"
        chooser.new_engine()
    ss.group = group
    kept(st.radio, "Who answers", "group", list(G), changed=moved, captions=[chooser.ABOUT["bonsai"], chooser.ABOUT["custom"],
         "Larger models. Your question is sent to that company.", chooser.ABOUT["dmind"]])
    ep = chooser.endpoint()
    if ss.engine in chooser.SERVICES:
        ss.service = ss.engine
        kept(st.radio, "Service", "engine", chooser.SERVICES, changed=chooser.new_engine, captions=[chooser.ABOUT[k] for k in chooser.SERVICES],
             format_func=lambda k: engines.ENDPOINTS[k].short + (", key held" if chooser.has_key(k) else ""))
        ep = chooser.endpoint()
        if ss.engine == "hf" and ss.get("hf_oauth"):
            st.caption(f"Signed in as {ss.hf_user or 'a Hugging Face user'}. Calls bill that account.")
        elif ep.base_url:
            chooser.key_field(ss.engine)
            st.caption(f"The key is sent only to {ep.short}. To have it here next time, open **API keys** and turn on **Remember on this device**.")
    if ss.engine == "custom" and not ss.get("looked") and local.is_local(ss.custom_url):      # choosing it is the request to look
        ss.looked = True
        with st.spinner("Looking for models on this computer…"):
            await chooser.find()  # noqa: F704
        st.rerun()
    hosted = await chooser.hosted_if(ss.engine == "hf")  # noqa: F704
    if ss.get("note"):
        (st.info if "**" in ss.note else st.caption)(ss.note)      # steps to follow, or a plain count
    if ss.engine == "ollama" and not ep.base_url:
        st.info("Ollama cloud does not accept questions from a web page. Two ways to use it: run drAIML on your computer (`python3 serve.py`), or sign in with "
                "`ollama signin` and choose **On a computer of yours** here. Your own Ollama then lists its cloud models too.")
    chooser.pick_model(hosted)
    if ep.lists and ep.base_url and st.button("Find models on this computer" if ss.engine == "custom" else f"List {ep.short}'s models", disabled=ep.needs_key and not chooser.has_key(ss.engine)):
        await chooser.find()  # noqa: F704
        st.rerun()
    if ss.engine == "custom":
        st.markdown("**Another address, or a key**")
        kept(st.text_input, "Address (OpenAI-compatible, ends in /v1)", "custom_url")
        chooser.key_field("custom")
        st.caption("The key is sent only to the address above.")
    where_to, sentence = chooser.where()
    (st.success if where_to in (engines.BROWSER, engines.LOCAL) else st.warning)(sentence)
    facts = chooser.known(ss.engine, ss.model)
    if ep.closed or (facts and facts.open is False):
        st.caption("This model is not open. Nobody outside the company that makes it can inspect it.")
    if ss.engine == "anthropic":
        st.caption("If Anthropic's safety filter declines a question by mistake, another Claude model may answer it in the same request. The answer then says which one, and your account pays that model's price.")
    if ss.model and not ep.terse and engines.is_small(ss.engine, ss.model, facts):
        st.caption("A small model, or one of unknown size: it chooses the sources' sentences and does not write its own.")

# ── keys ──
with drawer("keys", "API keys", f"{len(keys)} of {len(chooser.SERVICES)} services" if keys else "none yet"):
    st.markdown("A key lets drAIML use your own account with a service. It is sent only to that service. Checking a key is free.")
    if bonsai.available():
        want = st.toggle("Remember on this device", value=ss.remembering, help="Your keys, model and settings are then here next time. They are encrypted in this browser's own storage. "
                         "Anyone who can use this browser can use them, so leave this off on a shared computer.")
        if want != ss.remembering:
            if want:
                ss.remembering = True
                try:
                    await remember.keep()  # noqa: F704
                except bonsai.BonsaiError:
                    ss.remembering = False
                    st.error("This browser does not let drAIML keep anything. A private window is the usual reason.")
            else:
                await remember.forget()  # noqa: F704
            st.rerun()
    st.caption("Remembered in this browser until you press **Forget all keys**." if ss.remembering else "Kept in this tab, and gone when you close it.")
    for k in chooser.SERVICES:
        e, held = engines.ENDPOINTS[k], chooser.has_key(k)
        with st.expander(f"**{e.short}** {'in use now' if ss.engine == k and held else 'key held' if held else 'no key'}", expanded=ss.get("service_open") == k, key=f"svc_{k}"):
            st.caption(" ".join(x for x in (chooser.ABOUT[k], chooser.FREE.get(k, "")) if x))
            if k == "hf" and ss.get("hf_oauth"):
                st.markdown(f"Signed in as {ss.hf_user or 'a Hugging Face user'}. No token is needed.")
                continue
            if not e.base_url:
                st.markdown("Needs drAIML running on your computer (`python3 serve.py`), or your own Ollama.")
                continue
            field, act, take = st.columns([4, 1.3, 1.7], vertical_alignment="bottom")
            with field:
                chooser.key_field(k, "_list")
            if act.button("Check", key=f"check_{k}", disabled=not held, use_container_width=True):
                ss[f"said_{k}"] = await chooser.check(k)  # noqa: F704
            if take.button("Answer with it", key=f"use_{k}", disabled=not held or ss.engine == k, use_container_width=True):
                ss.engine, ss.drawer, ss.service_open = k, "keys", k
                chooser.new_engine()
                st.rerun()
            st.caption(ss[f"said_{k}"] if held and ss.get(f"said_{k}") else f"Get a key at [{chooser.KEYS_AT[k]}](https://{chooser.KEYS_AT[k]}).")
    if keys and st.button("Forget all keys"):
        ss.api_keys = {}
        await remember.forget()  # noqa: F704
        st.rerun()

# ── Bonsai ──
if mine:
    with drawer("bonsai", "Bonsai on this computer", f"running, {size(mine['memory'])} of memory" if mine["loaded"] else "saved here, not running" if mine["cached"] else "not downloaded"):
        st.markdown(f"Bonsai is a small open model that runs inside this browser. It downloads once, {bonsai.SIZE_MB} MB, and is checked against its published fingerprint.")
        if mine["took"]:
            st.caption(f"Downloaded this visit: {size(mine['used'])} in {mine['took']:.0f} s, {mine['used'] / mine['took'] / 1e6:.1f} MB a second ({mine['used'] * 8 / mine['took'] / 1e6:.0f} Mbit/s).")
        if mine["tps"]:
            st.caption(f"Last answer: {mine['tps']:.1f} tokens a second on {mine['threads']} cores.")

        def set_engine() -> None:
            ss.drawer = "bonsai"
            ss.engine_wish = {"cores": ss.get("b_cores", mine["cores"]), "free": ss.b_free, "gpu": ss.get("b_gpu", False), "gpuPct": ss.get("b_share", mine["gpuPct"])}
        for name, value in (("b_cores", mine["cores"]), ("b_free", mine["free"]), ("b_gpu", mine["gpu"]), ("b_share", mine["gpuPct"])):
            ss[name] = value
        if mine["most"] > 1:
            st.slider(f"Processor cores, of {mine['reported']}", 1, mine["most"], key="b_cores", on_change=set_engine, help="More answers sooner. Fewer leaves room for your other programs. One is always left free.")
        st.toggle("Free the memory after 5 quiet minutes", key="b_free", on_change=set_engine, help="Bonsai then takes a few seconds to start again. Nothing is downloaded twice.")
        if mine["hasGpu"]:
            st.toggle("Use the graphics card", key="b_gpu", on_change=set_engine, help="Only if this browser's card passes a check. Also used if you donate compute.")
            if mine["gpu"]:
                st.slider("Most of the card's time it may take (%)", 25, 100, step=5, key="b_share", on_change=set_engine)
        if mine["loaded"]:
            st.caption("Changes to cores and the graphics card count after a restart.")
        with st.container(horizontal=True):
            if not mine["loaded"] and st.button("Start Bonsai" if mine["cached"] else f"Download Bonsai ({bonsai.SIZE_MB} MB)"):
                if await chooser.start_bonsai():  # noqa: F704
                    ss.drawer = "bonsai"
                    st.rerun()
            for do, text, shown in (("restart", "Restart Bonsai", mine["loaded"]), ("unload", "Free the memory now", mine["loaded"]), ("forget", "Remove from this browser", mine["loaded"] or mine["cached"])):
                if shown and st.button(text, key=f"b_do_{do}"):
                    ss.drawer = "bonsai"
                    with st.spinner("One moment…"):
                        await bonsai.request("engine", op=do, wait=120)  # noqa: F704
                    st.rerun()

# ── answers ──
with drawer("answers", "Answers", f"{ss.passages} passages, {'asks before it searches' if not ss.auto else 'searches by itself'}"):
    kept(st.slider, "Passages to read", "passages", 3, 10, help="More gives a model more to go on, and takes longer.")
    kept(st.select_slider, "Longest answer (tokens)", "longest", [512, 1024, 1500, 2048, 4096], help="Raise it if a model stops because it used its whole length thinking.")
    kept(st.slider, "Temperature", "temperature", 0.0, 1.0, step=0.05, help="Lower keeps a model closer to the sources. OpenAI's, Anthropic's and xAI's models set their own.")
    kept(st.toggle, "Search open sources without asking", "auto", help="When the corpus has no good evidence, send the search words to Europe PMC, openFDA and Hugging Face at once.")
    kept(st.radio, "Pace with services", "pace", list(pace.MODES), format_func=pace.MODES.get, horizontal=True,
         help="Casual asks each service one question at a time and waits when an allowance is near, so free plans last. It never slows Bonsai or your own computer.")
    st.caption("Emergency rules, first aid and the check against the sources are always on. No setting here turns them off.")

# ── library ──
if lib:
    subjects = lib["subjects"]
    with drawer("library", "Your library and storage", f"{len(subjects)} subject{'' if len(subjects) == 1 else 's'}, {size(sum(x['bytes'] for x in subjects.values()))}" if lib["on"] else "off"):
        st.markdown("""drAIML can read more about the subjects you ask about and keep it in this browser. The first question on a subject asks for up to 25 articles; going on
with it asks for 100, then 250. A search you finish in the RAGEbar counts too. Your next question on that subject uses them.

**What is sent:** up to five words, to Europe PMC and openFDA, and only words that are names of topics or medicines in this corpus. Never your question.

**What is kept:** the articles and those words. They can show what you asked about, so leave this off on a shared computer.""")
        c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
        ss.lib_on, ss.lib_limit = lib["on"], lib["limit"]

        def set_library() -> None:
            ss.library_wish, ss.drawer = (ss.lib_on, ss.lib_limit), "library"
        c1.toggle("Let my library grow", key="lib_on", on_change=set_library)
        c2.selectbox("Most space it may use", library.LIMITS, key="lib_limit", on_change=set_library, format_func=lambda n: size(n * 1e6))
        if todo := ss.pop("library_wish", None):
            await library.switch(*todo)  # noqa: F704
            st.rerun()
        if library.now["subject"] or library.now["said"]:
            st.caption(f"Reading more about {library.now['subject']}." if library.now["subject"] else library.now["said"])
        if subjects:
            st.dataframe(pd.DataFrame([{"subject": x["terms"], "documents": x["docs"], "depth": f"{x['depth']} of {len(library.DEPTH)}", "fetched": x["added"], "kB": round(x["bytes"] / 1e3)}
                                       for x in sorted(subjects.values(), key=lambda x: -x["used"])]), hide_index=True, use_container_width=True)
            c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
            one = c1.selectbox("Remove one subject", list(subjects), None, format_func=lambda k: subjects[k]["terms"], placeholder="Choose a subject")
            if one:
                await library.remove(one, state._index)  # noqa: F704
                st.rerun()
            if c2.button("Delete the whole library", use_container_width=True):
                await library.clear(state._index)  # noqa: F704
                st.rerun()
        d = lib["data"]
        rest = d["page"] + library.worker_bytes()
        st.dataframe(pd.DataFrame([("Kept in this browser", size(lib["usage"])), ("The browser allows", size(lib["quota"]) if lib["quota"] else "It does not say"),
                                   ("Data used this visit by Bonsai", size(d["model"])), ("Data used this visit by the app and corpus", size(rest))], columns=["storage and data", "amount"]),
                     hide_index=True, use_container_width=True)
        st.caption((f"{d['unknown']} files did not say their size, so the real figure is higher. " if d["unknown"] else "")
                   + "What the browser allows is counted from the whole disk, not from what is free on it. "
                   + ("The browser has agreed not to clear this by itself." if lib["persisted"] else "The browser may clear it when the disk fills, and Safari after seven days without a visit."))

# ── account and compute ──
with drawer("account", "Account and this tab", f"signed in as {ss.hf_user}" if ss.get("hf_user") else "not signed in"):
    with st.container(horizontal=True):
        if state.oauth_available():
            st.button("Sign in with Hugging Face", on_click=bonsai.request_signin)
        if bonsai.available():
            st.button("Donate compute", on_click=bonsai.open_donate, help="Lend this computer's spare time to people who cannot run a model.")
        if ss.history:
            from draiml import consult
            st.download_button("Save the conversation", consult.transcript_markdown(ss.history), f"draiml-{date.today()}.md", "text/markdown")
        if (ss.history or ss.api_keys) and st.button("Clear this tab"):
            ss.history, ss.gap, ss.queue, ss.api_keys = [], None, None, {}
            await remember.forget()  # noqa: F704
            st.rerun()
    st.caption("Your questions, answers, keys and settings live in this tab and are gone when you close it, except keys and settings you had remembered. “Clear this tab” removes the conversation and the keys now. Bonsai and your library stay until you remove them above.")
