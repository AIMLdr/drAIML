"""RAGE for drAIML: retrieval to the ragesearch/1 standard (ragesearch.py, vendored unchanged from GATERAGE/ragebar).

Legs, fused by rank (RRF, k = 60):
  bm25   the standard's BM25 (k1 1.2, b 0.75, title counted twice) over the corpus, from prebuilt arrays
  atlas  the question's subject words inside a passage's title or other names for the topic
  live   BM25 over passages fetched during this visit (ingest.py); present only after a live search

Everything runs on the visitor's computer. A leg that fails says so in the response and never fails the search.
"""
from __future__ import annotations

import asyncio
import gzip
import io
import json
import re
import math
import os
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass

import numpy as np

from . import net
from .ragesearch import B, BM25, K1, Leg, envelope, query_terms, toks

BASE = os.environ.get("DRAIML_EVIDENCE_BASE") or "corpus"
FIELDS = ("text", "source", "ref", "url", "title", "grade", "date", "section", "cite", "aka")

# What kind of source a passage is. Set from source metadata, never by a model. Lower rank = stronger.
GRADES = {
    "guideline": (1, "Practice guideline"),
    "selfcare": (1, "First aid and self-care advice"),
    "label": (1, "Approved drug label"),
    "review": (2, "Systematic review or meta-analysis"),
    "reference": (2, "Patient reference"),
    "exercise": (2, "Exercise instructions"),
    "rct": (3, "Randomised controlled trial"),
    "trial": (4, "Clinical trial"),
    "narrative": (5, "Review article"),
    "observational": (5, "Other human study or article"),
    "encyclopedia": (5, "Encyclopedia article, not checked by clinicians"),
    "case": (6, "Case report"),
    "preclinical": (7, "Laboratory or animal study"),
}

# Words that say what is wanted, not what it is about: they never decide whether the corpus covers a question.
GENERIC = frozenset("""meal meals eating food foods curable incurable treatable infection infections hurt hurts hurting ache aches aching sore feel feels feeling felt keep keeps got getting get help helps helped bad badly really lot cure cures cured curing treat treats treated treating treatment treatments therapy therapies medicine
medicines medication medications drug drugs dose doses dosage dosing best good safe safely safety effective help helps
helping work works working symptom symptoms sign signs cause causes caused prevent prevents prevention preventing
diagnosis diagnose disease diseases syndrome condition conditions illness problem problems patient patients people
person adult adults child children kid kids man woman men women year years old month months week weeks day days
daily hour hours time times take taking taken use used using get gets getting got give gives given know want need feel
feels feeling think find found make makes new latest natural home remedy remedies long last lasts lasting often much
many still bad worse severe mild really please anyone something thing things having since ago been information normal
common risk risks effect effects side long-term term available open source options option""".split())


# British and American spellings of the same roots: haemorrhoids and hemorrhoids, coeliac and celiac.
ROOTS = [x.split("/") for x in ("haemo/hemo haema/hema aemia/emia rrhoea/rrhea pnoea/pnea oedema/edema oesoph/esoph paedi/pedi coeliac/celiac tumour/tumor anaesth/anesth gynaec/gynec "
                                "foet/fet fibre/fiber colour/color orthopaed/orthoped leukaem/leukem caesar/cesar sterilis/steriliz sanitis/sanitiz").split()]


def respell(word: str) -> str:
    """The word in the other spelling, or unchanged."""
    if len(word) < 5:
        return word
    us = word
    for a, b in ROOTS:
        us = us.replace(a, b)
    if us != word:
        return us
    for a, b in ROOTS:
        word = word.replace(b, a)
    return word


def variants(word: str) -> list[str]:
    """The word, its simple singular or plural, and its other spelling, so "rashes" finds "rash". The standard's tokens are untouched."""
    return list(dict.fromkeys(_forms(word) + _forms(respell(word))))


def _forms(word: str) -> list[str]:
    out = [word]
    if len(word) > 4:
        if word.endswith("ies"):
            out.append(word[:-3] + "y")
        elif word.endswith(("ches", "shes", "sses", "xes")):
            out.append(word[:-2])
        elif word.endswith("s") and not word.endswith(("ss", "us", "is")):
            out.append(word[:-1])
        elif not word.endswith("s"):
            out.append(word + "s")
    return out


def subject_terms(question: str) -> list[str]:
    return [t for t in query_terms(question) if t not in GENERIC and not t.isdigit()]


PAIR = re.compile(r"\b(hepatitis|vitamin|influenza|flu|type|factor|group|stage|grade|covid|omega|phase|hpv|hiv)[ -]?([a-z]\d{0,2}|\d{1,2})\b")


def pairs(question: str) -> list[str]:
    """Names whose meaning hangs on a letter or number that search drops: hepatitis C, vitamin D, type 2."""
    return list(dict.fromkeys(f"{a} {b}" for a, b in PAIR.findall(question.lower()) if b != "i" and (b != "a" or a in ("hepatitis", "vitamin", "influenza"))))


