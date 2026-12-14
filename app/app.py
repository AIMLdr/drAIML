"""drAIML: open medicine from an open corpus. Runs in the browser (stlite)."""
import os

import streamlit as st

from draiml import __version__, bonsai, chooser, remember, state

st.set_page_config(page_title="drAIML — open medicine", page_icon="⚕️", layout="wide")

if "hf_token" not in st.session_state:  # handed over by the page's "Sign in with Hugging Face"
    st.session_state.hf_token = os.environ.get("HF_TOKEN") or ""
    st.session_state.hf_user = os.environ.get("HF_USER") or ""
    st.session_state.hf_oauth = bool(st.session_state.hf_token)

state.init()
await remember.restore()      # keys and choices, if the person had them kept on this device
state.init()
state.start_loading()  # fetch the corpus while the visitor reads or types

nav = st.navigation([
    st.Page("views/consult.py", title="Consultation", default=True),
    st.Page("views/medicine.py", title="Open medicine"),
    st.Page("views/corpus.py", title="Corpus"),
    st.Page("views/models.py", title="Models and datasets"),
    st.Page("views/about.py", title="About"),
    st.Page("views/admin.py", title="Admin", visibility="hidden"),      # opened by the buttons in the page's header
], position="top")
if st.button("Admin", key="open_admin"):        # out of sight: admin.js presses it
    st.switch_page("views/admin.py")
bonsai.tell("reader", reader=st.session_state.get("audience", "patient"))      # the page wears the clinician's colours
nav.run()
await remember.keep()
chooser.announce()
st.html(f'<p class="foot">drAIML gives information, not a diagnosis, and does not replace a clinician. Version {__version__}, MIT licence, '
        '<a href="https://github.com/AIMLdr/drAIML" target="_blank" rel="noopener">source code</a>.</p>')
