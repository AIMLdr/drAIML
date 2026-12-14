"""Possible causes, from several voices that check each other.

A model may suggest a cause by name. Nothing else it writes about a cause is shown. A cause is listed only when an open
source about that condition has a sentence that mentions something the person described, and that sentence is what they
read. The search is a voice of its own, so one model on this device already makes two. Models then see the joint list
without names and say which do not fit. Agreement says how many voices named a cause, never how likely it is.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache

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
MISSING = re.compile(r"\bno (?=(?:joy|interest|energy|appetite|feeling|sleep|strength|pleasure)\b)", re.I)     # having none of these is the symptom
# words that place a symptom in time or describe a life, and so cannot tie a condition to it
PLAIN = frozenset("""day days week weeks month months year years morning evening today yesterday time times hour hours minute long short since after
before during ago lately recently sometimes often always constantly every started start begin began keep keeps kept getting get got worse worst better bad badly
feel feels feeling felt really quite little lot lots bit left right side both old age aged man woman male female boy girl son daughter mum mom dad wife husband
baby child kid person people help know think going went come comes came back little much many lots two three four five six seven eight nine ten one first
second last new big small around near between over under when while whenever once twice every everything everyone anything nothing edge above below outside inside behind same turn turns need want like also still just easy cause causes caused problem problems issue
symptom symptoms sign signs condition wrong possible what could have having home work flight sitting standing lying walking climbing""".split())
# everyday words and the pages' words for the same thing
SAME = [x.split("|") for x in """pee|peeing|urinate|urination|urine|water works|wee
belly|tummy|stomach|abdomen|abdominal|navel
ache|pain|painful|hurt|sore|soreness|tender|tenderness|agony
itch|itchy|scratch
tired|tiredness|fatigue|exhausted|weary|worn|energy|weakness|weak
breath|breathless|breathing|breathlessness|gasping
swollen|swelling|swell|puffy|puffiness
thirsty|thirst
poo|stool|bowel|toilet
sick|nausea|nauseous|queasy|nauseated
vomit|vomiting|threw
dizzy|dizziness|lightheaded|spins|spinning|vertigo
burning|burn|stinging
fever|temperature|feverish
pale|paleness|pallor
headache
throb|throbbing|pulsing|pounding
light|photophobia
cough
sneeze
runny|congestion|stuffy|snot|mucus|phlegm
numb|numbness|tingling|tingle|pins
calf|leg|shin|thigh
stiff|stiffness
loose|diarrhea|diarrhoea|watery
sad|sadness|hopeless|hopelessness|empty|tearful|crying|joy|interest|pleasure
anxious|anxiety|worry|worried|worrying|nervous|tense
finger|hand
weight|weigh
losing|loss|lost|lose
sleep|insomnia|asleep|sleeping|awake
rash|spots|patches|patch
lump|bump|mass|bulge|swelling
shaky|shaking|shake|tremor|trembling
forget|forgetful|forgetting|memory|remember
heart|heartbeat|pulse|palpitations|flutters|fluttering
racing|rapid|fast|pounding
skips|irregular
bleed|bleeding|blood|bloody
period|periods|menstrual
blister
flake|flakes|flaky|flaking|dandruff|scaly|scales
wheeze|wheezing
snore|snoring
constipated|constipation
bloated|bloating|gas
cramp
sweat|sweaty|sweating
hot|heat|warm|warmth
cold|chills
red|redness|reddish
blurry|blurred|cloudy
sight|vision|see
smell|odor|odour
twisted|sprained|sprain|injury
hair|bald
tooth|teeth
gum
spot|pimple|acne
mole
crust|crusts|crusty
nit|nits|eggs|lice
yellow|yellowing|yellowish
chew|chewing
swallow|swallowing
rest|resting
walk|walking
crash|accident|trauma|traumatic
terror|panic|fear
jumpy|startled
wash|washing|compulsions
craving|crave
discharge
scalp|head
joint
groin
testicle|testicles|scrotum|testicular
breastbone|chest
salt|salty
snack|meal|eating|food
pregnant|pregnancy
breastfeeding|breastfeed
discolored|discoloured|colour|color
bruised|bruise|bruising
ringing|buzzing|noise
jaw
droop|drooping|droops""".splitlines()]


@lru_cache(maxsize=60000)
def stem(w: str) -> str:
    """Crude on purpose: shaking, shakes and shaky meet; so do flake and flaky."""
    for end in ("iness", "ness", "ings", "ing", "edly", "ies", "ied", "ers", "ed", "es", "ly", "y", "s", "e"):
        if w.endswith(end) and len(w) - len(end) >= 3:
            w = w[:-len(end)]
            break
    return w[:-1] if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "sl" else w


WHOLE: dict[str, frozenset[str]] = {}
for _g in SAME:
    _s = frozenset(stem(w) for w in _g if " " not in w)
    for _w in _s:
        WHOLE[_w] = WHOLE.get(_w, frozenset()) | _s
PAIN = WHOLE["pain"]


def symptoms(text: str) -> list[frozenset[str]]:
    """What the person reports, as groups of word stems that mean the same. What they say they do not have is left out."""
    said, out = DENIED.sub(" ", MISSING.sub("loss of", text.replace("’", "'"))), []
    for w in toks(said):
        if len(w) < 3 or w in PLAIN or w in STOP or w.isdigit():
            continue
        g = WHOLE.get(stem(w)) or frozenset([stem(w)])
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
            if p[5] == "reference" and index.sources[p[1]]["name"] != "NHS website":   # its symptom lists are laid out differently; not measured yet
                pages.setdefault(p[2], []).append(i)
        index._pages = pages
    return index._pages


# pages about a body part, a test or a life stage are not causes
NOT_A_CAUSE = re.compile(r"^(?!hay fever|myalgic|gallbladder diseases|nail diseases|.* injuries and disorders).*\b(health|mammography|blood glucose|tests?|testing|screening|surgery|procedures?|nutrition|diets?|exercise|fitness|care|safety|vaccin\w+|medicines?|prevention|"
                         r"counseling|coping|caregivers?|symptoms|syndromes? \(general\)|and travel|rehabilitation|therapy|pain|anatomy|weight control|pregnancy|drinking|"
                         r"itching|fever|headache|cough|rashes|swelling|breathing problems|fatigue|dizziness and vertigo|nausea and vomiting|bleeding|choking|"
                         r"injuries|wounds|first aid|emergencies|donation|transplantation|imaging|tattoos|marijuana|parenting|development|diseases)\b", re.I)


# Pages about a procedure, a substance, a place or a hardship. Abuse and self-harm are for the crisis rules and a person to raise, never a guess in a list.
THINGS = frozenset(x.strip().lower() for x in """A1C|Abortion|Acupuncture|Air Pollution|Alcohol|Alcohol Use Disorder (AUD) Treatment|Anabolic Steroids|Anesthesia|Angioplasty|
Antibiotic Resistance|Antibiotics|Antidepressants|Antioxidants|Arsenic|Artificial Limbs|Asbestos|Assisted Living|Assisted Reproductive Technology|B Vitamins|Bereavement|
Biodefense and Bioterrorism|Biopsy|Birth Control|Birth Weight|Blood|Blood Thinners|Body Weight|Bone Density|Bone Grafts|Botox|Bowel Movement|Breast Reconstruction|Breastfeeding|
Bullying and Cyberbullying|CPR|CT Scans|Caffeine|Calcium|Cancer|Cancer Alternative Therapies|Cancer Chemotherapy|Cancer Immunotherapy|Cancer--Living with Cancer|Cannabis|Carbohydrates|
Cesarean Delivery|Child Abuse|Child Sexual Abuse|Childbirth|Chiropractic|Cholesterol|Cholesterol Levels: What You Need to Know|Circumcision|Cleaning, Disinfecting, and Sanitizing|
Climate Change|Clinical Trials|Cloning|Club Drugs|Cocaine|Cochlear Implants|Colonoscopy|Cosmetics|DASH Eating Plan|Dentures|Dialysis|Dietary Fats|Dietary Fiber|Dietary Proteins|
Dietary Supplements|Disabilities|Disaster Preparation and Recovery|Drowning|Drugs and Young People|Dual Diagnosis|E-Cigarettes|Earthquakes|Elder Abuse|Electromagnetic Fields|
Emergency Medical Services|End of Life Issues|Endoscopy|Ergonomics|Eyewear|Falls|Family History|Family Issues|Financial Assistance|Floods|Flu Shot|Folic Acid|Food Labeling|
Germs and Hygiene|Guide to Good Posture|HDL: The "Good" Cholesterol|HIV: PrEP and PEP|Healthy Aging|Healthy Living|Healthy Sleep|Hearing Aids|Heroin|Hip Replacement|Hormones|
Household Products|How to Lower Cholesterol|How to Prevent Diabetes|How to Prevent Heart Disease|How to Prevent High Blood Pressure|Hurricanes|Hysterectomy|Impaired Driving|
Indoor Air Pollution|Infection Control|Inhalants|Intimate Partner Violence|Iron|Knee Replacement|LDL: The "Bad" Cholesterol|Limb Loss|Living with HIV|Mastectomy|Medicaid|Medical Ethics|
Medicare|Medication Errors|Memory|Mercury|Methamphetamine|Minerals|Mobility Aids|Noise|Nuclear Scans|Nursing Homes|Nutritional Support|Oil Spills|Opioid Use Disorder (OUD) Treatment|
Orthodontia|Ostomy|Ozone|Pacemakers and Implantable Defibrillators|Patient Rights|Pesticides|Potassium|Puberty|Quitting Smoking|Radon|Reproductive Hazards|Safe Opioid Use|Scars|
Secondhand Smoke|Self-Harm|Sexual Assault|Skin Aging|Smokeless Tobacco|Smoking|Smoking and Youth|Sodium|Statins|Stem Cells|Steroids|Stillbirth|Sudden Infant Death Syndrome|Suicide|
Sun Exposure|Sweat|Talking With Your Doctor|Tanning|Tears|Teen Violence|Telehealth|Tornadoes|Triglycerides|Tsunamis|Tubal Ligation|Twins, Triplets, Multiple Births|
Understanding Medical Research|Urinalysis|Urine and Urination|VLDL Cholesterol|Vasectomy|Vital Signs|Vitamin A|Vitamin C|Vitamin D|Vitamin E|Vitamin K|Vitamins|Volcanoes|
Water Pollution|Wildfires|X-Rays""".split("|"))


def no_cause(title: str) -> bool:
    return title.lower() in THINGS or bool(NOT_A_CAUSE.search(title))


# what a page without a symptoms heading says for other reasons than to describe the condition
ASIDE = re.compile(r"\b(caused? by|causes? of|because|vaccin\w*|eat(ing)?|foods?|diets?|avoid\w*|doctors?|provider|dentist|surgery|therapy|cure[ds]?|"
                   r"research\w*|percent|million|more likely|most common|learn|help|if your (child|baby)|should|family history|run in families|NIH|National)\b", re.I)
HEADING = re.compile(r"(?:^|(?<=[.!?)\s]))((?:What|Who|How|Can|When|Why|Are|Is|Does|Do)\b[^.?!]{3,120}\?)")
OTHER = re.compile(r"\b(diagnos\w+|treat\w*|medicines?|test|tests|prevent\w*|risk)\b", re.I)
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
            if (under or own) and 4 <= len(x.split()) <= 90 and x[:1].isupper() and not DOSE.search(x) and not OTHER.search(x):
                out.append(x)
    return out, under


def _match(sentence: str, wanted: list[frozenset[str]]) -> set[int]:
    got = set()
    for m in re.finditer(r"[a-z0-9]+", sentence.lower()):
        if not NOT_HERE.search(sentence[:m.start()]):
            w = stem(m[0])
            got |= {i for i, g in enumerate(wanted) if w in g}
    return got


@dataclass
class _Page:
    title: str
    rows: list                    # (sentence about symptoms, its passage)
    stems: Counter                # words in those sentences
    other: frozenset              # words elsewhere on the page


def _plain(index: EvidenceIndex, ids: list[int]):
    """Sentences of a page that has no symptoms heading, without those about causes, risk, diet, tests or treatment."""
    for i in ids:
        r = index.record(i)
        h = Hit(0, 0.0, r["text"], r["source"], r["licence"], r["ref"], r["url"], r["title"], r["grade"], r["date"], r["section"], r["cite"])
        keep = True
        for part in HEADING.split(h.text):
            if HEADING.fullmatch(part):
                keep = bool(ABOUT_SYMPTOMS.search(part) or re.match(r"what (is|are)\b(?!.*\b(treat|cause|risk|test))", part, re.I))
            elif keep:
                for x in (y.strip() for z in re.split(r"(?<=[.!])\s+(?=[A-Z])", part.strip()) for y in RUN_ON.split(z)):
                    if 4 <= len(x.split()) <= 60 and x[:1].isupper() and not (DOSE.search(x) or ASIDE.search(x) or OTHER.search(x)):
                        yield x, h


def _pages(index: EvidenceIndex) -> tuple[dict[int, _Page], dict[str, float]]:
    """Every patient page's symptom sentences, and how telling each word is among them. Made once for each corpus."""
    if not hasattr(index, "_symptom_pages"):
        pages, df = {}, Counter()
        for ids in _topics(index).values():
            rows, under, words = [], False, set()
            for i in ids:
                r = index.record(i)
                h = Hit(0, 0.0, r["text"], r["source"], r["licence"], r["ref"], r["url"], r["title"], r["grade"], r["date"], r["section"], r["cite"])
                xs, under = symptom_sentences(h, under)
                rows += [(x, h) for x in xs]
                words |= {stem(w) for w in toks(r["text"])}
            title = index.passages[ids[0]][4]
            if len(rows) < 3:       # short pages describe the condition without a heading that says so
                have = {x for x, _ in rows}
                rows += [(x, h) for x, h in _plain(index, ids) if x not in have]
            stems = Counter(stem(w) for x, _ in rows for w in toks(x)) + Counter(stem(w) for w in toks(title))
            pages[ids[0]] = _Page(title, rows, stems, frozenset(words))
            if not no_cause(title):
                df.update(set(stems))
        n = len(pages)
        index._symptom_pages = pages, {w: math.log(1 + n / c) for w, c in df.items()}
    return index._symptom_pages


