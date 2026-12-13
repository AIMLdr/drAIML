"""First aid and self-care: what to do now, before any model and without one.

The steps and warning signs are the NHS website's own words (app/data/firstaid.json, built by scripts/firstaid.py). drAIML adds only the
one-line summary at the top, the choice of card, and the question it asks when a description fits more than one.
"""
from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

from .safety import normalise

DATA = Path(__file__).resolve().parents[1] / "data/firstaid.json"
OGL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"


@dataclass(frozen=True)
class Topic:
    lead: str             # the conclusion, in drAIML's words
    words: str            # what a person writes about it
    unless: str = r"(?!)" # words that mean something else
    help_first: bool = False   # the warning signs come before the steps


BREAK = r"\b(broke|broken|break|fractured?|cracked?|snapped)\b"
HURT = r"\b(twist\w*|roll(ed|ing)|sprain\w*|strain\w*|pulled|tripped|fell|fall|knock\w*|bang\w*|injur\w*|land(ed|ing)|landed|tore|torn|hurt (it|my|his|her)|went over on|kicked|playing|running|football|sports?)\b"
SWOLLEN = r"\b(swollen|swelling|swelled|swells?|puffy|puffed)\b"
LOWER = r"\b(ankles?|foot|feet|legs?|calf|calves)\b"
CHILD = r"\b(bab(y|ies)|babys|child|childs|children|kids?|toddlers?|son|sons|daughter|daughters|infant|newborn|\d+ ?(month|year|yr)s? old|little (boy|girl|one))\b"
SEA = r"\b(jelly ?fish|stingray|sting ray|weever|urchin|man o.? ?war|in the sea|at the beach|sea creature)\b"
ANIMAL = r"\b(animals?|dogs?|cats?|kitten|puppy|horse|rat|hamster|rabbit|monkey|bat|squirrel|human|person|child|kid|someone)\b"
INSECT = r"\b(insects?|bugs?|bees?|wasps?|hornets?|ants?|mosquito\w*|midges?|ticks?|fleas?|horse ?fl(y|ies)|spiders?|bed ?bugs?|mites?|caterpillars?)\b"

