"""List every open medical model and dataset on the Hugging Face Hub → directory/directory.json.gz

    python3 scripts/build_directory.py update     what is new, changed, closed or gone since the last time; about 10 minutes
    python3 scripts/build_directory.py --refresh  everything again
    python3 scripts/build_directory.py map        sort the saved list again after changing app/data/dataset_map.json; offline

    --mode casual (default), intense or dangerous, as in repomapper: how fast the Hub is asked, and how much of its limit is left unspent

It also writes directory/README.md, the map for people and machines, and directory/changes.json, what each update found.
Standard library only, no token. The Hub client and its bottleneck are cryptoAGI/repomapper's, in scripts/vendor/repomapper. The rules for what is listed are in app/draiml/hub.py, which the page uses as well.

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
import urllib.parse
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "scripts" / "vendor")]
from draiml import hub  # noqa: E402
from draiml.hub import FIELDS, HUB, QUERIES, list_url, row, why_not  # noqa: E402
from draiml.licences import is_open, licence_of  # noqa: E402
from repomapper.hf import Hub  # noqa: E402
from repomapper.pace import DEFAULT_MODE, MODES  # noqa: E402

CACHE = ROOT / "build" / "cache" / "hub"
OUT = ROOT / "directory"
MODE, _api = DEFAULT_MODE, None
CLOSED_NAME = re.compile(r"llama[-_ ]?[234]|llama[-_ ]?(7|13|65|70)b|gemma", re.I)  # no base named, but the name says it


def api() -> Hub:
    """One Hub client for the run: repomapper's, with its bottleneck. It spaces the calls, reads the Hub's rate limit, and leaves part of it unspent."""
    global _api
    _api = _api or Hub(mode=MODE)
    return _api


def crawl(kind: str, since: str = "", **params) -> list[dict]:
    """All of a list, or with `since` only what changed from that day on."""
    url, out = list_url(kind, 500, card=True, direction=-1, sort="lastModified" if since else "downloads", **params), []
    while url:
        _, text, link = api().get(url)
        rows = json.loads(text)
        new = [r for r in rows if (r.get("lastModified") or "")[:10] >= since]
        out += new
        url = link if len(new) == len(rows) else None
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
            j = api().json(f"models/{urllib.parse.quote(mid)}?expand[]=cardData&expand[]=tags", missing_ok=True) if re.fullmatch(r"[\w.-]+/[\w.-]+", mid) else None
            self.cache[mid] = j and {"id": mid, "cardData": {k: v for k, v in (j.get("cardData") or {}).items() if k in ("license", "base_model")},
                                     "tags": [t for t in j.get("tags", []) if t.startswith("license:")]}
            if len(self.cache) % 100 == 0:
                print(f"  base models looked up: {len(self.cache)}", flush=True)
                self.save()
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


# ── what repomapper does for an account, done here for a subject ──
def still_there(kind: str, rows: list[list], found: dict) -> tuple[list[list], dict[str, str]]:
    """The rows with today's likes and downloads, and those that are gone. Absence from the lists is only a hint: each one is then asked for by name."""
    seen: dict[str, dict] = {}
    for how, word in QUERIES:
        url = f"{HUB}{kind}?{urllib.parse.urlencode({how: word, 'limit': 1000})}&expand[]=likes&expand[]=downloads"
        while url:
            _, text, url = api().get(url)
            seen.update({r["id"]: r for r in json.loads(text)})
    likes, downloads = FIELDS.index("likes"), FIELDS.index("downloads")
    absent = [r[0] for r in rows if r[0] not in seen and r[0] not in found]
    print(f"  {kind}: {len(absent)} of {len(rows)} no longer in the Hub's lists; asking for each", flush=True)
    if len(absent) > max(20, len(rows) // 20):
        sys.exit("That is too many to be true, so nothing was changed. Try again later.")
    gone = {}
    for i in absent:
        j = api().json(f"{kind}/{urllib.parse.quote(i)}", missing_ok=True)
        if not j:
            gone[i] = "gone or private"       # without a login the Hub answers the same for both
        elif j["id"] != i:
            gone[i] = f"renamed to {j['id']}"
    for r in rows:
        if r[0] in seen:
            r[likes], r[downloads] = seen[r[0]].get("likes") or 0, seen[r[0]].get("downloads") or 0
    return [r for r in rows if r[0] not in gone], gone


def copies(rows: list[list], known: dict[str, str]) -> dict[str, str]:
    """{copy: the dataset it was copied from}. Only datasets that share a name are asked; a copy under a new name is not found."""
    names = Counter(r[0].split("/")[1].lower() for r in rows)
    ask = [r[0] for r in rows if names[r[0].split("/")[1].lower()] > 1 and r[0] not in known]
    print(f"  {len(ask)} datasets share a name; asking where each came from", flush=True)
    f = CACHE / "origins.json"
    for n, i in enumerate(ask, 1):
        log = api().json(f"datasets/{urllib.parse.quote(i)}/commits/main?limit=100", missing_ok=True) or []
        known[i] = hub.origin([c["title"] for c in log])
        if n % 50 == 0 or n == len(ask):
            print(f"  {n} of {len(ask)}", flush=True)
            f.write_text(json.dumps(known))
    here = {r[0] for r in rows}
    return {i: up for i, up in sorted(known.items()) if up and i in here}


def origins(old: dict | None) -> dict[str, str]:
    """Where datasets came from, as far as it was asked before. Without the cache, the saved list says which are copies."""
    f = CACHE / "origins.json"
    return json.loads(f.read_text()) if f.exists() else {r[0]: old["copies"].get(r[0], "") for r in old["datasets"]} if old and "copies" in old else {}


def read_me(out: dict, changes: list[dict]) -> str:
    """The map. Every number is counted from the list, never written by hand."""
    rows = [dict(zip(FIELDS, r), category=out["categories"][c]) for r, c in zip(out["datasets"], out["sorted"])]
    count, day = Counter(r["category"] for r in rows), out["checked"][:10]
    link = lambda i: f"[{i}](https://huggingface.co/datasets/{i})"  # noqa: E731
    groups = {c["name"]: c["group"] for c in hub._map()[0]["categories"]}
    o = ["# Open medical datasets on Hugging Face, mapped", "",
         f"{len(rows):,} datasets, read from the Hub on {day}. Made by `scripts/build_directory.py` with the logic of [repomapper](https://github.com/cryptoAGI/repomapper).", "",
         "**Listed does not mean checked.** The licence is what each author states. The category is guessed from the name and topics. drAIML answers from only [two of these datasets](../docs/INGEST.md#datasets-that-can-answer).", "",
         "Search them in the app under **Models and datasets**, which also asks the Hub what changed since this day.", "",
         "| Category | Group | Datasets |", "|---|---|---:|"]
    o += [f"| {f'[{c}](#{anchor(c)})' if c in groups else c} | {groups.get(c, '')} | {count[c]:,} |" for c in out["categories"]]
    copied = out.get("copies", {})        # missing: never asked
    ups = Counter(copied.values())
    o += [""]
    if ups:
        o += [f"**Copies:** {len(copied):,} datasets say in their first commit that they were duplicated from another. Most copied: "
          + ", ".join(f"{link(i)} ({n})" for i, n in ups.most_common(5)) + ". A copy made another way is not recognised.", ""]
    if changes:
        c = changes[0]
        o += [f"**Last update, {c['from']} to {c['to']}:** {len(c['datasets']['new']):,} datasets new, {c['datasets']['refreshed']:,} changed, "
              f"{len(c['datasets']['closed']):,} no longer fit, {len(c['datasets']['gone']):,} gone or renamed. Their names are in [changes.json](changes.json).", ""]
    o += ["**[Every dataset, by category and publisher](datasets/README.md)**", "", "The most liked of each category, copies left out:", ""]
    for c in out["categories"]:
        if c in groups and count[c]:
            best = sorted((r for r in rows if r["category"] == c and r["id"] not in copied), key=lambda r: (-r["likes"], -r["downloads"], r["id"]))[:8]
            o += [f"## {c}", ""] + [f"- {link(r['id'])}: {r['licence']}{', ' + r['task'] if r['task'] else ''}, {r['likes']:,} likes, changed {r['updated']}" for r in best] + [""]
    o += ["## Files", "", "- `directory.json.gz`: `fields` names the columns of `datasets` and `models`. `sorted` holds, for each dataset in order, its place in `categories`. `copies` maps a copy to its origin.",
          "- [`datasets/`](datasets/README.md): the same list as pages to read.", "- `changes.json`: what the last 20 updates found.", "- `meta.json`: counts, and how many were left out and why.", ""]
    return "\n".join(o)


def anchor(t: str) -> str:
    return re.sub(r"[^\w\- ]", "", t.lower()).replace(" ", "-")


PAGE = 1000           # rows on one page: GitHub stops drawing much longer tables


def full_list(out: dict) -> dict[str, str]:
    """{file name: page}: every dataset, by category, by publisher. A category over PAGE rows is continued on more pages."""
    rows = [dict(zip(FIELDS, r), category=out["categories"][c]) for r, c in zip(out["datasets"], out["sorted"])]
    copied, pages, index = out.get("copies", {}), {}, []
    cell = lambda t: re.sub(r"[|\r\n]+", " ", str(t)).strip()  # noqa: E731
    for c in out["categories"]:
        mine = sorted((r for r in rows if r["category"] == c), key=lambda r: r["id"].lower())
        parts = [mine[n:n + PAGE] for n in range(0, len(mine), PAGE)]
        names = [f"{anchor(c)}{f'-{n}' if n > 1 else ''}.md" for n in range(1, len(parts) + 1)]
        if parts:
            index.append(f"| {c} | {len(mine):,} | " + (f"[{parts[0][0]['id'].split('/')[0]} to {parts[0][-1]['id'].split('/')[0]}]({names[0]})" if len(parts) == 1 else "pages " + ", ".join(f"[{n}]({x})" for n, x in enumerate(names, 1))) + " |")
        for n, (part, name) in enumerate(zip(parts, names), 1):
            o = [f"# {c}" + (f", page {n} of {len(parts)}" if len(parts) > 1 else ""), "",
                 f"{len(mine):,} datasets, by publisher. [All categories](README.md). Listed does not mean checked: the licence is what its author states.", "",
                 "| Dataset | Licence | For | Likes | Changed |", "|---|---|---|---:|---|"]
            o += [f"| [{r['id']}](https://huggingface.co/datasets/{r['id']}){' (a copy)' if r['id'] in copied else ''} | {cell(r['licence'])} | {cell(r['task'])} | {r['likes']:,} | {r['updated']} |" for r in part]
            if len(parts) > 1:
                o += ["", "Pages: " + ", ".join(f"[{i}]({x})" if i != n else str(i) for i, x in enumerate(names, 1))]
            pages[name] = "\n".join(o) + "\n"
    who = Counter(r["id"].split("/")[0] for r in rows if "/" in r["id"])
    most: dict[str, Counter] = {}
    for r in rows:
        most.setdefault(r["id"].split("/")[0], Counter())[r["category"]] += 1
    pages["README.md"] = "\n".join([
        "# Every open medical dataset, by category and publisher", "",
        f"{len(rows):,} datasets on Hugging Face from {len(who):,} publishers, read on {out['checked'][:10]}. Made by `scripts/build_directory.py`. Back to [the map](../README.md).", "",
        "These belong to their publishers, not to drAIML. Listed does not mean checked, and drAIML answers from only [two of them](../../docs/INGEST.md#datasets-that-can-answer).", "",
        "| Category | Datasets | Publishers |", "|---|---:|---|", *index, "",
        "## Who publishes most", "", "| Publisher | Datasets | Mostly |", "|---|---:|---|",
        *[f"| [{w}](https://huggingface.co/{w}/datasets) | {n:,} | {most[w].most_common(1)[0][0]} |" for w, n in who.most_common(40)], ""])
    return pages


def write(out: dict, change: dict | None = None) -> None:
    for kind in ("models", "datasets"):
        out[kind].sort(key=lambda r: (-r[3], -r[2], r[0]))
    place = {c: n for n, c in enumerate(hub.categories())}
    task, tags = FIELDS.index("task"), FIELDS.index("tags")
    out["categories"], out["sorted"] = list(place), [place[hub.category(r[0], r[task], r[tags])] for r in out["datasets"]]
    OUT.mkdir(exist_ok=True)
    p, log = OUT / "directory.json.gz", OUT / "changes.json"
    changes = json.loads(log.read_text()) if log.exists() else []
    if change:
        changes = [change, *changes][:20]
        log.write_text(json.dumps(changes, indent=1, ensure_ascii=False) + "\n")
    p.write_bytes(gzip.compress(json.dumps(out, separators=(",", ":"), ensure_ascii=False).encode(), 9, mtime=0))
    meta = {"built": out["built"], "checked": out["checked"], "models": len(out["models"]), "datasets": len(out["datasets"]), "copies": len(out.get("copies", {})), "left_out": out["left_out"]}
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    (OUT / "README.md").write_text(read_me(out, changes), encoding="utf-8")
    pages, full = full_list(out), OUT / "datasets"
    full.mkdir(exist_ok=True)
    for f in full.glob("*.md"):
        if f.name not in pages:
            f.unlink()          # a category that has fewer pages now
    for name, text in pages.items():
        (full / name).write_text(text, encoding="utf-8")
    print(f"wrote {p.name}: {len(out['models'])} models, {len(out['datasets'])} datasets, {len(out.get('copies', {}))} copies, {p.stat().st_size / 1e6:.2f} MB" + (f", {_api.calls} calls to the Hub" if _api else ""))


def saved() -> dict:
    old = json.loads(gzip.decompress((OUT / "directory.json.gz").read_bytes()))
    if old["fields"] != FIELDS:
        sys.exit("The directory has other columns. Run this once without `update`.")
    return old


def stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def build(refresh: bool) -> None:
    now = stamp()
    old = saved() if (OUT / "directory.json.gz").exists() else None
    out = {"built": now, "checked": now, "fields": FIELDS, "left_out": {}}
    for kind in ("models", "datasets"):
        out[kind], left = judge(collect(kind, refresh), kind[:-1])
        out["left_out"][kind] = dict(left.most_common())
        print(f"{kind}: {len(out[kind])} listed; left out {dict(left.most_common())}", flush=True)
    out["copies"] = copies(out["datasets"], origins(old))
    write(out)


def update() -> None:
    """Ask only for what changed since the last time, lay it over the list, and take out what is gone."""
    now, old = stamp(), saved()
    since = (date.fromisoformat(old["checked"][:10]) - timedelta(days=1)).isoformat()
    change = {"from": old["checked"][:10], "to": now[:10]}
    for kind in ("models", "datasets"):
        found = collect(kind, since=since)
        rows, _ = judge(found, kind[:-1], json.loads((CACHE / f"{kind}.json").read_text()) if (CACHE / f"{kind}.json").exists() else None)
        had, keep = {r[0] for r in old[kind]}, {r[0] for r in rows}
        one = change[kind] = {"new": sorted(keep - had), "refreshed": len(keep & had), "closed": sorted((set(found) - keep) & had)}
        old[kind], one["gone"] = still_there(kind, [r for r in old[kind] if r[0] not in found] + rows, found)
        print(f"{kind}: {len(found)} changed since {since}; " + ", ".join(f"{v if isinstance(v, int) else len(v)} {k}" for k, v in one.items()), flush=True)
    old["copies"] = copies(old["datasets"], origins(old))
    write({**old, "checked": now}, change)


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--mode" in args:
        n = args.index("--mode")
        MODE = args[n + 1] if n + 1 < len(args) else ""
        del args[n:n + 2]
        if MODE not in MODES:
            sys.exit(f"--mode takes one of: {', '.join(MODES)}")
    if set(args) - {"update", "map", "--refresh"}:
        sys.exit(__doc__)
    CACHE.mkdir(parents=True, exist_ok=True)
    update() if "update" in args else write(saved()) if "map" in args else build("--refresh" in args)