def _page(index: EvidenceIndex, ids: list[int], wanted: list[frozenset[str]]) -> tuple[Hit, list[str], set[int]] | None:
    """What one page says about symptoms that the person described: at most two sentences, and which of their words are in them."""
    weights = [_weight(index, g) for g in wanted]
    worth = lambda got: sum(weights[i] for i in got)  # noqa: E731
    found = [(got, -n, x, h) for n, (x, h) in enumerate(_pages(index)[0][ids[0]].rows) if (got := _match(x, wanted))]
    if not found:
        return None
    found.sort(key=lambda f: (-round(worth(f[0]), 3), -f[1]))
    got, _, x, h = found[0]
    quotes, seen = [x], set(got)
    more = max(found[1:], key=lambda f: worth(f[0] - seen), default=None)
    if more and more[0] - seen:
        quotes.append(more[2])
        seen |= more[0]
    return h, quotes, seen


def _weight(index: EvidenceIndex, g: frozenset[str]) -> float:
    """How telling a word is: rare among symptoms counts for more. A word no page uses for a symptom counts for nothing."""
    idf = _pages(index)[1]
    return min((idf[w] for w in g if w in idf), default=0.0)


def enough(index: EvidenceIndex, got: set[int], wanted: list[frozenset[str]], need: float) -> bool:
    """One vague word in common ("pain") does not tie a condition to a description; one telling word ("snore") can."""
    weights = [_weight(index, g) for g in wanted]
    total, have = sum(weights) or 1.0, sum(weights[i] for i in got)
    return have / total >= need and (len(got) >= 2 or have >= TELLING or sum(w > 0 for w in weights) == 1)