def holds(text: str, pair: str) -> bool:
    return f" {pair} " in f" {' '.join(toks(text))} "


def bm25_arrays(passages) -> dict:
    postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
    lengths = np.zeros(len(passages), dtype=np.uint32)
    for i, p in enumerate(passages):
        tf = Counter(toks(f"{p[4]} {p[4]} {p[0]}"))
        lengths[i] = sum(tf.values())
        for t, c in tf.items():
            postings[t].append((i, c))
    vocab = sorted(postings)
    offsets = np.cumsum([0] + [len(postings[t]) for t in vocab], dtype=np.int64)
    ids = np.array([i for t in vocab for i, _ in postings[t]], dtype=np.int32)
    tf = np.array([c for t in vocab for _, c in postings[t]], dtype=np.uint16)
    return {"vocab": np.array(vocab), "offsets": offsets, "ids": ids, "tf": tf, "lengths": lengths}


@dataclass
class Hit:
    rank: int
    score: float
    text: str
    source: str
    licence: str
    ref: str
    url: str
    title: str = ""
    grade: str = "observational"
    date: str = ""
    section: str = ""
    cite: str = ""
    ranks: dict | None = None
    live: bool = False
    aka: str = ""                # other names of the topic

    @property
    def grade_label(self) -> str:
        return GRADES.get(self.grade, (9, self.grade))[1]


class EvidenceIndex:
    def __init__(self, payload: dict, meta: dict | None = None, arrays: dict | None = None):
        self.sources, self.passages, self.meta = payload["sources"], payload["passages"], meta or {}
        a = arrays or bm25_arrays(self.passages)
        self.vocab = {t: j for j, t in enumerate(a["vocab"].tolist())}
        self.offsets, self.ids, self.tf = a["offsets"], a["ids"], a["tf"].astype(np.float64)
        lengths = a["lengths"].astype(np.float64)
        self.N = len(self.passages)
        self.norm = K1 * (1 - B + B * lengths / (lengths.mean() if self.N else 1.0))
        self._titles = [f" {' '.join(toks(p[4] + ' ' + (p[9] if len(p) > 9 else '')))} " for p in self.passages]
        self.live: list[dict] = []
        self._live: BM25 | None = None

    def df(self, t: str) -> int:
        j = self.vocab.get(t)
        return 0 if j is None else int(self.offsets[j + 1] - self.offsets[j])

    def idf(self, t: str) -> float:
        df = max((self.df(v) for v in variants(t)), default=0)
        return math.log(1 + (self.N - df + 0.5) / (df + 0.5))

    def bm25(self, words: list[str], k: int = 60) -> list[tuple[int, float]]:
        s = np.zeros(self.N, dtype=np.float64)
        for t in words:
            j = self.vocab.get(t)
            if j is None:
                continue
            lo, hi = int(self.offsets[j]), int(self.offsets[j + 1])
            ids, tf = self.ids[lo:hi], self.tf[lo:hi]
            s[ids] += math.log(1 + (self.N - (hi - lo) + 0.5) / (hi - lo + 0.5)) * tf * (K1 + 1) / (tf + self.norm[ids])
        top = np.argsort(-s, kind="stable")[:k]
        return [(int(i), float(s[i])) for i in top if s[i] > 0]

    def atlas(self, subject: list[str], k: int = 60) -> list[int]:
        """Passages whose title or other names hold every subject word; else none. Stronger sources first."""
        if not subject:
            return []
        out = []
        for i, title in enumerate(self._titles):
            if all(any(f" {v} " in title for v in variants(t)) for t in subject):
                out.append((GRADES.get(self.passages[i][5], (9,))[0], len(title), i))
        return [i for *_, i in sorted(out)[:k]]

    def named(self, wanted: list[str], k: int = 60) -> list[int]:
        """Passages that hold every pair word for word: in the title first, then by strength of source."""
        out = []
        for i, p in enumerate(self.passages):
            first = wanted[0].split()[0]
            if first not in p[0].lower() and first not in self._titles[i]:
                continue
            if all(f" {w} " in self._titles[i] or holds(p[0], w) for w in wanted):
                out.append((not all(f" {w} " in self._titles[i] for w in wanted), GRADES.get(p[5], (9,))[0], i))
        return [i for *_, i in sorted(out)[:k]]

    def add_live(self, items: list[dict]) -> int:
        """Passages fetched in this visit. Kept in memory only."""
        seen = {p["ref"] + p["text"][:80] for p in self.live} | {p[2] + p[0][:80] for p in self.passages}
        new = [p for p in items if p["ref"] + p["text"][:80] not in seen]
        self.live += new
        self._live = BM25([{"id": f"live:{n}", "text": p["text"], "title": p["title"]} for n, p in enumerate(self.live)]) if self.live else None
        return len(new)

    def drop_live(self) -> None:
        self.live, self._live = [], None

    def record(self, pid) -> dict:
        if isinstance(pid, str):
            return {**self.live[int(pid[5:])], "live": True}
        d = dict(zip(FIELDS, self.passages[pid]))
        s = self.sources[d["source"]]
        return {**d, "source": s["name"], "licence": s["licence"], "live": False}


