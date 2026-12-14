"""Which repositories on the Hugging Face Hub count as open and medical, and what changed there lately.

scripts/build_directory.py and the Models and datasets page both use this, so the list made here and the one a visitor brings
up to date in the browser follow the same rules. Being listed is not an endorsement: nobody has tested these.
"""
from __future__ import annotations

import asyncio
import json
import re
import urllib.parse
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from . import net
from .licences import is_open, licence_of

HUB = "https://huggingface.co/api/"
VIEWER = "https://datasets-server.huggingface.co/"
TAGS = ["medical", "medicine", "healthcare", "health", "clinical", "biomedical", "radiology", "pathology", "medical-imaging",
        "mental-health", "drug-discovery", "pubmed", "ehr"]
WORDS = ["medical", "clinical", "biomed", "radiology", "pubmed", "medicine", "healthcare", "meditron", "dermatology", "oncology",
         "pathology", "ecg", "x-ray", "icd10", "physiotherapy", "mental-health", "drug", "dental", "disease", "cancer", "nursing"]
NAME = re.compile(r"medic|clinic|biomed|biobert|biogpt|health|radiolog|patholog|pubmed|\bpmc|mimic-?(iii|iv|cxr|3|4)|meditron|patient|disease|cancer|"
                  r"tumou?r|diagnos|surg|dermat|\becg|x-?ray|\bmri\b|psychiat|psycholog|psychother|nurs(e|ing)|pharma|\bdrug|dental|retina|"
                  r"histolog|histopath|icd-?(9|10|11)|physio|hospital|therap|symptom|oncolog|healthbench|doctor", re.I)
UNSUITED = re.compile(r"abliterat|uncensor|heretic|roleplay|\brp\b|personalityengine|nsfw|derestrict", re.I)
COPY = re.compile(r"gguf|ggml|gptq|\bawq\b|exl2|-mlx|mlx-|[-_](4|8|6)bit|bnb|onnx|openvino|[-_]i1$|fp8|imatrix", re.I)
FIELDS = ["id", "licence", "downloads", "likes", "task", "updated", "named", "bases_known", "created", "tags"]
QUERIES = [("filter", t) for t in TAGS] + [("search", w) for w in WORDS]


def named(x: dict) -> bool:
    return bool(NAME.search(x["id"].split("/")[-1]))


def why_not(x: dict, kind: str) -> str | None:
    """The reason to leave a repository out, or None. A model's base models are checked separately."""
    tags = x.get("tags") or []
    if not named(x) and not set(TAGS) & set(tags):
        return "not medical"
    return not_open(x, kind)


def not_open(x: dict, kind: str) -> str | None:
    tags = x.get("tags") or []
    if UNSUITED.search(x["id"]):
        return "uncensored or role-play"
    if kind == "model" and (COPY.search(x["id"]) or any(t.startswith("base_model:quantized:") for t in tags)):
        return "quantised copies"
    if not licence_of(x):
        return "no licence stated"
    if not is_open(licence_of(x), kind):
        return "licence not open"
    return "gated" if x.get("gated") else None


def row(x: dict, bases_known: bool = True) -> list:
    """One line of the directory, in the order of FIELDS."""
    tags = x.get("tags") or []
    task = x.get("pipeline_tag") or next((t.split(":", 1)[1] for t in tags if t.startswith("task_categories:")), "")
    topics = [t.lower() for t in tags if ":" not in t and len(t) < 40 and t != task][:12]
    return [x["id"], licence_of(x), x.get("downloads") or 0, x.get("likes") or 0, task, (x.get("lastModified") or "")[:10], int(named(x)), int(bases_known),
            (x.get("createdAt") or "")[:10], " ".join(topics)]



# ── the map: every dataset in one category, the way cryptoAGI/repomapper sorts repositories ──
@lru_cache(1)
def _map() -> tuple[dict, dict, list]:
    m = json.loads((Path(__file__).resolve().parents[1] / "data" / "dataset_map.json").read_text(encoding="utf-8"))
    return m, {o: c["name"] for c in m["categories"] for o in c.get("owners", [])}, [(c["name"], re.compile(c["pattern"], re.I)) for c in m["categories"]]