TELLING = 4.0


def suggest(index: EvidenceIndex, wanted: list[frozenset[str]], most: int = 5) -> list[str]:
    """The search as a voice: the conditions whose patient pages say most of what was described."""
    weights, out = [_weight(index, g) for g in wanted], []
    for first, page in _pages(index)[0].items():
        if no_cause(page.title):
            continue
        in_symptoms = {i for i, g in enumerate(wanted) if any(w in page.stems for w in g)}
        if not in_symptoms:
            continue
        p = _page(index, [first], wanted)
        if not p or not enough(index, p[2], wanted, 0.25):
            continue
        elsewhere = {i for i, g in enumerate(wanted) if i not in in_symptoms and any(w in page.other for w in g)}
        score = sum(weights[i] for i in in_symptoms) + 0.3 * sum(weights[i] for i in elsewhere)
        score += 0.5 * sum(weights[i] for i in _match(p[1][0], wanted))                  # said together is a better sign than said apart
        score += 0.5 * sum(weights[i] for i in _match(page.title, wanted))               # the person named it, or nearly
        score /= 1 + 0.15 * math.log(1 + sum(page.stems.values()) / 40)                  # a page that lists everything matches everyone
        out.append((-round(score, 3), not (len(p[2]) > 1 and DANGER.match(page.title)), len(page.title), page.title))
    out.sort()
    best = [t for s, _, _, t in out[:most] if s <= 0.6 * out[0][0]]
    # one that cannot wait is not left out because five others fit a little better
    return best + [t for s, calm, _, t in out[most:] if not calm and s <= 0.7 * out[0][0]][:2]


def find_page(index: EvidenceIndex, name: str) -> list[int] | None:
    """The patient page about the condition a model named: its title or another name for it holds every word."""
    bare = re.sub(r"\([^)]*\)", " ", name)
    words = [w for w in toks(bare) if len(w) > 2 and w not in STOP and w not in ("acute", "chronic", "disease", "syndrome", "disorder", "infection", "possible", "early", "type")]
    if not words:
        return None
    best = None
    for ids in _topics(index).values():
        i = ids[0]
        if index.passages[i][4].lower() in THINGS:
            continue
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
                e["urgent"] = e["urgent"] or (urgent and bool(ids) and not no_cause(title))   # named as dangerous, and a real condition: still worth raising
                continue
            h, quotes, got = page
            c = found.get(h.ref)
            if c is None:
                c = found[h.ref] = Cause(h.title, h, quotes, danger=bool(DANGER.match(h.title)), said=[w for w in dict.fromkeys(said) if any(stem(w) in wanted[i] for i in got)])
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
