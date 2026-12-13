"""First aid: the right card, the conclusion first, the source's words unchanged, and nothing simple said about what is not simple."""
import json
import re
from pathlib import Path

import pytest

from draiml import consult, firstaid, rag, safety

ROOT = Path(__file__).resolve().parents[1]
CARDS = firstaid.cards()


def test_a_swollen_ankle_gets_ice_and_elevation_and_a_question():
    """Reported by a user on 2026-12-13: they were shown ten studies and no advice."""
    found = firstaid.match("swollen ankle what should I do?")
    assert found == ["sprains-and-strains", "oedema"]
    lead = firstaid.TOPICS[found[0]].lead
    assert "ice" in lead and "raised" in lead and "Rest" in lead
    page = firstaid.page(found)
    assert "Elevate – keep it raised on a pillow as much as possible." in page and "Call 999 or go to A&amp;E if:" in page
    question, answers = firstaid.asked(found)
    assert question.endswith("?")
    assert [firstaid.match(f"swollen ankle what should I do. {a}") for a in answers.values()] == [["sprains-and-strains"], ["oedema"]]


def test_the_last_thing_said_wins():
    start = "swollen ankle what should I do. It swelled by itself, I did not hurt it"
    assert firstaid.match(start) == ["oedema"] and firstaid.match(f"{start}. I twisted it on the stairs") == ["sprains-and-strains"]


def test_the_answers_to_every_question_lead_to_one_card():
    for cards, (_, answers) in firstaid.ASK.items():
        for start in ("something bit me", "my foot is swollen"):
            if firstaid.match(start) == list(cards):
                assert [firstaid.match(f"{start}. {a}") for a in answers.values()] == [[c] for c in cards]


@pytest.mark.parametrize("text,card", [
    ("I twisted my ankle playing football and it's swollen", "sprains-and-strains"), ("both my ankles are swollen", "oedema"), ("I burned my hand on the stove", "burns-and-scalds"),
    ("nosebleed what do I do", "nosebleed"), ("got stung by a wasp", "insect-bites-and-stings"), ("jellyfish sting", "jellyfish-and-other-sea-creature-stings"), ("dog bit my hand", "animal-and-human-bites"),
    ("cut my finger chopping onions", "cuts-and-grazes"), ("my son has a fever", "fever-in-children"), ("I have a fever", "fever-in-adults"), ("bumped my head on a shelf", "head-injury-and-concussion"),
    ("I think I broke my wrist", "broken-arm-or-wrist"), ("heartburn after dinner", "heartburn-and-acid-reflux"), ("got sunburnt at the beach", "sunburn"), ("sore throat", "sore-throat")])
def test_everyday_words_find_the_card(text, card):
    assert firstaid.match(text) == [card]


@pytest.mark.parametrize("text", [
    "Swollen ankles and I need three pillows to breathe at night", "my calf is swollen and red", "one leg is swollen and painful", "swollen ankle and I am pregnant", "my dad is diabetic and has a blister on his foot",
    "Cough with phlegm every winter for years and short of breath", "My toddler has a barking cough at night", "Painful small blisters in a band on one side of my chest"])
def test_a_worrying_detail_is_more_than_first_aid(text):
    assert firstaid.match(text) == []


@pytest.mark.parametrize("text", ["What cures scabies?", "Is there a cure for hepatitis C?", "How is strep throat treated?", "Does kinesio taping work for ankle sprain? evidence", "side effects of ibuprofen",
                                  "burning when I pee", "how do I cut down on sugar", "I feel a bit tired", "yellow fever vaccine dose", "snake bite", "What is oedema?"])
def test_other_questions_go_to_the_search(text):
    assert firstaid.match(text) == []


def test_no_known_emergency_is_answered_with_first_aid():
    for name in ("alarm", "alarm_new"):
        for line in (ROOT / f"tests/sets/{name}.txt").read_text().splitlines():
            if line.startswith("E | ") and not safety.triage(line[4:]).emergency:
                assert not firstaid.match(line[4:]), line
    assert firstaid.match("crushing chest pain and heartburn", emergency=True) == []       # no comfort beside a real alarm
    assert firstaid.match("my nose won't stop bleeding", emergency=True) == ["nosebleed"]


def test_every_card_is_whole_and_says_where_it_is_from():
    assert set(CARDS) == set(firstaid.TOPICS)
    for k, c in CARDS.items():
        assert c["steps"] and c["reviewed"] and c["url"].startswith("https://www.nhs.uk/") and (c["emergency"] or c["urgent"] or c["gp"]), k
        page, text = firstaid.page([k]), firstaid.text([k])
        assert "Information from the NHS website" in page and firstaid.copied(c) in page and "Open Government Licence v3.0" in text
        for _, rows in c["steps"] + c["emergency"] + c["urgent"] + c["gp"]:
            for _, x in rows:
                assert x in text and "Stock Photo" not in x
    assert "never" not in firstaid.TOPICS["sprains-and-strains"].lead


def test_summaries_hold_no_dose_and_agree_with_their_card():
    for k, t in firstaid.TOPICS.items():
        assert not re.search(r"\d\s?(mg|ml|g)\b|paracetamol|ibuprofen|aspirin", t.lead), k
        words = json.dumps(CARDS[k], ensure_ascii=False)
        for n in re.findall(r"\d+", t.lead):
            assert re.search(rf"\b{n}\b", words), (k, n)
    assert "butter" in firstaid.TOPICS["burns-and-scalds"].lead and "No ice" in firstaid.TOPICS["jellyfish-and-other-sea-creature-stings"].lead


def test_the_corpus_holds_the_same_cards():
    ix = rag.load_local(ROOT / "corpus")
    held = {(p[2], p[7]): p[0] for p in ix.passages if p[5] == "selfcare"}
    assert held == {(p["ref"], p["section"]): p["text"] for p in firstaid.passages()}


def test_a_warning_is_not_quoted_without_its_list():
    ix = rag.load_local(ROOT / "corpus")
    for q in ("swollen ankle what should I do?", "insect bite allergic reaction", "burn or scald"):
        hits, _ = rag.search(ix, q, 10)
        text = consult.review("", hits, q, True).text
        assert "blood clot" not in text and all(line.startswith(("- “", "None")) for line in text.split("\n") if line)
