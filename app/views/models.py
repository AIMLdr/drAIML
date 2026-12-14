import urllib.parse
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from draiml import catalogue, hub, local, net, state

state.init()
ss = st.session_state
st.title("Models and datasets")
st.caption("Every model on this shortlist is open source — an OSI licence on the model **and** on every base model it was built "
           "from. MedGemma, Llama- and Gemma-3-based medical models are left out for that reason. Hosted availability "
           "is read live from Hugging Face Inference Providers.")


def use(engine: str, model: str, url: str | None = None):
    ss.engine, ss.model = engine, model
    if url:
        ss.custom_url = url
    st.switch_page("views/consult.py")


tabs = st.tabs(["Hosted engines", "Medical specialists", "Medical vision", "Tools", "Datasets", "All open models"])

with tabs[0]:
    hosted = await catalogue.hosted_engines()  # noqa: F704
    st.markdown(f"**{len(hosted)}** open chat models are live on HF Inference Providers right now. ★ = recommended "
                "for consultation. Calls bill the signed-in visitor's HF account.")
    df = pd.DataFrame([{"★": "★" if e["curated"] else "", "model": e["id"], "licence": e["licence"],
                        "vision": "🖼" if e["vision"] else "", "context": e["ctx"] or None,
                        "$/M tok (in+out)": e["price_per_m"], "providers": ", ".join(e["providers"]),
                        "note": e["note"]} for e in hosted])
    ev = st.dataframe(df, hide_index=True, use_container_width=True, on_select="rerun", selection_mode="single-row",
                      column_config={"context": st.column_config.NumberColumn(format="%d"),
                                     "$/M tok (in+out)": st.column_config.NumberColumn(format="%.2f")})
    rows = ev.selection.rows if ev and ev.selection else []
    if rows:
        mid = df.iloc[rows[0]]["model"]
        if st.button(f"Consult with {mid}", type="primary"):
            use("hf", mid)

with tabs[1]:
    st.markdown("Medical fine-tunes with open weights. None is currently served by HF Inference Providers, so run "
                "them on your own computer with [Ollama](https://ollama.com/download). Your question then stays there.\n\n"
                "Run the line under a model in a terminal, then press **Use via Ollama**. drAIML tells you if Ollama needs anything else. "
                f"[Full guide]({local.GUIDE})")
    for m in catalogue.curated_models("specialist"):
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            size = f" · {m['params_b']}B" if m.get("params_b") else ""
            c1.markdown(f"**[{m['id']}](https://huggingface.co/{m['id']})** · `{m['licence']}`{size} · "
                        f"{m.get('specialty', '')}")
            if m.get("note"):
                c1.caption(m["note"])
            if m.get("providers"):
                c1.success("Live on HF Inference: " + ", ".join(m["providers"]))
            cmd = catalogue.ollama_command(m.get("gguf"))
            if cmd:
                c1.code(cmd, language="bash")
                if c2.button("Use via Ollama", key="sp_" + m["id"]):
                    use("custom", "hf.co/" + m["gguf"], ss.custom_url or "http://localhost:11434/v1")
            else:
                c1.caption("No open GGUF build found — serve the safetensors with vLLM or TGI, then choose “This computer”.")

with tabs[2]:
    st.markdown("Open medical vision-language models (radiology, pathology, dermatology). Image upload in the "
                "consultation is planned; today use them via your own endpoint.")
    for m in catalogue.curated_models("vision") + catalogue.curated_models("vision-engine"):
        cmd = catalogue.ollama_command(m.get("gguf"))
        st.markdown(f"- **[{m['id']}](https://huggingface.co/{m['id']})** · `{m['licence']}` · {m.get('specialty', m.get('note', ''))}"
                    + (f"  \n  `{cmd}`" if cmd else ""))

with tabs[3]:
    st.markdown("Embeddings, encoders, entity recognition, removing personal details, and speech — the building blocks.")
    tools = [m for m in catalogue.curated()["models"] if m["role"] in ("embedding", "encoder", "ner", "deidentify", "speech")]
    st.dataframe(pd.DataFrame([{"model": m["id"], "role": m["role"], "licence": m["licence"],
                                "hosted": ", ".join(m.get("providers") or []), "note": m.get("note", "")}
                               for m in tools]), hide_index=True, use_container_width=True)

