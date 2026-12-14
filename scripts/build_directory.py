"""List every open medical model and dataset on the Hugging Face Hub → directory/directory.json.gz

    python3 scripts/build_directory.py update     ask for what changed since the last time; a few minutes
    python3 scripts/build_directory.py --refresh  everything again, about 30 minutes; also drops repositories that were deleted

Standard library only, no token. The rules for what is listed are in app/draiml/hub.py, which the page uses as well.

"Medical": a medical tag, or a medical word in the repository's name. "Open": the licence gate in draiml/licences.py, for
the model and every base model it names. Gated repositories, quantised copies and "uncensored" models are left
out. The counts of what was left out are kept in the file. Nothing here is an endorsement: nobody has tested these.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from draiml.hub import FIELDS, HUB, QUERIES, list_url, next_page, row, why_not  # noqa: E402
from draiml.licences import is_open, licence_of  # noqa: E402

CACHE = ROOT / "build" / "cache" / "hub"
CLOSED_NAME = re.compile(r"llama[-_ ]?[234]|llama[-_ ]?(7|13|65|70)b|gemma", re.I)  # no base named, but the name says it


def get(url: str):
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "drAIML/3.0"}), timeout=60) as r:
                return json.load(r), r.headers.get("Link", "")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                return None, ""
            time.sleep(60 if e.code == 429 else 5 * (attempt + 1))
        except OSError:
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"gave up on {url}")


def crawl(kind: str, since: str = "", **params) -> list[dict]:
    """All of a list, or with `since` only what changed from that day on."""
    url, out = list_url(kind, 500, card=True, direction=-1, sort="lastModified" if since else "downloads", **params), []
    while url:
        rows, link = get(url)
        rows = rows or []
        new = [r for r in rows if (r.get("lastModified") or "")[:10] >= since]
        out += new
        url = next_page(link) if len(new) == len(rows) else None
        time.sleep(0.3)
    return out


def bases(x: dict) -> list[str]:
    b = (x.get("cardData") or {}).get("base_model") or []
    return [i for i in ([b] if isinstance(b, str) else b) if isinstance(i, str) and "/" in i and i != x["id"]]


class Chain:
    """Is every base model open too? Looked up once each, kept in build/cache."""

    def __init__(self, known: dict[str, dict]):
        self.known, self.file, self.unseen = known, CACHE / "bases.json", set()
        self.cache = json.loads(self.file.read_text()) if self.file.exists() else {}

    def info(self, mid: str):
        if mid in self.known:
            return self.known[mid]
        if mid not in self.cache:
            j, _ = get(f"{HUB}models/{urllib.parse.quote(mid)}?expand[]=cardData&expand[]=tags") if re.fullmatch(r"[\w.-]+/[\w.-]+", mid) else (None, "")
            self.cache[mid] = j and {"id": mid, "cardData": {k: v for k, v in (j.get("cardData") or {}).items() if k in ("license", "base_model")},
                                     "tags": [t for t in j.get("tags", []) if t.startswith("license:")]}
            if len(self.cache) % 100 == 0:
                print(f"  base models looked up: {len(self.cache)}", flush=True)
                self.save()
            time.sleep(0.6)  # 500 calls in 5 minutes is the Hub's limit without a token
        return self.cache[mid]

    def save(self):
        self.file.write_text(json.dumps(self.cache))

    def ok(self, x: dict, seen: frozenset = frozenset()) -> str:
        """"open", "closed", or "unknown" when a base cannot be read or none is named by a suspicious name."""
        if not is_open(licence_of(x), "model"):
            return "closed"
        bs = [b for b in bases(x) if b not in seen]
        if not bs:
            return "closed" if CLOSED_NAME.search(x["id"]) and not seen and "tinyllama" not in x["id"].lower() else "open"
        worst = "open"
        for b in bs:
            i = self.info(b)
            r = ("closed" if CLOSED_NAME.search(b) else "unknown") if i is None else self.ok(i, seen | {x["id"], b}) if len(seen) < 12 else "unknown"
            if r == "closed":
                return r
            worst = r if r == "unknown" else worst
        return worst


def collect(kind: str, refresh: bool = False, since: str = "") -> dict[str, dict]:
    f = CACHE / f"{kind}.json"
    if not since and not refresh and f.exists() and time.time() - f.stat().st_mtime < 2 * 86400:
        return json.loads(f.read_text())
    found: dict[str, dict] = {}
    for how, word in QUERIES:
        rows = crawl(kind, since, **{how: word})
        found.update({r["id"]: r for r in rows})
        print(f"  {kind} {how}={word}: {len(rows)}, {len(found)} in all", flush=True)
    if not since:
        f.write_text(json.dumps(found))
    return found


def judge(found: dict[str, dict], one: str, known: dict[str, dict] | None = None) -> tuple[list[list], Counter]:
    """The rows to list, and why the others are not."""
    left, rows = Counter(), []
    chain = Chain({**(known or {}), **found}) if one == "model" else None
    for x in found.values():
        why = why_not(x, one)
        state = "open" if why or not chain else chain.ok(x)
        if why or state == "closed":
            left[why or "base model not open"] += 1
        else:
            rows.append(row(x, state == "open"))
    if chain:
        chain.save()
    return rows, left


def write(out: dict) -> None:
    for kind in ("models", "datasets"):
        out[kind].sort(key=lambda r: (-r[3], -r[2], r[0]))
    (ROOT / "directory").mkdir(exist_ok=True)
    p = ROOT / "directory" / "directory.json.gz"
    p.write_bytes(gzip.compress(json.dumps(out, separators=(",", ":"), ensure_ascii=False).encode(), 9, mtime=0))
    meta = {"built": out["built"], "checked": out["checked"], "models": len(out["models"]), "datasets": len(out["datasets"]), "left_out": out["left_out"]}
    (ROOT / "directory" / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"wrote {p.name}: {len(out['models'])} models, {len(out['datasets'])} datasets, {p.stat().st_size / 1e6:.2f} MB")


def stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def build(refresh: bool) -> None:
    now = stamp()
    out = {"built": now, "checked": now, "fields": FIELDS, "left_out": {}}
    for kind in ("models", "datasets"):
        out[kind], left = judge(collect(kind, refresh), kind[:-1])
        out["left_out"][kind] = dict(left.most_common())
        print(f"{kind}: {len(out[kind])} listed; left out {dict(left.most_common())}", flush=True)
    write(out)


def update() -> None:
    """Ask only for what changed since the last time, and lay it over the list. Deleted repositories go at the next full build."""
    now, old = stamp(), json.loads(gzip.decompress((ROOT / "directory" / "directory.json.gz").read_bytes()))
    if old["fields"] != FIELDS:
        sys.exit("The directory has other columns. Run this once without `update`.")
    since = (date.fromisoformat(old["checked"][:10]) - timedelta(days=1)).isoformat()
    for kind in ("models", "datasets"):
        found = collect(kind, since=since)
        rows, _ = judge(found, kind[:-1], json.loads((CACHE / f"{kind}.json").read_text()) if (CACHE / f"{kind}.json").exists() else None)
        had, keep = {r[0] for r in old[kind]}, {r[0] for r in rows}
        print(f"{kind}: {len(found)} changed since {since}; {len(keep - had)} new, {len(keep & had)} refreshed, {len((set(found) - keep) & had)} no longer fit")
        old[kind] = [r for r in old[kind] if r[0] not in found] + rows
    write({**old, "checked": now})


if __name__ == "__main__":
    CACHE.mkdir(parents=True, exist_ok=True)
    update() if "update" in sys.argv[1:] else build("--refresh" in sys.argv[1:])
