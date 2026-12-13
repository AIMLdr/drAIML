"""drAIML's old address (streamlit run draiml.py, aimldr.streamlit.app). drAIML 3 runs in the visitor's browser, so this
page only points there: it takes no questions and no keys. Version 1 is in drAIMLfoundations.zip."""
import streamlit as st

st.set_page_config(page_title="drAIML", page_icon="⚕️")
st.title("⚕️ drAIML has moved")
st.error("Emergency? Call your local emergency number.")
st.write("drAIML now runs in your own browser, with nothing stored on a server.")
st.link_button("Open drAIML", "https://huggingface.co/spaces/PYTHAI/drAIML", type="primary")
