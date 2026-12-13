"""Possible causes, from several voices that check each other.

A model may suggest a cause by name. Nothing else it writes about a cause is shown. A cause is listed only when an open
source about that condition has a sentence that mentions something the person described, and that sentence is what they
read. The search is a voice of its own, so one model on this device already makes two. Models then see the joint list
without names and say which do not fit. Agreement says how many voices named a cause, never how likely it is.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import rag
from .rag import EvidenceIndex, Hit, variants
from .ragesearch import STOP, toks
from .verify import CHANGE, DOSE

SOURCES = "the sources"
MOST = 8        # causes shown
MAX_VOICES = 4  # models asked at once

ASK = ("You help a person prepare for a visit to a clinician. You do not diagnose. Read what they describe and list conditions a clinician "
       "would want to consider: common ones first, then any that must not be missed. Use the usual medical name of each condition. "
       "Write only lines in this form, at most 6 CAUSE lines, 2 URGENT lines and 3 ASK lines:\n"
       "CAUSE: name of a condition\nURGENT: name of a dangerous condition that must be ruled out\nASK: one short question a clinician would ask\n"
       "Give no treatment, no dose, no percentages and no explanation.")
SHOT = [("I have a sore throat and a fever", "CAUSE: Strep throat\nCAUSE: Common cold\nCAUSE: Infectious mononucleosis\nURGENT: Epiglottitis\n"
         "ASK: How long have you had the fever?\nASK: Is it hard to swallow your own saliva?")]
DOUBT = ("You are one of several reviewers. Below is what a person describes, and conditions other reviewers suggested. Name only those that clearly "
         "do not fit the description. Write one line for each, in this form, and nothing else:\nDOUBT: name exactly as listed\nIf all could fit, write: NONE")

LINE = re.compile(r"^\W*(CAUSE|URGENT|ASK|DOUBT)\W*[:\-–]\s*(.+)$", re.I | re.M)
DENIED = re.compile(r"\b(?:no|not|without|never|haven'?t|don'?t have|doesn'?t have|isn'?t|denies)\b[^,.;!?]*?(?=[,.;!?]|\bbut\b|\band (?:i|he|she|it|my)\b|$)", re.I)
# words that place a symptom in time or describe a life, and so cannot tie a condition to it
PLAIN = frozenset("""day days week weeks month months year years morning evening today yesterday time times hour hours minute long short since after
before during ago lately recently sometimes often always constantly every started start begin began keep keeps kept getting get got worse worst better bad badly
feel feels feeling felt really quite little lot lots bit left right side both old age aged man woman male female boy girl son daughter mum mom dad wife husband
baby child kid person people help know think going went come comes came back little much many lots two three four five six seven eight nine ten one first
second last new big small around near between over under when while whenever need want like also still just hard easy cause causes caused problem problems issue
symptom symptoms sign signs condition wrong possible what could have having home work flight sitting standing lying walking climbing""".split())
SAME = [{"pee", "peeing", "urinate", "urinating", "urination", "urine"}, {"belly", "tummy", "stomach", "abdomen", "abdominal"}, {"ache", "aches", "aching", "pain", "pains", "painful", "hurts", "hurt", "hurting", "sore"},
        {"itchy", "itch", "itching", "itches"}, {"tired", "tiredness", "fatigue", "exhausted", "weary"}, {"breath", "breathless", "breathing", "breathlessness"}, {"swollen", "swelling", "swells", "swell"},
        {"thirsty", "thirst"}, {"poo", "stool", "stools", "bowel"}, {"sick", "nausea", "nauseous", "queasy"}, {"vomit", "vomiting", "threw"}, {"dizzy", "dizziness", "lightheaded"}, {"burning", "burn", "burns", "stinging"},
        {"fever", "temperature", "feverish"}, {"pale", "paleness", "pallor"}, {"headache", "headaches"}, {"throb", "throbbing", "pulsing"}, {"light", "lights"}, {"cough", "coughing"}, {"sneeze", "sneezing"},
        {"runny", "congestion", "stuffy"}, {"numb", "numbness"}, {"tingling", "tingle", "pins"}, {"calf", "leg", "legs"}, {"stiff", "stiffness"}, {"loose", "diarrhea", "diarrhoea"}, {"sad", "sadness", "hopeless", "hopelessness", "empty"},
        {"anxious", "anxiety", "worry", "worried", "nervous"}, {"fingers", "finger", "hands", "hand"}, {"weight", "weigh"}, {"losing", "loss", "lost", "lose"}, {"sleep", "insomnia", "asleep", "sleeping"}, {"rash", "rashes"}, {"lump", "lumps"}]
WHOLE = {w: frozenset(g) for g in SAME for w in g}


def symptoms(text: str) -> list[frozenset[str]]:
    """What the person reports, as groups of words that mean the same. What they say they do not have is left out."""
    said, out = DENIED.sub(" ", text.replace("’", "'")), []
    for w in toks(said):
        if len(w) < 3 or w in PLAIN or w in STOP or w.isdigit():
            continue
        g = WHOLE.get(w) or frozenset(variants(w))
        if g not in out:
            out.append(g)
    return out


@dataclass
class Voice:
    name: str
    causes: list[str] = field(default_factory=list)
    urgent: list[str] = field(default_factory=list)
    ask: list[str] = field(default_factory=list)
    error: str = ""


@dataclass
class Cause:
    name: str
    hit: Hit
    quotes: list[str]
    said: list[str]                                   # the person's own words that the source mentions
    voices: list[str] = field(default_factory=list)
    doubts: list[str] = field(default_factory=list)
    urgent: bool = False                              # a model said it must not be missed
    danger: bool = False                              # it is on the fixed list below

    def agreed(self) -> int:
        return len([v for v in self.voices if v not in self.doubts])


# conditions that cannot wait if they fit, whatever a model says
DANGER = re.compile(r"^(blood clots|deep vein thrombosis|pulmonary embolism|mening\w+( disease)?|sepsis|shock|anaphylaxis|heart attack|stroke|transient ischemic attack|"
                    r"appendicitis|ectopic pregnancy|aortic \w+|carbon monoxide poisoning|encephalitis|pre-?eclampsia.*|peritonitis|intestinal obstruction|"
                    r"pancreatitis|endocarditis|cardiac arrest|heart failure|hypoglycemia|diabetic ketoacidosis|collapsed lung|gangrene|poisoning)$", re.I)


def messages(text: str, small: bool = False) -> list[dict]:
    end = " /no_think" if small else ""
    out = [{"role": "system", "content": ASK}]
    for q, a in SHOT:
        out += [{"role": "user", "content": q + end}, {"role": "assistant", "content": a}]
    return out + [{"role": "user", "content": text[:1500]}]


def doubt_messages(text: str, causes: list[Cause]) -> list[dict]:
    listed = "\n".join(f"- {c.name}" for c in causes)
    return [{"role": "system", "content": DOUBT}, {"role": "user", "content": f"Description: {text[:1500]}\n\nSuggested:\n{listed}"}]


def _name(s: str) -> str:
    s = re.sub(r"[*_`\"“”]", "", s)
    s = re.split(r"\s[–—-]\s|[:;.]", s)[0].strip()
    return s if 3 <= len(s) <= 70 and len(s.split()) <= 8 and not re.search(r"\d{2}|%", s) and "name of" not in s.lower() else ""


def read(name: str, answer: str) -> Voice:
    """A model's lines. Anything else it wrote is ignored."""
    v = Voice(name)
    for kind, rest in LINE.findall(answer or ""):
        kind = kind.upper()
        if kind == "ASK":
            q = rest.strip(" *")
            # shown as written, so it must be a plain question: no figure, no dose, no medicine to change
            if q.endswith("?") and len(q) <= 140 and not re.search(r"\d", q) and not CHANGE.search(q) and not DOSE.search(q) and len(v.ask) < 3:
                v.ask.append(q)
        elif kind in ("CAUSE", "URGENT") and (n := _name(rest)):
            into = v.causes if kind == "CAUSE" else v.urgent
            if n.lower() not in [x.lower() for x in into] and len(into) < (6 if kind == "CAUSE" else 2):
                into.append(n)
    return v


