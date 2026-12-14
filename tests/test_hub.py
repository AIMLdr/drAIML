"""The dataset list keeps up with the Hub: new, changed, and no longer open."""
import asyncio
import gzip
import json
from pathlib import Path

import pytest

from draiml import hub, net

ROOT = Path(__file__).resolve().parents[1]


def repo(i, day="2026-12-13", lic="mit", tags=("medical", "diabetes"), **kw):
    return {"id": i, "tags": [*tags, *([f"license:{lic}"] if lic else [])], "lastModified": f"{day}T10:00:00.000Z", "createdAt": f"{kw.pop('made', day)}T09:00:00.000Z",
            "likes": 1, "downloads": 2, "gated": False, **kw}


def listing():
    rows = [hub.row(repo(i, "2026-11-01", made="2026-01-01")) for i in ("a/clinic-notes", "a/will-close", "a/same")]
    return hub.Listing({"fields": hub.FIELDS, "datasets": rows, "built": "2026-12-01T00:00:00Z", "checked": "2026-12-10T00:00:00Z"})


def test_new_changed_and_closed_datasets(monkeypatch):
    asked = []

    async def page(url):
        asked.append(url)
        if "cursor" in url:
            return [repo("b/second-page", "2026-12-12")], ""
        if "filter=medical&" in url:
            return [repo("b/brand-new"), repo("a/clinic-notes", likes=9, made="2026-01-01"), repo("a/will-close", lic="cc-by-nc-4.0")], '<https://huggingface.co/api/datasets?cursor=x>; rel="next"'
        return [repo("z/too-old", "2026-10-01")], '<https://huggingface.co/api/datasets?cursor=older>; rel="next"'
    monkeypatch.setattr(net, "get_page", page)
    now = listing()
    asyncio.run(now.refresh())
    assert set(now.rows) == {"a/clinic-notes", "a/same", "b/brand-new", "b/second-page"} and now.missed == 0 and now.added == 2
    assert now.rows["a/clinic-notes"]["likes"] == 9 and now.gone == {"a/will-close": "licence not open"}
    assert not any("older" in u for u in asked) and len(asked) == len(hub.QUERIES) + 1     # it stops at the first page with nothing new
    assert all("sort=lastModified" in u and "direction=-1" in u for u in asked if "cursor" not in u)
    assert [r["id"] for r in now.find("diabetes", wide=True, order="created")][0].startswith("b/")      # found by its topic
    assert [r["id"] for r in now.find("clinic diabetes", wide=True)] == ["a/clinic-notes"]


def test_the_saved_list_still_works_when_the_hub_does_not(monkeypatch):
    async def page(url):
        raise net.HTTPError(429, "slow down", url)
    monkeypatch.setattr(net, "get_page", page)
    now = listing()
    asyncio.run(now.refresh())
    assert len(now.rows) == 3 and now.missed == len(hub.QUERIES)        # and the page says so
    with pytest.raises(ConnectionError):
        asyncio.run(hub.search("gout"))


def test_a_very_old_list_admits_that_it_is_behind(monkeypatch):
    async def page(url):
        return [repo("b/medical-more")], '<https://huggingface.co/api/datasets?cursor=n>; rel="next"'
    monkeypatch.setattr(net, "get_page", page)
    assert asyncio.run(hub.changed("2020-01-01"))[1] == len(hub.QUERIES)


@pytest.mark.parametrize("x,why", [(repo("a/medical"), None), (repo("a/cats", tags=("cats",)), "not medical"), (repo("a/medical", lic="other"), "licence not open"),
                                   (repo("a/medical", lic=None), "no licence stated"), (repo("a/medical", gated="auto"), "gated"), (repo("a/nsfw-medical"), "uncensored or role-play")])
def test_what_is_left_out(x, why):
    assert hub.why_not(x, "dataset") == why


