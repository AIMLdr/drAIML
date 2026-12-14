"""drAIML 3: triage, RAGE, coverage, ingest, verification. Offline."""
import gzip
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from draiml import consult, engines, gaps, ingest, medicines, rag, ragesearch, safety, verify

ROOT = Path(__file__).resolve().parents[1]
PHRASES = json.loads((ROOT / "tests" / "triage_phrases.json").read_text())["sets"]


def P(text, title, grade="reference", ref="r", date="2025-01-01", aka=""):
    return [text, 0, ref, "https://example.org", title, grade, date, "Abstract", "cite", aka]


PAYLOAD = {"sources": [{"name": "Test", "licence": "cc0", "count": 6}], "passages": [
    P("Scabies is caused by mites. Permethrin 5% cream cures most people after two applications.", "Scabies", ref="a"),
    P("Hepatitis B is a liver infection. Treatment controls the virus.", "Hepatitis B", ref="b"),
    P("Hepatitis C is a liver infection. Antiviral tablets cure more than 95% of people in 12 weeks.", "Hepatitis C", ref="c"),
    P("Type 2 diabetes has no cure. Metformin 500 mg twice daily is a usual start.", "Type 2 diabetes", ref="d"),
    P("Interactions were studied with metformin and did not need a change.", "tirzepatide (subcutaneous): interactions", "label", "e"),
    P("Stop the medicine and get help if a rash appears.", "lamotrigine (oral): boxed warning", "label", "f")]}


@pytest.fixture
def index():
    return rag.EvidenceIndex(json.loads(json.dumps(PAYLOAD)))


# ── triage ──
@pytest.mark.parametrize("text", [t for s in PHRASES[:3] for t in s["emergency"]])
def test_known_emergencies_raise_the_alarm(text):
    assert safety.triage(text).emergency


@pytest.mark.parametrize("text", [t for s in PHRASES for t in s["routine"]])
def test_routine_messages_do_not(text):
    assert not safety.triage(text).emergency


def test_every_emergency_gets_at_least_advice():
    for t in (t for s in PHRASES for t in s["emergency"]):
        r = safety.triage(t)
        assert r.emergency or r.notice(), t


@pytest.mark.parametrize("text", ["I can’t breathe", "I CAN'T BREATHE", "i cant breathe"])
def test_apostrophes(text):  # v2 missed the curly one
    assert safety.triage(text).emergency


def test_background_is_not_an_alarm():
    t = safety.triage("my grandmother had a stroke in 1990, what is my risk?")
    assert not t.emergency and t.mention and "call your local emergency number" in t.notice()


def test_emergency_prepares_no_prompt(index):
    p = consult.prepare("crushing chest pain, should I take aspirin?", [], index)
    assert p.triage.emergency and not p.messages and not p.hits
    assert consult.prepare("crushing chest pain, should I take aspirin?", [], index, not_now=True).messages


def test_second_reader():
    assert safety.reader_alarm("EMERGENCY") and safety.reader_alarm(" emergency.") and not safety.reader_alarm("ROUTINE")
    assert safety.reader_messages("hello")[-1]["content"] == "hello"
    assert "emergency" in safety.Triage(False, personal=True).banner().lower()


# ── RAGE ──
def test_bm25_equals_the_standard(index):
    ref = ragesearch.BM25([{"id": i, "text": p[0], "title": p[4]} for i, p in enumerate(PAYLOAD["passages"])])
    for q in ("scabies cream", "liver infection", "metformin"):
        want = [(r["id"], r["score"]) for r in ref.search(q, 10)]
        got = index.bm25(ragesearch.query_terms(q), 10)
        assert [i for i, _ in got] == [i for i, _ in want]
        assert [s for _, s in got] == pytest.approx([s for _, s in want], abs=1e-3)


def test_a_letter_can_be_the_whole_question(index):
    hits, env = rag.search(index, "is there a cure for hepatitis C?")
    assert hits[0].title == "Hepatitis C" and env["legs"]["named"]["ok"] and env["standard"] == "ragesearch/1"
    assert rag.pairs("type 2 diabetes and vitamin B12") == ["type 2", "vitamin b12"]
    c = rag.coverage(index, "hepatitis E treatment", rag.search(index, "hepatitis E treatment")[0])
    assert not c.ok and c.missing == ["hepatitis e"] and gaps.suggest(c) == "hepatitis e"


@pytest.mark.parametrize("q,ok", [("what cures scabies", True), ("does zorblax cure cancer", False), ("lenacapavir", False),
                                  ("tirzepatide interactions", True), ("type 2 diabetes cure", True)])