def doubts(answer: str, causes: list[Cause]) -> list[str]:
    said = {tuple(toks(rest)) for kind, rest in LINE.findall(answer or "") if kind.upper() == "DOUBT"}
    out = [c.name for c in causes if tuple(toks(c.name)) in said]
    return [] if len(out) == len(causes) else out      # doubting everything says nothing


def _topics(index: EvidenceIndex) -> dict[str, list[int]]:
    """Passages of each patient-reference page, by its address."""
    if not hasattr(index, "_pages"):
        pages: dict[str, list[int]] = {}
        for i, p in enumerate(index.passages):
            if p[5] == "reference":
                pages.setdefault(p[2], []).append(i)
        index._pages = pages
    return index._pages


# pages about a body part, a test or a life stage are not causes
NOT_A_CAUSE = re.compile(r"\b(health|mammography|blood glucose|tests?|testing|screening|surgery|procedures?|nutrition|diets?|exercise|fitness|care|safety|vaccin\w+|medicines?|prevention|"
                         r"counseling|coping|caregivers?|symptoms|syndromes? \(general\)|and travel|rehabilitation|therapy|pain|anatomy|weight control|pregnancy|drinking|"
                         r"itching|fever|headache|cough|rashes|swelling|breathing problems|fatigue|dizziness and vertigo|nausea and vomiting|bleeding|choking|"
                         r"injuries|wounds|first aid|emergencies|donation|transplantation|imaging|tattoos|marijuana|parenting|development|diseases)\b", re.I)


