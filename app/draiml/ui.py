"""Pieces shared by the views."""
from __future__ import annotations

import html

import streamlit as st

LICENCE = {"us-public-domain": "public domain (US)", "cc0": "CC0", "cc-by": "CC BY", "cc-by-sa": "CC BY-SA"}


def passage(h: dict, n: int | None = None, limit: int = 1200) -> None:
    """One passage with what a reader needs to judge it: kind of source, date, licence, link, and which legs found it."""
    from .rag import GRADES
    label = GRADES.get(h["grade"], (9, h["grade"]))[1]
    num = f"**[{n}]** " if n else ""
    new = " · found just now" if h.get("live") else ""
    st.markdown(f"{num}**[{h['title']}]({h['url']})**  \n{label} · {h['section']} · {h['date'][:7] or 'no date'}{new}")
    text = h["text"] if len(h["text"]) <= limit else h["text"][:limit].rsplit(" ", 1)[0] + " …"
    st.text(text)
    legs = ", ".join(f"{k} #{v}" for k, v in (h.get("ranks") or {}).items())
    st.caption(f"{h['cite']} · {LICENCE.get(h['licence'], h['licence'])} · {h['ref']}" + (f" · RAGE: {legs}" if legs else ""))


def legs_line(env: dict) -> str:
    """What each search leg did, as ragesearch/1 reports it."""
    return " · ".join(f"{k} {v['n']} in {v['ms']:.0f} ms" if v["ok"] else f"{k}: {v.get('error')}" for k, v in (env.get("legs") or {}).items())


def esc(s: str) -> str:
    return html.escape(s or "")