TOPICS: dict[str, Topic] = {
    "broken-ankle": Topic("Keep your weight off it, raise it, cool it with wrapped ice, and get it seen by a doctor.", rf"(?=.*\bankles?\b)(?=.*({BREAK}|odd angle|bone|cant (walk|stand|put)))", help_first=True),
    "broken-arm-or-wrist": Topic("Support it in a sling, keep it still, cool it with wrapped ice, and get it seen by a doctor.", rf"(?=.*\b(arm|wrist|elbow|forearm)\b)(?=.*({BREAK}|odd angle))", help_first=True),
    "broken-toe": Topic("Rest and raise your foot, put wrapped ice on the toe, and wear wide, stiff-soled shoes.", rf"(?=.*\btoes?\b)(?=.*({BREAK}|stubbed|bang\w*|{SWOLLEN}))", r"nail|skin"),
    "head-injury-and-concussion": Topic("Check the warning signs first. If there are none: rest, hold wrapped ice on it, and have an adult stay for 24 hours.",
                                        r"\b(head injury|concuss\w*)\b|\b(hit|bang\w*|bump\w*|knock\w*|whack\w*|smack\w*)\b.{0,25}\b(head|forehead)\b|\b(bump|lump|blow)\b.{0,20}\bhead\b", help_first=True),
    "sprains-and-strains": Topic("Rest it, put wrapped ice on it for up to 20 minutes at a time, support it with a bandage, and keep it raised.",
                                 rf"\b(sprain\w*|pulled (a |my )?(muscle|hamstring|calf|groin)|muscle strain|strained (a |my )?(muscle|calf|hamstring|groin|wrist|ankle|knee|back|thigh))\b"
                                 rf"|(?=.*\b(ankles?|foot|knees?|wrists?|thumbs?|fingers?|legs?|calf|thigh|hamstring)\b)(?=.*\b(twist\w*|roll(ed|ing) (it|my|over|on)|went over on|bent back)\b)"
                                 rf"|(?=.*{SWOLLEN})(?=.*\b(ankles?|foot|knees?|wrists?|thumbs?|legs?)\b)(?=.*{HURT})"
                                 r"|\b(ankle|wrist|thumb|finger) (pain|hurts?|is sore|is jammed)\b|\b(sore|jammed|painful) (ankle|wrist|thumb|finger)\b", rf"\beye|{INSECT}|\bsting|\bbit(e|ten)\b|pregnan"),
    "oedema": Topic("Raise your legs when you can, keep moving gently, and wear loose, comfortable shoes. See a doctor if you do not know the cause.",
                    rf"(?=.*{SWOLLEN})(?=.*{LOWER})|\boedema\b|\bedema\b", rf"{INSECT}|\bsting|\bstung|\bbit(e|ten)\b|\bknee|sprain"),
    "burns-and-scalds": Topic("Cool it under cool running water for 20 minutes, take off rings and loose clothing near it, then cover it with cling film. No creams, oils or butter.",
                              r"\b(burns?|burnt|burned|burning) (my|his|her|myself|himself|herself|on|from|hand|finger|arm|skin)\b|\b(hand|finger|arm|leg|skin|tongue|steam|oven|iron|stove|kettle|minor|small) burns?\b|\b(scald\w*|got burn(t|ed))\b|^burns?\b|\bburnt?\b.{0,40}\b(stove|oven|iron|kettle|pan|steam|hot|water|oil|tea|coffee|hob|candle)\b|\b(spilled|spilt|splashed)\b.{0,20}\b(hot|boiling)\b",
                              r"sun ?burn|burn(t|ed)? (in|by) the sun|heart ?burn|when i pee|pee(ing)?\b|urinat|stomach|chest|throat|razor|friction|calories|\bout\b"),
    "sunburn": Topic("Get out of the sun, cool the skin with a cool shower or damp towel, use aftersun or plain moisturiser, and drink plenty of water.", r"\bsun ?burn\w*|\bburn(t|ed)? (in|by|from) the sun\b"),
    "nosebleed": Topic("Sit down, lean forward, and pinch your nose just above the nostrils for 10 to 15 minutes.",
                       r"\bnose ?-?bleeds?\b|\bbleeding nose\b|\bnose\b.{0,20}\bbleed\w*|\bblood\b.{0,20}\b(from|out of)\b.{0,8}\bnose\b"),
    "cuts-and-grazes": Topic("Press firmly with a clean cloth until the bleeding stops, rinse the wound with clean water, then cover it.",
                             r"\b(cut|sliced|grazed|scraped|gashed|skinned|nicked) (my|his|her|the|a|open) ?\w*|\b(a|small|deep|minor|paper|bad) (cut|graze|scrape|gash)\b|^(cuts?|grazes?|scrapes?)\b|\b(scraped|grazed|skinned|cut) (knee|elbow|hand|finger|shin|leg|arm)s?\b|\b(finger|hand|knee|leg|arm) (cut|graze|scrape)\b",
                             r"cut (my|the|a|his|her)? ?(down|out|back|hair|nails|grass|risk|dose|pill|tablets?|wrists?)|short ?cut|paper ?work|surg|on purpose|harm"),
    "animal-and-human-bites": Topic("Wash the wound with soap and warm water, press on it if it bleeds heavily, then cover it. Get medical advice for any bite to the hand, foot, face or head.",
                                    rf"(?=.*\b(bit|bites?|bitten)\b)(?=.*{ANIMAL})", rf"{INSECT}|\bsnake|\bbit (more|less|of|better|worse)|\ba bit\b"),
    "jellyfish-and-other-sea-creature-stings": Topic("Rinse with seawater, not fresh water, take out any spines with tweezers, then soak in very warm water for 30 minutes. No ice.",
                                                     rf"(?=.*\b(sting|stings|stung|stepped on)\b)(?=.*{SEA})|\bjelly ?fish\b"),
    "insect-bites-and-stings": Topic("Take out any sting or tick, wash the skin with soap and water, put a cold cloth or wrapped ice on it, and do not scratch.",
                                     rf"(?=.*\b(bit|bites?|bitten|sting|stings|stung)\b)(?=.*{INSECT})|\b(insect|bug) bites?\b|\bstung\b|\b(itchy|swollen) bites?\b|\btick (on|in)\b", rf"{SEA}|eyes? (sting|stung)"),
    "blisters": Topic("Keep it clean, cover it with a soft plaster, and do not burst it.", r"\bblisters?\b", r"burn|scald|mouth|lip|genital|cold sore|shingles|chicken ?pox|all over"),
    "heat-exhaustion-heatstroke": Topic("Move to a cool place, take off extra clothing, drink water, and cool the skin. Call for emergency help if not better in 30 minutes.",
                                        r"\bheat ?(stroke|exhaustion)\b|\bsun ?stroke\b|\boverheat(ed|ing)\b|\b(dizzy|sick|faint|unwell|headache)\b.{0,40}\b(heat|hot sun|hot day|too long in the sun)\b", help_first=True),
    "hypothermia": Topic("This is a medical emergency: call for help. Meanwhile get them indoors, out of wet clothes and wrapped up.", r"\bhypothermia\b", help_first=True),
    "frostbite": Topic("Get medical help. Meanwhile go indoors, take off rings and wet clothing, and warm the skin gently in warm, not hot, water. Do not rub it.", r"\bfrost ?(bite|bitten|nip)\b", help_first=True),
    "chilblains": Topic("Warm the skin slowly, keep it dry and covered, and do not scratch.", r"\bchilblains?\b"),
    "eye-injuries": Topic("Rinse the eye with lots of clean water for at least 20 minutes, do not rub it, and get help for a chemical or anything that pierced it.",
                          r"\b(something|dust|sand|grit|shampoo|soap|eyelash|dirt|chemical|bleach|sawdust|chilli|pepper)\b.{0,25}\beyes?\b|\b(poked|scratched|hit|hurt|injured)\b.{0,15}\beyes?\b|\beye (injury|injuries)\b|\bblack eye\b", help_first=True),
    "knocked-out-tooth": Topic("Hold it by the white part, rinse it in milk if dirty, put it back or keep it in milk, and see a dentist at once. Never put a baby tooth back.",
                               r"\b(tooth|teeth)\b.{0,25}\b(knocked|fell|came|fallen|broke[n]?|punched)\b.{0,6}\bout\b|\b(knocked|punched|broke)\b.{0,6}\bout\b.{0,20}\b(tooth|teeth)\b"),
    "fainting": Topic("Check they are breathing, lay them on their back and raise their legs. Call for emergency help if they do not wake within a minute.", r"\bfaint(ed|ing|s)?\b|\bpass(ed|ing)? out\b", r"faint (line|smell|rash|mark)", help_first=True),
    "food-poisoning": Topic("Rest, and drink plenty of fluids in small sips. It usually passes within a week.", r"\bfood poison\w*|\b(ate|eaten|eating)\b.{0,30}\b(sick|vomit\w*|throwing up|diarr\w*)\b"),
    "diarrhoea-and-vomiting": Topic("Rest, and drink plenty of fluids in small sips. It usually stops in a few days.",
                                    r"\bdiarr?h?o?ea\b|\b(the )?runs\b|\bvomit(ing|ed)?\b|\bthrow(ing|n)? up\b|\bthrew up\b|\b(stomach|tummy) (bug|flu)\b|\bbeing sick\b|\bloose stools?\b", r"pregnan|chemo|blood|antibiotic|he runs|she runs|runs in"),
    "dehydration": Topic("Drink fluids, starting with small sips, and avoid caffeine and alcohol.", r"\bdehydrat\w*\b"),
    "fever-in-children": Topic("Give plenty to drink, do not over- or underdress them, and check on them often, also at night. Check the warning signs.", rf"(?=.*\b(fever\w*|high temperature|temperature of|running a temperature|burning up)\b)(?=.*{CHILD})", r"\b(hay|yellow|scarlet|dengue|valley|glandular) fever"),
    "fever-in-adults": Topic("Rest, drink plenty of fluids, and stay at home until the temperature is down.", r"\b(fever\w*|high temperature|running a temperature)\b", rf"{CHILD}|\b(hay|yellow|scarlet|dengue|valley|glandular|q|lassa|typhoid|rheumatic) fever|travel|chemo|stiff neck|rash|pregnan"),
    "sore-throat": Topic("Drink plenty, eat cool or soft foods, rest, and gargle warm salty water if you are an adult. It usually passes within a week.", r"\bsore throat\b|\bthroat (hurts|is sore|pain|is killing)\b|\bhurts to swallow\b", r"\bstrep"),
    "common-cold": Topic("Rest, drink plenty of fluids, and give it one to two weeks. Antibiotics do not help a cold.", r"\b(a|the|common|head|bad|my|this) cold\b(?! (sore|sweat|hand|feet|foot|water|pack|arm|weather))(?<!in the cold)|\b(runny|stuffy|blocked) nose\b", r"hay fever|pollen|allerg|cold sores?"),
    "cough": Topic("Rest and drink plenty of fluids. Most coughs clear up within 3 to 4 weeks.", r"\bcough(s|ing)?\b", r"whooping|blood|copd|asthma|cancer|tubercul|syrup"),
    "headaches": Topic("Drink water, rest, and do not skip meals. Check the warning signs if it is sudden, severe or new for you.", r"\bhead ?aches?\b|\bhead (hurts|is pounding|is killing)\b", r"migraine|cluster|pregnan"),
    "earache": Topic("Hold a warm flannel on the ear, put nothing inside it, and keep water out.", r"\bear ?aches?\b|\bears? (hurts?|pain|is sore)\b|\bsore ear\b"),
    "toothache": Topic("Eat soft food away from the sore tooth, rinse with salt water if you are an adult, and book a dentist if it lasts more than 2 days.", r"\btooth ?aches?\b|\b(tooth|teeth) (hurts?|pain|is killing|is sore)\b"),
    "back-pain": Topic("Stay active, use wrapped ice for pain or heat for stiffness, and do not stay in bed.", r"\bback ?(ache|pain)\b|\bback (hurts|is killing|is sore|went out|spasm)\b|\b(sore|bad|stiff|put) (my )?(lower )?back\b|\bput my back out\b", r"chest|chronic|surgery|sciatica|pregnan|went back|come back"),
    "neck-pain-and-stiff-neck": Topic("Keep it moving gently, use heat or cold packs, and sleep on a low, firm pillow.", r"\b(stiff|sore|crick in (my|the)) neck\b|\bneck (pain|hurts|is stiff|is sore|ache)\b", r"fever|temperature|headache|rash|light|accident|crash"),
    "shoulder-pain": Topic("Keep the shoulder moving gently, rest the arm on a cushion when sitting, and use heat or cold packs.", r"\bshoulder (pain|hurts|is sore|ache)\b|\b(sore|stiff|painful) shoulder\b", r"chest|jaw|rotator|dislocat|stroke"),
    "knee-pain": Topic("Keep weight off it, and put wrapped ice on it for up to 20 minutes every 2 to 3 hours.", rf"\bknees? (pain|hurts?|is sore|ache|is swollen)\b|\b(sore|swollen|painful) knees?\b|(?=.*{SWOLLEN})(?=.*\bknees?\b)", r"osteoarthritis|arthritis|replacement|surgery|exercise"),
    "leg-cramps": Topic("Stretch and massage the muscle, or stand with your weight on that leg. It usually passes quickly.", r"\b(leg|calf|foot|night|muscle) cramps?\b|\bcramps? in (my|the) (leg|calf|foot)\b|\bcharley horse\b"),
    "constipation": Topic("Drink plenty of water, eat more fruit and fibre, move more, and do not delay going.", r"\bconstipat\w*\b|\bcant poo(p)?\b", r"opioid|morphine|pregnan|baby"),
    "indigestion": Topic("Cut down on coffee, alcohol and rich food, do not eat before bed, and raise your head and shoulders in bed.", r"\bindigestion\b|\bdyspepsia\b|\bupset stomach\b"),
    "heartburn-and-acid-reflux": Topic("Eat smaller meals, avoid what sets it off, do not eat 3 to 4 hours before bed, and raise the head of the bed.", r"\bheart ?burn\b|\bacid reflux\b"),
    "hives": Topic("Ask a pharmacist about an antihistamine. Call for emergency help for any swelling of the lips, mouth or throat, or trouble breathing.", r"\bhives\b|\bnettle rash\b|\burticaria\b", r"chronic", help_first=True),
    "hay-fever": Topic("Keep pollen away: petroleum jelly around the nostrils, wraparound glasses, windows shut, and a shower after being outside.", r"\bhay ?fever\b|\bpollen\b"),
    "conjunctivitis": Topic("Clean the eyelids with boiled, cooled water, hold a cold flannel on them, and do not rub or wear contact lenses.", r"\bconjunctivitis\b|\bpink ?eye\b|\b(sticky|crusty|gunky) eyes?\b"),
    "stye": Topic("Hold a clean, warm, wet flannel on the eye for 5 to 10 minutes, 2 to 4 times a day. Do not burst it.", r"\bstyes?\b"),
    "cold-sores": Topic("Keep your hands off it, avoid salty or acidic food, and drink plenty. It usually clears within 10 days.", r"\bcold sores?\b"),
    "hiccups": Topic("Hold your breath for a short time, sip ice-cold water, or pull your knees to your chest.", r"\bhicc?ups?\b|\bhiccough"),
}
_WORDS = {k: (re.compile(t.words), re.compile(t.unless)) for k, t in TOPICS.items()}