def test_searching_inside_waits_for_the_index_and_hides_pictures(monkeypatch):
    calls = []

    async def get(url, headers=None):
        calls.append(url)
        if len(calls) < 3:
            raise net.HTTPError(503, '{"error":"the dataset index is loading, this can take a minute"}', url)
        return {"num_rows_total": 41, "rows": [{"row": {"text": "x" * 900, "scan": {"src": "https://h/1.png"}, "n": 3}}]}
    monkeypatch.setattr(net, "get_json", get)
    rows, total = asyncio.run(hub.look("a/b", "default", "train", "gout & toes", patience=0))
    assert total == 41 and len(rows[0]["text"]) == 401 and rows[0]["scan"] == "(picture or sound)" and rows[0]["n"] == 3
    assert "query=gout+%26+toes" in calls[0] and len(calls) == 3

    async def no(url, headers=None):
        raise net.HTTPError(404, '{"error":"not found"}', url)
    monkeypatch.setattr(net, "get_json", no)
    with pytest.raises(net.HTTPError):
        asyncio.run(hub.look("a/b", "default", "train", "gout"))


def test_the_published_directory_has_what_the_page_reads():
    d = json.loads(gzip.decompress((ROOT / "directory/directory.json.gz").read_bytes()))
    assert d["fields"] == hub.FIELDS and d["checked"] >= d["built"][:10]
    assert len(d["datasets"]) > 11000 and all(len(r) == len(hub.FIELDS) for r in d["datasets"])
    src = (ROOT / "scripts/build_directory.py").read_text()
    assert "\nNAME = " not in src        # one set of rules, in hub.py


def test_asking_by_name_also_finds_open_datasets_without_a_medical_tag():
    now = listing()
    found = {x["id"]: x for x in (repo("a/diabetes-cgm", tags=()), repo("a/prediabetes", tags=()), repo("a/diabetes-closed", lic="other", tags=()), repo("a/diabetes-clinic"))}
    untagged, left = now.asked("diabetes", found)
    assert [r["id"] for r in untagged] == ["a/diabetes-cgm"] and "a/diabetes-cgm" not in now.rows and "a/diabetes-clinic" in now.rows
    assert left == {"not medical": 2}


# ── the map, after cryptoAGI/repomapper ──
@pytest.mark.parametrize("repo, topics, want", [
    ("a/ChestXray14", "", "Scans and X-rays"), ("a/vqa-rad", "", "Scans and X-rays"), ("a/PTB-XL-ECG", "", "Heart, brain and body signals"),
    ("a/behavioral-pack", "", "Not sorted"), ("a/environmental-health", "", "Not sorted"), ("a/orchestration", "", "Not sorted"), ("a/DeliverBench", "", "Exams, questions and tests of models"),
    ("a/knee-rehab", "", "Physiotherapy, movement and sport"), ("a/PhysioNet-2021", "ecg", "Heart, brain and body signals"), ("a/notes", "mental-health", "Mental health and psychology"),
    ("electricsheepafrica/africa-covid-19-infections", "", "Health statistics by country"), ("nameonly", "", "Not sorted")])
def test_a_dataset_is_sorted_by_publisher_then_name_then_topics(repo, topics, want):
    assert hub.category(repo, "", topics) == want


def test_a_copy_is_known_by_its_first_commit():
    assert hub.origin(["Update README.md", "Duplicate from qiaojin/PubMedQA"]) == "qiaojin/PubMedQA"
    assert hub.origin(["Duplicate from a/b", "initial commit"]) == "" and hub.origin([]) == ""


def test_copies_stay_out_of_the_way_until_asked_for():
    now = listing()
    now.copies = {"a/same": "a/clinic-notes", "a/will-close": "x/not-in-the-list"}
    assert {r["id"] for r in now.find(wide=True, copies=False)} == {"a/clinic-notes", "a/will-close"} and now.copied() == ["a/same"]
    assert len(now.find(wide=True)) == 3 and sum(now.counts().values()) == 3


def test_the_saved_map_agrees_with_its_rules():
    d = json.loads(gzip.decompress((ROOT / "directory" / "directory.json.gz").read_bytes()))
    task, tags = hub.FIELDS.index("task"), hub.FIELDS.index("tags")
    assert d["categories"] == hub.categories() and len(d["sorted"]) == len(d["datasets"])
    wrong = [r[0] for r, c in zip(d["datasets"], d["sorted"]) if hub.category(r[0], r[task], r[tags]) != d["categories"][c]]
    assert not wrong, "run scripts/build_directory.py map"
    here = {r[0] for r in d["datasets"]}
    assert set(d["copies"]) <= here and not any(c == up for c, up in d["copies"].items())
    text = (ROOT / "directory" / "README.md").read_text()
    assert f"{len(here):,} datasets, read from the Hub on {d['checked'][:10]}" in text


