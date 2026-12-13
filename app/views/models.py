import pandas as pd
import streamlit as st

from draiml import catalogue, local, state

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


tabs = st.tabs(["Hosted engines", "Medical specialists", "Medical vision", "Tools", "Datasets", "Everything open"])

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
    st.markdown("Open medical datasets. drAIML does **not** answer from these: its own sources are on the Corpus page. Many hold exam "
                "questions or AI-written text, and a dataset's licence does not always cover the text inside it.")
    st.dataframe(pd.DataFrame([{"dataset": d["id"], "kind": d["role"], "licence": d["licence"], "note": d.get("note", ""), "downloads": d["downloads"],
                                "link": f"https://huggingface.co/datasets/{d['id']}"} for d in catalogue.curated_datasets()]),
                 hide_index=True, use_container_width=True, column_config={"link": st.column_config.LinkColumn(display_text="open")})

with tabs[5]:
    st.markdown("Every open medical model and dataset found on Hugging Face. Nobody has tested them for drAIML. Being listed means only that the "
                "licence is open, for models including the base models they name.")
    if st.toggle("Load the full list"):
        d = await catalogue.directory()  # noqa: F704
        c1, c2, c3 = st.columns([1, 2, 2])
        kind = c1.radio("Show", ["models", "datasets"])
        words = c2.text_input("Words in the name or task", placeholder="radiology, icd, whisper")
        task = c3.selectbox("Task", ["", *sorted({r[4] for r in d[kind] if r[4]})], format_func=lambda t: t or "any")
        wide = st.checkbox("Include general repositories that only carry a medical tag")
        rows = catalogue.find(d, kind, words, task, named=not wide)
        st.caption(f"{len(rows):,} of {len(d[kind]):,} {kind}, most liked first, showing up to 500. Read from the Hub on {d['built'][:10]}. Left out: "
                   + ", ".join(f"{n:,} {why}" for why, n in d["left_out"][kind].items()) + ".")
        pre = "https://huggingface.co/" + ("datasets/" if kind == "datasets" else "")
        st.dataframe(pd.DataFrame([{"name": r["id"], "licence": r["licence"], "task": r["task"], "downloads (30 days)": r["downloads"], "likes": r["likes"],
                                    "updated": r["updated"], "base licences": "checked" if r["bases_known"] else "could not check", "link": pre + r["id"]} for r in rows[:500]]),
                     hide_index=True, use_container_width=True, column_config={"link": st.column_config.LinkColumn(display_text="open")})
