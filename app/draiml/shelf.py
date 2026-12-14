"""Open datasets on Hugging Face as part of the corpus: searched from this browser when drAIML's own passages cannot answer.

Two kinds:
  SHELF    published medicine whose origin and licence a person has read up on. Its rows become passages, and can answer.
  matches  any other dataset of the map whose name or topics fit. They are named, with a link, and never answer: nobody has checked them.

What is sent: the search words the person approved, to Hugging Face. Nothing is downloaded but the rows found.
"""
from __future__ import annotations

import asyncio
import re
from urllib.parse import quote, urlencode

from . import hub, ingest, net, rag

# `basis` says why the licence covers the text itself, which a dataset's label alone does not show.
SHELF = {
    "lavita/MedQuAD": {
        "name": "MedQuAD, from US health institutes", "licence": "cc-by", "grade": "reference", "date": "2019",
        "basis": "Questions and answers taken from pages of the US National Institutes of Health. Its makers publish it under CC BY 4.0 (github.com/abachaa/MedQuAD) "
                 "and removed the answers that MedlinePlus has under copyright; this copy keeps those rows empty, and they are skipped."},
    "gamino/wiki_medical_terms": {
        "name": "Wikipedia, medical articles", "licence": "cc-by-sa", "grade": "encyclopedia", "date": "",
        "basis": "Text of English Wikipedia, which is CC BY-SA 4.0 whatever the copy is labelled. The copy does not say when it was made."},
}
KINDS = {"information": "what it is", "outlook": "outlook", "exams and tests": "tests", "susceptibility": "who is at risk", "genetic changes": "genes", "considerations": "what to consider"}
_LISTS = re.compile(r"^\s*(These resources address|Summary:?\s*$)", re.I)      # a list of links without its links


WIDE = {"pain", "painful", "ache", "aching", "sore", "swelling", "swollen", "fever", "tired", "bleeding", "itch", "itching", "injury", "injuries", "disease", "syndrome"}


def about(title: str, text: str, words: str) -> bool:
    """Is this row on the subject, and not only mentioning it? One of the words is in its title, and all of them are somewhere in it."""
    subject, name = rag.subject_terms(words) or words.split(), set(rag.toks(title))
    subject = [w for w in subject if w not in WIDE] or subject         # "heel pain" is about the heel: an article on pain does not answer it
    whole = name | set(rag.toks(text))
    return any(v in name for w in subject for v in rag.variants(w)) and all(any(v in whole for v in rag.variants(w)) for w in subject)


def medquad(r: dict) -> tuple[str, str, str, str, str] | None:
    """(id, title, text, address, section)"""
    text, url = ingest.clean(r.get("answer") or ""), re.sub(r"^http:", "https:", r.get("document_url") or "")
    if len(text) < 60 or text == "None" or _LISTS.match(text) or not url.startswith("https://"):
        return None
    kind = r.get("question_type") or ""
    return r.get("question_id") or "", f"{r.get('question_focus') or ''}: {KINDS.get(kind, kind)}", text, url, KINDS.get(kind, kind)


def wikipedia(r: dict) -> tuple[str, str, str, str, str] | None:
    title, text = (r.get("page_title") or "").strip(), ingest.clean(r.get("page_text") or "")
    return (title, title, text, f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}", "Article") if title and len(text) > 200 else None


READ = {"lavita/MedQuAD": medquad, "gamino/wiki_medical_terms": wikipedia}


def passages(repo: str, rows: list[dict], words: str, most: int = 8) -> list[dict]:
    s, out, docs = SHELF[repo], [], 0
    for row in rows:
        got = READ[repo](row)
        if not got or not about(got[1], got[2], words):
            continue
        docs += 1
        if docs > most:
            break
        key, title, text, url, section = got
        for n, part in enumerate(ingest.split_text(text)[:6]):
            out.append({"text": part, "source": s["name"], "licence": s["licence"], "ref": f"{repo}#{key}", "url": url, "title": title, "grade": s["grade"], "date": s["date"],
                        "section": section + (f" ({n + 1})" if n else ""), "cite": f"{s['name']}{', ' + s['date'] if s['date'] else ', date unknown'}", "aka": ""})
    return out


async def ask(repo: str, words: str, length: int = 60) -> list[dict]:
    url = f"{hub.VIEWER}search?{urlencode({'dataset': repo, 'config': 'default', 'split': 'train', 'query': words, 'length': length})}"
    for last in (False, False, True):
        try:
            return [r["row"] for r in (await net.get_json(url)).get("rows", [])]
        except net.HTTPError as e:
            if last or e.status not in (500, 503) or "loading" not in e.body:
                raise
            await asyncio.sleep(6)          # the service builds its index on the first search of the day
    return []


async def search(terms: str) -> list[dict]:
    """Passages on these words from the shelf. One dataset that fails does not stop the other."""
    words = ingest.safe_terms(" ".join(rag.subject_terms(terms)) or terms, 5)
    if not words:
        return []
    got = await asyncio.gather(*(asyncio.wait_for(ask(r, words), 25) for r in SHELF), return_exceptions=True)
    if all(isinstance(g, BaseException) for g in got):
        raise got[0]
    return [p for repo, rows in zip(SHELF, got) if not isinstance(rows, BaseException) for p in passages(repo, rows, words)]


def matches(listing: hub.Listing, terms: str, most: int = 5) -> list[dict]:
    """Other open datasets named for this subject: {id, licence, category}. The most liked first, copies and real people's notes left out."""
    subject = [w for w in rag.subject_terms(terms) if len(w) > 3]
    found = {}
    for w in subject:
        pattern = re.compile("|".join(rf"(?<![a-z]){re.escape(v)}" for v in rag.variants(w) if len(v) > 3) or r"$^", re.I)
        for r in listing.rows.values():
            if listing.copies.get(r["id"]) not in listing.rows and r["id"] not in SHELF and pattern.search(f"{r['id'].split('/')[-1]} {r.get('tags', '')}"):
                if listing.category(r) not in ("Patient notes and records", "Doctor and patient conversations"):
                    found.setdefault(r["id"], [r, 0])[1] += 1
    return [{"id": r["id"], "licence": r["licence"], "category": listing.category(r)} for r, _ in sorted(found.values(), key=lambda x: (-x[1], -x[0]["likes"], -x[0]["downloads"]))[:most]]