# A description that fits two cards: the question to ask, and what each answer adds to it.
ASK: dict[tuple[str, ...], tuple[str, dict[str, str]]] = {
    ("sprains-and-strains", "oedema"): ("Did you hurt it, or did it swell by itself?", {"I twisted or knocked it": "I twisted it and it is an injury", "It swelled by itself": "It swelled by itself, I did not hurt it"}),
    ("insect-bites-and-stings", "animal-and-human-bites"): ("What bit you?", {"An insect, spider or tick": "It was an insect bite", "An animal or a person": "An animal bit me"}),
}
# Details that make it more than a first aid question: the full search and the model's emergency check take these. Read before the topic words.
NOT_SIMPLE = re.compile(r"\b(breath\w*|chest|weeks|months(?! old)|for years|every (winter|year|month)|los(t|ing) weight|pregnan\w*|numb\w*|veins?|glands?|barking|groin|tonsils?|wont heal|not healing|keeps? coming back"
                        r"|diabet\w*|heart (failure|disease|condition)|kidney\w*|liver|cancer|chemo\w*|immune|blood thinners?|warfarin|clots?|all over|lump|pus|infected|red streaks?|confused|drowsy|surgery|operation|years? and|in a band|bruised? easily"
                        r"|smell|bump on|between my|when i pull|blood in|coughing (up )?blood|vomiting blood|pins and needles|tingling|calf is|one leg|stiff lower back in the morning)\b")