with tabs[4]:
    st.markdown("drAIML does **not** answer from these: its own sources are on the Corpus page. Many hold exam questions or AI-written text, "
                "and a dataset's licence does not always cover the text inside it.")
    ss.setdefault("ds_show", "Every open dataset")
    show = st.radio("Show", ["Every open dataset", "The shortlist"], key="ds_show", horizontal=True, label_visibility="collapsed")
    if show == "The shortlist":
        st.dataframe(pd.DataFrame([{"dataset": d["id"], "kind": d["role"], "licence": d["licence"], "note": d.get("note", ""), "downloads": d["downloads"],
                                    "link": f"https://huggingface.co/datasets/{d['id']}"} for d in catalogue.curated_datasets()]),
                     hide_index=True, use_container_width=True, column_config={"link": st.column_config.LinkColumn(display_text="open")})
    elif not ss.get("ds_open"):
        st.markdown("Search every open medical dataset on Hugging Face, with those added or changed today. Opening the list downloads about 3 MB and asks Hugging Face what is new.")
        if st.button("Open the list", type="primary"):
            ss.ds_open = True
            st.rerun()
    else:
        try:
            with st.spinner("Asking Hugging Face what is new…"):
                now = await catalogue.datasets(refresh=ss.pop("ds_again", False))  # noqa: F704
        except Exception as e:  # noqa: BLE001
            st.error(f"The list could not be opened ({type(e).__name__}). Check your connection, then reload the page.")
            st.stop()
        c1, c2 = st.columns(2)
        words = c1.text_input("Words in the name, task or topic", placeholder="diabetes, radiology, nursing", key="ds_words")
        per = now.counts()
        about = c2.selectbox("Category", ["", *(c for c in hub.categories() if per[c])], format_func=lambda c: f"{c} ({per[c]:,})" if c else f"all ({len(now.rows):,})", key="ds_about",
                             help="Guessed from the publisher, the name and the topics, so some are in the wrong place.")
        c2, c3 = st.columns(2)
        order = c2.selectbox("Order", ["updated", "created", "likes", "downloads"], key="ds_order",
                             format_func={"updated": "Last changed", "created": "Newest", "likes": "Most liked", "downloads": "Most downloaded"}.get)
        task = c3.selectbox("Task", ["", *sorted({r["task"] for r in now.rows.values() if r["task"]})], format_func=lambda t: t or "any", key="ds_task")
        wide = st.checkbox("Include general datasets that only carry a medical tag", value=True, key="ds_wide")
        again = st.checkbox(f"Show copies too ({len(now.copied()):,})", key="ds_copies", help="Datasets whose first change says they were duplicated from another one in this list.")
        asked = ss.setdefault("ds_asked", {})
        if words.strip() and st.button(f"Ask Hugging Face for “{words.strip()[:40]}”", help="Looks for these words in names and topics on the Hub now. Only these words are sent."):
            try:
                found = await hub.search(words)  # noqa: F704
                asked[words] = (len(found), *now.asked(words, found))
            except Exception:  # noqa: BLE001
                st.warning("Hugging Face did not answer. The list below is what drAIML has.")
        if words in asked:
            n, untagged, left = asked[words]
            st.caption(f"Hugging Face found {n}{' or more' if n >= 100 else ''}. " + (f"Left out: {', '.join(f'{k} {why}' for why, k in left.most_common())}. " if left else "")
                       + f"[See them all there](https://huggingface.co/datasets?search={urllib.parse.quote(words)}).")
        rows = now.find(words, task, wide, order, about, again)
        more = [r for r in (asked[words][1] if words in asked else []) if r["id"] not in now.rows and not task and not about]
        rows += [{**r, "untagged": True} for r in more]
        checked = (f"Up to date with Hugging Face: {now.added:,} added since the list was made on {now.built}." if not now.missed else
                   f"Hugging Face did not answer, so this is the list of {now.built}." if now.missed >= len(hub.QUERIES) else
                   f"Partly up to date: {now.missed} of {len(hub.QUERIES)} questions to Hugging Face were not fully answered.")
        with st.container(horizontal=True, vertical_alignment="center"):
            st.caption(f"{len(rows) - len(more):,} of {len(now.rows):,} datasets{', showing 500' if len(rows) > 500 else ''}{f', and {len(more)} that match your words but are not tagged as medical' if more else ''}. {checked}")
            if st.button("Check again"):
                ss.ds_again = True
                st.rerun()
        month = (date.today() - timedelta(days=30)).isoformat()
        picked = st.dataframe(pd.DataFrame([{"": "untagged" if r.get("untagged") else "new" if r.get("created", "") >= month else "changed" if r["updated"] >= month else "", "dataset": r["id"], "category": now.category(r), "last changed": r["updated"],
                                             "licence": r["licence"], "task": r["task"], "downloads (30 days)": r["downloads"], "likes": r["likes"]} for r in rows[:500]],
                                           columns=["", "dataset", "category", "last changed", "licence", "task", "downloads (30 days)", "likes"]),
                              hide_index=True, use_container_width=True, on_select="rerun", selection_mode="single-row",
                              key=f"ds_table_{words}_{order}_{task}_{about}_{again}_{wide}_{len(more)}")      # a new search starts with nothing chosen
        sel = [n for n in (picked.selection.rows if picked else []) if n < len(rows)]
        if not sel:
            st.caption("“New” and “changed” mean within the last 30 days. Choose a row to see what changed and to search inside.")
        else:
            r = rows[sel[0]]
            with st.container(border=True):
                st.subheader(r["id"])
                st.markdown(f"[Open on Hugging Face](https://huggingface.co/datasets/{r['id']}) · {r['licence']}" + (f" · made {r['created']}" if r.get("created") else "") + f" · changed {r['updated']}")
                log, where = await net.gather_limited([hub.history(r["id"]), hub.parts(r["id"])])  # noqa: F704
                if isinstance(log, net.HTTPError) and log.status in (401, 403, 404):
                    st.warning("This dataset is gone, or its author made it private, since the list was made.")
                up = now.copies.get(r["id"]) or (hub.origin([t for _, t in log]) if not isinstance(log, Exception) else "")
                if up:
                    st.markdown(f"**A copy of** [{up}](https://huggingface.co/datasets/{up}), or it began as one.")
                n = sum(now.copies.get(c) == r["id"] for c in now.rows)
                if n:
                    st.caption(f"{n} other dataset{'s' if n > 1 else ''} in this list began as a copy of this one.")
                if not isinstance(log, Exception) and log:
                    st.markdown("**Latest changes**")
                    st.dataframe(pd.DataFrame(log, columns=["day", "what its author wrote"]), hide_index=True, use_container_width=True)
                st.markdown("**Look inside**")
                if isinstance(where, Exception) or not where:
                    st.caption("Hugging Face cannot show the inside of this dataset. Its own page may have more.")
                else:
                    c1, c2 = st.columns([2, 3])
                    part = c1.selectbox("Part", where, format_func=lambda p: p[1] if p[0] == "default" else f"{p[0]}, {p[1]}", key=f"ds_part_{r['id']}")
                    inside = c2.text_input("Words to find in it", key=f"ds_in_{r['id']}", help="These words are sent to Hugging Face. Leave out anything that identifies a person.").strip()
                    try:
                        with st.spinner("The first search of a dataset can take a minute…" if inside else "Reading…"):
                            got, total = await hub.look(r["id"], *part, inside)  # noqa: F704
                        st.caption(f"{total:,} rows{' hold these words' if inside else ''}" + (f", showing {len(got)}" if total > len(got) else "") + ". Nobody has checked them for drAIML, and they are not medical advice.")
                        if got:
                            st.dataframe(pd.DataFrame(got), hide_index=True, use_container_width=True)
                    except Exception as e:  # noqa: BLE001
                        st.caption("Hugging Face cannot search inside this dataset." if inside and isinstance(e, net.HTTPError) and e.status < 500 else
                                   "Hugging Face is still preparing this dataset. Try again in a minute." if isinstance(e, net.HTTPError) and e.status in (500, 503) else
                                   "Hugging Face could not read this part.")

