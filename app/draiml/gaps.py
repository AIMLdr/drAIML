"""Gaps: questions the corpus could not answer become search words, and search words become corpus.

Only search words leave a consultation, and only after the person has seen them, may change them and presses the
button. The question itself is never stored or sent by this module.
"""
from __future__ import annotations

import re
from urllib.parse import quote

from .ingest import safe_terms
from .rag import Coverage

ISSUES = "https://github.com/AIMLdr/drAIML/issues/new"
TITLE = "corpus gap: "


def suggest(cov: Coverage, limit: int = 5) -> str:
    """Search words for the box: the subject in the order it was asked."""
    names = [m for m in cov.missing if " " in m]
    rest = [w for w in cov.subject if not any(w in n.split() for n in names)]
    return safe_terms(" ".join(names + rest), limit)


def report_url(terms: str) -> str:
    """A prefilled GitHub issue. Public, so the app says so beside the link."""
    t = safe_terms(terms)
    body = ("drAIML's corpus had no good evidence for these search words:\n\n"
            f"`{t}`\n\nPlease do not add personal health details: this page is public.")
    return f"{ISSUES}?title={quote(TITLE + t)}&body={quote(body)}&labels=corpus-gap"


def from_issue_title(title: str) -> str | None:
    """Search words from a reported gap. Issue text is written by anyone, so it is reduced to plain words."""
    m = re.match(r"\s*corpus gap:\s*(.+)", title or "", re.I)
    return (safe_terms(m.group(1), 6) or None) if m else None