@dataclass
class Coverage:
    """Can the corpus speak to this question? Measured on the question's subject words, weighted by rarity."""
    ok: bool
    score: float
    missing: list[str]
    subject: list[str]


def _about(h: Hit, word: str) -> bool:
    """Named in the title, or said at least three times: a passing mention does not make a passage about something."""
    vs = variants(word)
    return any(v in toks(f"{h.title} {h.aka}") for v in vs) or sum(t in vs for t in toks(h.text)) >= 3


def coverage(index: EvidenceIndex, question: str, hits: list[Hit], need: float = 0.6) -> Coverage:
    subject = subject_terms(question)
    if not subject:
        return Coverage(bool(hits), 1.0 if hits else 0.0, [], [])
    weight = {t: index.idf(t) for t in subject}
    total, best, found = sum(weight.values()), 0.0, set()
    for h in hits[:6]:
        words = set(toks(f"{h.title} {h.aka} {h.text}"))
        got = {t for t in subject if any(v in words for v in variants(t))}
        found |= got
        best = max(best, sum(weight[t] for t in got) / total)
    # a short question names its subject: the rarest word must be there ("lenacapavir", "zorblax")
    rarest = max(subject, key=weight.get)
    ok = best >= need and (len(subject) > 4 or any(_about(h, rarest) for h in hits[:6]))
    if len(subject) > 6:  # a long story holds many side words; a third of its weight in one passage is a match
        ok = best >= 0.33
    lost = [w for w in pairs(question) if not any(holds(f"{h.title} {h.text}", w) for h in hits[:6])]
    if lost:
        return Coverage(False, round(best, 2), lost, subject)
    return Coverage(ok, round(best, 2), [t for t in subject if t not in found], subject)


def search(index: EvidenceIndex, query: str, k: int = 6, focus: str = "", per_ref: int = 2) -> tuple[list[Hit], dict]:
    """Top hits and the ragesearch/1 envelope. `focus` adds mode words to bm25 only, never to the subject."""
    words = list(dict.fromkeys(v for t in query_terms(f"{query} {focus}") for v in variants(t)))
    legs = []
    lg = Leg("bm25", "BM25 k1=1.2 b=0.75 over the corpus")
    legs.append(lg.done([i for i, _ in index.bm25(words)]))
    lg = Leg("atlas", "subject words in a title or topic name")
    legs.append(lg.done(index.atlas(subject_terms(query))))
    if named := pairs(query):
        lg = Leg("named", "exact names that hang on a letter or number")
        legs.append(lg.done(index.named(named)))
    if index._live is not None:
        lg = Leg("live", "BM25 over passages fetched in this visit")
        legs.append(lg.done([r["id"] for r in index._live.search(" ".join(words), 60)]))
    ids = {i for l in legs for i in l.ids}
    recs = {i: index.record(i) for i in ids}
    env = envelope(query, legs, recs, {"name": "drAIML", "passages": index.N, "live": len(index.live),
                                       "built": index.meta.get("built")}, k=10 ** 6)
    hits, seen = [], Counter()
    for r in env["results"]:
        if seen[r["ref"]] >= per_ref:  # one document may not fill the list
            continue
        seen[r["ref"]] += 1
        hits.append(Hit(len(hits) + 1, r["rrf"], r["text"], r["source"], r["licence"], r["ref"], r["url"], r["title"],
                        r["grade"], r["date"], r["section"], r["cite"], r["ranks"], r["live"], r.get("aka", "")))
        if len(hits) >= k:
            break
    env["results"] = [asdict(h) for h in hits]
    return hits, env


def read_arrays(data: bytes) -> dict:
    z = np.load(io.BytesIO(data), allow_pickle=False)
    return {k: z[k] for k in ("vocab", "offsets", "ids", "tf", "lengths")}


async def load(base: str = "") -> EvidenceIndex:
    base = base or BASE
    meta = json.loads(await net.get_bytes(f"{base}/meta.json"))
    v = f"?v={meta['sha256'][:12]}"
    raw, arr = await asyncio.gather(net.get_bytes(f"{base}/passages.json.gz{v}"), net.get_bytes(f"{base}/bm25.npz{v}"))
    raw = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw  # some hosts already unpack .gz
    return EvidenceIndex(json.loads(raw), meta, read_arrays(arr))


def load_local(folder) -> EvidenceIndex:
    from pathlib import Path
    f = Path(folder)
    return EvidenceIndex(json.loads(gzip.decompress((f / "passages.json.gz").read_bytes())),
                         json.loads((f / "meta.json").read_text()), read_arrays((f / "bm25.npz").read_bytes()))
