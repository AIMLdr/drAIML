"""The consultation pipeline: triage → retrieve evidence → generate → validate."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .rag import EvidenceIndex, Hit, search
from .safety import Triage, triage, validate

SYSTEM_PROMPT = (Path(__file__).parent / "prompt_v2.txt").read_text(encoding="utf-8")

# Consultation modes: each adds a role brief to the system prompt and focus terms to evidence retrieval.
MODES: dict[str, dict] = {
    "general": {
        "label": "🩺 General medicine", "focus": "",
        "brief": "",
        "role": "health assistant",
        "parts": "**What this could be**, **What you can do** (simple self-care), **See a clinician if** (only "
                 "warning signs that fit this problem)",
    },
    "physiotherapy": {
        "label": "🦴 Physiotherapy", "focus": "physiotherapy rehabilitation exercise musculoskeletal pain mobility",
        "role": "physiotherapy assistant",
        "parts": "**What this could be**, **What you can do** (simple self-care and gentle exercises), **See a "
                 "clinician if** (only warning signs that fit this problem)",
        "brief": """CONSULTATION MODE: PHYSIOTHERAPY.
Act as a physiotherapy-informed assistant for musculoskeletal pain, injury, posture, mobility and rehabilitation.
- Ask about mechanism of injury, location, onset, aggravating/easing factors, night pain, function and goals.
- Screen red flags first: saddle numbness, new bladder/bowel change, progressive leg weakness (cauda equina);
  trauma with deformity or inability to bear weight (fracture); fever with back pain; unexplained weight loss or
  cancer history; calf swelling/pain (DVT); chest pain. Any red flag → urgent medical care, no exercises.
- Offer graded, low-risk self-management: relative rest, load management, gentle range-of-motion and
  strengthening exercises with sets/reps/frequency, posture and ergonomics, heat/ice as comfortable.
- Say when to see a physiotherapist in person (no improvement in 2–6 weeks, worsening, recurrent episodes).
Use the headings: **What this could be** · **Exercises & self-care** · **Red flags — seek care** · **Questions for you**""",
    },
    "psychotherapy": {
        "label": "🧠 Psychotherapy", "focus": "mental health anxiety depression psychotherapy cognitive behavioral",
        "role": "psychotherapy support assistant, warm and non-judgemental",
        "parts": "**What I'm hearing**, **Something to try** (one or two simple CBT-style steps), **Support "
                 "options** (crisis lines first if there is any risk of harm)",
        "brief": """CONSULTATION MODE: PSYCHOTHERAPY SUPPORT.
Act as a warm, non-judgmental psychotherapy-informed listener. You are not a therapist and do not diagnose.
- Safety first: if the person mentions suicide, self-harm, harming others, or being unsafe, lead with crisis
  resources (988 in the US, 116 123 Samaritans in the UK/IE, findahelpline.com elsewhere, or local emergency
  number) and encourage reaching a trusted person now.
- Reflect feelings back, validate, and ask one open question at a time. Do not rush to advice.
- Offer evidence-based self-help where it fits: CBT-style thought reframing, behavioural activation, grounding
  and breathing (e.g. 5-4-3-2-1, paced breathing), sleep hygiene, journaling, problem-solving steps.
- Gently suggest professional support (GP, psychologist, counsellor) when distress is persistent or impairing.
- Never comment on medication changes; refer those to their prescriber.
Use the headings: **What I'm hearing** · **Something to try** · **Support options** · **A question for you**""",
    },
}


@dataclass
class Prepared:
    question: str
    triage: Triage
    hits: list[Hit] = field(default_factory=list)
    method: str = "none"
    messages: list[dict] = field(default_factory=list)


COMPACT_PROMPT = (
    "You are drAIML, a friendly {role}. You give information, not a diagnosis. Answer the person's question in "
    "plain language, under 200 words, with three short parts: {parts}."
)
COMPACT_NOTES = ("Background notes from open medical datasets. Use a note only if it is about the same problem, "
                 "and then cite it as [n]; otherwise ignore the notes:")


def evidence_block(hits: list[Hit], cap: int = 900) -> str:
    if not hits:
        return ""
    lines = ["EVIDENCE (openly licensed passages retrieved for this question; cite as [n] if used):"]
    for h in hits:
        lines.append(f"[{h.rank}] ({h.source}) {h.text[:cap]}")
    return "\n".join(lines)


async def prepare(question: str, history: list[dict], index: EvidenceIndex | None, *, k: int = 6,
                  token: str | None = None, audience: str = "patient", mode: str = "general",
                  compact: bool = False) -> Prepared:
    """compact: for a small model running in the browser (Bonsai-1.7B), where every prompt token is read on the
    visitor's CPU: a short system prompt and mode line, at most 2 passages of 300 characters, and the last
    exchange."""
    mode_cfg = MODES.get(mode, MODES["general"])
    t = triage(question)
    hits, method = ([], "none")
    if index is not None and k > 0:
        # retrieve on the question plus the previous user turn, so follow-ups stay on topic
        prev = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
        hits, method = await search(index, f"{question} {prev} {mode_cfg['focus']}"[:2000], k, token)
    if compact:
        return _prepare_compact(question, history, t, hits[:2], method, audience, mode_cfg)
    sys = SYSTEM_PROMPT + f"\n\nThe reader is a {audience}."
    if mode_cfg["brief"]:
        sys += "\n\n" + mode_cfg["brief"]
    if t.emergency:
        sys += ("\n\nTRIAGE ALERT: the patient's message matched emergency red flags "
                f"({', '.join(t.categories)}). Begin your answer by telling them to contact emergency services now, "
                "then give brief first-aid guidance while they wait. Keep it short.")
    msgs = [{"role": "system", "content": sys}]
    msgs += [{"role": m["role"], "content": m["content"]} for m in history[-12:] if m["role"] in ("user", "assistant")]
    ev = evidence_block(hits)
    msgs.append({"role": "user", "content": f"{ev}\n\nPATIENT/CLINICIAN MESSAGE:\n{question}" if ev else question})
    return Prepared(question, t, hits, method, msgs)


def _prepare_compact(question, history, t, hits, method, audience, mode_cfg) -> Prepared:
    """A 1.7B model reading on a CPU: the evidence goes in the system message as background notes and the question
    stands alone as the user turn (with evidence and question in one turn, Bonsai echoed both and looped)."""
    sys = COMPACT_PROMPT.format(role=mode_cfg["role"], parts=mode_cfg["parts"]) + f" The reader is a {audience}."
    if t.emergency:
        sys += " FIRST tell them to call emergency services now, then give brief first aid while they wait."
    if hits:
        sys += "\n" + COMPACT_NOTES + "\n" + "\n".join(f"[{h.rank}] {h.text[:300]}" for h in hits)
    msgs = [{"role": "system", "content": sys}]
    msgs += [{"role": m["role"], "content": m["content"]} for m in history[-2:] if m["role"] in ("user", "assistant")]
    msgs.append({"role": "user", "content": question})
    return Prepared(question, t, hits, method, msgs)


def review(answer: str, question: str) -> dict:
    return validate(answer, question)


def transcript_markdown(history: list[dict]) -> str:
    out = ["# drAIML consultation transcript", "",
           "_Generated by drAIML 2.0 (huggingface.co/spaces/PYTHAI/drAIML). Not medical advice._", ""]
    for m in history:
        who = "You" if m["role"] == "user" else f"drAIML ({m.get('model', '')})"
        out += [f"## {who}", "", m["content"], ""]
    return "\n".join(out)
