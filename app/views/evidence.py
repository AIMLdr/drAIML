import streamlit as st

from draiml import rag, state

state.init()
st.title("🔎 Evidence search")
st.caption("Search drAIML's open evidence index directly — no sign-in needed. Passages come from openly licensed "
           "datasets on the Hugging Face Hub ([PYTHAI/drAIML-evidence](https://huggingface.co/datasets/PYTHAI/drAIML-evidence)).")

index = await state.evidence_index()  # noqa: F704
if index is None:
    st.stop()

srcs = index.sources
st.markdown(" · ".join(f"[{s['repo']}](https://huggingface.co/datasets/{s['repo']}) `{s['licence']}` {s['count']:,}"
                       for s in srcs))
c1, c2 = st.columns([4, 1])
q = c1.text_input("Query", placeholder="e.g. safe antibiotic for UTI in pregnancy", label_visibility="collapsed")
k = c2.number_input("Results", 1, 30, 10, label_visibility="collapsed")
if q:
    hits, method = await rag.search(index, q, int(k), state.key_for("hf"))  # noqa: F704
    st.caption(f"{len(hits)} results · {method} over {index.N:,} passages")
    if not hits:
        st.info("No passage matches those words. Try medical terms or synonyms.")
    for h in hits:
        with st.container(border=True):
            link = f" · [source]({h.url})" if h.url else ""
            st.markdown(f"**[{h.rank}]** [`{h.source}`](https://huggingface.co/datasets/{h.source}) · {h.licence} · "
                        f"`{h.ref}`{link}")
            st.markdown(h.text.replace("\n", "  \n"))