# Injuries where the steps still help while an emergency call is made.
MEANWHILE = {"nosebleed", "cuts-and-grazes", "burns-and-scalds", "knocked-out-tooth", "fainting", "heat-exhaustion-heatstroke", "hypothermia", "frostbite", "broken-ankle", "broken-arm-or-wrist",
             "head-injury-and-concussion", "animal-and-human-bites", "eye-injuries", "jellyfish-and-other-sea-creature-stings"}
BY_ITSELF = re.compile(r"\b(by itself|on its own|did ?nt (hurt|injure)|did not (hurt|injure)|without (an )?injury|for no reason|both (ankles|feet|legs|my))\b")
WANTS = re.compile(r"\bwhat (should|can|do|to do|helps?|now)\b|\bhow (do|can|should|to)\b|\b(treat|ease|relieve|soothe|stop|help|first aid|remed(y|ies)|fix|get rid of|look after|care for)\b")
ABOUT_ME = re.compile(r"\b(i|im|ive|my|me|hes|shes|he|she|his|her|our|we|someone)\b")
STUDYING = re.compile(r"\b(evidence|stud(y|ies)|trials?|research|systematic|meta.?analys\w+|effective\w*|compared?|versus|vs|guidelines?|mechanism|incidence|prevalence|risk factors?|side effects?|interactions?|dos(e|es|age)|vaccin\w+"
                      r"|difference between|what (is|are)|what causes|why (do|does|is|are)|define|definition)\b")


