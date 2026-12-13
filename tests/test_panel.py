"""Possible causes: only conditions a source links to the description, in that source's words."""
import re

import pytest

from draiml import panel, rag


@pytest.fixture(scope="module")
def index():
    return rag.load_local("corpus")


def names(index, text, *voices):
    found, left = panel.combine(index, text, [panel.Voice(panel.SOURCES, panel.suggest(index, panel.symptoms(text))), *voices])
    return found, left


@pytest.mark.parametrize("text,want", [
    ("Burning when I pee and lower belly ache for three days", "Urinary Tract Infections"),
    ("Itchy rash between my fingers, worse at night", "Scabies"),
    ("Always thirsty, peeing a lot and losing weight", "Diabetes"),
    ("One-sided throbbing headache with nausea and light hurts", "Migraine"),
    ("my calf is swollen and painful after a long flight", "Blood Clots"),
    ("I feel sad and hopeless and can't sleep", "Depression"),
    ("Heartburn after meals and a sour taste", "GERD"),
])
def test_the_sources_alone_name_a_fitting_condition(index, text, want):
    assert want in [c.name for c in names(index, text)[0]]


def test_invented_words_give_no_cause(index):
    assert names(index, "zorblax in my flurb")[0] == []


def test_every_quotation_is_in_its_page_and_carries_no_dose(index):
    pages = {p[2]: "" for p in index.passages if p[5] == "reference"}
    for p in index.passages:
        if p[2] in pages:
            pages[p[2]] += " " + p[0]
    for text in ("Burning when I pee and lower belly ache", "cough and runny nose", "stiff painful knees"):
        for c in names(index, text)[0]:
            for q in c.quotes:
                assert q in pages[c.hit.ref] and not panel.DOSE.search(q)


def test_a_denied_symptom_is_not_searched():
    words = {w for g in panel.symptoms("I have a cough but no fever") for w in g}
    assert "cough" in words and "fever" not in words


def test_a_models_invention_is_left_out_and_its_real_danger_is_still_raised(index):
    v = panel.read("m", "CAUSE: Florbitis\nCAUSE: Urinary tract infection\nURGENT: Appendicitis\nURGENT: Fever\nYou should take 500 mg of amoxicillin.")
    found, left = names(index, "Burning when I pee", v)
    assert "Florbitis" not in [c.name for c in found] and any(x["text"] == "Florbitis" and not x["urgent"] for x in left)
    assert "amoxicillin" not in panel.as_text(found, panel.questions([v]), 2)
    raised = [x["text"] for x in left if x["urgent"]]
    assert "Appendicitis" in raised and "Fever" not in raised


def test_a_models_question_may_not_carry_a_figure_or_a_dose():
    v = panel.read("m", "ASK: Should you take 500 mg?\nASK: Could you be pregnant?\nASK: not a question")
    assert v.ask == ["Could you be pregnant?"]


def test_dangerous_conditions_a_model_names_come_first(index):
    v = panel.read("m", "CAUSE: Muscle cramps\nCAUSE: Deep vein thrombosis")
    assert names(index, "my calf is swollen and painful", v)[0][0].danger


def test_doubting_everything_says_nothing(index):
    found, _ = names(index, "Burning when I pee and lower belly ache")
    assert len(found) > 1
    assert panel.doubts("\n".join(f"DOUBT: {c.name}" for c in found), found) == []
    assert panel.doubts(f"DOUBT: {found[0].name}", found) == [found[0].name]


def test_a_list_is_shown_by_line_with_its_words_unchanged():
    pytest.importorskip("streamlit")
    from draiml import ui
    q = "You may have a UTI if you notice: Pain or burning Fever or shakiness An urge to urinate often"
    out = ui.lines(q)
    assert out.count("<br>") == 3 and re.sub(r"\s+", " ", out.replace("<br>", " ")) == q
