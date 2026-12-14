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


WHO = [re.compile(p, re.I) for p in (r"\b(child(ren)?|pa?ediatric|kids?|toddlers?|adolescents?|infants?|neonat\w+|newborns?|bab(y|ies)|months?)\b", r"\badults?\b",
                                     r"\b(pregnan\w+|breast-?feeding|lactat\w+)\b", r"\b(elderly|older|geriatric)\b", r"\b(renal|kidney)\b", r"\b(hepatic|liver)\b")]


def _windows(h: Hit) -> list[str]:
    """Each sentence with the one before it: where a figure and the people it is for must both be."""
    xs = re.split(r"(?<=[.!?;])\s+", h.text)
    return [f"{xs[i - 1] if i else ''} {x}" for i, x in enumerate(xs)]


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
        if not any(amt <= amounts(w) and all(p.search(w) for p in WHO if p.search(body)) for n in good for w in _windows(hits[n])):
            return "the source does not give these figures together, or not for these people"
    if CURE.search(body) and not NOT_CURE.search(body) and not body.rstrip(" *").endswith("?"):
        if not any(CURE_SUPPORT.search(x) and not NOT_CURE.search(x) for x in re.split(r"(?<=[.!?;])\s+", src)):
            return "no cited passage describes a cure"
    m = CHANGE.search(body)
    if good and unrelated(body, [hits[n] for n in good]):
        return "the cited passage is about something else"
    if m and not DEFER.search(body):
        verb = m.group(1).lower().split()[0]
        same = r"\b(stop\w*|discontinu\w*|withdraw\w*|interrupt\w*)\b" if verb in ("stop", "quit", "discontinue", "come", "skip") else r"\b(increas\w*|reduc\w*|doubl\w*|halv\w*|adjust\w*)\b"
        if not re.search(same, src, re.I):
            return "it suggests changing a medicine without evidence"
    return None


def unrelated(body: str, cited: list[Hit]) -> bool:
    """Is the cited passage about something else altogether? Cautious: a fair paraphrase keeps at least the subject's name, so only
    a sentence of four or more content words that shares at most one of them, and under 15%, counts."""
    words = {_stem(w) for w in query_terms(body) if w not in FILLER}
    shared = words & {_stem(w) for h in cited for w in toks(f"{h.title} {h.aka} {h.text}")}
    return len(words) >= 4 and len(shared) <= 1 and len(shared) / len(words) < 0.15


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
OPENER = re.compile(r"^(it|its|these|this|they|their|those|he|she|his|her|such|however|also|but|and|or|if so|in addition|moreover|furthermore|thus|therefore|we|our|here)\b", re.I)
STUDY = re.compile(r"\b(aim(s|ed)?|objectives?|we|our|this (study|review|article|paper|meta-analysis|case)|the (study|review|trial|trials) (was|were|aim\w*|evaluat\w*|compar\w*|includ\w*)|"
                   r"were (included|searched|randomi[sz]ed|enrolled)|databases?|participants|confidence interval|CI|subjects|outcomes?|subgroup|markers?|validated|placebo|eligible|literature|clinical trials?|"
                   r"rodents?|mice|rats?|animal models?|efficacy and safety|nonadheren\w*|physicians|further research|not been (validated|evaluated)|remains? (uncertain|unclear))\b|"
                   r"^to (develop|update|compare|evaluate|assess|determine|examine|investigate)\b|\bP ?[=<]|\bn ?=|\d\.\d+ [A-Z]|^(importance|exposure|note)\b", re.I)
DOSE = re.compile(NUM + r"\s*-?\s*(mg|mcg|µg|μg|micrograms?|milligrams?|grams?|g|ml|iu|units?|tablets?|capsules?|puffs?|drops?)\b", re.I)


def source_sentences(h: Hit) -> list[str]:
    """Sentences that can stand alone as a quotation: whole, not a question, not leaning on the one before, no dose."""
    out = []
    if h.grade == "preclinical":  # an animal result quoted alone reads like a result in people
        return out
    if h.section.startswith("When to get help"):  # "You could have a blood clot" means nothing without its list
        return out
    for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])|\n", h.text):
        x = re.sub(r"^(background|objectives?|introduction|methods?|results?|conclusions?|findings|aims?|purpose)(/\w+)?:?\s+(?=[A-Z])", "", x.strip(), flags=re.I)
        x = re.sub(r"^(?:[A-Z]{3,}[ ,&]+(?:AND +|OF +)?)+(?=[A-Z][a-z])", "", x)  # a label's heading run into its text
        if 6 <= len(x.split()) <= 55 and x[-1:] in ".!" and x[0].isupper() and not OPENER.match(x) and not DOSE.search(x):
            out.append(x)
    return out


def quote(answer: str, hits: list[Hit], ranked: list[tuple[str, int]], most: int = 4) -> Verdict:
    """For small models. Their sentences are only pointers: each is replaced by the source sentence it comes closest to, and
    `ranked` (the search's own choice) fills the rest. Nothing the model wrote is shown."""
    v, picks = Verdict(""), []
    pool = [(x, h.rank, {_stem(w) for w in query_terms(x)}, bool(NEGATED.search(x))) for h in hits for x in source_sentences(h) if not STUDY.search(x)]
    for line in (answer or "").split("\n"):
        for s in sentences(re.sub(r"\[[^\]]{0,12}\]", "", line)):
            words = {_stem(w) for w in query_terms(s) if w not in FILLER}
            if len(words) < 2 or s.rstrip(" *").endswith("?"):
                continue
            near = max(((len(words & w) / len(words | w), -n, x) for x, n, w, no in pool if no == bool(NEGATED.search(s))), default=(0, 0, ""))
            if near[0] >= 0.35:
                picks.append((near[2], -near[1]))
    for x, n in [*ranked[:1], *picks, *ranked[1:]]:
        if len(v.cited) and len(v.text.split("\n")) >= most:
            break
        if x not in v.text:
            v.text += f"{chr(10) if v.text else ''}- “{x}” [{n}]"
            v.claims += 1
            v.supported += 1
            v.cited += [n] * (n not in v.cited)
    table = {h.rank: h for h in hits}
    if v.cited:
        v.grade = min((table[n].grade for n in v.cited), key=lambda g: GRADES.get(g, (9,))[0])
    return v


def check(answer: str, hits: list[Hit]) -> Verdict:
    table = {h.rank: h for h in hits}
    v, lines, said = Verdict(""), [], set()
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
