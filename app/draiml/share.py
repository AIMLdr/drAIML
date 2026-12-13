"""Response actions: copy to clipboard and export as .txt. Built as a row so share targets
(social, email) can be added beside them later."""
from __future__ import annotations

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


def actions_row(m: dict, question: str, key: str) -> None:
    """Under an answer: copy it, or save it as a text file. Both happen in this page."""
    dark = (st.context.theme.type == "dark") if hasattr(st.context, "theme") and st.context.theme else False
    fg, bd, bg = ("#e3efee", "#2c4a48", "#132220") if dark else ("#12302f", "#cfdcdb", "#ffffff")
    components.html(f"""
<style>html,body{{margin:0;padding:0;overflow:hidden}} div{{display:flex;gap:10px}}
button{{font:600 15px system-ui,sans-serif;color:{fg};background:{bg};border:1px solid {bd};border-radius:8px;padding:0 14px;height:40px;cursor:pointer}}
button:focus-visible{{outline:2px solid {fg};outline-offset:-4px}}</style>
<div><button id="copy">Copy answer</button><button id="save">Save as text</button></div>
<script>
const t = {script_literal(response_text(m, question))};
const done = (b, now) => {{ const was = b.textContent; b.textContent = now; setTimeout(() => b.textContent = was, 1600); }};
copy.onclick = async () => {{
  try {{ await navigator.clipboard.writeText(t); }}
  catch (e) {{
    const a = document.createElement('textarea'); a.value = t; document.body.appendChild(a);
    a.select(); document.execCommand('copy'); a.remove();
  }}
  done(copy, 'Copied');
}};
save.onclick = () => {{
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([t], {{type: 'text/plain'}}));
  a.download = {script_literal(f"draiml-answer-{key}.txt")}; a.click(); done(save, 'Saved');
}};
</script>""", height=42)