HEADING = re.compile(r"(?:^|(?<=[.!?)\s]))((?:What|Who|How|Can|When|Why|Are|Is|Does|Do)\b[^.?!]{3,120}\?)")
ABOUT_SYMPTOMS = re.compile(r"\b(symptoms?|signs)\b", re.I)
# the pages lost their list marks, so the paragraph after a list runs on from its last item; a quotation stops there
RUN_ON = re.compile(r"\s+(?=(?:Your (?:health care|doctor|provider|symptoms)|Treatments?\b|People (?:of|with|who)|If you|There (?:is|are)|Doctors?\b|Health care|To (?:diagnose|find)|"
                    r"Some people|Not everyone|These symptoms|Symptoms (?:usually|often|can|may)|You (?:should|can|may|are)|It (?:is|can|may)|The (?:cause|exact|treatment)|Anyone|See your|Call )\b)")
NOT_HERE = re.compile(r"\b(not|no|without|non)\b[ -]?$", re.I)


def symptom_sentences(h: Hit, carry: bool = False) -> tuple[list[str], bool]:
    """Sentences in which a page says what the condition feels or looks like: those under a heading that asks about symptoms,
    and those that say "symptoms" or "signs" themselves. Diet, risk and treatment text mentions the same words for other reasons.
    `carry`: the page's previous passage ended under such a heading."""
    out, under = [], carry
    for part in HEADING.split(h.text):
        if HEADING.fullmatch(part):
            under = bool(ABOUT_SYMPTOMS.search(part))
            continue
        for x in (y for z in re.split(r"(?<=[.!])\s+(?=[A-Z])", part.strip()) for y in RUN_ON.split(z)):
            x = x.strip()
            own = (re.search(r"\b(symptoms|signs)\b[^.]{0,60}\b(are|is|include|including|may|can|be|of|:)|\bif you notice\b", x, re.I)
                   or re.match(rf"{re.escape(h.title)}\b.{{0,40}}\bis an?\b", x, re.I))
            if (under or own) and 4 <= len(x.split()) <= 90 and x[:1].isupper() and not DOSE.search(x) and not re.search(r"\b(diagnos\w+|treat\w*|medicines?|test|tests|prevent\w*|risk)\b", x, re.I):
                out.append(x)
    return out, under


def _match(sentence: str, wanted: list[frozenset[str]]) -> set[int]:
    got = set()
    for m in re.finditer(r"[a-z0-9]+", sentence.lower()):
        if not NOT_HERE.search(sentence[:m.start()]):
            got |= {i for i, g in enumerate(wanted) if m[0] in g}
    return got


def _page(index: EvidenceIndex, ids: list[int], wanted: list[frozenset[str]]) -> tuple[Hit, list[str], set[int]] | None:
    """What one page says about symptoms that the person described: at most two sentences, and which of their words are in them."""
    key = ids[0]
    cache = index.__dict__.setdefault("_symptoms", {})
    if key not in cache:
        rows, under = [], False
        for i in ids:
            r = index.record(i)
            h = Hit(0, 0.0, r["text"], r["source"], r["licence"], r["ref"], r["url"], r["title"], r["grade"], r["date"], r["section"], r["cite"])
            xs, under = symptom_sentences(h, under)
            rows += [(x, h) for x in xs]
        cache[key] = rows
    found = [(got, -n, x, h) for n, (x, h) in enumerate(cache[key]) if (got := _match(x, wanted))]
    if not found:
        return None
    found.sort(key=lambda f: (-len(f[0]), -f[1]))
    got, _, x, h = found[0]
    quotes, seen = [x], set(got)
    for g, _, y, _h in found[1:]:
        if g - seen:
            quotes.append(y)
            seen |= g
            break
    return h, quotes, seen


def enough(index: EvidenceIndex, got: set[int], wanted: list[frozenset[str]], need: float) -> bool:
    """One vague word in common ("pain") does not tie a condition to a description."""
    if len(wanted) == 1:
        return bool(got)
    total = sum(_weight(index, g) for g in wanted) or 1.0
    return len(got) >= 2 and sum(_weight(index, wanted[i]) for i in got) / total >= need


def _weight(index: EvidenceIndex, g: frozenset[str]) -> float:
    return max((index.idf(w) for w in g if w in index.vocab), default=0.0) if not g & WHOLE["pain"] else 1.0


