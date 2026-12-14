"""Maintain drAIML's corpus: openly licensed evidence, rebuilt from its sources and grown from reported gaps.

    python scripts/corpus.py grow nhs guidelines        bring in or update single sources; the rest stays (see SOURCES)
    python scripts/corpus.py grow gaps                  search for the queued gaps only
    python scripts/corpus.py add "heel pain insoles"    search Europe PMC and openFDA for these words, and keep what passes
    python scripts/corpus.py prune                      ask Europe PMC which articles were retracted, and take them out
    python scripts/corpus.py build                      ask every source again (about 30 minutes the first time)
    python scripts/corpus.py build --topics 40          small build for a trial, into an empty corpus
    python scripts/corpus.py gaps --issues              read "corpus gap: …" issues on GitHub into corpus/gaps.json
    python scripts/corpus.py gaps --add "lenacapavir"   add search words by hand
    python scripts/corpus.py stats | verify

Responses are cached in build/cache, so a rebuild asks only for what is new; --refresh asks again.
Every command adds to the corpus that is there and prints what came in, changed and went. Articles stay until they are retracted; a source
that gives everything it has (SOURCES, whole) replaces its own passages. The result is written to a new folder, verified, then swapped in:
a failed run leaves the old corpus in place.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import gzip
import hashlib
import io
import json
import re
import shutil
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "scripts")]
from draiml import firstaid, gaps as gapmod, ingest, net, rag  # noqa: E402
import exercises  # noqa: E402
import nhs  # noqa: E402
import sanitation  # noqa: E402

OUT, CACHE = ROOT / "corpus", ROOT / "build" / "cache"
MEDLINE = "https://medlineplus.gov/xml.html"
ORANGE = "https://www.fda.gov/media/76860/download"
REPO = "AIMLdr/drAIML"
MAX_MB = 20  # the visitor downloads this
OPEN = {"cc0", "cc-by", "cc-by-sa", "us-public-domain", "ogl-uk-3.0"}

# Biologics, newer and combination medicines that the Orange Book's generic ranking would miss.
EXTRA_MEDICINES = """sofosbuvir|ledipasvir|velpatasvir|glecaprevir|lenacapavir|dolutegravir|nirsevimab|insulin glargine|
insulin lispro|insulin aspart|semaglutide|tirzepatide|adalimumab|pembrolizumab|trastuzumab|rituximab|epinephrine|naloxone|
ivermectin|permethrin|praziquantel|albendazole|artesunate|tafenoquine|bedaquiline|pretomanid|rifampin|isoniazid|pyrazinamide|
ethambutol|benznidazole|nifurtimox|miltefosine|triclabendazole|fexinidazole|moxidectin|penicillin g benzathine|amoxicillin|
fidaxomicin|bezlotoxumab|acetaminophen|ibuprofen|aspirin|naproxen|loperamide|cetirizine|loratadine|diphenhydramine|famotidine|
omeprazole|miconazole|clotrimazole|terbinafine|hydrocortisone|polyethylene glycol 3350|nicotine|levonorgestrel|mifepristone|
misoprostol|oxytocin|tranexamic acid|hydroxyurea|buprenorphine|methadone|lithium|exagamglogene autotemcel""".replace("\n", "").split("|")
# Topics MedlinePlus has no page for, or where trial evidence matters most here.
EXTRA_TOPICS = """helicobacter pylori eradication|hepatitis c direct-acting antivirals|hiv pre-exposure prophylaxis|
sickle cell gene therapy|tuberculosis short regimen|malaria artemisinin|neglected tropical diseases treatment|
cutaneous leishmaniasis treatment|onchocerciasis ivermectin|schistosomiasis praziquantel|chagas benznidazole|drug repurposing|
oral rehydration diarrhoea|low back pain exercise|knee osteoarthritis exercise|rotator cuff exercise|ankle sprain rehabilitation|
tendinopathy loading exercise|neck pain exercise|stroke rehabilitation|falls prevention exercise|plantar fasciitis|
anterior cruciate ligament rehabilitation|depression behavioural activation|anxiety cognitive behavioural therapy|
insomnia cognitive behavioural therapy|ptsd psychotherapy|grief counselling|panic disorder treatment|mindfulness stress|
chronic rhinosinusitis saline irrigation|bacterial vaginosis treatment|scabies ivermectin permethrin|head lice treatment|
strep throat antibiotics|urinary tract infection antibiotics pregnancy|clostridioides difficile faecal transplant""".replace("\n", "").split("|")


async def cached(url: str, refresh: bool, kind: str = "bin", tries: int = 4) -> bytes | None:
    """GET with a disk cache. 404 is remembered as nothing; other failures are retried, then raised."""
    f = CACHE / kind / hashlib.sha256(url.encode()).hexdigest()[:32]
    if f.exists() and not refresh:
        return f.read_bytes() or None
    for n in range(tries):
        try:
            data = await net.get_bytes(url)
            break
        except net.HTTPError as e:
            if e.status == 404:
                data = b""
                break
            if n == tries - 1 or e.status in (400, 401, 403):
                raise
        except Exception:
            if n == tries - 1:
                raise
        await asyncio.sleep(3 * 2 ** n)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)
    return data or None


# ── sources only the builder can read ──
async def medlineplus(refresh: bool) -> list[dict]:
    page = (await cached(MEDLINE, refresh, "medlineplus")).decode("utf-8", "replace")
    name = sorted(re.findall(r"mplus_topics_compressed_\d{4}-\d\d-\d\d\.zip", page))[-1]
    z = zipfile.ZipFile(io.BytesIO(await cached(f"https://medlineplus.gov/xml/{name}", refresh, "medlineplus")))
    return parse_medlineplus(z.read(z.namelist()[0]), name[-14:-4])


def parse_medlineplus(xml: bytes, day: str) -> list[dict]:
    """English health topic summaries (public domain). Linked sites, images and encyclopedia text are not taken."""
    out = []
    for t in ET.fromstring(xml).iter("health-topic"):
        if t.get("language") != "English":
            continue
        text = ingest.clean(t.findtext("full-summary") or "")
        if len(text) < 80:
            continue
        aka = "; ".join(filter(None, (a.text for a in t.findall("also-called"))))
        parts = ingest.split_text(text)
        for n, part in enumerate(parts):
            out.append({"text": part, "source": "MedlinePlus", "licence": "us-public-domain", "ref": f"MedlinePlus {t.get('id')}",
                        "url": t.get("url"), "title": t.get("title"), "grade": "reference", "date": day, "aka": aka,
                        "section": "Summary" + (f" {n + 1}/{len(parts)}" if len(parts) > 1 else ""),
                        "cite": "MedlinePlus, US National Library of Medicine"})
    return out


def _day(s: str):
    try:
        return datetime.strptime(s.strip(), "%b %d, %Y").date()
    except ValueError:
        return None


def parse_orange(blob: bytes, today: date) -> dict:
    """{ingredient: generic and US patent facts} from the FDA Orange Book."""
    z = zipfile.ZipFile(io.BytesIO(blob))
    names = {n.lower(): n for n in z.namelist()}
    rows = lambda n: csv.DictReader(io.StringIO(z.read(names[n]).decode("latin-1")), delimiter="~", quoting=csv.QUOTE_NONE)  # noqa: E731
    block: dict[tuple, date] = {}
    for fn, col in (("patent.txt", "Patent_Expire_Date_Text"), ("exclusivity.txt", "Exclusivity_Date")):
        for r in rows(fn):
            d = _day(r[col] or "")
            if d and d > today and (r.get("Delist_Flag") or "").strip() != "Y":
                k = (r["Appl_No"], r["Product_No"])
                block[k] = max(block.get(k, d), d)
    out: dict[str, dict] = {}
    for r in rows("products.txt"):
        if r["Type"].strip() == "DISCN":
            continue
        e = out.setdefault(r["Ingredient"].strip().lower(), {"generics": set(), "brands": set(), "forms": set(), "products": 0, "clear": 0, "until": None})
        if r["Appl_Type"] == "A":
            e["generics"].add(r["Appl_No"])
        else:
            e["brands"].add(r["Trade_Name"].strip().title())
        e["forms"].add(r["DF;Route"].replace(";", ", ").lower())
        e["products"] += 1
        until = block.get((r["Appl_No"], r["Product_No"]))
        if until:
            e["until"] = max(e["until"] or until, until)
        else:
            e["clear"] += 1
    return {k: {"generics": len(e["generics"]), "brands": sorted(e["brands"])[:6], "forms": sorted(e["forms"])[:8], "products": e["products"],
                "clear": e["clear"], "until": e["until"].isoformat() if e["until"] else None} for k, e in sorted(out.items())}


def base_name(ingredient: str) -> str:
    """"metformin hydrochloride" → "metformin": salts are dropped so one label query serves them all."""
    salts = (r"hydrochloride|sodium|potassium|calcium|sulfate|maleate|tartrate|succinate|fumarate|acetate|phosphate|mesylate|besylate|"
             r"citrate|hydrobromide|magnesium|bitartrate|hydrate|monohydrate|dihydrate|trihydrate|disodium|tromethamine|medoxomil|axetil|"
             r"proxetil|gluconate|lactate|nitrate|bromide|chloride|anhydrous|hemihydrate|dimesylate|tosylate|pamoate|hyclate|propionate|valerate|dipropionate|furoate")
    return re.sub(rf"\b({salts})\b", "", ingredient).strip() or ingredient


# ── gaps ──
def read_gaps() -> dict:
    f = OUT / "gaps.json"
    return json.loads(f.read_text()) if f.exists() else {}


def write_gaps(g: dict) -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / "gaps.json").write_text(json.dumps(g, indent=1, sort_keys=True) + "\n")


async def gaps_cmd(a) -> None:
    g, found = read_gaps(), []
    if a.issues:
        for page in range(1, 6):
            items = await net.get_json(f"https://api.github.com/repos/{REPO}/issues?state=open&per_page=100&page={page}")
            found += [t for i in items if "pull_request" not in i and (t := gapmod.from_issue_title(i["title"]))]
            if len(items) < 100:
                break
    found += [t for x in a.add or [] if (t := ingest.safe_terms(x, 6))]
    for t in found:
        g.setdefault(t, {"added": date.today().isoformat(), "passages": None})
    write_gaps(g)
    print(f"{len(found)} reported, {len(g)} in the queue; run build to answer them")


# ── build ──
async def pool(label: str, jobs: list, limit: int):
    """Run (key, coroutine function) jobs. Failures are counted and returned, never hidden."""
    sem, out, bad, done = asyncio.Semaphore(limit), {}, [], 0

    async def one(key, fn):
        nonlocal done
        async with sem:
            try:
                out[key] = await fn()
            except Exception as e:  # noqa: BLE001
                bad.append(f"{key}: {type(e).__name__} {str(e)[:100]}")
        done += 1
        if done % 100 == 0 or done == len(jobs):
            print(f"  {label}: {done}/{len(jobs)} ({len(bad)} failed)", flush=True)

    await asyncio.gather(*(one(k, f) for k, f in jobs))
    return out, bad


@dataclass(frozen=True)
class Source:
    """One place the corpus comes from. To add a source: a function that returns passages (rag.FIELDS, with a licence from OPEN), and a line in SOURCES."""
    about: str
    fetch: object                 # async (refresh) -> passages
    mine: object                  # passage -> is it from here
    whole: bool = True            # fetch returns all there is, so what is missing from it goes


async def guidelines(refresh: bool) -> list[dict]:
    """Every practice guideline in Europe PMC under an open licence: its abstract, with the recommendations it states."""
    out, cursor = [], "*"
    while True:
        got = json.loads(await cached(ingest.guidelines_url(cursor), refresh, "epmc"))
        out += [p for p in ingest.parse_epmc(got) if p["grade"] == "guideline"]
        after = got.get("nextCursorMark")
        if not after or after == cursor or not got["resultList"]["result"]:
            return out
        cursor = after


async def studies(label: str, terms: list[str], refresh: bool) -> list[dict]:
    """Studies whose title names what was asked for. Other designs only where there are few strong ones."""
    async def ask(t: str) -> list[dict]:
        words, keep = ingest.safe_terms(t).lower().split(), []
        for strong in (True, False):
            got = ingest.parse_epmc(json.loads(await cached(ingest.epmc_url(t, 10, strong), refresh, "epmc") or b"{}"))
            good = ("guideline", "review", "rct") if strong else ("guideline", "review", "rct", "trial", "narrative")
            keep += [p for p in got if p["grade"] in good and sum(any(v in rag.toks(p["title"]) for v in rag.variants(w)) for w in words) >= min(2, len(words))]
            if len({p["ref"] for p in keep}) > 2:
                break
        return keep

    found, bad = await pool(label, [(t, lambda t=t: ask(t)) for t in terms], 4)
    print("nothing for: " + "; ".join(t for t in terms if not found.get(t)) + f"\n{len(bad)} not answered", flush=True)
    return list({(p["ref"], p["section"]): p for t in terms for p in found.get(t, [])}.values())


async def _now(rows: list[dict]) -> list[dict]:
    return rows


SOURCES = {
    "medlineplus": Source("MedlinePlus health topics", medlineplus, lambda p: p["source"] == "MedlinePlus"),
    "nhs": Source("NHS website health topics (first run scripts/nhs.py fetch)", lambda refresh: _now(nhs.rows()), lambda p: p["source"] == "NHS website" and p["grade"] == "reference" and "/live-well/" not in p["url"]),
    "exercises": Source("exercise steps: NHS Live Well and the US Army manual (first run scripts/exercises.py fetch)", lambda refresh: _now(exercises.rows()), lambda p: p["grade"] == "exercise" or "/live-well/" in p["url"]),
    "sports": Source("sports injury and rehabilitation studies in Europe PMC", lambda refresh: studies("sports and rehabilitation", exercises.STUDIES, refresh), lambda p: False, whole=False),
    "sanitation": Source("safe water and field hygiene: US EPA and the US Army manual (first run scripts/sanitation.py fetch)", lambda refresh: _now(sanitation.rows()), lambda p: p["source"] in ("US EPA", "US Army field hygiene manual")),
    "cleanstudies": Source("studies on sterilising, infection control, water and sanitation in Europe PMC", lambda refresh: studies("sanitation", sanitation.STUDIES, refresh), lambda p: False, whole=False),
    "firstaid": Source("first aid cards (first run scripts/firstaid.py)", lambda refresh: _now(firstaid.passages()), lambda p: p["grade"] == "selfcare"),
    "guidelines": Source("practice guidelines in Europe PMC", guidelines, lambda p: p["source"] == "Europe PMC" and p["grade"] == "guideline", whole=False),
}


def current() -> list[dict]:
    """The passages in corpus/ now."""
    if not (OUT / "meta.json").exists():
        return []
    ix = rag.load_local(OUT)
    return [ix.record(i) for i in range(ix.N)]


def merge(old: list[dict], new: list[dict], mine=None) -> list[dict]:
    """`new` joins `old`. A document that comes again replaces its earlier text. `mine` marks a source whose missing documents go."""
    refs = {p["ref"] for p in new}
    rows, seen = [], set()
    for p in [p for p in old if p["ref"] not in refs and not (mine and mine(p))] + new:
        h = (p["ref"], p["section"], p["text"])
        if h not in seen and p["licence"] in OPEN:
            seen.add(h)
            rows.append(p)
    return rows


def changes(old: list[dict], new: list[dict]) -> str:
    """What came in, changed and went, by document."""
    def docs(rows):
        d = {}
        for p in rows:
            d.setdefault(p["ref"], [p["source"], p["grade"], p["title"], []])[3].append(p["text"])
        return d
    a, b, lines = docs(old), docs(new), []
    for word, refs in (("in", [r for r in b if r not in a]), ("changed", [r for r in b if r in a and sorted(a[r][3]) != sorted(b[r][3])]), ("out", [r for r in a if r not in b])):
        d = a if word == "out" else b
        kinds = {}
        for r in refs:
            kinds.setdefault(f"{d[r][0]}, {d[r][1]}", []).append(d[r][2])
        lines += [f"  {word}: {len(t)} {k} ({'; '.join(x[:50] for x in t[:4])}{' …' if len(t) > 4 else ''})" for k, t in kinds.items()]
    return "\n".join(lines) or "  nothing changed"


def install(rows: list[dict], gaps: dict | None = None, medicines: dict | None = None, failures: list[str] = (), took: float = 0.0) -> None:
    old = current()
    print(changes(old, rows), flush=True)
    write(rows, medicines if medicines is not None else json.loads(gzip.decompress((OUT / "medicines.json.gz").read_bytes())),
          read_gaps() if gaps is None else gaps, list(failures), took)


async def search_for(terms: str) -> list[dict]:
    found, report = await ingest.live(terms)
    print(f"  {terms}: {len({p['ref'] for p in found})} documents; " + ", ".join(f"{k} {v}" for k, v in report.items()), flush=True)
    return found


async def grow(names: list[str], refresh: bool) -> None:
    t0, rows, gaps = time.time(), current(), read_gaps()
    for name in names:
        if name == "gaps":
            for g in gaps:
                found = await search_for(g)
                rows = merge(rows, found)
                gaps[g].update(passages=len(found), tried=date.today().isoformat())
            continue
        s = SOURCES[name]
        got = await s.fetch(refresh)
        if not got:
            sys.exit(f"{name} gave nothing, so nothing was changed")
        rows = merge(rows, got, s.mine if s.whole else None)
    install(rows, gaps, took=time.time() - t0)


async def add(terms: list[str]) -> None:
    rows = current()
    for t in terms:
        rows = merge(rows, await search_for(ingest.safe_terms(t)))
    install(rows)


async def retracted(refs: list[str]) -> set[str]:
    """Which of these articles Europe PMC now marks as retracted or withdrawn."""
    out = set()
    parts = [refs[i:i + 80] for i in range(0, len(refs), 80)]
    answers, bad = await pool("retractions", [(n, lambda p=p: net.get_json(ingest.status_url(p))) for n, p in enumerate(parts)], 4)
    if bad:
        sys.exit(f"{len(bad)} of {len(parts)} checks failed, so nothing was changed: {bad[0]}")
    for got in answers.values():
        out |= {r for x in got["resultList"]["result"] for r in (x.get("pmcid"), f"PMID{x.get('pmid')}")}
    return out & set(refs)


async def prune() -> None:
    rows = current()
    refs = list(dict.fromkeys(p["ref"] for p in rows if p["source"] == "Europe PMC"))
    gone = await retracted(refs)
    print(f"{len(refs)} articles checked, {len(gone)} retracted")
    if gone:
        install([p for p in rows if p["ref"] not in gone])


async def build(a) -> None:
    t0, failures = time.time(), []
    topics = await medlineplus(a.refresh)
    names = list(dict.fromkeys(p["title"] for p in topics))
    print(f"MedlinePlus: {len(names)} topics", flush=True)
    orange = parse_orange(await cached(ORANGE, a.refresh, "orange"), date.today())
    ranked = [k for k, v in sorted(orange.items(), key=lambda kv: -kv[1]["generics"]) if v["generics"] and ";" not in k]
    meds = list(dict.fromkeys([m.strip() for m in EXTRA_MEDICINES] + [base_name(k) for k in ranked]))[:a.medicines]
    print(f"Orange Book: {len(orange)} ingredients; asking for {len(meds)} labels", flush=True)
    gaps = read_gaps()
    if a.topics:
        names, meds = names[:a.topics], meds[:a.topics]

    async def epmc(terms, size):
        got = ingest.parse_epmc(json.loads(await cached(ingest.epmc_url(terms, size), a.refresh, "epmc") or b"{}"))
        if len({p["ref"] for p in got}) < 3:
            refs = {p["ref"] for p in got}
            got += [p for p in ingest.parse_epmc(json.loads(await cached(ingest.epmc_url(terms, size, strong=False), a.refresh, "epmc") or b"{}"))
                    if p["ref"] not in refs]
        return got

    async def label(name):
        from urllib.parse import quote
        t = ingest.safe_terms(name)
        q = f'openfda.generic_name:"{t}" AND _exists_:openfda.application_number'
        got = ingest.parse_label(json.loads(await cached(f"{ingest.FDA}?search={quote(q)}&limit=8", a.refresh, "fda") or b"{}"))
        single = [p for p in got if "," not in p["title"].split(" (")[0].split(":")[0] and " and " not in p["title"]]
        keep = list(dict.fromkeys(p["ref"] for p in (single or got)))[:2]
        return [p for p in got if p["ref"] in keep]

    topic_terms = lambda n: ingest.safe_terms(re.sub(r"\(.*?\)|\b(and|or|the|of|in|your|disorders?|diseases?)\b", " ", n, flags=re.I), 4)  # noqa: E731
    jobs = [(f"topic {n}", lambda n=n: epmc(topic_terms(n), a.articles)) for n in names if topic_terms(n)]
    jobs += [(f"extra {n.strip()}", lambda n=n: epmc(n.strip(), a.articles * 2)) for n in EXTRA_TOPICS]
    jobs += [(f"gap {n}", lambda n=n: epmc(n, a.articles * 2)) for n in gaps]
    arts, bad = await pool("Europe PMC", jobs, 4)
    failures += bad
    labs, bad = await pool("openFDA", [(m, lambda m=m: label(m)) for m in dict.fromkeys([*meds, *gaps])], 3)
    failures += bad
    for g in gaps:
        gaps[g]["passages"] = len(arts.get(f"gap {g}", [])) + len(labs.get(g, []))
        gaps[g]["tried"] = date.today().isoformat()

    rows = [] if a.topics else current()
    for name, got in (("medlineplus", topics), ("nhs", nhs.rows()), ("firstaid", firstaid.passages()), ("exercises", exercises.rows())):
        if got:
            rows = merge(rows, got, SOURCES[name].mine)
    rows = merge(rows, [p for k in labs for p in labs[k]], lambda p: p["grade"] == "label")      # a label's newer version has another number
    rows = merge(rows, [p for k in arts for p in arts[k]] + ([] if a.topics else [p for name in ("guidelines", "sports", "cleanstudies") for p in await SOURCES[name].fetch(a.refresh)]))
    if not a.topics and (gone := await retracted(list(dict.fromkeys(p["ref"] for p in rows if p["source"] == "Europe PMC")))):
        print(f"retracted since: {len(gone)}")
        rows = [p for p in rows if p["ref"] not in gone]
    install(rows, gaps, orange, failures, time.time() - t0)


def write(rows: list[dict], medicines: dict, gaps: dict, failures: list[str], took: float) -> None:
    tmp = OUT.with_name("corpus.new")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    rows = [{**p, "aka": exercises.also(p["title"])} if p["source"] == "Europe PMC" else p for p in rows]
    keys = list(dict.fromkeys((p["source"], p["licence"]) for p in rows))
    sources = [{"name": s, "licence": l, "count": sum((p["source"], p["licence"]) == (s, l) for p in rows)} for s, l in keys]
    passages = [[keys.index((p["source"], p["licence"])) if f == "source" else p.get(f, "") for f in rag.FIELDS] for p in rows]
    raw = json.dumps({"sources": sources, "passages": passages}, ensure_ascii=False, separators=(",", ":")).encode()
    (tmp / "passages.json.gz").write_bytes(gzip.compress(raw, 9, mtime=0))
    np.savez_compressed(tmp / "bm25.npz", **rag.bm25_arrays(passages))
    (tmp / "medicines.json.gz").write_bytes(gzip.compress(json.dumps(medicines, separators=(",", ":")).encode(), 9, mtime=0))
    grades = {g: sum(p["grade"] == g for p in rows) for g in rag.GRADES}
    meta = {"version": "3.0.0", "standard": "ragesearch/1", "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "count": len(rows),
            "documents": len({p["ref"] for p in rows}), "sha256": hashlib.sha256(raw).hexdigest(), "sources": sources, "grades": grades, "topics": sum(1 for r in {p["ref"].split("/")[0] for p in rows if p["grade"] == "reference"}),
            "medicines": len(medicines), "gaps": {"queued": len(gaps), "answered": sum(bool(g.get("passages")) for g in gaps.values())},
            "failures": len(failures)}
    (tmp / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    (tmp / "gaps.json").write_text(json.dumps(gaps, indent=1, sort_keys=True) + "\n")
    problems = verify(tmp)
    if problems:
        sys.exit("build NOT installed:\n  " + "\n  ".join(problems))
    shutil.rmtree(OUT, ignore_errors=True)
    tmp.rename(OUT)
    (ROOT / "build").mkdir(exist_ok=True)
    (ROOT / "build" / "failures.txt").write_text("\n".join(failures))
    print(f"installed corpus/: {len(rows)} passages in {took:.0f}s; {len(failures)} lookups failed (build/failures.txt)")
    stats()


def verify(folder: Path = OUT) -> list[str]:
    bad = []
    ix = rag.load_local(folder)
    for p in ix.passages:
        r = dict(zip(rag.FIELDS, p))
        if r["grade"] not in rag.GRADES or not r["url"].startswith("https://") or not r["ref"] or not r["cite"]:
            bad.append(f"incomplete passage {r['ref']} {r['title'][:50]}")
    bad += [f"licence not open: {s}" for s in ix.sources if s["licence"] not in OPEN]
    raw = gzip.decompress((folder / "passages.json.gz").read_bytes())
    if hashlib.sha256(raw).hexdigest() != ix.meta["sha256"]:
        bad.append("sha256 does not match meta.json")
    if len(ix.offsets) != len(ix.vocab) + 1 or ix.N != ix.meta["count"]:
        bad.append("index does not match passages")
    mb = sum(f.stat().st_size for f in folder.iterdir()) / 1e6
    if mb > MAX_MB:
        bad.append(f"{mb:.1f} MB is over the {MAX_MB} MB budget")
    return bad[:20]


def stats() -> None:
    m = json.loads((OUT / "meta.json").read_text())
    print(json.dumps({k: m[k] for k in ("built", "count", "documents", "sources", "grades", "medicines", "gaps", "failures")}, indent=1))
    print({f.name: f"{f.stat().st_size / 1e6:.2f} MB" for f in sorted(OUT.iterdir())})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--refresh", action="store_true")
    b.add_argument("--topics", type=int, default=0, help="limit topics and medicines (trial build)")
    b.add_argument("--medicines", type=int, default=420)
    b.add_argument("--articles", type=int, default=6, help="articles asked for per topic")
    g = sub.add_parser("gaps")
    g.add_argument("--issues", action="store_true")
    g.add_argument("--add", nargs="*")
    r = sub.add_parser("grow", help="; ".join(f"{k}: {s.about}" for k, s in SOURCES.items()))
    r.add_argument("names", nargs="+", choices=[*SOURCES, "gaps"])
    r.add_argument("--refresh", action="store_true")
    sub.add_parser("add").add_argument("terms", nargs="+")
    sub.add_parser("prune")
    sub.add_parser("stats")
    sub.add_parser("verify")
    a = ap.parse_args()
    if a.cmd == "build":
        asyncio.run(build(a))
    elif a.cmd == "gaps":
        asyncio.run(gaps_cmd(a))
    elif a.cmd == "grow":
        asyncio.run(grow(a.names, a.refresh))
    elif a.cmd == "add":
        asyncio.run(add(a.terms))
    elif a.cmd == "prune":
        asyncio.run(prune())
    elif a.cmd == "stats":
        stats()
    else:
        bad = verify()
        print("\n".join(bad) or "corpus verified")
        sys.exit(bool(bad))


if __name__ == "__main__":
    main()
