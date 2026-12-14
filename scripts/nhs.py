"""The NHS website's health topics as corpus passages, in its own words.

    python scripts/nhs.py fetch       copy the pages into build/cache/nhs (about a page a second; pages already there are not asked for again)
    python scripts/nhs.py show piles  what one topic becomes

Text only, under the Open Government Licence v3.0: https://www.nhs.uk/our-policies/terms-and-conditions/
Each passage keeps its link and the day it was copied. Pages that robots.txt closes are not asked for. Put them in the corpus with: scripts/corpus.py grow nhs
"""
from __future__ import annotations

import gzip
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from firstaid import NOT_ADVICE, Page  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "build/cache/nhs"
SITE = "https://www.nhs.uk"
AGENT = "Mozilla/5.0 (compatible; drAIML corpus builder)"
TOPIC = re.compile(r'<a[^>]+href="(?:https://www\.nhs\.uk)?/((?:conditions|symptoms|mental-health/conditions)/[a-z0-9-]+)/"[^>]*>(.*?)</a>', re.S)
SKIP = re.compile(r"/(social-care-and-support|coronavirus|vaccinations|contraception|pregnancy-and-baby|nhs-|clinical-trials)")
NO_TEXT = re.compile(r"^(Support links|More in |Contents|Page last reviewed|Next review|Video:|Media last|Media review|Information:$|Further information|Find out more|Related|Help us improve|Social care|Recording information|More information$|National Congenital|National Disease Reg|Information about you|If you have .* your clinical team will pass|Credit:)|https?://|Photo Library|/ ?Alamy", re.I)


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
        return gzip.decompress(data) if r.headers.get("Content-Encoding") == "gzip" else data


def words(x: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x))).strip()


def fetch(refresh: bool = False, wait: float = 1.0) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    robots = urllib.robotparser.RobotFileParser()
    robots.parse(get(f"{SITE}/robots.txt").decode("utf-8", "replace").splitlines())
    names: dict[str, list[str]] = {}
    for path, name in TOPIC.findall(get(f"{SITE}/conditions/").decode("utf-8")):
        names.setdefault(path, []).append(words(name))
    queue, seen, bad = [p for p in names if not SKIP.search(f"/{p}")], set(), []
    while queue:
        path = queue.pop(0)
        f = CACHE / (path.replace("/", "~") + ".json.gz")
        if path in seen or not robots.can_fetch("drAIML", f"{SITE}/{path}/"):
            continue
        seen.add(path)
        if f.exists() and not refresh:
            page = json.loads(gzip.decompress(f.read_bytes()))
        else:
            time.sleep(wait)
            try:
                raw = get(f"{SITE}/{path}/").decode("utf-8")
            except (urllib.error.URLError, TimeoutError) as e:
                bad.append(f"{path}: {e}")
                continue
            main = re.search(r"(?s)<main.*?</main>", raw)
            also = re.search(r'"alternateName":\s*(\[[^\]]*\]|"[^"]*")', raw)
            page = {"path": path, "copied": date.today().isoformat(), "main": main[0] if main else "", "names": names.get(path, []), "also": json.loads(also[1]) if also else [],
                    "parts": sorted(set(re.findall(rf'href="(?:{SITE})?/({re.escape(path)}/[a-z0-9-]+)/"', raw)))}
            f.write_bytes(gzip.compress(json.dumps(page, ensure_ascii=False).encode()))
        if path.count("/") == 1 + path.startswith("mental-health"):
            queue += [p for p in page["parts"] if p not in seen]
        if len(seen) % 50 == 0:
            print(f"{len(seen)} pages, {len(queue)} to go, {len(bad)} failed", flush=True)
    print(f"done: {len(seen)} pages, {len(bad)} failed\n" + "\n".join(bad), flush=True)


HELP = re.compile(r"^(Immediate action required|Urgent advice|Non-urgent advice): ")
SIZE = 1400