def categories() -> list[str]:
    return [c["name"] for c in _map()[0]["categories"]] + [_map()[0]["default_category"]]


def category(repo: str, task: str = "", topics: str = "") -> str:
    m, owners, rules = _map()
    owner, name = repo.split("/", 1) if "/" in repo else ("", repo)
    if owner in owners:
        return owners[owner]
    for text in (f"{name} {re.sub(r'(?<=[a-z])(?=[A-Z])', '-', name)}", f"{task} {topics}"):       # ChestXray is also chest-xray
        for c, pattern in rules:
            if pattern.search(text):
                return c
    return m["default_category"]


COPIED = re.compile(r"^Duplicate from (?:datasets/)?([\w.-]+/[\w.-]+)")


def origin(titles: list[str]) -> str:
    """The dataset this one was copied from, as the Hub's copy button wrote it in the first commit; titles are newest first."""
    m = COPIED.match(titles[-1]) if titles else None
    return m.group(1) if m else ""


def list_url(kind: str, limit: int = 100, card: bool = False, **params) -> str:
    expand = ["tags", "downloads", "likes", "gated", "lastModified", "createdAt"] + (["cardData"] if card else []) + (["pipeline_tag"] if kind == "models" else [])
    return f"{HUB}{kind}?{urllib.parse.urlencode({**params, 'limit': limit})}" + "".join(f"&expand[]={e}" for e in expand)


def next_page(link: str | None) -> str | None:
    m = re.search(r'<([^>]+)>; rel="next"', link or "")
    return m.group(1) if m else None


async def changed(since: str, kind: str = "datasets", pages: int = 5) -> tuple[dict[str, dict], int]:
    """Every repository of ours that was added or changed on the Hub since a day, and how many of the questions went unanswered.
    A new repository has also been changed, so one order, latest change first, finds both."""
    found: dict[str, dict] = {}

    async def ask(how: str, word: str) -> bool:
        url = list_url(kind, sort="lastModified", direction=-1, **{how: word})
        for _ in range(pages):
            rows, link = await net.get_page(url)
            new = [r for r in rows if (r.get("lastModified") or "")[:10] >= since]
            found.update({r["id"]: r for r in new})
            url = next_page(link) if len(new) == len(rows) else None
            if not url:
                return True
        return False        # older than these pages reach
    got = await net.gather_limited([ask(*q) for q in QUERIES], 8)
    return found, sum(g is not True for g in got)


async def search(words: str, kind: str = "datasets") -> dict[str, dict]:
    """Ask the Hub for words in a name, and for the same words as a tag. The words go to Hugging Face."""
    words = " ".join(words.split())[:80]
    asks = [list_url(kind, sort="downloads", direction=-1, search=words), list_url(kind, sort="downloads", direction=-1, filter=words.lower().replace(" ", "-"))]
    got = [g for g in await net.gather_limited([net.get_page(u) for u in asks], 2) if not isinstance(g, Exception)]
    if not got:
        raise ConnectionError("the Hub did not answer")
    return {r["id"]: r for rows, _ in got for r in rows}