class FakeHub:
    """Answers as repomapper's client does."""
    calls = 0

    def __init__(self, lists, there):
        self.lists, self.there = lists, there

    def get(self, url, missing_ok=False):
        return 200, json.dumps(self.lists), None

    def json(self, path, missing_ok=False):
        return self.there.get(path.split("/", 1)[1].split("/commits")[0])


def test_what_is_gone_is_asked_for_by_name_first(monkeypatch):
    import sys
    monkeypatch.setattr(sys, "path", [str(ROOT / "scripts"), *sys.path])
    import build_directory as b
    rows = [hub.row(repo(i)) for i in ("a/here", "a/hidden-from-lists", "a/deleted", "a/old-name")]
    monkeypatch.setattr(b, "_api", FakeHub([{"id": "a/here", "likes": 7, "downloads": 8}], {"a/hidden-from-lists": {"id": "a/hidden-from-lists"}, "a/old-name": {"id": "a/new-name"}}))
    kept, gone = b.still_there("datasets", rows, {})
    assert [r[0] for r in kept] == ["a/here", "a/hidden-from-lists"] and kept[0][2:4] == [8, 7]
    assert gone == {"a/deleted": "gone or private", "a/old-name": "renamed to a/new-name"}
    many = [hub.row(repo(f"b/{n}")) for n in range(400)]
    with pytest.raises(SystemExit):         # a broken answer from the Hub must not empty the list
        b.still_there("datasets", many, {})


def test_only_names_that_repeat_are_traced(monkeypatch, tmp_path):
    import sys
    monkeypatch.setattr(sys, "path", [str(ROOT / "scripts"), *sys.path])
    import build_directory as b
    monkeypatch.setattr(b, "CACHE", tmp_path)
    monkeypatch.setattr(b, "_api", FakeHub([], {"b/QA": [{"title": "Duplicate from a/qa"}], "a/qa": [{"title": "initial commit"}]}))
    known = {}
    assert b.copies([hub.row(repo(i)) for i in ("a/qa", "b/QA", "c/alone")], known) == {"b/QA": "a/qa"} and set(known) == {"a/qa", "b/QA"}


def test_a_list_that_was_never_traced_is_not_taken_for_one_without_copies(monkeypatch, tmp_path):
    import sys
    monkeypatch.setattr(sys, "path", [str(ROOT / "scripts"), *sys.path])
    import build_directory as b
    monkeypatch.setattr(b, "CACHE", tmp_path)
    monkeypatch.setattr(b, "OUT", tmp_path)
    rows = [hub.row(repo(i)) for i in ("a/qa", "b/QA")]
    out = {"built": "2026-12-14", "checked": "2026-12-14", "fields": hub.FIELDS, "left_out": {}, "models": [], "datasets": rows}
    b.write(dict(out))
    assert b.origins(b.saved()) == {}                                       # so the next update asks
    b.write({**out, "copies": {"b/QA": "a/qa"}})
    assert b.origins(b.saved()) == {"a/qa": "", "b/QA": "a/qa"}


def test_every_dataset_is_on_exactly_one_page():
    import re
    import sys
    from collections import Counter
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_directory
    d = json.loads(gzip.decompress((ROOT / "directory/directory.json.gz").read_bytes()))
    folder = ROOT / "directory/datasets"
    pages = {p.name: p.read_text(encoding="utf-8") for p in folder.glob("*.md")}
    assert pages == build_directory.full_list(d)          # after a change: python3 scripts/build_directory.py map
    listed = Counter(i for name, t in pages.items() if name != "README.md" for i in re.findall(r"^\| \[([^\]]+)\]\(https://huggingface\.co/datasets/", t, re.M))
    assert set(listed) == {r[0] for r in d["datasets"]} and max(listed.values()) == 1
    said = re.search(r"All ([\d,]+) dataset", (ROOT / "docs/ORGANIZATION.md").read_text(encoding="utf-8"))[1]
    assert said == f"{len(d['datasets']):,}" and max(len(t) for t in pages.values()) < 400_000