def passages(page: dict, taken: set[str] = frozenset(), reader: Page | None = None) -> list[dict]:
    """One page as passages, cut under its own headings. A list stays with the line that introduces it.
    `taken`: headings a first aid card already holds."""
    reader = reader or Page()
    reader.feed(page["main"])
    title, part, sections, help_, help_open = "", "About", {}, [], False
    for tag, box, x in reader.out:
        if tag == "h1":
            title = title or x
            continue
        if NO_TEXT.search(x) or NOT_ADVICE.search(x) or x in ("Do", "Don’t", "Don't") and x in taken:
            help_open = False
            part = "" if tag.startswith("h") else part
            continue
        if tag.startswith("h"):
            help_open = box in ("emergency", "urgent", "non-urgent")
            if help_open:
                help_.append([HELP.sub("", x).rstrip(":") + ":"])
            elif tag == "h2":
                part = "" if x in taken else x
            elif part:
                sections.setdefault(part, []).append([x + ("" if x[-1:] in ".?!:" else ":")])
        elif box == "details" or tag == "summary":
            continue
        elif help_open and help_:
            help_[-1].append(x)
        elif part and part != "Contents":
            blocks = sections.setdefault(part, [])
            if blocks and (tag == "li" or len(blocks[-1]) == 1 and blocks[-1][0].endswith(":")):
                blocks[-1].append(x)
            else:
                blocks.append([x])
    if help_ and "help" not in taken:
        sections["When to get help"] = help_
    slug = page["path"].split("/", 1)[1].removeprefix("conditions/")
    day = date.fromisoformat(page["copied"])
    topic = words(title).split(" - ")[0]
    aka = "; ".join(dict.fromkeys(x for x in [slug.split("/")[0].replace("-", " "), *page["also"], *(re.sub(r",? see .*", "", n) for n in page["names"])] if x and x.lower() != topic.lower()))
    out = []
    for name, blocks in sections.items():
        bits, cur = [], ""
        for b in blocks:
            text = "\n".join(b)
            if cur and len(cur) + len(text) > SIZE:
                bits.append(cur)
                cur = ""
            cur = f"{cur}\n{text}".strip()
        for n, text in enumerate([*bits, cur]):
            if len(text) < 40 or text.endswith(":") and "\n" not in text:
                continue
            out.append({"text": text, "source": "NHS website", "licence": "ogl-uk-3.0", "ref": f"NHS page {slug}", "url": f"{SITE}/{page['path']}/", "title": topic, "grade": "reference",
                        "date": page["copied"], "aka": aka, "section": name[:90] + (f" {n + 1}/{len(bits) + 1}" if bits else ""),
                        "cite": f"Information from the NHS website as at {day.day} {day:%B %Y}"})
    return out


def rows() -> list[dict]:
    """Every page in the cache. What a first aid card already says is left to the card."""
    cards = json.loads((ROOT / "app/data/firstaid.json").read_text(encoding="utf-8"))["cards"]
    held = {c["url"]: {h for h, _ in c["steps"]} | {"help"} for c in cards.values()}
    parents = {}
    out = []
    for f in sorted(CACHE.glob("*.json.gz")):
        page = json.loads(gzip.decompress(f.read_bytes()))
        if page["names"] or page["also"]:
            parents[page["path"]] = page
        up = parents.get(page["path"].rsplit("/", 1)[0])
        if up:                                                 # a later page of a topic has its names too
            page["names"], page["also"] = page["names"] or up["names"], page["also"] or up["also"]
        if page["main"]:
            out += passages(page, held.get(f"{SITE}/{page['path']}/", frozenset()))
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["show"]:
        for r in rows():
            if r["ref"].removeprefix("NHS page ").split("/")[0] == sys.argv[2]:
                print(f"\n=== {r['ref']} | {r['title']} | {r['section']} | {r['aka']} | {len(r['text'])}\n{r['text']}")
    if sys.argv[1:2] == ["fetch"]:
        fetch("--refresh" in sys.argv)
