"""Checks on an answer before anyone reads it. Plain code, no model.

A sentence is removed when it
  - gives a dose, a percentage or another measured amount that its cited passage does not contain (or cites nothing)
  - claims a cure that its cited passage does not describe
  - tells someone to stop, skip or change a medicine when its cited passage says nothing of the kind
  - cites only passages that do not exist
What was removed, and why, is returned so the page can show it. These checks catch unsupported claims. They cannot
prove that a supported sentence is right for a person.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .rag import GRADES, Hit
from .ragesearch import query_terms, toks

CITE = re.compile(r"\[(\d{1,2}(?:\s*[,;]\s*\d{1,2})*)\]")
UNIT = (r"mg/kg|mcg/kg|g/kg|mg|mcg|µg|μg|micrograms?|milligrams?|grams?|g|ml|millilit(?:re|er)s?|iu|units?|%|percent|per ?cent|"
        r"tablets?|capsules?|pills?|puffs?|drops?|sprays?|doses?|teaspoons?|tablespoons?|times (?:a|per) day|times daily|hours?|hourly")
NUM = r"(\d[\d,]*(?:\.\d+)?)"
AMOUNT = re.compile(NUM + r"(?:\s*(?:-|–|to)\s*" + NUM + r")?\s*-?(" + UNIT + r")(?![a-z])", re.I)
WORDNUM = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
           "nine": "9", "ten": "10", "twelve": "12", "once": "1 times", "twice": "2 times"}
CURE = re.compile(r"\b(cures?|cured|curing|curative|curable)\b", re.I)
NOT_CURE = re.compile(r"\b(no|not|isn'?t|cannot|can'?t|never|without|doesn'?t|don'?t|unlikely|incurable|yet)\b[^.]{0,40}\b(cure[sd]?|curing|curative|curable)\b", re.I)
CURE_SUPPORT = re.compile(r"\b(cure[sd]?|curing|curative|curable|eradicat\w+|sustained virologic(al)? response|SVR(12|24)?)\b", re.I)
CHANGE = re.compile(r"\b(stop|skip|quit|discontinue|double|halve|increase|reduce|come off)\b (taking |using )?(your |the |all )?(\w+ ){0,2}"
                    r"(medicine|medication|medications|medicines|insulin|tablets|pills|dose|dosage|treatment|antidepressants?|blood thinners?|warfarin|steroids?|antibiotics?)\b", re.I)
DEFER = re.compile(r"\b(do not|don'?t|never|without (talking|asking|speaking|checking|consulting)|before (talking|asking|speaking|checking)|ask|talk to|check with|unless)\b", re.I)


NEGATED = re.compile(r"\b(not|no|never|without|cannot|neither|nor|unsafe|ineffective|avoid)\b|n['’]t\b", re.I)


@dataclass
class Verdict:
    text: str
    removed: list[dict] = field(default_factory=list)
    cited: list[int] = field(default_factory=list)
    claims: int = 0          # sentences kept
    supported: int = 0       # of those, how many cite a passage
    grade: str = ""
    cures: list[int] = field(default_factory=list)

    @property
    def answered(self) -> bool:
        return bool(self.cited)


def cites(s: str) -> list[int]:
    return [int(n) for m in CITE.finditer(s) for n in re.split(r"\s*[,;]\s*", m.group(1))]


def _num(s: str) -> str:
    s = s.replace(",", "")
    return s.rstrip("0").rstrip(".") if "." in s else s


def _unit(u: str) -> str:
    u = re.sub(r"\s+", " ", u.lower()).replace("μ", "µ")
    for pat, to in ((r"micrograms?|µg", "mcg"), (r"milligrams?", "mg"), (r"grams?", "g"), (r"millilit(re|er)s?", "ml"),
                    (r"per ?cent", "%"), (r"times (a|per) day", "times daily"), (r"hourly", "hour")):
        u = re.sub(rf"^{pat}$", to, u)
    return u[:-1] if u.endswith("s") and not u.startswith("times") else u


def amounts(text: str) -> set[tuple[str, str]]:
    """{(number, unit)}: "500-1000 mg" gives both ends, "two tablets" gives (2, tablet)."""
    t = re.sub(r"\b(" + "|".join(WORDNUM) + r")\b", lambda m: WORDNUM[m.group(1).lower()], text, flags=re.I)
    t = re.sub(r"\btimes times\b", "times", t)
    out = set()
    for m in AMOUNT.finditer(t):
        u = _unit(m.group(3))
        out.add((_num(m.group(1)), u))
        if m.group(2):
            out.add((_num(m.group(2)), u))
    return out


def sentences(line: str) -> list[str]:
    """Split between sentences, keeping a citation that follows the full stop with the sentence it belongs to."""
    line = re.sub(r"([.!?])\s*((?:\[\d[\d,; ]*\]\s*)+)", lambda m: f" {m.group(2).strip()}{m.group(1)} ", line)
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z*•\"(])", line) if s.strip()]


def why_remove(s: str, hits: dict[int, Hit]) -> str | None:
    ids = cites(s)
    good = [n for n in ids if n in hits]
    body = CITE.sub("", s)
    if ids and not good:
        return "it cites a passage that does not exist"
    src = " ".join(f"{hits[n].title} {hits[n].text}" for n in good)
    amt = amounts(body)
    if amt:
        if not good:
            return "it gives an amount without citing evidence"
        lost = amt - amounts(src)
        if lost:
            return "the cited passage does not contain " + ", ".join(sorted(f"{n} {u}" for n, u in lost))
    if CURE.search(body) and not NOT_CURE.search(body) and not body.rstrip(" *").endswith("?"):
        if not any(CURE_SUPPORT.search(x) and not NOT_CURE.search(x) for x in re.split(r"(?<=[.!?;])\s+", src)):
            return "no cited passage describes a cure"
    m = CHANGE.search(body)
    if m and not DEFER.search(body):
        verb = m.group(1).lower().split()[0]
        same = r"\b(stop\w*|discontinu\w*|withdraw\w*|interrupt\w*)\b" if verb in ("stop", "quit", "discontinue", "come", "skip") else r"\b(increas\w*|reduc\w*|doubl\w*|halv\w*|adjust\w*)\b"
        if not re.search(same, src, re.I):
            return "it suggests changing a medicine without evidence"
    return None


def _stem(w: str) -> str:
    """Enough to join treat, treated and treatment; antiviral and antivirals."""
    return re.sub(r"(ments?|ings?|ed|es|s|e)$", "", w)[:7] if len(w) > 4 else w


def attribute(s: str, hits: list[Hit]) -> int | None:
    """The passage an uncited sentence restates, if there is one. Either one sentence of it holds all the content words and
    agrees on yes or no, or (for five words or more, none of them a negation) the passage holds at least 70% of them."""
    body = CITE.sub("", s)
    if body.rstrip(" *").endswith("?"):
        return None
    words = {_stem(w) for w in query_terms(body) if w not in FILLER}
    no = bool(NEGATED.search(body))
    if len(words) < 2:
        return None
    for h in hits:
        title = {_stem(w) for w in toks(h.title)}
        for x in re.split(r"(?<=[.!?])\s+", h.text):
            if bool(NEGATED.search(x)) == no and not x.endswith("?") and words <= (title | {_stem(w) for w in toks(x)}) and words & {_stem(w) for w in toks(x)}:
                return h.rank
    if no or len(words) < 5:
        return None
    share = [(sum(w in t for w in words) / len(words), -h.rank, h.rank) for h in hits for t in [{_stem(w) for w in toks(f"{h.title} {h.text}")}]]
    best = max(share, default=(0, 0, None))
    return best[2] if best[0] >= 0.7 else None


FILLER = frozenset("yes currently known facts fact given suggest suggests indicate indicates state usually often commonly used use uses".split())
SEEK = re.compile(r"\b(doctor|clinician|pharmacist|nurse|emergency|urgent|midwife|professional|provider)\b", re.I)
EMPTY = re.compile(r"\b(do(es)? not (say|answer|mention|describe|provide)|no (information|evidence|facts)|not (clear|enough))\b", re.I)


def check(answer: str, hits: list[Hit], attribute_all: bool = False) -> Verdict:
    """attribute_all is for small models, whose citation numbers mean little: their numbers are dropped, code looks for the
    passage behind each sentence, and a sentence with none is removed unless it only sends the reader to a clinician."""
    table = {h.rank: h for h in hits}
    v, lines, said = Verdict(""), [], set()
    if attribute_all:
        answer = re.sub(r"\[[^\]]{0,12}\]", "", answer or "")
    for line in (answer or "").split("\n"):
        kept = []
        head = re.match(r"^(\s*(?:[-*•]|\d+[.)]|#+)\s+)?", line)
        prefix, rest = head.group(0), line[head.end():]
        for s in sentences(rest):
            if not cites(s) and (n := attribute(s, hits)):
                s = re.sub(r"([.!?]?)(\**)\s*$", rf" [{n}]\1\2", s, count=1)
            same = tuple(toks(CITE.sub("", s)))
            if len(same) > 3 and same in said:
                continue  # small models loop
            said.add(same)
            why = why_remove(s, table)
            if not why and attribute_all and len(same) > 3 and not cites(s) and not s.rstrip(" *").endswith("?") and not SEEK.search(s) and not EMPTY.search(s):
                why = "no passage found says this"
            if why:
                v.removed.append({"text": CITE.sub("", s).strip(), "why": why})
                continue
            good = [n for n in cites(s) if n in table]
            s = CITE.sub(lambda m: "".join(f"[{n}]" for n in cites(m.group(0)) if n in table), s)
            kept.append(s)
            if len(re.findall(r"\w+", s)) > 3:
                v.claims += 1
                v.supported += bool(good)
            v.cited += [n for n in good if n not in v.cited]
            if CURE.search(s) and not NOT_CURE.search(s) and good:
                v.cures += [n for n in good if n not in v.cures]
        if kept or not rest.strip():
            lines.append(prefix + " ".join(kept))
    v.text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    if v.cited:
        v.grade = min((table[n].grade for n in v.cited), key=lambda g: GRADES.get(g, (9,))[0])
    return v