def match(question: str, emergency: bool = False) -> list[str]:
    """The cards for this message, best first: none when it asks about research or a medicine, is not about a first aid topic, or holds a detail that
    needs more than first aid. `emergency`: only the injuries whose steps help while the call is made."""
    t = re.sub(r"[^\w\s.-]", " ", normalise(question))
    if emergency:
        return [k for k, (words, unless) in _WORDS.items() if k in MEANWHILE and words.search(t) and not unless.search(t)][:1]
    if NOT_SIMPLE.search(t):
        return []
    if STUDYING.search(t) or not (WANTS.search(t) or ABOUT_ME.search(t) or len(t.split()) <= 6):
        return []
    found = [k for k, (words, unless) in _WORDS.items() if words.search(t) and not unless.search(t)]
    if re.search(r"\b(bit|bites?|bitten)\b", t) and not found and re.search(r"\b(a|the|this|got|been) (bite|bitten)\b|\b(something|it) bit\b|^bites?\b", t) and not re.search(r"\bsnake|\ba bit\b", t):
        return ["insect-bites-and-stings", "animal-and-human-bites"]
    alone, hurt = [max((m.end() for m in re.finditer(p, t)), default=-1) for p in (BY_ITSELF, HURT)]
    by_itself = alone >= 0 and alone >= hurt - 12                 # "I did not hurt it" names both; a later correction wins
    if "oedema" in found and not by_itself:
        if re.search(HURT, t) or any(k.startswith(("broken", "sprains")) for k in found):
            found.remove("oedema")
        elif not re.search(r"\bo?edema\b", t):
            found = ["sprains-and-strains", "oedema"]
    if "oedema" in found and by_itself:
        found = ["oedema"]
    for strong, weak in (("broken-ankle", "sprains-and-strains"), ("broken-arm-or-wrist", "sprains-and-strains"), ("broken-toe", "sprains-and-strains"), ("sprains-and-strains", "knee-pain"),
                         ("food-poisoning", "diarrhoea-and-vomiting"), ("head-injury-and-concussion", "headaches"), ("heat-exhaustion-heatstroke", "headaches"), ("common-cold", "cough"),
                         ("common-cold", "sore-throat"), ("sunburn", "burns-and-scalds"), ("sunburn", "blisters"), ("head-injury-and-concussion", "fainting"), ("heat-exhaustion-heatstroke", "fainting")):
        if strong in found and weak in found:
            found.remove(weak)
    return found[:2]


