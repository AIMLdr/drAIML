import pandas as pd
import streamlit as st

from draiml import gaps, library, rag, safety, state, ui

state.init()
st.title("Corpus")
st.caption("Everything drAIML answers from. Search it here, or with the RAGEbar at the top of the page.")
index = await state.evidence_index()  # noqa: F704
if index is None:
    st.stop()
m = index.meta

c = st.columns(4)
c[0].metric("Passages", f"{m['count']:,}")
c[1].metric("Documents", f"{m['documents']:,}")
c[2].metric("Medicines", f"{m['medicines']:,}")
c[3].metric("Built", m["built"][:10])

q = st.text_input("Search the corpus", placeholder="nitrofurantoin pregnancy")
if q:
    t = safety.triage(q)
    if t.emergency:
        st.error(t.banner())
    hits, env = rag.search(index, q, 12)
    cov = rag.coverage(index, q, hits)
    st.caption(f"RAGE ({env['standard']}, fused by rank): {ui.legs_line(env)}")
    if not cov.ok:
        words = gaps.suggest(cov)
        st.warning("nothing that really covers this." if hits else "nothing. the engine is furious.")
        if words:
            st.caption(f"[Report this gap]({gaps.report_url(words)}) (opens a public GitHub issue with the words “{words}”).")
    for h in hits:
        with st.container(border=True):
            ui.passage(h.__dict__, h.rank)

st.subheader("Sources")
st.dataframe(pd.DataFrame([{"source": s["name"], "licence": ui.LICENCE.get(s["licence"], s["licence"]), "passages": s["count"]} for s in m["sources"]]),
             hide_index=True, use_container_width=True)
st.subheader("Kinds of evidence")
st.dataframe(pd.DataFrame([{"kind": rag.GRADES[g][1], "passages": n} for g, n in m["grades"].items() if n]), hide_index=True, use_container_width=True)
if library.available():
    st.subheader("Your library on this device")
    st.markdown("drAIML can read more about the subjects you ask about, and keep it in this browser for your next question.")
    if st.button("Open your library in Admin"):
        st.session_state.drawer = "library"
        st.switch_page("views/admin.py")
st.markdown("""
**What is left out:** papers under non-commercial, no-derivatives or unknown licences; retracted papers, preprints, letters and
protocols; labels of unapproved and homeopathic products; exam questions and AI-written text.

**How it grows:** when a consultation finds no good evidence, drAIML offers to search Europe PMC, openFDA and two open datasets with words you
approve. You can report the words as a gap, so the next update of the corpus searches for them.
""")
st.caption(f"Gaps reported: {m['gaps']['queued']} · answered by this build: {m['gaps']['answered']}")
