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