class Listing:
    """The open datasets of the saved directory, with what the Hub has said since laid over it."""

    def __init__(self, directory: dict):
        self.rows = {r[0]: dict(zip(directory["fields"], r)) for r in directory["datasets"]}
        for r, c in zip(directory["datasets"], directory.get("sorted", [])):
            self.rows[r[0]]["category"] = directory["categories"][c]
        self.copies: dict[str, str] = directory.get("copies", {})
        self.saved = set(self.rows)
        self.built = directory.get("checked", directory["built"])[:10]
        self.gone: dict[str, str] = {}
        self.missed = len(QUERIES)      # questions to the Hub that were not answered; all of them, until it is asked

    def take(self, found: dict[str, dict]) -> Counter:
        """Add, refresh or remove. Returns what was left out, and why."""
        out: Counter = Counter()
        for i, x in found.items():
            why = why_not(x, "dataset")
            if why:
                out[why] += 1
                if self.rows.pop(i, None):
                    self.gone[i] = why
            else:
                self.rows[i] = dict(zip(FIELDS, row(x)))
                self.gone.pop(i, None)
        return out

    async def refresh(self) -> None:
        # a day's overlap: the directory may have been made while the Hub was being changed
        found, self.missed = await changed((date.fromisoformat(self.built) - timedelta(days=1)).isoformat())
        self.take(found)

    def asked(self, words: str, found: dict[str, dict]) -> tuple[list[dict], Counter]:
        """What a search on the Hub brought. An open dataset that holds the person's words but no medical tag is returned, not
        added: they asked for it by name, and the next person did not."""
        left, untagged = self.take(found), []
        ask = [re.compile(rf"(?<![a-z]){re.escape(w)}", re.I) for w in words.split()]       # "gout" is not in "ragout"
        for x in found.values():
            if why_not(x, "dataset") == "not medical" and not not_open(x, "dataset"):
                r = dict(zip(FIELDS, row(x)))
                if all(p.search(f"{r['id']} {r['tags']}") for p in ask):
                    untagged.append(r)
        left["not medical"] -= len(untagged)
        return untagged, +left

    @property
    def added(self) -> int:
        return len(set(self.rows) - self.saved)

    def category(self, r: dict) -> str:
        if "category" not in r:         # new since the list was made
            r["category"] = category(r["id"], r["task"], r.get("tags", ""))
        return r["category"]

    def counts(self) -> Counter:
        return Counter(self.category(r) for r in self.rows.values())

    def copied(self) -> list[str]:
        """Copies whose original is in the list too."""
        return [c for c, up in self.copies.items() if c in self.rows and up in self.rows]

    def find(self, words: str = "", task: str = "", wide: bool = False, order: str = "updated", about: str = "", copies: bool = True) -> list[dict]:
        ask = words.lower().split()
        rows = [r for r in self.rows.values() if (wide or r["named"]) and (not task or r["task"] == task)
                and (copies or self.copies.get(r["id"]) not in self.rows) and (not about or self.category(r) == about)
                and all(w in f"{r['id']} {r['task']} {r.get('tags', '')}".lower() for w in ask)]
        return sorted(rows, key=lambda r: (r.get(order) or "" if order in ("updated", "created") else r[order], r["likes"], r["downloads"]), reverse=True)


# ── one dataset ──
def _cell(v, most: int = 400):
    """A cell as short text. Pictures and sounds arrive as links; they are named, not shown."""
    if isinstance(v, dict) and "src" in v or isinstance(v, list) and v and isinstance(v[0], dict) and "src" in v[0]:
        return "(picture or sound)"
    if isinstance(v, (dict, list)):
        v = json.dumps(v, ensure_ascii=False)
    return v[:most] + "…" if isinstance(v, str) and len(v) > most else v


async def history(repo: str, n: int = 5) -> list[tuple[str, str]]:
    """The latest changes to a dataset: (day, what its author wrote)."""
    got = await net.get_json(f"{HUB}datasets/{urllib.parse.quote(repo)}/commits/main?limit={n}")
    return [(c["date"][:10], c["title"]) for c in got[:n]]


async def parts(repo: str) -> list[tuple[str, str]]:
    """(config, split) pairs that the viewer can read. None for a dataset it cannot."""
    got = await net.get_json(f"{VIEWER}splits?dataset={urllib.parse.quote(repo)}")
    return [(s["config"], s["split"]) for s in got.get("splits", [])]


async def look(repo: str, config: str, split: str, words: str = "", n: int = 10, patience: float = 8) -> tuple[list[dict], int]:
    """The first rows, or the rows that hold the words: (rows, how many there are). The viewer builds its index on the first search."""
    q = {"dataset": repo, "config": config, "split": split, "offset": 0, "length": n, **({"query": words} if words else {})}
    for attempt in range(6):
        try:
            got = await net.get_json(f"{VIEWER}{'search' if words else 'rows'}?{urllib.parse.urlencode(q)}")
            return [{k: _cell(v) for k, v in r["row"].items()} for r in got.get("rows", [])], got.get("num_rows_total") or 0
        except net.HTTPError as e:
            if e.status not in (500, 503) or "loading" not in e.body or attempt == 5:
                raise
            await asyncio.sleep(patience)
    return [], 0
