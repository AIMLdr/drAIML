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
    st.Page("views/consult.py", title="Consultation", default=True),
    st.Page("views/medicine.py", title="Open medicine"),
    st.Page("views/corpus.py", title="Corpus"),
    st.Page("views/models.py", title="Models and datasets"),
    st.Page("views/about.py", title="About"),
], position="top")
nav.run()
st.html(f'<p class="foot">drAIML gives information, not a diagnosis, and does not replace a clinician. Version {__version__}, MIT licence, '
        '<a href="https://github.com/AIMLdr/drAIML" target="_blank" rel="noopener">source code</a>.</p>')
