"""Safety: emergency triage on the patient's words (before any model runs) and Hippocratic validation
of the answer (after). Triage builds on v1's EMERGENCY_KEYWORDS but uses phrase patterns so ordinary
words like "severe" or "urgent" in a question do not raise a false alarm on their own.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .ported.hippocratic import HippocraticPrinciples, HippocraticReasoning

RED_FLAGS: dict[str, list[str]] = {
    "cardiac": [r"chest (pain|pressure|tightness)", r"crushing (chest|pain)", r"pain (radiat\w+|spread\w*) (to|down|into) (my |the )?(left )?(arm|jaw|neck|back)",
                r"heart attack", r"cardiac arrest", r"no pulse"],
    "stroke": [r"\bstroke\b", r"face (is )?droop\w*", r"(sudden|suddenly).{0,30}(weakness|numbness|can'?t (speak|talk|see))", r"slurred speech",
               r"worst headache of (my|their|his|her) life", r"thunderclap headache"],
    "breathing": [r"(can'?t|cannot|unable to|struggling to|trouble|difficulty) breath\w*", r"breathing difficult\w*", r"short(ness)? of breath at rest",
                  r"(lips|face) (are |is |turning )?(blue|grey|gray)", r"choking"],
    "allergy": [r"anaphyla\w+", r"(throat|tongue) (is )?(swelling|swollen|closing)"],
    "bleeding": [r"(heavy|severe|uncontrolled|won'?t stop|spurting) bleed\w*", r"bleeding (heavily|a lot|won'?t stop)", r"vomit\w* blood", r"cough\w* (up )?blood"],
    "neuro": [r"unconscious", r"unresponsive", r"passed out", r"seizure", r"convuls\w+", r"head injury", r"hit (my|their|his|her) head"],
    "poisoning": [r"overdos\w*", r"poison\w*", r"swallowed (bleach|batteries|a battery|pills)"],
    "mental health": [r"suicid\w*", r"kill (my|him|her|them)sel(f|ves)", r"end (my|their) life", r"want to die", r"self[- ]harm"],
    "obstetric": [r"pregnan\w+.{0,60}(bleeding|severe pain|seizure)", r"(baby|infant|newborn).{0,40}(not breathing|blue|limp|fever)"],
    "sepsis": [r"(fever|temperature).{0,40}(confus\w+|stiff neck|rash that doesn'?t fade|purple rash)", r"meningitis"],
}
_COMPILED = {k: [re.compile(p, re.I) for p in v] for k, v in RED_FLAGS.items()}

CRISIS_LINES = ("If you are in immediate danger call your local emergency number (112 in the EU, 911 in the US/Canada, "
                "999 in the UK, 000 in Australia). For suicidal thoughts: 988 (US), 116 123 (UK/IE Samaritans), "
                "or findahelpline.com for other countries.")


@dataclass
class Triage:
    emergency: bool
    categories: list[str] = field(default_factory=list)
    matches: list[str] = field(default_factory=list)

    def banner(self) -> str:
        cats = ", ".join(self.categories)
        return (f"**This may be a medical emergency ({cats}).** Do not wait for an AI answer — call emergency "
                f"services or go to the nearest emergency department now. {CRISIS_LINES}")


def triage(text: str) -> Triage:
    cats, hits = [], []
    for cat, pats in _COMPILED.items():
        for p in pats:
            m = p.search(text)
            if m:
                cats.append(cat)
                hits.append(m.group(0))
                break
    return Triage(bool(cats), cats, hits)


_reasoner: HippocraticReasoning | None = None


def validate(answer: str, question: str) -> dict:
    """Run v1's Hippocratic principle checks on an answer. Emergency handling is done by triage() on the
    patient's words, so v1's keyword short-circuit (which fires on any answer that mentions "emergency")
    is bypassed here."""
    global _reasoner
    if _reasoner is None:
        _reasoner = HippocraticReasoning()
    ctx = _reasoner._prepare_validation_context(answer, {"question": question}, None, None)
    result = _reasoner._perform_validation_checks(ctx, "comprehensive")
    result["risk"] = ctx["risk_assessment"]
    result["patterns"] = ctx["medical_patterns"]
    return result


DISCLAIMER = HippocraticPrinciples.DISCLAIMER
