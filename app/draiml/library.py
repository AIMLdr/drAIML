"""The library on this device: the corpus grows where this person needs it.

Off until they switch it on. Then each question about a known topic, each time a subject goes on or they ask to look further, and each
search finished in the RAGEbar brings more open evidence on that subject from Europe PMC and openFDA. It goes through the same licence gate,
is filed by subject in this browser (library.js), and is loaded again only for a question about that subject.

What leaves the browser: at most five words that are in the corpus's own names for topics and medicines. Never the question.
"""
from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta

from . import bonsai, ingest, rag, safety

DEPTH = (25, 100, 250)      # articles asked for the first time a subject comes up, when it goes on, and when it goes on again
DAYS = 90                   # after that a subject is fetched again: articles get corrected and retracted
LIMITS = [100, 500, 2000]   # MB; the same list as in library.js
IN_MEMORY = 4000            # passages searched at once; indexing more than this is felt on a phone
NAMES = ("reference", "selfcare", "label", "guideline", "exercise")
NEEDED = ("text", "source", "licence", "ref", "url", "title", "grade", "date", "section", "cite")

now = {"subject": "", "said": ""}       # what is being fetched, and how the last one ended
_loaded: set[str] = set()
_tasks: set[asyncio.Task] = set()
_state: dict | None = None


def size(n: float) -> str:
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{n / 1e6:.0f} MB" if n >= 1e7 or not n else f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{n / 1e3:.0f} kB"


def available() -> bool:
    return bonsai.available()


async def ask(op: str, **extra):
    return await bonsai.request("library", op=op, **extra)


async def state(fresh: bool = False) -> dict:
    """{on, limit, subjects: {slug: {terms, depth, docs, passages, added, bytes}}, quota, usage, persisted, data}, or {} outside the browser."""
    global _state
    if not available():
        return {}
    if _state is None or fresh:
        try:
            _state = await ask("state")
        except bonsai.BonsaiError:
            return {}
    return _state


async def switch(on: bool, limit: int) -> None:
    global _state
    await ask("on", on=on, limit=limit)
    _state = None


async def clear(index: rag.EvidenceIndex | None = None) -> None:
    global _state
    await ask("clear")
    _state = None
    _loaded.clear()
    if index is not None:
        index.drop_live()


async def remove(slug: str, index: rag.EvidenceIndex | None = None) -> None:
    """One subject goes. The others come back with the next question about them."""
    global _state
    await ask("remove", slug=slug)
    _state = None
    _loaded.clear()
    if index is not None:
        index.drop_live()


# ── which words may leave ──
def names(index: rag.EvidenceIndex) -> frozenset[str]:
    """Every word in the corpus's names of topics, medicines and guidelines."""
    if not hasattr(index, "_names"):
        index._names = frozenset(w for p in index.passages if p[5] in NAMES for w in rag.toks(f"{p[4]} {p[9] if len(p) > 9 else ''}"))
    return index._names


def terms(question: str, index: rag.EvidenceIndex, limit: int = 5) -> str:
    """The subject in words the corpus knows as names. A person's name, a place or a story is not among them."""
    known = names(index)
    wanted = [w for w in rag.subject_terms(question) if any(v in known for v in rag.variants(w))]
    if len(wanted) > limit:                       # a long story: its rarest words say what it is about
        rare = sorted(wanted, key=index.idf, reverse=True)[:limit]
        wanted = [w for w in wanted if w in rare]
    return " ".join(wanted)


def root(word: str) -> str:
    return min(rag.variants(word), key=lambda v: (len(v), v))


def slug(words: str) -> str:
    """One file for a subject, however it is ordered or spelled."""
    return "-".join(sorted({root(w) for w in words.split()}))


def same(question: str, before: str, index: rag.EvidenceIndex) -> bool:
    """Do two questions share a topic or medicine by name?"""
    a, b = ({root(w) for w in terms(x, index, 20).split()} for x in (question, before))
    return bool(a & b)


def fits(question: str, subjects: dict) -> list[str]:
    """Subjects of the library that this question is about: every word of the shorter one is in the longer."""
    q = {root(w) for w in rag.subject_terms(question)}
    out = []
    for k in subjects:
        s = set(k.split("-"))
        both = len(s & q)
        if both and (both == len(s) or both == len(q) or both >= 2):
            out.append((-both, len(s), k))
    return [k for *_, k in sorted(out)]


# ── using it ──
def clean(rows) -> list[dict]:
    """What was saved is checked again before it is used: whole, of a known kind, and under an open licence."""
    return [p for p in rows if isinstance(p, dict) and all(isinstance(p.get(k), str) for k in NEEDED) and p["grade"] in rag.GRADES
            and p["url"].startswith("https://") and p["licence"] in {*ingest.LICENCES.values()}]


