"""Response actions: copy to clipboard and export as .txt. Built as a row so share targets
(social, email) can be added beside them later."""
from __future__ import annotations

import html
import json
import time

import streamlit as st
import streamlit.components.v1 as components

DISCLAIMER = ("drAIML provides information, not diagnosis, and does not replace a clinician. "
              "In an emergency call your local emergency number.")


def response_text(m: dict, question: str = "") -> str:
    """Plain-text export of one answer, with its question, model and cited sources."""
    lines = ["drAIML 3 — consultation response",
             f"Date: {time.strftime('%Y-%m-%d %H:%M')}",
             f"Model: {m.get('model', '')}", ""]
    if question:
        lines += ["Question:", question, ""]
    lines += ["Answer:", m.get("content", ""), ""]
    if m.get("hits"):
        lines.append("Evidence:")
        for h in m["hits"]:
            url = f" {h['url']}" if h.get("url") else ""
            lines.append(f"  [{h['rank']}] {h['title']}. {h['cite']}. {h['ref']} ({h['licence']}){url}")
        lines.append("")
    lines += ["—", DISCLAIMER, "https://huggingface.co/spaces/PYTHAI/drAIML"]
    return "\n".join(lines)


def script_literal(text: str) -> str:
    """A JS string literal safe inside an HTML <script> block. json.dumps alone lets a model's answer containing
    "</script>" close the block and run its own HTML on the Space's origin (where the HF sign-in token lives)."""
    return (json.dumps(text).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def _copy_button(text: str, dark: bool) -> None:
    fg, bd, bg = ("#e3efee", "#2c4a48", "#13201f") if dark else ("#12302f", "#cfdcdb", "#ffffff")
    components.html(f"""
<style>html,body{{margin:0;padding:0;overflow:hidden}}</style>
<button id="b" title="Copy this response" aria-label="Copy this response"
  style="font:14px 'Source Sans 3',system-ui,sans-serif;color:{fg};background:{bg};border:1px solid {bd};
         border-radius:8px;padding:4px 10px;cursor:pointer;width:100%;height:40px;box-sizing:border-box">⧉ Copy</button>
<script>
const t = {script_literal(text)};
const b = document.getElementById('b');
b.onclick = async () => {{
  try {{ await navigator.clipboard.writeText(t); }}
  catch (e) {{
    const a = document.createElement('textarea'); a.value = t; document.body.appendChild(a);
    a.select(); document.execCommand('copy'); a.remove();
  }}
  b.textContent = '✓ Copied'; setTimeout(() => b.textContent = '⧉ Copy', 1600);
}};
</script>""", height=42)


def actions_row(m: dict, question: str, key: str) -> None:
    """Top-right actions for an answer: model label on the left, Copy and .txt on the right."""
    dark = (st.context.theme.type == "dark") if hasattr(st.context, "theme") and st.context.theme else False
    left, c_copy, c_txt = st.columns([6, 1.1, 1.1], vertical_alignment="center")
    left.caption(html.escape(m.get("model", "")))
    text = response_text(m, question)
    with c_copy:
        _copy_button(text, dark)
    c_txt.download_button("⬇ .txt", text, file_name=f"draiml-response-{key}.txt", mime="text/plain",
                          key=f"txt_{key}", on_click="ignore", use_container_width=True,
                          help="Export this response as a text file")
