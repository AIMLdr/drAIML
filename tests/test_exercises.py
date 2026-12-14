"""The physiotherapy skill: which exercises are shown, when none are, and that the corpus holds them all."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "scripts")]
from draiml import consult, exercises, rag  # noqa: E402


@pytest.fixture(scope="module")
def index():
    return rag.load_local(ROOT / "corpus")


def names(found):
    return [m["name"] for m in found["moves"]]


def test_every_exercise_named_here_is_in_the_corpus(index):
    held = exercises.library(index)
    for area, (_, gentle, hard) in exercises.AREAS.items():
        assert all((n.lower(), True) in held for n in gentle) and all((n.lower(), False) in held for n in hard), area


@pytest.mark.parametrize("q", ["back pain and numb legs, which exercises?", "exercises after hip replacement", "stretches for a swollen ankle", "I just twisted my knee, what exercises help?", "neck exercises in pregnancy",
                               "hip exercises for osteoporosis", "I cannot walk on my ankle, exercises?", "leg exercises, chest pain when I climb stairs", "shoulder exercises after a dislocation", "exercises for a broken wrist"])
def test_no_exercises_with_a_warning_sign_an_operation_or_a_fresh_injury(index, q):
    assert exercises.match(q, index, True) is None


@pytest.mark.parametrize("q", ["Exercises for knee osteoarthritis", "What helps plantar fasciitis?", "runner's knee exercises for sport", "hamstring strain, want to run again", "golfer's elbow exercises"])
def test_an_injury_gets_only_gentle_exercises_and_is_told_so(index, q):
    found = exercises.match(q, index, True)
    assert found["hurt"] and all(m["source"] == "NHS website" and "for-runners" not in m["url"] for m in found["moves"])
    assert "not chosen for your injury" in exercises.lead(found)


def test_sport_and_everyday_questions(index):
    assert names(exercises.match("How should I warm up before running?", index))[0] == "March on the spot"
    assert all(m["source"] == "US Army fitness manual" for m in exercises.match("strengthen my shoulders for swimming", index)["moves"])
    assert names(exercises.match("balance exercises", index)) == ["Sideways walking", "Heel-to-toe walk", "One-leg stand"]


def test_other_questions_get_none(index):
    assert all(exercises.match(q, index) is None for q in ("Is ibuprofen safe?", "my knee hurts", "What cures scabies?", "training a hospital team"))
    assert exercises.match("balance exercises", None) is None


def test_the_page_holds_every_step_and_its_source(index):
    found = exercises.match("How do I stretch my calf muscles?", index)
    page, plain = exercises.page(found), exercises.text(found)
    for m in found["moves"]:
        assert m["url"] in page and m["url"] in plain and all(x in plain for x in m["text"].split("\n")[1:])
    assert exercises.STOP in plain and "written for fit soldiers" in page


def test_exercise_passages_are_open_complete_and_free_of_parade_commands(index):
    rows = [index.record(i) for i, p in enumerate(index.passages) if p[5] == "exercise"]
    assert len(rows) > 200 and {r["licence"] for r in rows} == {"ogl-uk-3.0", "us-public-domain"}
    for r in rows:
        assert not any(x in r["text"] for x in ("On the command", "MOVE.”", "blank", "Glossary", "PREGNAN")) and len(r["text"]) > 80, r["title"]


def test_the_manual_reader():
    import exercises as build
    page = ("  THE RECOVERY DRILL\n   16-1. The Recovery Drill is wide.\n7. CALF STRETCH\n   16-9. The Calf Stretch increases flexibility. Figure 16-7 illustrates the movement as Soldiers conduct it in a formation:\n"
            "     ⚫ The starting position is the Straddle Stance\n        position with hands on hips.\n                 Figure 16-7. RD7 Calf Stretch\n01 October 2022        ATP 7-22.02 (INCL C1)       16-5\n"
            "     ⚫ On the command, “READY, STRETCH,” take a step backward with the left leg. Hold for 20–30 seconds.\n\nGlossary\n  SECTION I – ACRONYMS\n  AFT Army Fitness Test\n")
    (r,) = build.manual(page)
    assert r["title"] == "Calf stretch" and r["text"].split("\n") == ["The Calf Stretch increases flexibility.", "The starting position is the Straddle Stance position with hands on hips.",
                                                                     "Take a step backward with the left leg. Hold for 20–30 seconds."]
    assert build.also("Exercise for patellofemoral pain") == "runner's knee" and build.also("Asthma in adults") == ""


def test_physiotherapy_questions_are_covered(index):
    focus = consult.MODES["physiotherapy"]["focus"]
    for q in ["runner's knee exercises", "jumper's knee", "golfer's elbow", "calf stretch", "foam rolling", "overtraining syndrome", "sitting exercises", "warm up before exercise", *consult.MODES["physiotherapy"]["examples"], *consult.CLINICIAN["physiotherapy"]]:
        hits, _ = rag.search(index, q, focus=focus)
        assert rag.coverage(index, q, hits).ok, q
