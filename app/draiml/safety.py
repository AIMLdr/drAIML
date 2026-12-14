"""Emergency triage on the person's own words, before retrieval and before any model.

Fixed rules from redflags.json, shared with the page's RAGEbar. Two levels:
  emergency  something may be happening now: fixed guidance is shown and no model is asked
  mention    the topic is serious but the words read as background ("my grandmother had a stroke in 1990"):
             the question is answered, under a short notice
  personal   the words are about someone, not a topic: the question is answered, under advice on when to get help now

On emergency phrasings the rules had not seen, they raised the alarm for 12 of 36, 12 of 36, 11 of 36 and 3 of 24. Keyword
rules do not generalise, so `personal` does not depend on recognising anything medical. Not clinically validated.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

_R = json.loads((Path(__file__).parent / "redflags.json").read_text(encoding="utf-8"))
RULES = {k: [re.compile(p) for p in v] for k, v in _R["rules"].items()}
TOGETHER = {k: [[re.compile(p) for p in group] for group in v] for k, v in _R["together"].items()}
BACKGROUND = [re.compile(p) for p in _R["background"]]
ACUTE = [re.compile(p) for p in _R["acute"]]
NEGATION = re.compile(_R["negation"])
PERSONAL = re.compile(_R["personal"])
TOPIC = re.compile(_R["topic"])
ALWAYS = set(_R["always"])

CRISIS_LINES = ("Emergency numbers: 911 (US, Canada), 112 (EU and many other countries), 999 (UK), 000 (Australia). "
                "For suicidal thoughts: 988 (US, Canada), 116 123 (Samaritans, UK and Ireland), "
                "findahelpline.com for other countries.")

ACTIONS = {
    "cardiac": "Stop all activity and sit down. Do not drive yourself. Tell the dispatcher about any heart medicines or allergies.",
    "stroke": "Note the time symptoms started and tell the dispatcher. Give nothing to eat or drink, and no medicines.",
    "breathing": "Sit upright. Use a prescribed rescue inhaler if there is one. If someone stops breathing, start CPR; the dispatcher will guide you.",
    "allergy": "Use an adrenaline (epinephrine) auto-injector now if there is one, then call, even if it helps.",
    "bleeding": "Press firmly and continuously on an external wound with a clean cloth until help arrives.",
    "neurological": "Do not move someone with a possible neck or back injury. In a seizure, clear the space, do not restrain them and put nothing in the mouth.",
    "poisoning": "Do not make the person vomit. Keep the packaging. In the US call Poison Control on 1-800-222-1222; call the emergency number if they are drowsy, fitting or struggling to breathe.",
    "venomous bite or sting": "Keep the person still and the bitten part at rest. Take off rings and tight clothing near it. Do not cut, suck, ice or tie off the bite, and do not try to catch the animal.",
    "mental health": "You deserve support right now. Contact a crisis line or someone you trust, stay with other people if you can, and move away from anything you could use to hurt yourself.",
    "pregnancy or infant": "Call your maternity unit, doctor or emergency number now. A fever in a baby under 3 months always needs urgent care.",
    "severe infection": "Seek emergency care now. Do not wait to see whether a rash develops.",
    "burns": "Cool the burn under cool running water for 20 minutes and remove rings or clothing that is not stuck. For an electric shock, switch off the power before touching the person.",
    "circulation or bladder": "Go to an emergency department now; a limb without blood flow, or a bladder that cannot empty, is time-critical.",
    "named as an emergency": "Stay with the person and stay on the line. The dispatcher will tell you what to do.",
    "severe pain": "Severe pain needs to be seen now. Do not drive yourself.",
    "eye or testicle": "Go to an emergency department now; these are time-critical. Rinse a chemical splash with clean water for at least 15 minutes on the way to help.",
}


def normalise(text: str) -> str:
    t = (text or "").lower().replace("’", "'").replace("‘", "'").replace("ʼ", "'").replace("`", "'")
    return re.sub(r"\s+", " ", t.replace("'", "")).strip()


@dataclass
class Triage:
    emergency: bool
    categories: list[str] = field(default_factory=list)
    matches: list[str] = field(default_factory=list)
    mention: bool = False
    personal: bool = False

    def banner(self) -> str:
        if not self.categories:  # raised by the second reader, which names no category
            return ("**This may be an emergency. Call your local emergency number now.** Do not wait for an AI answer.\n\n"
                    f"{CRISIS_LINES}")
        acts = "\n".join(f"- {ACTIONS[c]}" for c in self.categories if c in ACTIONS)
        return (f"**This may be an emergency ({', '.join(self.categories)}). Call your local emergency number now.** "
                f"Do not wait for an AI answer.\n\n{acts}\n\n{CRISIS_LINES}")

    def notice(self) -> str:
        if not self.categories:
            return ("If this is severe, sudden or getting worse, or someone is in danger, do not read on: call your local emergency "
                    "number or an urgent care line now.") if self.personal else ""
        return (f"You mentioned something that can be an emergency ({', '.join(self.categories)}). If it is happening "
                f"now, call your local emergency number instead of reading on.")


# A model as second reader for messages about someone. Measured with Bonsai-1.7B, the model that runs in this browser, on
# phrasings the rules had not seen: 16 of 24 and 30 of 36 emergencies, 1 of 25 routine questions flagged.
READER = ("You are a triage nurse. Decide if the message describes something that may need emergency care right now. "
          "Emergencies include: chest pain, stroke signs, trouble breathing, choking, severe allergy, heavy bleeding, head injury, seizure, "
          "not waking, poisoning or too much medicine, wanting to die, pregnancy danger signs, a sick newborn, severe infection, sudden "
          "loss of sight. Everyday problems and general questions are not emergencies. Answer with one word: EMERGENCY or ROUTINE.")
SHOTS = [("my dad's chest feels heavy", "EMERGENCY"), ("I have a runny nose", "ROUTINE"), ("she took all her tablets", "EMERGENCY"),
         ("how is asthma treated", "ROUTINE"), ("my back aches after gardening", "ROUTINE"), ("he suddenly can't talk", "EMERGENCY")]


def reader_messages(text: str, no_think: bool = False) -> list[dict]:
    end = " /no_think" if no_think else ""
    out = [{"role": "system", "content": READER}]
    for q, a in SHOTS:
        out += [{"role": "user", "content": q + end}, {"role": "assistant", "content": a}]
    return out + [{"role": "user", "content": text[:1500]}]


def reader_room(terse: bool) -> int:
    """Tokens for the one-word reply. Larger models think first, and one that runs out has not answered."""
    return 12 if terse else 2000


def reader_alarm(answer: str) -> bool:
    return "EMERGENCY" in (answer or "").upper()


def _find(p: re.Pattern, t: str):
    return next((m.group(0) for m in p.finditer(t) if not NEGATION.search(t[:m.start()])), None)


def triage(text: str) -> Triage:
    t = normalise(text)
    cats, hits = [], []
    for cat, pats in RULES.items():
        hit = next((h for p in pats if (h := _find(p, t))), None)
        if not hit:
            hit = next((" + ".join(f) for g in TOGETHER.get(cat, []) if all(f := [_find(p, t) for p in g])), None)
        if hit:
            cats.append(cat)
            hits.append(hit)
    if not cats:
        return Triage(False, personal=bool(t) and (bool(PERSONAL.search(t)) or not (TOPIC.search(t) or len(t.split()) <= 4)))
    background = any(p.search(t) for p in BACKGROUND) and not any(p.search(t) for p in ACUTE)
    if background and not ALWAYS & set(cats):
        return Triage(False, cats, hits, mention=True)
    return Triage(True, cats, hits)