def long(question: str) -> bool:
    """More than a plain request: the emergency check reads it before a card is shown."""
    return len(question.split()) > 14


@lru_cache(maxsize=1)
def cards() -> dict[str, dict]:
    return json.loads(DATA.read_text(encoding="utf-8"))["cards"]


def asked(found: list[str]) -> tuple[str, dict[str, str]] | None:
    return ASK.get(tuple(found))


def copied(c: dict) -> str:
    d = date.fromisoformat(c["copied"])
    return f"{d.day} {d:%B %Y}"


WHEN = {"sprains-and-strains": "If it was hurt", "oedema": "If it swelled by itself", "insect-bites-and-stings": "If it was an insect, spider or tick", "animal-and-human-bites": "If it was an animal or a person"}
UK = ("999, 111, A&E and GP are UK services. Elsewhere, call your own emergency number, an urgent care line or a doctor. "
      "Paracetamol is called acetaminophen in the US and Canada.")


def _rows(rows: list) -> str:
    out, inside = [], False
    for tag, x in rows:
        if (tag == "li") != inside:
            out.append("<ul>" if tag == "li" else "</ul>")
            inside = not inside
        out.append(f"<li>{html.escape(x)}</li>" if tag == "li" else f"<p>{html.escape(x)}</p>")
    return "".join(out) + ("</ul>" if inside else "")