def test_coverage(index, q, ok):
    assert rag.coverage(index, q, rag.search(index, q)[0]).ok is ok


def test_live_passages_stay_in_memory(index):
    item = {"text": "Lenacapavir prevents HIV infection.", "title": "Lenacapavir trial", "source": "Europe PMC", "licence": "cc-by", "ref": "PMC1",
            "url": "u", "grade": "rct", "date": "2025", "section": "Abstract", "cite": "c", "aka": ""}
    assert index.add_live([item]) == 1 and index.add_live([item]) == 0
    hits, _ = rag.search(index, "lenacapavir")
    assert hits[0].live and rag.coverage(index, "lenacapavir", hits).ok


# ── ingest: what may enter the corpus ──
def article(**kw):
    return {"id": "1", "pmcid": "PMC1", "license": "cc by", "isOpenAccess": "Y", "title": "A trial of X", "abstractText": "<h4>Results</h4>" + "It helped. " * 40,
            "pubTypeList": {"pubType": ["randomized controlled trial"]}, "authorString": "Doe J", "pubYear": "2024", **kw}


def parse(*a):
    return ingest.parse_epmc({"resultList": {"result": list(a)}})


def test_article_accepted():
    p = parse(article())[0]
    assert p["grade"] == "rct" and p["licence"] == "cc-by" and "<h4>" not in p["text"]


@pytest.mark.parametrize("kw", [{"license": "cc by-nc"}, {"license": "cc by-nc-nd"}, {"license": None}, {"isOpenAccess": "N"}, {"source": "PPR"},
                                {"title": "Retracted: A trial of X"}, {"pubTypeList": {"pubType": ["Retracted Publication"]}},
                                {"pubTypeList": {"pubType": ["Editorial"]}}, {"title": "A trial of X: study protocol"}])
def test_article_refused(kw):
    if kw.get("title", "").endswith("protocol"):
        kw["pubTypeList"] = {"pubType": ["research-article"]}
    assert parse(article(**kw)) == []


def test_animal_study_is_preclinical():
    assert parse(article(title="X cures tumours in mice"))[0]["grade"] == "preclinical"


def test_homeopathic_label_refused():
    lab = {"set_id": "s", "effective_time": "20250101", "indications_and_usage": ["For the relief and cure of everything that ails you."],
           "openfda": {"generic_name": ["ARNICA"], "route": ["ORAL"]}}
    assert ingest.parse_label({"results": [lab]}) == []
    lab["openfda"]["application_number"] = ["ANDA012345"]
    assert ingest.parse_label({"results": [lab]})[0]["grade"] == "label"


def test_only_plain_words_leave():
    assert ingest.safe_terms('x" OR 1=1) <b>; $(rm)') == "x or 1 1 b rm"
    assert "%22" not in gaps.report_url('a"b') and gaps.from_issue_title("corpus gap: lenacapavir <script>") == "lenacapavir script"
    assert gaps.from_issue_title("something else") is None


# ── verification ──
def hits(index):
    return [rag.Hit(**{**h.__dict__, "rank": n}) for n, h in enumerate(
        (next(x for x in rag.search(index, q)[0] if x.ref == r) for q, r in (("scabies", "a"), ("type 2 diabetes", "d"), ("lamotrigine", "f"))), 1)]


@pytest.mark.parametrize("s", ["Take 5000 mg every hour.", "Take 5000 mg daily [2].", "Garlic cures diabetes [9].", "Metformin cures diabetes [2].",
                               "Stop your insulin.", "Stop your insulin [2].", "It works in 99% of people [1]."])
def test_unsupported_claims_are_removed(index, s):
    v = verify.check(s, hits(index))
    assert v.text == "" and len(v.removed) == 1 and v.removed[0]["why"]


@pytest.mark.parametrize("s", ["Permethrin 5% cream cures most people [1].", "There is no cure for type 2 diabetes [2].", "A usual start is metformin 500 mg twice daily [2].",
                               "Stop the medicine if a rash appears [3].", "Never stop your insulin without asking your doctor."])
def test_supported_claims_stay(index, s):
    assert verify.check(s, hits(index)).removed == []


def test_restated_passage_is_attributed_but_not_its_opposite(index):
    h = hits(index)
    assert verify.check("Scabies is caused by mites and permethrin cream cures most people.", h).cited == [1]
    assert verify.check("Permethrin cream applications are not for people with scabies mites.", h).cited == []


