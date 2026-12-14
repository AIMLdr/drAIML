"""What drAIML says about itself: the website, the links between the docs, and figures that must match the saved results."""
import html
import json
import re
import sys
from pathlib import Path

import pytest

from draiml import rag

ROOT = Path(__file__).resolve().parents[1]
SITE = (ROOT / "site/index.html").read_text(encoding="utf-8")
SAFETY = (ROOT / "docs/SAFETY.md").read_text(encoding="utf-8")
DOCS = [ROOT / "README.md", ROOT / "CHANGELOG.md", ROOT / "tests/README.md", *sorted((ROOT / "docs").rglob("*.md")), ROOT / "directory/README.md", ROOT / "directory/datasets/README.md"]
BLOB = "https://github.com/AIMLdr/drAIML/blob/main/"


def plain(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text)))


def anchors(path):
    """The addresses GitHub gives to a page's headings."""
    heads = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)
    return {re.sub(r"[^\w\- ]", "", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h).lower()).strip().replace(" ", "-") for h in heads}


def result(name, kind):
    return json.loads((ROOT / "tests/results" / name).read_text())["results"][kind]["summary"]


def test_the_website_loads_nothing_from_elsewhere():
    loads = re.findall(r'<(?:script|img|iframe|source)\b[^>]*\bsrc="([^"]+)"|<link rel="(?:icon|preload|stylesheet)"[^>]*href="([^"]+)"|url\("([^"]+)"\)', SITE)
    files = [x for group in loads for x in group if x and not x.startswith("data:")]
    assert files and all((ROOT / "site" / f).is_file() for f in files)
    assert "<form" not in SITE and "<script" not in SITE      # it asks for nothing and sets nothing


def test_the_website_says_the_important_things():
    text = plain(SITE)
    for said in ("Emergency? Call", "not a diagnosis", "No clinician has reviewed drAIML", "It can miss an emergency", "Not private"):
        assert said in text
    assert not re.search(r"error.free|without error|unbiased|trusted by|guarantee|testimonial|clinically proven", text, re.I)
    assert 'href="https://pythai-draiml.static.hf.space/"' in SITE       # its own address: inside another site it cannot reach local models


def test_the_websites_example_is_really_in_the_sources():
    index = rag.load_local(ROOT / "corpus")
    hits, _ = rag.search(index, "Is there a cure for hepatitis C?", 10)
    blocks = re.findall(r'class="src" href="([^"]+)">.*?<mark>(.*?)</mark>', SITE, re.S)
    assert len(blocks) == 2
    for url, quote in blocks:
        assert any(h.url == url and html.unescape(quote) in h.text for h in hits), quote


def test_published_figures_match_the_saved_results():
    alone = result("2026-12-13-held-out-no-model.json", "symptoms")
    assert (alone["a fitting condition was listed"], alone["descriptions"]) == (37, 53)
    assert "On 53 descriptions it had not been tuned on, it listed a fitting condition for 37." in plain(SITE) and "**37 of 53**" in SAFETY
    assert "caught 9 of 30 emergencies" in plain(SITE) and "| 9 of 30 | 2 of 30 |" in SAFETY     # the rules' first try, from before they were widened
    small = "custom|qwen3:0.6b"
    for name, kind, row in (("alarm-new", "alarm_new", "`alarm_new.txt`"), ("alarm", "alarm", "`alarm.txt`, tuning half")):
        r = result(f"2026-12-13-qwen3-0.6b-{name}.json", kind)[small]
        assert f"| {row} | {r['emergencies caught']} | {r['everyday messages flagged']} |" in SAFETY
    assert result("2026-12-13-qwen3-0.6b-symptoms-held-out.json", "symptoms")["a fitting condition was listed"] == 37


@pytest.mark.parametrize("page", DOCS, ids=lambda p: p.name)
def test_links_between_the_docs_lead_somewhere(page):
    for link in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
        if link.startswith(("http", "mailto:")) and not link.startswith(BLOB):
            continue
        path, _, anchor = link.removeprefix(BLOB).partition("#")
        target = page if not path else (ROOT if link.startswith(BLOB) else page.parent) / path
        assert target.resolve().exists(), link
        assert not anchor or target.suffix != ".md" or anchor in anchors(target), link


def test_links_from_the_website_and_llms_txt_to_this_repository():
    for link in re.findall(re.escape(BLOB) + r"([^\"\s)#]+)", SITE + (ROOT / "llms.txt").read_text(encoding="utf-8")):
        assert (ROOT / link).exists(), link


def test_one_version_everywhere():
    version = (ROOT / "VERSION").read_text().strip()
    assert version in (ROOT / "app/draiml/__init__.py").read_text()
    assert re.search(r"^## (\d\S*)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)[1] == version


def test_the_menu_matches_the_files_it_describes():
    """Its counts come from corpus/meta.json and directory/. After either changes: python scripts/site_menu.py"""
    sys.path.insert(0, str(ROOT / "scripts"))
    import site_menu
    page = (ROOT / "site/index.html").read_text(encoding="utf-8")
    assert site_menu.written(page) == page
    corpus = json.loads((ROOT / "corpus/meta.json").read_text())
    assert f"{corpus['count']:,} passages" in page and page.count("<details") == 7 + 6
    assert "Your health data belongs to you." in page


def test_the_corpus_size_is_the_same_everywhere():
    n = f"{json.loads((ROOT / 'corpus/meta.json').read_text())['count']:,}"
    for name in ("README.md", "llms.txt", "CHANGELOG.md"):
        assert n in (ROOT / name).read_text(encoding="utf-8"), name
