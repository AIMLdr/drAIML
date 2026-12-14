"""Hygiene and safe water in the corpus, and clean hands in the tests themselves."""
import re
import sys
from pathlib import Path

import pytest

from draiml import rag

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sanitation  # noqa: E402


@pytest.fixture(scope="module")
def index():
    return rag.load_local(ROOT / "corpus")


@pytest.mark.parametrize("question,source", [("How do I make water safe to drink in an emergency?", "US EPA"), ("How do I disinfect drinking water with bleach?", "US EPA"),
                                             ("How long should I wash my hands in the field?", "US Army field hygiene manual"), ("How do latrines prevent disease?", "US Army field hygiene manual")])
def test_everyday_sanitation_is_covered(index, question, source):
    hits, _ = rag.search(index, question, 6)
    assert rag.coverage(index, question, hits).ok and source in [h.source for h in hits[:3]]


def test_the_count_published_for_the_ten_questions(index):
    asked = ["How do I sterilise instruments without an autoclave?", "How do I make water safe to drink in an emergency?", "How long should I wash my hands?", "How do I dig a safe latrine?",
             "How do I set up a sterile field?", "How do I disinfect a surface contaminated with blood?", "How should medical waste be disposed of?", "How do I prevent cholera in a camp?",
             "What is the difference between cleaning, disinfection and sterilisation?", "How do I clean a wound without sterile water?"]
    n = sum(rag.coverage(index, q, rag.search(index, q, 10)[0]).ok for q in asked)
    safety = (ROOT / "docs/SAFETY.md").read_text(encoding="utf-8")
    assert f"the corpus covers {n} of ten" in safety and f"Today it covers {n}." in (ROOT / "docs/ROADMAP.md").read_text(encoding="utf-8")
    assert all(q in safety for q in asked)


def test_sanitation_passages_name_their_source_and_licence(index):
    rows = [r for r in (index.record(i) for i in range(index.N)) if r["source"] in ("US EPA", "US Army field hygiene manual")]
    assert len(rows) == 18
    for r in rows:
        assert r["licence"] == "us-public-domain" and r["url"] in (sanitation.EPA, sanitation.MANUAL) and r["cite"]
        assert not re.search(r"TC 4-02\.3|[-]", r["text"])


def test_the_builder_does_not_fetch_from_a_site_that_asks_it_not_to():
    code = (ROOT / "scripts/sanitation.py").read_text(encoding="utf-8")
    assert "nhs.get(EPA)" in code and "nhs.get(MANUAL)" not in code


# ── clean hands: no real person in the tests ──
PRIVATE = {"an email address": r"\b[\w.+-]+@(?!example\b|[\w.-]*\.(?:example|invalid|test)\b)[\w-]+\.[a-z]{2,}\b", "a US social security number": r"\b\d{3}-\d{2}-\d{4}\b",
           "a date of birth": r"(?i)\b(?:d\.?o\.?b|date of birth|born on)\b\W{0,3}\d", "an NHS number": r"\b\d{3} \d{3} \d{4}\b", "a key": r"\b(?:hf_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9-]{24,}|gsk_[A-Za-z0-9]{30,})\b"}


@pytest.mark.parametrize("path", sorted(p for p in (ROOT / "tests").rglob("*") if p.suffix in {".py", ".json", ".txt", ".md"} and p.name != "test_sanitation.py"), ids=lambda p: p.name)
def test_no_test_or_saved_result_identifies_a_person(path):
    text = path.read_text(encoding="utf-8")
    found = {what: m[0] for what, p in PRIVATE.items() if (m := re.search(p, text))}
    assert not found


def test_the_scan_itself_works():
    for text in ("write to jane@hospital.org", "123-45-6789", "DOB: 4/5/1961", "943 476 5919", "hf_" + "a" * 34):
        assert any(re.search(p, text) for p in PRIVATE.values()), text