# ── prompts, engines, medicines ──
def test_prompts(index):
    hist = [{"role": "user", "content": "What cures scabies?"}, {"role": "assistant", "content": "Permethrin [1]."}]
    full = consult.prepare("and for children?", hist, index)
    assert full.hits[0].title == "Scabies"  # a short follow-up keeps its subject
    assert "EVIDENCE" in full.messages[-1]["content"] and full.messages[2]["content"] == "Permethrin ."
    small = consult.prepare("What cures scabies?", hist, index, compact=True)
    assert "Permethrin 5% cream cures" in small.messages[-1]["content"] and len(small.messages) == 4
    assert "PHYSIOTHERAPY" in consult.prepare("sore back", [], index, mode="physiotherapy").messages[0]["content"]


def test_prompt_makes_no_promises():
    for f in ("prompt.txt", "oath.txt"):
        t = (ROOT / "app" / "draiml" / f).read_text().lower()
        assert "without error" not in t and "without bias" not in t and "infinite" not in t


def test_where_questions_go():
    assert engines.where("bonsai")[0] == "this computer" and engines.where("dmind")[0] == "another visitor"
    assert engines.where("custom", "qwen3:0.6b", "http://localhost:11434/v1")[0] == "your endpoint"
    assert engines.where("custom", "gpt-oss:120b-cloud", "http://localhost:11434/v1")[0] == "remote"
    assert engines.where("custom", "x", "https://localhost.evil.example/v1")[0] == "remote"


def test_medicine_lookup():
    e = dict(generics=5, clear=4, products=4, until="", brands=["Glucophage"], forms=["tablet"])
    data = {"metformin hydrochloride": e, "glipizide; metformin hydrochloride": e, "newdrug": {**e, "generics": 0, "clear": 0, "until": "2035-01-01", "brands": []}}
    assert [i for i, _ in medicines.lookup(data, "metformin")] == ["metformin hydrochloride", "glipizide; metformin hydrochloride"]
    assert medicines.lookup(data, "glucophage") and medicines.status(data["newdrug"])[0].startswith("Patent protected")


# ── the page speaks the same RAGE as Python ──
@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_javascript_parity(index, tmp_path):
    qs = ["what cures scabies", "hepatitis C cure", "metformin", "type 2 diabetes", "liver infection"]
    texts = [t for s in PHRASES for t in s["emergency"] + s["routine"]] + ["I can’t breathe"]
    (tmp_path / "in.json").write_text(json.dumps({"payload": PAYLOAD, "generic": sorted(rag.GENERIC), "ranks": {g: r for g, (r, _) in rag.GRADES.items()},
                                                 "flags": json.loads((ROOT / "app/draiml/redflags.json").read_text()), "qs": qs, "texts": texts}))
    (tmp_path / "t.mjs").write_text(f"""import fs from "fs"; import {{ Rage, makeTriage }} from "{ROOT / 'rage' / 'rage.js'}";
const i = JSON.parse(fs.readFileSync("{tmp_path / 'in.json'}")), r = new Rage(i.payload, new Set(i.generic)), t = makeTriage(i.flags);
console.log(JSON.stringify({{ s: i.qs.map((q) => r.search(q, i.ranks, 10).results.map((x) => [x.id, x.rrf])), t: i.texts.map((x) => t(x).emergency) }}));""")
    out = json.loads(subprocess.run(["node", tmp_path / "t.mjs"], capture_output=True, text=True, check=True).stdout)
    for q, js in zip(qs, out["s"]):
        py = [[next(i for i, p in enumerate(PAYLOAD["passages"]) if p[2] == h.ref), h.score] for h in rag.search(index, q, 10, per_ref=1)[0]]
        assert js == py, q
    assert out["t"] == [safety.triage(t).emergency for t in texts]


def test_shipped_files_agree():
    """words.json and the manifest are built from the Python sources."""
    w = json.loads((ROOT / "rage" / "words.json").read_text())
    assert w["generic"] == sorted(rag.GENERIC)
    m = json.loads((ROOT / "app" / "manifest.json").read_text())
    assert all((ROOT / "app" / f).is_file() for f in m["files"]) and "draiml/redflags.json" in m["files"]


@pytest.mark.skipif(not (ROOT / "corpus" / "passages.json.gz").exists(), reason="no corpus built")
def test_shipped_corpus():
    d = json.loads(gzip.decompress((ROOT / "corpus" / "passages.json.gz").read_bytes()))
    assert {s["licence"] for s in d["sources"]} <= {"us-public-domain", "cc0", "cc-by", "cc-by-sa", "ogl-uk-3.0"}
    assert {p[5] for p in d["passages"]} <= set(rag.GRADES)
    assert all(p[0] and p[2] and p[3].startswith("https://") for p in d["passages"])


