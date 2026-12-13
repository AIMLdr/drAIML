"""Pieces shared by the views."""
from __future__ import annotations

import html
import re

import streamlit as st

LICENCE = {"us-public-domain": "public domain (US)", "cc0": "CC0", "cc-by": "CC BY", "cc-by-sa": "CC BY-SA"}


def passage(h: dict, n: int | None = None, limit: int = 1200, legs: bool = True) -> None:
    """One passage with what a reader needs to judge it: kind of source, date, licence, link, and which legs found it."""
    from .rag import GRADES
    label = GRADES.get(h["grade"], (9, h["grade"]))[1]
    num = f"**[{n}]** " if n else ""
    new = " · found just now" if h.get("live") else ""
    st.markdown(f"{num}**[{h['title']}]({h['url']})**  \n{label} · {h['section']} · {h['date'][:7] or 'no date'}{new}")
    text = h["text"] if len(h["text"]) <= limit else h["text"][:limit].rsplit(" ", 1)[0] + " …"
    st.text(text)
    found = ", ".join(f"{k} #{v}" for k, v in (h.get("ranks") or {}).items())
    st.caption(f"{h['cite']} · {LICENCE.get(h['licence'], h['licence'])} · {h['ref']}" + (f" · RAGE: {found}" if found and legs else ""))


def legs_line(env: dict) -> str:
    """What each search leg did, as ragesearch/1 reports it."""
    return " · ".join(f"{k} {v['n']} in {v['ms']:.0f} ms" if v["ok"] else f"{k}: {v.get('error')}" for k, v in (env.get("legs") or {}).items())


def esc(s: str) -> str:
    return html.escape(s or "")


QUOTED = re.compile(r"^- “(.+)” \[(\d+)\]$")


def leaflet(content: str, hits: list[dict]) -> str:
    """An answer made of quotations, as HTML: each source named once, above its own sentences, which are highlighted.
    Returns "" when the answer is not made of quotations."""
    from .rag import GRADES
    table, by, says = {h["rank"]: h for h in hits}, {}, []
    for line in filter(str.strip, content.split("\n")):
        m = QUOTED.match(line)
        if m and int(m[2]) in table:
            by.setdefault(int(m[2]), []).append(m[1])
        else:
            says.append(line.replace("**", ""))
    if not by:
        return ""
    out = [f'<p class="says">{esc(x)}</p>' for x in says]
    for n, quotes in by.items():
        h = table[n]
        title = esc(h["title"])
        if re.match(r"https?://", h["url"] or ""):
            title = f'<a href="{esc(h["url"])}" target="_blank" rel="noopener">{title}</a>'
        kind = GRADES.get(h["grade"], (9, h["grade"]))[1]
        year = f", {h['date'][:4]}" if h["date"] else ""
        out.append(f'<section><p class="from">{title}<br>{esc(kind)}{esc(year)}. Source {n}</p>'
                   + "".join(f"<blockquote><mark>{esc(q)}</mark></blockquote>" for q in quotes) + "</section>")
    return f'<div class="leaflet">{"".join(out)}</div>'
