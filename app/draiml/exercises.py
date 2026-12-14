"""The physiotherapy skill: whole exercises, in the source's own steps, beside the answer. No model chooses or writes them.

A sentence quoted out of an exercise is of little use, so the steps are shown complete, with the source's own caution. Which ones is decided here,
by part of the body and by fixed rules:
- a warning sign, an operation, a pregnancy or a fresh injury in the question: no exercises.
- pain, an injury or a condition: only the gentle NHS ones, and the page says they were not chosen for it.
- otherwise: gentle ones first, or for sport and training the harder ones first.
tests/test_exercises.py checks that the corpus holds every exercise named here.
"""
from __future__ import annotations

import html
import re

from .rag import EvidenceIndex

WANTED = re.compile(r"exercis|stretch|strengthen|warm(ing)?[ -]?up|cool(ing)?[ -]?down|\brehab|physio|mobili[sz]|flexib|\bbalance|work[ -]?out|routine|training|\bdrills?\b", re.I)
NEVER = re.compile(r"numb|tingl|weakness|bladder|bowel|incontinen|fever|deform|fractur|broke|dislocat|surg|operation|operated|replacement|reconstruct|post-?op|pregnan|postpartum|post-?natal|after (giving )?birth|chest pain|"
                   r"faint|dizz|stroke|heart|cancer|swell|swoll|bruis|popp?ed|(can.?t|cannot|unable to|can not) (walk|stand|bear|move|put)|\b(just|today|yesterday|this morning|last night)\b|concuss|head injury|blood clot|osteopor", re.I)
HURT = re.compile(r"pain|\bsore|hurt|ach(e|es|ing)\b|injur|sprain|strain|\btears?\b|torn|arthrit|\w+itis\b|opathy|syndrome|stiff|sciatica|disc\b|impinge|frozen|rotator|tendon|ligament|meniscus|spur|splint|\w+'s (knee|elbow|shoulder)", re.I)
SPORT = re.compile(r"sport|athlet|\bgym\b|runn(er|ing)|\brun\b|football|soccer|rugby|tennis(?! elbow)|basketball|swimm|cycl|lifting|weights|training|\bfit(ter|ness)?\b|power|explosive|soldier", re.I)

# part of the body or aim: what a question calls it, gentle NHS exercises, and harder ones (NHS for runners, then the US Army manual)
AREAS: dict[str, tuple[str, list[str], list[str]]] = {
    "warm-up": (r"warm(ing)?[ -]?up", ["March on the spot", "Heel digs", "Knee lifts", "Shoulder rolls", "Knee bends"], ["Bend and reach", "Rear lunge", "Windmill"]),
    "cool-down": (r"cool(ing)?[ -]?down|after (a )?(work ?out|run|exercis|sport|training)", ["Buttock stretch", "Hamstring stretch", "Inner thigh stretch", "Calf stretch", "Thigh stretch"], ["Overhead arm pull", "Thigh stretch"]),
    "balance": (r"\bbalanc|\bfalls?\b|falling", ["Sideways walking", "Heel-to-toe walk", "One-leg stand", "Step-up"], []),
    "sitting": (r"sitting|seated|\bchair|\bdesk", ["Chest stretch", "Upper-body twist", "Hip marching", "Ankle stretch"], []),
    "ankle and calf": (r"ankle|calf|calves|achilles|\bshins?\b|\bfoot\b|\bfeet\b|\bheels?\b|plantar", ["Calf stretch", "Ankle stretch", "Calf raises"], ["Heel raise", "Incline calf raise"]),
    "back of the thigh": (r"hamstring|back of (the|my) (leg|thigh)", ["Hamstring stretch", "Leg extension"], ["Single-leg deadlift", "Suspension hamstring curl"]),
    "knee and thigh": (r"\bknees?\b|thigh|quad|\bACL\b|patell|menisc|\blegs?\b", ["Sit-to-stand", "Mini-squats", "Thigh stretch"], ["Wall squats", "Thigh contraction", "Lunges"]),
    "hip": (r"\bhips?\b|groin|glute|buttock|adductor", ["Hip marching", "Sideways leg lift", "Buttock stretch", "Inner thigh stretch"], ["Lateral leg raise", "Medial leg raise", "Back bridge"]),
    "neck": (r"\bneck|whiplash", ["Neck rotation", "Neck stretch"], []),
    "back and core": (r"\bback\b|spine|\bcore\b|abdom|\babs\b|posture|trunk|sciatica|lumbar", ["Upper-body twist", "Sideways bend", "Chest stretch"], ["Back bridge", "Side bridge", "Quadraplex"]),
    "shoulder": (r"shoulder|rotator|\bchest\b", ["Shoulder rolls", "Chest stretch", "Wall press-up"], ["I raise", "T raise", "Y raise", "W raise"]),
    "arm": (r"elbow|wrist|\bhands?\b|\barms?\b|biceps|triceps|grip", ["Biceps curls", "Wall press-up"], ["Triceps extension", "Biceps curl"]),
    "strength": (r"strength|strong|muscle|resistance", ["Sit-to-stand", "Wall press-up", "Calf raises"], ["Push-up", "Forward lunge", "Side bridge"]),
}
# The NHS's own words, from the safety information beside its exercise videos: https://www.nhs.uk/live-well/exercise/exercises-sciatica-problems/
STOP = "Stop the exercise immediately if you feel any pain or become unwell."
MOST = 4
AIMS = ("warm-up", "cool-down", "balance", "sitting", "strength")