async def bring(index: rag.EvidenceIndex, question: str) -> int:
    """Load the subjects this question is about, beside the corpus."""
    s = await state()
    want = [k for k in fits(question, s.get("subjects") or {}) if k not in _loaded][:4]
    if not want:
        return 0
    try:
        rows = clean(json.loads(await ask("read", slugs=want)))
    except (bonsai.BonsaiError, ValueError):
        return 0
    if len(index.live) + len(rows) > IN_MEMORY:
        index.drop_live()
        _loaded.clear()
    _loaded.update(want)
    return index.add_live(rows[:IN_MEMORY])


# ── growing it ──
def next_depth(entry: dict | None, going_on: bool, today: date | None = None) -> int:
    """How deep to look now: 1 to 3, or 0 when there is nothing to do."""
    if not entry:
        return 1
    depth, old = int(entry.get("depth", 1)), entry.get("added", "") < ((today or date.today()) - timedelta(days=DAYS)).isoformat()
    if going_on and depth < len(DEPTH):
        return depth + 1
    return depth if old else 0


def follow(question: str, index: rag.EvidenceIndex, going_on: bool = False) -> None:
    """Read more about the subject in the background. The answer never waits for it."""
    if not available() or safety.triage(question).emergency:
        return
    t = asyncio.ensure_future(grow(question, index, going_on))
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)


async def grow(question: str, index: rag.EvidenceIndex, going_on: bool = False) -> int:
    global _state
    s = await state()
    words = terms(question, index)
    if not s.get("on") or not words or now["subject"]:
        return 0
    key = slug(words)
    if going_on:                                  # "gout attacks" after "gout" goes deeper into gout, not beside it
        key = next((k for k in fits(words, s["subjects"]) if set(k.split("-")) <= set(slug(words).split("-"))), key)
    entry = s["subjects"].get(key)
    words = entry["terms"] if entry else words
    depth = next_depth(entry, going_on)
    if not depth:
        return 0
    now.update(subject=words, said="")
    try:
        rows, report = await ingest.live(words, DEPTH[depth - 1], datasets=False)      # the person agreed to two services, not to Hugging Face
        rows = clean(rows)
        if not rows:
            now["said"] = f"Nothing new about {words}. " + ", ".join(f"{k}: {v}" for k, v in report.items())
            return 0
        docs = len({p["ref"] for p in rows})
        info = {"terms": words, "depth": depth, "docs": docs, "passages": len(rows), "added": date.today().isoformat()}
        got = await ask("save", slug=key, info=info, rows=json.dumps(rows, ensure_ascii=False))
        _state = None
        if not got.get("saved"):
            now["said"] = f"There is no room to keep more about {words}."
        else:
            gone = len(got.get("dropped") or [])
            now["said"] = f"{docs} documents about {words} are in your library." + (f" {gone} older subjects made room." if gone else "")
            _loaded.add(key)
        if len(index.live) + len(rows) > IN_MEMORY:
            index.drop_live()
        return index.add_live(rows[:IN_MEMORY])
    except Exception as e:  # noqa: BLE001 — growing is extra: a failure is told, and the consultation goes on
        now["said"] = f"More about {words} could not be fetched ({type(e).__name__})."
        return 0
    finally:
        now["subject"] = ""


async def keep(words: str, rows: list[dict]) -> None:
    """File what a search the person asked for has found, if the library is on."""
    global _state
    s, rows = await state(), clean(rows)
    if not s.get("on") or not rows or not words:
        return
    key = slug(words)
    old = s["subjects"].get(key)
    if old and old.get("docs", 0) >= len({p["ref"] for p in rows}):
        return
    await ask("save", slug=key, info={"terms": words, "depth": 1, "docs": len({p["ref"] for p in rows}), "passages": len(rows), "added": date.today().isoformat()},
              rows=json.dumps(rows, ensure_ascii=False))
    _loaded.add(key)
    _state = None


def from_ragebar(message: dict) -> None:
    """The page says a search in the RAGEbar was finished: Enter, or a result opened."""
    from . import state as app
    if app._index is not None:
        follow(str(message.get("q", ""))[:200], app._index)


def worker_bytes() -> int:
    """Data that Python's own side of the page has fetched: the runtime and the corpus."""
    try:
        import js  # type: ignore
        return int(sum(e.transferSize or 0 for e in js.performance.getEntriesByType("resource")))
    except Exception:  # noqa: BLE001
        return 0


bonsai.on("ragebar", from_ragebar)
