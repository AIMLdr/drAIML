"""The corpus can grow: nothing is lost on the way, every way in passes the licence gate, and names meet in any spelling."""
import sys
import asyncio
import json
import re
from datetime import date
from pathlib import Path

import pytest

from draiml import bonsai, ingest, library, rag

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import corpus  # noqa: E402
import nhs  # noqa: E402


def row(ref, text="Some text.", source="Europe PMC", grade="review", licence="cc-by", section="Abstract"):
    return {"ref": ref, "text": text, "source": source, "grade": grade, "licence": licence, "section": section, "title": ref, "url": "https://x.org", "date": "2026-01-01", "cite": "c", "aka": ""}


def test_growing_keeps_what_was_there_and_replaces_what_came_again():
    old = [row("PMC1", "old"), row("PMC2", "stays")]
    got = corpus.merge(old, [row("PMC1", "new"), row("PMC3")])
    assert {(p["ref"], p["text"]) for p in got} == {("PMC1", "new"), ("PMC2", "stays"), ("PMC3", "Some text.")}
    assert corpus.merge(got, [row("PMC1", "new")]) and len(corpus.merge(got, got)) == 3


def test_a_whole_source_replaces_only_itself():
    old = [row("N1", source="NHS website", grade="reference", licence="ogl-uk-3.0"), row("N2", source="NHS website", grade="selfcare", licence="ogl-uk-3.0"), row("PMC1")]
    got = corpus.merge(old, [row("N3", source="NHS website", grade="reference", licence="ogl-uk-3.0")], corpus.SOURCES["nhs"].mine)
    assert {p["ref"] for p in got} == {"N2", "N3", "PMC1"}


@pytest.mark.parametrize("licence", ["cc-by-nc", "cc-by-nd", "cc-by-nc-sa", "", "unknown"])
def test_no_way_in_without_an_open_licence(licence):
    assert corpus.merge([], [row("PMC1", licence=licence)]) == []


def test_the_report_says_what_came_and_went():
    said = corpus.changes([row("PMC1"), row("PMC2", "a")], [row("PMC2", "b"), row("PMC3")])
    assert "in: 1" in said and "changed: 1" in said and "out: 1" in said
    assert corpus.changes([row("PMC1")], [row("PMC1")]).strip() == "nothing changed"


def test_retracted_articles_are_asked_for_by_number():
    url = ingest.status_url(["PMC12", "PMID34"])
    assert "PMCID%3APMC12" in url and "EXT_ID%3A34" in url and "retracted%20publication" in url


@pytest.mark.parametrize("a,b", [("haemorrhoids", "hemorrhoids"), ("anaemia", "anemia"), ("coeliac", "celiac"), ("oedema", "edema"), ("diarrhoea", "diarrhea"), ("apnoea", "apnea"), ("oesophagus", "esophagus"),
                                 ("tumours", "tumors"), ("leukaemia", "leukemia"), ("gynaecology", "gynecology"), ("sterilise", "sterilize"), ("sanitiser", "sanitizer")])
def test_british_and_american_spellings_meet(a, b):
    assert b in rag.variants(a) and a in rag.variants(b)


@pytest.mark.parametrize("word", ["hemp", "women", "pedal", "scabies", "treatment", "poem"])
def test_other_words_keep_their_spelling(word):
    assert rag.respell(word) == word


PAGE = {"path": "conditions/piles", "copied": "2026-12-13", "names": ["Haemorrhoids, see Piles"], "also": ["Haemorrhoids"], "main": """<main><h1>Piles</h1><p>Piles are lumps inside and around your bottom (anus).</p>
<h2>Symptoms of piles</h2><p>Symptoms of piles include:</p><ul><li>bright red blood after you poo</li><li>an itchy bottom</li></ul><p>Credit: A B / Science Photo Library: https://x.org/1</p>
<div class="nhsuk-card nhsuk-card--care nhsuk-card--care--urgent"><h2>Urgent advice: Ask for an urgent GP appointment if:</h2><p>You have piles and:</p><ul><li>you feel hot and shivery</li></ul></div>
<h2>Support links</h2><p>Some charity that can help you with piles and more</p></main>"""}


def test_a_health_topic_keeps_its_words_names_and_warnings():
    got = {p["section"]: p for p in nhs.passages(PAGE)}
    assert set(got) == {"About", "Symptoms of piles", "When to get help"}
    assert got["Symptoms of piles"]["text"] == "Symptoms of piles include:\nbright red blood after you poo\nan itchy bottom"
    assert got["When to get help"]["text"].startswith("Ask for an urgent GP appointment if:") and "Haemorrhoids" in got["About"]["aka"]
    assert got["About"]["cite"] == "Information from the NHS website as at 13 December 2026" and got["About"]["licence"] == "ogl-uk-3.0"


@pytest.fixture
def index():
    P = lambda text, title, grade="reference", aka="": [text, 0, title, "https://x.org", title, grade, "2026-01-01", "Summary", "c", aka]  # noqa: E731
    return rag.EvidenceIndex({"sources": [{"name": "x", "licence": "cc-by"}], "passages": [P("Gout hurts.", "Gout", aka="Gouty arthritis"), P("Heel pain.", "Heel injuries"), P("Kidney.", "Kidney stones"),
                                                                                         P("Uses of allopurinol.", "allopurinol (oral): uses", "label"), P("Tobias and others studied toes.", "A study by Tobias", "observational")]})


def test_only_names_the_corpus_knows_leave(index):
    assert library.terms("My son Tobias from Leeds has gout, will allopurinol help?", index) == "gout allopurinol"
    assert library.terms("Tobias is unhappy at school", index) == ""
    assert len(library.terms("gout arthritis heel injuries kidney stones allopurinol", index).split()) == 5


