"""drAIML 3 — open medicine from an open corpus. Runs in the browser (stlite)."""
import os

import streamlit as st

from draiml import __version__, state

st.set_page_config(page_title="drAIML — open medicine", page_icon="⚕️", layout="wide")

if "hf_token" not in st.session_state:  # handed over by the page's "Sign in with Hugging Face"
    st.session_state.hf_token = os.environ.get("HF_TOKEN") or ""
    st.session_state.hf_user = os.environ.get("HF_USER") or ""
    st.session_state.hf_oauth = bool(st.session_state.hf_token)

state.start_loading()  # fetch the corpus while the visitor reads or types

nav = st.navigation([
    st.Page("views/consult.py", title="Consultation", icon="🩺", default=True),
    st.Page("views/medicine.py", title="Open medicine", icon="💊"),
    st.Page("views/corpus.py", title="Corpus", icon="📚"),
    st.Page("views/models.py", title="Models · Datasets", icon="🧠"),
    st.Page("views/about.py", title="About · Oath", icon="⚕️"),
])
with st.sidebar:
    st.markdown(f"### ⚕️ drAIML `{__version__}`")
nav.run()
st.markdown("---\n**Information, not a diagnosis.** drAIML does not replace a clinician. In an emergency call your local "
            "emergency number. · MIT · [source](https://github.com/AIMLdr/drAIML)")