with tabs[5]:
    st.markdown("Every open medical model found on Hugging Face. Nobody has tested them for drAIML. Being listed means only that the licence is open, "
                "including the base models they name.")
    if st.toggle("Load the full list"):
        d = await catalogue.directory()  # noqa: F704
        c2, c3 = st.columns(2)
        words = c2.text_input("Words in the name, task or topic", placeholder="radiology, icd, whisper", key="m_words")
        task = c3.selectbox("Task", ["", *sorted({r[4] for r in d["models"] if r[4]})], format_func=lambda t: t or "any", key="m_task")
        wide = st.checkbox("Include general models that only carry a medical tag", key="m_wide")
        rows = catalogue.find(d, "models", words, task, named=not wide)
        st.caption(f"{len(rows):,} of {len(d['models']):,} models, most liked first, showing up to 500. Read from the Hub on {d.get('checked', d['built'])[:10]}. "
                   f"Left out when the list was made on {d['built'][:10]}: " + ", ".join(f"{n:,} {why}" for why, n in d["left_out"]["models"].items()) + ".")
        st.dataframe(pd.DataFrame([{"name": r["id"], "licence": r["licence"], "task": r["task"], "downloads (30 days)": r["downloads"], "likes": r["likes"],
                                    "updated": r["updated"], "base licences": "checked" if r["bases_known"] else "could not check", "link": "https://huggingface.co/" + r["id"]} for r in rows[:500]]),
                     hide_index=True, use_container_width=True, column_config={"link": st.column_config.LinkColumn(display_text="open")})