def test_a_subject_has_one_file_and_is_found_again():
    assert library.slug("heel injuries") == library.slug("injury heel") and library.slug("haemorrhoid") == library.slug("hemorrhoids")
    held = {library.slug("gout allopurinol"): {}, library.slug("kidney stone"): {}}
    assert library.fits("can gout be cured?", held) == [library.slug("gout allopurinol")] and library.fits("sore throat", held) == []


def test_going_on_is_about_the_topic_not_the_sentence(index):
    assert library.same("what else prevents gout attacks?", "My son Tobias has gout, what helps?", index)
    assert not library.same("My son Tobias has a sore heel", "My son Tobias has gout", index)


def test_a_subject_goes_deeper_when_it_goes_on():
    day = date(2026, 12, 13)
    assert library.next_depth(None, False, day) == 1
    e = {"depth": 1, "added": "2026-12-13"}
    assert library.next_depth(e, False, day) == 0 and library.next_depth(e, True, day) == 2 and library.next_depth({**e, "depth": 3}, True, day) == 0
    assert library.next_depth({"depth": 3, "added": "2026-01-01"}, False, day) == 3      # old: articles may have been corrected


class Page:
    """library.js, as far as Python sees it."""
    def __init__(self, on=True):
        self.s, self.rows, self.asked = {"on": on, "limit": 500, "subjects": {}}, {}, []

    async def __call__(self, kind, *, wait=30, op="", **m):
        if op == "read":
            return json.dumps([p for k in m["slugs"] for p in json.loads(self.rows[k])])
        if op == "save":
            self.s["subjects"][m["slug"]], self.rows[m["slug"]] = {**m["info"], "bytes": 1, "used": 0}, m["rows"]
            return {"saved": True, "dropped": []}
        return json.loads(json.dumps(self.s))


def grown(monkeypatch, page, found):
    async def live(words, size=8, datasets=True):
        assert not datasets                     # the library asks only the services its switch names
        page.asked.append((words, size))
        return found, {"Europe PMC": len(found)}
    monkeypatch.setattr(bonsai, "available", lambda: True)
    monkeypatch.setattr(bonsai, "request", page)
    monkeypatch.setattr(ingest, "live", live)
    monkeypatch.setattr(library, "_state", None)
    library._loaded.clear()


def test_the_library_grows_and_serves_the_next_visit(index, monkeypatch):
    page = Page()
    grown(monkeypatch, page, [row("PMC1", "Cherries and gout flares."), row("PMC2", "Closed.", licence="cc-by-nc")])
    assert asyncio.run(library.grow("My son Tobias has gout", index)) == 1
    assert page.asked == [("gout", 25)] and [p["ref"] for p in json.loads(page.rows["gout"])] == ["PMC1"]
    asyncio.run(library.grow("gout again", index))
    asyncio.run(library.grow("does arthritis come with gout?", index, going_on=True))
    assert page.asked == [("gout", 25), ("gout", 100)]
    index.drop_live()
    library._loaded.clear()
    assert asyncio.run(library.bring(index, "sore heel")) == 0 and asyncio.run(library.bring(index, "diet for gout")) == 1 and index.live[0]["ref"] == "PMC1"


def test_nothing_is_sent_while_the_library_is_off(index, monkeypatch):
    page = Page(on=False)
    grown(monkeypatch, page, [row("PMC1")])
    asyncio.run(library.grow("gout", index, going_on=True))
    asyncio.run(library.keep("gout", [row("PMC1")]))
    assert page.asked == [] and page.rows == {}


def test_a_failed_fetch_is_told_and_changes_nothing(index, monkeypatch):
    page = Page()
    grown(monkeypatch, page, [])
    async def broken(words, size=8):
        raise OSError("offline")
    monkeypatch.setattr(ingest, "live", broken)
    assert asyncio.run(library.grow("gout", index)) == 0 and "could not be fetched" in library.now["said"] and not library.now["subject"] and page.rows == {}


def test_what_was_saved_is_checked_before_use():
    good = row("PMC1")
    assert library.clean([good, {**good, "url": "javascript:1"}, {**good, "licence": "cc-by-nd"}, {"ref": "x"}, 3, {**good, "grade": "miracle"}]) == [good]


def test_page_and_python_offer_the_same_limits():
    js = (ROOT / "library.js").read_text()
    assert f"LIMITS = {library.LIMITS}" in js


def test_marks_never_reach_a_title():
    from draiml import ingest
    assert ingest.clean("Role of &lt;i&gt;KIT&lt;/i&gt; and <i>H. pylori</i>, p &lt;0.05") == "Role of KIT and H. pylori, p <0.05"
    import gzip
    rows = json.loads(gzip.decompress((ROOT / "corpus/passages.json.gz").read_bytes()))["passages"]
    assert not [r[4] for r in rows if re.search(r"</?(i|b|em|su[bp])>", r[4], re.I)]


@pytest.mark.parametrize("path", sorted([*(ROOT / "scripts").glob("*.py"), *(ROOT / "app").rglob("*.py")]), ids=lambda p: p.name)
def test_no_code_calls_a_name_that_does_not_exist(path):
    """A renamed function once broke the rebuild of the whole corpus, and no test ran it."""
    import ast
    import builtins
    tree = ast.parse(path.read_text(encoding="utf-8"))
    known = set(dir(builtins)) | {"__file__"}
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            known.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            known.add(n.name)
        elif isinstance(n, ast.arg):
            known.add(n.arg)
        elif isinstance(n, ast.alias):
            known.add((n.asname or n.name).split(".")[0])
        elif isinstance(n, ast.ExceptHandler) and n.name:
            known.add(n.name)
        elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
            known.add(n.name)
    assert not {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} - known
