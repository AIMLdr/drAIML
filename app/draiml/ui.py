"""Pieces shared by the views."""
from __future__ import annotations

import html
import re

import streamlit as st

LICENCE = {"us-public-domain": "public domain (US)", "cc0": "CC0", "cc-by": "CC BY", "cc-by-sa": "CC BY-SA", "ogl-uk-3.0": "Open Government Licence v3.0"}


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


TITLES = {"answer": "Answer", "evidence": "From the sources", "gap": "No good evidence", "causes": "Possible causes", "emergency": "Emergency", "firstaid": "What to do now"}


def window_head(kind: str, who: str, name: str = "") -> str:
    """The title bar of a response window. The page (windows.js) works its buttons."""
    return (f'<div class="whead" data-kind="{esc(kind)}"><strong>{TITLES.get(kind, "Answer")}</strong><span class="who">{esc(who)}</span>'
            '<span class="wbtns">' + (f'<button type="button" data-act="from" data-id="{esc(name)}">Ask from here</button>' if name else "") +
            '<button type="button" data-act="fold" aria-expanded="true">Fold</button>'
            '<button type="button" data-act="full" aria-pressed="false">Full screen</button></span></div>')


def board(cells: list[tuple[str, str, str, str]]) -> str:
    """The readings at the top of Admin: (what, reading, note, lamp)."""
    return '<dl class="board">' + "".join(f'<div data-lamp="{lamp}"><dt>{esc(what)}</dt><dd>{esc(reading)}</dd><dd class="note">{esc(note)}</dd></div>' for what, reading, note, lamp in cells) + "</dl>"


def action_bar(text: str, name: str) -> str:
    return ('<div class="acts"><button type="button" data-act="copy">Copy</button><button type="button" data-act="save">Save as text</button>'
            f'<button type="button" data-act="listen">Listen</button><pre hidden data-name="{esc(name)}">{esc(text)}</pre></div>')


def _strong(grade: str) -> str:
    return "a" if grade in ("reference", "guideline", "label", "selfcare", "exercise") else "b" if grade in ("review", "rct") else "c"


def source_bar(hits: list[dict], used: set[int]) -> str:
    """One segment for each passage found: filled when it is quoted or cited, outlined when not. Shade says what kind it is."""
    if not hits:
        return ""
    from .rag import GRADES
    segs = "".join(f'<i class="{_strong(h["grade"])}{" used" if h["rank"] in used else ""}" title="{h["rank"]}. {esc(h["title"])}: {esc(GRADES.get(h["grade"], (9, h["grade"]))[1])}"></i>'
                   for h in hits)
    kinds = [("a", "patient references, first aid advice, guidelines and drug labels"), ("b", "reviews and randomised trials"), ("c", "other studies")]
    have = {_strong(h["grade"]) for h in hits}
    key = "".join(f'<span><i class="{k} used"></i>{t}</span>' for k, t in kinds if k in have)
    n = len({h["rank"] for h in hits} & used)
    return f'<div class="bar"><p>{len(hits)} passages found, {n} used in this answer</p><div class="segs">{segs}</div><p class="key">{key}</p></div>'


def voices_bar(cause: dict, voices: list[str]) -> str:
    if len(voices) < 2:
        return ""
    segs = "".join(f'<i class="{"no" if v in cause["doubts"] else "used" if v in cause["voices"] else ""}" title="{esc(v)}"></i>' for v in voices)
    line = f"Named by {len(cause['voices'])} of {len(voices)}: {', '.join(cause['voices'])}" + (f". Doubted by {', '.join(cause['doubts'])}" if cause["doubts"] else "")
    return f'<div class="bar voices"><div class="segs">{segs}</div><p>{esc(line)}</p></div>'


def lines(quote: str) -> str:
    """The pages lost their list marks; a quotation that was a list is shown one item to a line, its words unchanged."""
    parts = re.split(r"(?<=[a-z):])\s+(?=[A-Z][a-z]|An? )", quote)
    return "<br>".join(esc(x) for x in parts) if len(parts) > 2 else esc(quote)


def causes_page(m: dict) -> str:
    """Conditions a source links to what the person wrote, each with that source's own words."""
    out = ['<p class="says">Conditions to raise with a clinician. This is not a diagnosis. Common and rare ones are listed together, '
           "and the order does not say how likely each one is.</p>"]
    for c in m["causes"]:
        flag = '<p class="flag">Can be an emergency. If this could fit, get medical help now.</p>' if c["danger"] else \
               '<p class="flag soft">A model says this one should not be missed.</p>' if c["urgent"] else ""
        out.append(f'<section class="cause{" danger" if c["danger"] else ""}"><h3>{esc(c["name"])}</h3>{flag}{voices_bar(c, m["voices"])}'
                   f'<p class="from">You wrote: {esc(", ".join(c["said"]))}. Its symptoms, from <a href="{esc(c["url"])}" target="_blank" rel="noopener">MedlinePlus</a>:</p>'
                   + "".join(f"<blockquote><mark>{lines(q)}</mark></blockquote>" for q in c["quotes"]) + "</section>")
    return f'<div class="leaflet">{"".join(out)}</div>'