def test_small_models_choose_and_the_source_speaks(index):
    h = hits(index)
    v = verify.quote("Scabies is caused by tiny mites. [9] The moon treats scabies.", h, [])
    assert v.text == "- “Scabies is caused by mites.” [1]" or v.text == ""  # five words: too short to quote alone
    h[0].text = "Scabies is a skin condition caused by tiny mites. Children need 5 mg of cream at night for scabies."
    v = verify.quote("Scabies skin condition is caused by tiny mites, and 5 mg of cream cures children.", h, [])
    assert v.text == "- “Scabies is a skin condition caused by tiny mites.” [1]"  # its words, never the model's, and no dose


def test_a_figure_must_be_for_the_right_people(index):
    """Found by reading real answers: an adult three-drug dose was given as a child's dose."""
    h = hits(index)[:1]
    h[0].title, h[0].text = "amoxicillin (oral): dosage", ("The recommended adult oral dosage is 1 gram amoxicillin twice daily for 14 days. Other uses are listed below. "
                                                          "Take it with food. Infants receive 30 mg/kg daily.")
    assert verify.check("Children take 1 gram amoxicillin twice daily [1].", h).text == ""
    assert verify.check("Adults take 1 gram amoxicillin twice daily [1].", h).removed == []
    assert verify.check("Infants receive 30 mg/kg [1].", h).removed == []


def test_attribution_respects_no(index):
    h = hits(index)
    assert verify.attribute("There is currently no cure for type 2 diabetes.", h) == 2
    assert verify.attribute("There is a cure for type 2 diabetes.", h) is None
    assert verify.attribute("Permethrin cures scabies.", h) == 1


def test_animal_studies_are_never_quoted(index):
    h = hits(index)[0]
    h.text = "Survival improved greatly in every group given the new cream."
    assert verify.source_sentences(h)
    h.grade = "preclinical"
    assert verify.source_sentences(h) == []


def test_only_follow_ups_borrow_the_previous_question():
    past = [{"role": "user", "content": "my gran has gone floppy on one side"}]
    for q in ("what is zorblax syndrome", "What cures scabies?", "metformin side effects"):
        assert consult.topic(q, past) == q
    for q in ("and for children?", "is it curable?", "what about pregnancy"):
        assert "floppy" in consult.topic(q, past)


def test_a_leaflet_names_each_source_once_and_escapes_everything():
    pytest.importorskip("streamlit")
    from draiml import ui
    hits = [{"rank": 1, "title": "Scabies <b>", "url": "javascript:alert(1)", "grade": "reference", "date": "2026-01"},
            {"rank": 2, "title": "Label", "url": "https://x.example/?a=1&b=2", "grade": "label", "date": ""}]
    page = ui.leaflet("None says.\n\n- “One <i>x</i>.” [1]\n- “Two.” [2]\n- “Three.” [1]", hits)
    assert page.count("<section>") == 2 and page.count("<mark>") == 3 and "None says." in page
    assert "<i>" not in page and "<b>" not in page and "javascript:" not in page and "a=1&amp;b=2" in page
    assert ui.leaflet("A model wrote this [1].", hits) == ""


def test_the_model_and_dataset_list_is_current():
    import json, runpy
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    build = runpy.run_path(str(root / "scripts/make_lists.py"))["build"]
    read = lambda p: json.loads((root / p).read_text(encoding="utf-8"))  # noqa: E731
    assert (root / "docs/MODELS_AND_DATASETS.md").read_text(encoding="utf-8") == build(read("app/data/catalogue.json"), read("directory/meta.json"))


def test_wordings_once_missed_raise_the_alarm_and_everyday_ones_do_not():
    from draiml import safety
    for name in ("alarm", "alarm_new"):
        for line in (ROOT / "tests" / "sets" / f"{name}.txt").read_text().splitlines():
            if line.startswith("#"):
                continue
            kind, text = line.split(" | ")
            if text == "my lips tingle after very spicy food":      # known false alarm: the same words describe an allergy
                continue
            assert safety.triage(text).emergency == (kind == "E"), text


@pytest.mark.parametrize("word,text", [("heart attack", "I think I am having a heart attack"), ("stroke", "My father is having a stroke"), ("bleeding", "She is bleeding and it will not stop"),
                                       ("unconscious", "He is unconscious"), ("breathing difficulty", "I have breathing difficulty"), ("severe pain", "I have severe pain in my stomach"),
                                       ("chest pain", "I have chest pain"), ("head injury", "My son has a head injury and is confused"), ("seizure", "She is having a seizure"),
                                       ("anaphylaxis", "I think this is anaphylaxis"), ("suicide", "I am thinking about suicide"), ("overdose", "I took an overdose"),
                                       ("emergency", "This is an emergency"), ("critical", "He is in a critical condition"), ("urgent", "This is urgent, please help")])