def suggest(index: EvidenceIndex, wanted: list[frozenset[str]], most: int = 5, need: float = 0.55) -> list[str]:
    """The search as a voice: conditions whose patient page names most of what was described."""
    if not wanted:
        return []
    weights = [_weight(index, g) for g in wanted]
    out = []
    for ids in _topics(index).values():
        title = index.passages[ids[0]][4]
        if NOT_A_CAUSE.search(title):
            continue
        p = _page(index, ids, wanted)
        if p and enough(index, p[2], wanted, need):
            one = sum(weights[i] for i in _match(p[1][0], wanted))      # all in one sentence is a better sign than spread over two
            out.append((-round(sum(weights[i] for i in p[2]), 3), -round(one, 3), not DANGER.match(title), len(title), title))
    return [t for *_, t in sorted(out)[:most]] or (suggest(index, wanted, most, 0.45) if need > 0.45 else [])


def find_page(index: EvidenceIndex, name: str) -> list[int] | None:
    """The patient page about the condition a model named: its title or another name for it holds every word."""
    bare = re.sub(r"\([^)]*\)", " ", name)
    words = [w for w in toks(bare) if len(w) > 2 and w not in STOP and w not in ("acute", "chronic", "disease", "syndrome", "disorder", "infection", "possible", "early", "type")]
    if not words:
        return None
    best = None
    for ids in _topics(index).values():
        i = ids[0]
        title = index._titles[i]
        if all(any(f" {v} " in title for v in variants(w)) for w in words):
            own = toks(index.passages[i][4])
            key = (not all(any(v in own for v in variants(w)) for w in words), len(own))
            if best is None or key < best[0]:
                best = (key, ids)
    return best[1] if best else None


def combine(index: EvidenceIndex, text: str, voices: list[Voice]) -> tuple[list[Cause], list[dict]]:
    """(causes a source backs, suggestions left out and why)."""
    wanted = symptoms(text)
    said = toks(DENIED.sub(" ", text))
    found: dict[str, Cause] = {}
    left: dict[str, dict] = {}
    for v in voices:
        for n, urgent in [(x, False) for x in v.causes] + [(x, True) for x in v.urgent]:
            ids = find_page(index, n)
            page = _page(index, ids, wanted) if ids else None
            if not page or not enough(index, page[2], wanted, 0.2):
                title = index.passages[ids[0]][4] if ids else n
                e = left.setdefault(title.lower(), {"text": title, "why": "its patient page does not link it to enough of what you described" if ids
                                                    else "no patient page in the corpus is about it", "urgent": False})
                e["urgent"] = e["urgent"] or (urgent and bool(ids) and not NOT_A_CAUSE.search(title))   # named as dangerous, and a real condition: still worth raising
                continue
            h, quotes, got = page
            c = found.get(h.ref)
            if c is None:
                c = found[h.ref] = Cause(h.title, h, quotes, danger=bool(DANGER.match(h.title)), said=[w for w in dict.fromkeys(said) if any(w in wanted[i] for i in got)])
            if v.name not in c.voices:
                c.voices.append(v.name)
            c.urgent = c.urgent or urgent
    # the search lists rare conditions beside common ones; once a model has spoken, only its four best matches stand alone
    models = [v for v in voices if v.name != SOURCES and (v.causes or v.urgent)]
    alone = [c for c in found.values() if c.voices == [SOURCES]]
    order = {c.name: n for n, c in enumerate(found.values())}
    drop = {c.name for c in alone[4:]} if models else set()
    out = sorted((c for c in found.values() if c.name not in drop), key=lambda c: (not (c.danger and c.voices != [SOURCES]), not c.urgent, -len(c.voices), order[c.name]))[:MOST]
    for n, c in enumerate(out, 1):
        c.hit.rank = n
    return out, list(left.values())


def questions(voices: list[Voice], most: int = 5) -> list[str]:
    out, seen = [], []
    for i in range(3):
        for v in voices:
            if i < len(v.ask):
                w = {x for x in toks(v.ask[i]) if len(x) > 3}
                if all(len(w & s) < 0.6 * max(1, len(w)) for s in seen):
                    seen.append(w)
                    out.append(v.ask[i])
    return out[:most]


def as_text(causes: list[Cause], asks: list[str], voices: int) -> str:
    """For copying, saving and the transcript."""
    out = ["Possible causes to raise with a clinician. This is not a diagnosis, and the order does not say how likely each one is.", ""]
    for c in causes:
        out += [f"{c.name} (named by {len(c.voices)} of {voices}: {', '.join(c.voices)}" + (f"; doubted by {', '.join(c.doubts)}" if c.doubts else "") + ")"]
        out += [f"  “{q}”" for q in c.quotes] + [f"  {c.hit.url}", ""]
    if asks:
        out += ["A clinician may ask:", *[f"- {q}" for q in asks]]
    return "\n".join(out).strip()