def _listed(head: str, rows: list) -> list:
    """The do and don't lists arrive as paragraphs on some pages; they are shown as the lists they are."""
    return [["li", x] for _, x in rows] if re.fullmatch(r"Do|Don.t", head) and all(len(x) < 320 for _, x in rows) else rows


def page(found: list[str]) -> str:
    """The cards as HTML: what to do, then when to get help, in the source's words."""
    out = []
    for k in found:
        c, t = cards()[k], TOPICS[k]
        steps = "".join(f'<h4>{html.escape(h)}</h4>{_rows(_listed(h, r))}' for h, r in c["steps"])
        urgent = "".join(f'<div class="now"><h4>{html.escape(h)}</h4>{_rows(r)}</div>' for h, r in c["emergency"]) + "".join(f'<div class="soon"><h4>{html.escape(h)}</h4>{_rows(r)}</div>' for h, r in c["urgent"])
        later = "".join(f'<div class="later"><h4>{html.escape(h)}</h4>{_rows(r)}</div>' for h, r in c["gp"])
        title = f"{WHEN[k]}: {c['title']}" if len(found) > 1 and asked(found) else c["title"]
        lead = f'<p class="lead">{html.escape(t.lead)}</p>' if k != found[0] else ""      # the first one is already at the top
        out.append(f'<section class="care"><h3>{html.escape(title)}</h3>{lead}{(urgent + steps if t.help_first else steps + urgent) + later}'
                   f'<p class="from"><a href="{html.escape(c["url"])}" target="_blank" rel="noopener">Information from the NHS website</a> as at {copied(c)}. Last reviewed there: {html.escape(c["reviewed"])}.</p></section>')
    return f'<div class="leaflet">{"".join(out)}</div>'


def text(found: list[str]) -> str:
    """The same as plain text, for copying, saving and reading aloud."""
    out = []
    for k in found:
        c, t = cards()[k], TOPICS[k]
        parts = [c["emergency"] + c["urgent"], c["steps"]] if t.help_first else [c["steps"], c["emergency"] + c["urgent"]]
        out += [c["title"], t.lead, ""]
        for head, rows in [*parts[0], *parts[1], *c["gp"]]:
            out += [head] + [("- " if tag == "li" else "") + x for tag, x in _listed(head, rows)] + [""]
        out += [f"Information from the NHS website as at {copied(c)}: {c['url']}", ""]
    return "\n".join([*out, f"Information from the NHS website is licensed under the Open Government Licence v3.0: {OGL}", UK])


def passages() -> list[dict]:
    """The cards as corpus passages, so the search and the models can use them too."""
    out = []
    for k, c in cards().items():
        base = {"source": "NHS website", "licence": "ogl-uk-3.0", "ref": f"NHS {k}", "url": c["url"], "title": c["title"], "grade": "selfcare", "date": c["copied"], "aka": k.replace("-", " "),
                "cite": f"Information from the NHS website as at {copied(c)}"}
        for section, parts in (("What to do", c["steps"]), ("When to get help", c["emergency"] + c["urgent"] + c["gp"])):
            body = "\n".join(line for head, rows in parts for line in [f"{head}:" if not head.endswith(":") else head, *(x for _, x in rows)])
            out.append({**base, "section": section, "text": (c["about"] + "\n" if section == "What to do" else "") + body})
    return out