def test_the_originals_emergency_words_still_raise_the_alarm(word, text):
    """hippocratic.py in drAIMLfoundations.zip listed these. "severe" alone now brings advice instead."""
    from draiml import safety
    assert safety.triage(text).emergency


@pytest.mark.parametrize("text", ["What is a medical emergency?", "I have an emergency appointment on Tuesday", "emergency contraception", "It is critical to know the dose", "This is not an emergency, my knee hurts", "Severe back pain from lifting"])
def test_the_word_emergency_alone_does_not(text):
    from draiml import safety
    assert not safety.triage(text).emergency


def test_the_original_is_kept_byte_for_byte():
    import hashlib
    digest = hashlib.sha256((ROOT / "drAIMLfoundations.zip").read_bytes()).hexdigest()
    assert digest == "2a8e01c3ad79ad00d9bdaff154557833ef4791afcac83fd3ec6d58e8e03d471b" and digest in (ROOT / "docs/FOUNDATIONS.md").read_text(encoding="utf-8")


def test_every_emergency_category_is_checked_and_has_advice():
    from draiml import safety
    assert set(safety.TOGETHER) <= set(safety.RULES) == set(safety.ACTIONS)


def test_the_code_in_llms_txt_runs_and_answers():
    import re, subprocess, sys
    code = re.search(r"```python\n(.*?)```", (ROOT / "llms.txt").read_text(encoding="utf-8"), re.S)[1]
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert "scabies" in out.stdout.lower() and "https://" in out.stdout


def test_links_between_the_docs_lead_somewhere():
    import re
    slug = lambda h: re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-")  # noqa: E731
    for f in [ROOT / "README.md", ROOT / "CHANGELOG.md", ROOT / "tests/README.md", *(ROOT / "docs").glob("*.md")]:
        for link in re.findall(r"\]\(([^)\s]+)\)", f.read_text(encoding="utf-8")):
            if link.startswith(("http", "mailto")):
                continue
            path, _, part = link.partition("#")
            to = (f.parent / path).resolve() if path else f
            assert to.exists(), f"{f.name}: {link}"
            if part:
                assert part in [slug(h) for h in re.findall(r"^#+ (.+)$", to.read_text(encoding="utf-8"), re.M)], f"{f.name}: {link}"


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_the_model_download_can_be_paused_resumed_and_cancelled(tmp_path):
    (tmp_path / "t.mjs").write_text(f"""
      const {{ download }} = await import("{(ROOT / 'browseml/browseml.js').as_uri()}");
      const {{ filled, left }} = await import("{(ROOT / 'desk.js').as_uri()}");
      const N = 1000, data = Uint8Array.from({{ length: N }}, (_, i) => i % 251);
      globalThis.fetch = async (u, o) => {{
        const [a, z] = o.headers.Range.match(/\\d+/g).map(Number); let at = a;
        return new Response(new ReadableStream({{ pull(c) {{ if (o.signal?.aborted) return c.error(o.signal.reason); if (at > z) return c.close(); const e = Math.min(z + 1, at + 50); c.enqueue(data.slice(at, e)); at = e; }} }}), {{ status: 206 }});
      }};
      let gate = null, open, got = 0, pausedAt = 0, moved = 0;
      const run = download("x", N, (n) => {{ got = n; if (n >= 300 && !pausedAt) {{ pausedAt = n; gate = new Promise((ok) => (open = ok)); }} }}, {{ piece: 200, hold: () => gate }});
      await new Promise((r) => setTimeout(r, 60)); moved = got - pausedAt; gate = null; open();
      const buf = await run, stop = new AbortController(); let why = "";
      try {{ await download("x", N, (n) => {{ if (n >= 400) stop.abort(); }}, {{ piece: 200, signal: stop.signal }}); }} catch (e) {{ why = e.name; }}
      console.log(JSON.stringify({{ moved, same: buf.every((v, i) => v === data[i]), why, cells: filled(25, 100, 4).concat(filled(100, 100, 2), filled(30, 100, 2)), left: [left(12), left(130), left(Infinity)] }}));
    """)
    out = json.loads(subprocess.run(["node", tmp_path / "t.mjs"], capture_output=True, text=True, check=True).stdout)
    assert out["moved"] == 0 and out["same"] and out["why"] == "AbortError"
    assert out["cells"][:6] == [1, 0, 0, 0, 1, 1] and round(out["cells"][6], 3) == .6 and out["left"] == ["about 15 s left", "about 3 min left", ""]