def library(index: EvidenceIndex) -> dict[tuple[str, bool], dict]:
    """The corpus's exercises by name; True marks the NHS pages anyone can follow. The stretch routine's versions come after the gentler ones."""
    if not hasattr(index, "_exercises"):
        found: dict = {}
        for i, p in enumerate(index.passages):
            if p[5] != "exercise":
                continue
            r = index.record(i)
            nhs = r["source"] == "NHS website"
            name = r["aka"].split(";")[0] if nhs else r["title"]
            key = (name.lower(), nhs and "for-runners" not in r["url"])
            if key in found and found[key]["ref"] == r["ref"]:
                found[key]["text"] += "\n" + r["text"]       # a long one is stored in parts
            else:
                found.setdefault(key, {"name": name, **{k: r[k] for k in ("text", "url", "ref", "cite", "source", "section")}})
        index._exercises = found
    return index._exercises


def match(question: str, index: EvidenceIndex | None, physio: bool = False) -> dict | None:
    """The exercises to show beside an answer, or None. physio: the person chose that kind of question, so naming a part of the body is enough."""
    if index is None or NEVER.search(question) or not (physio or WANTED.search(question)):
        return None
    areas = [k for k, (words, *_) in AREAS.items() if re.search(words, question, re.I)]
    if not areas or not (WANTED.search(question) or HURT.search(question)):
        return None
    if len(areas) > 1 and "strength" in areas:
        areas.remove("strength")
    hurt, sport, held = bool(HURT.search(question)), bool(SPORT.search(question)), library(index)
    picked = []
    for a in areas[:2]:
        _, gentle, hard = AREAS[a]
        easy = [held.get((n.lower(), True)) for n in gentle]
        more = [] if hurt else [held.get((n.lower(), False)) for n in hard]
        picked += [x for x in ((more + easy) if sport and a not in ("warm-up", "cool-down") else (easy[:3] + more[:2])) if x][:MOST if len(areas) == 1 else 2]
    moves = list({m["ref"] + m["name"]: m for m in picked}.values())
    return {"areas": areas[:2], "hurt": hurt, "moves": moves} if moves else None


def lead(found: dict) -> str:
    aims = [a for a in found["areas"] if a in AIMS]
    parts = [a for a in found["areas"] if a not in AIMS]
    what = " ".join([" and ".join(aims), "exercises"]).strip() + (f" for the {' and the '.join(parts)}" if parts else "")
    if found["hurt"]:
        return (f"General gentle {what}. They were not chosen for your injury or condition: ask a physiotherapist or a GP which ones suit you before you start.")
    return f"General {what}, for people who are well. If you have an injury or a health condition, ask a physiotherapist or a GP first."


def _steps(m: dict) -> list[str]:
    lines = m["text"].split("\n")
    return lines[1:] if lines[0].rstrip(":").lower().startswith(m["name"].lower()) and lines[0].endswith(":") else lines


def _head(m: dict) -> str:
    first = m["text"].split("\n")[0]
    return first.rstrip(":") if first.endswith(":") and len(first) < 90 and first.lower().startswith(m["name"].lower()) else m["name"]


LETTER = ' style="list-style:none"'      # the source numbers these steps itself


def page(found: dict) -> str:
    out = []
    for m in found["moves"]:
        army = "" if m["source"] == "NHS website" else '<p class="lead">Harder: written for fit soldiers in training.</p>'
        out.append(f'<section class="care"><h4>{html.escape(_head(m))}</h4>{army}<ul>' + "".join(f"<li{LETTER if re.match('[A-Z][.] ', x) else ''}>{html.escape(x)}</li>" for x in _steps(m))
                   + f'</ul><p class="from"><a href="{html.escape(m["url"])}" target="_blank" rel="noopener">{html.escape(m["cite"])}</a></p></section>')
    return f'<div class="leaflet">{"".join(out)}</div>'


def text(found: dict) -> str:
    """The same as plain text, for copying and saving."""
    out = ["Exercises", lead(found), STOP, ""]
    for m in found["moves"]:
        out += [_head(m), *(f"- {x}" for x in _steps(m)), f"{m['cite']}: {m['url']}", ""]
    return "\n".join(out)
