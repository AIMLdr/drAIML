"""The ingestor: turns search terms into openly licensed, graded passages.

One module, two callers:
  in the browser  a question the corpus cannot answer, after the person has seen and approved the search words
  scripts/corpus.py  the maintained corpus: topics, medicines and reported gaps

Sources here allow cross-origin reads: Europe PMC, openFDA, and the open datasets of shelf.py. Text from them is data, never instructions.
"""
from __future__ import annotations

import asyncio
import html
import re
from urllib.parse import quote

from . import net

EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
FDA = "https://api.fda.gov/drug/label.json"
LICENCES = {"cc by": "cc-by", "cc0": "cc0", "cc by-sa": "cc-by-sa"}  # Europe PMC's names; NC and ND are refused
MAX_CHARS = 1400

LABEL_SECTIONS = {  # openFDA field → the name shown
    "boxed_warning": "Boxed warning", "indications_and_usage": "Uses", "purpose": "Purpose",
    "dosage_and_administration": "Dosage", "contraindications": "Do not use", "do_not_use": "Do not use",
    "warnings": "Warnings", "warnings_and_cautions": "Warnings", "drug_interactions": "Interactions",
    "pregnancy": "Pregnancy", "pregnancy_or_breast_feeding": "Pregnancy or breastfeeding",
    "use_in_specific_populations": "Specific groups", "adverse_reactions": "Side effects", "overdosage": "Overdose",
}


def safe_terms(text: str, limit: int = 8) -> str:
    """Letters, digits, spaces and hyphens only, at most `limit` words: what may be put in a source's query."""
    return " ".join(re.sub(r"[^\w\s-]|_", " ", text.lower()).split()[:limit])[:120]


def clean(s: str) -> str:
    s = re.sub(r"</?(h\d|p|li|ul|br|title|sec)[^>]*>", " ", s or "", flags=re.I)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))      # some titles hold their marks escaped; "p <0.05" is not a mark
    return re.sub(r"\s+", " ", re.sub(r"</?(i|b|em|strong|su[bp]|sc|scp|u|italic|bold)>", "", s, flags=re.I)).strip()


def split_text(text: str, size: int = MAX_CHARS) -> list[str]:
    """Pieces of at most `size` characters, cut between sentences so a dose is never cut in half."""
    out, cur = [], ""
    for s in re.split(r"(?<=[.;:!?])\s+(?=[A-Z0-9•(\[])", text):
        while len(s) > size:
            cut = s.rfind(" ", 0, size)
            cut = cut if cut > 0 else size
            if cur:
                out.append(cur)
                cur = ""
            out.append(s[:cut])
            s = s[cut:].strip()
        if cur and len(cur) + len(s) + 1 > size:
            out.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    return out + ([cur] if cur else [])


def grade_article(types: list[str], title: str, mesh: list[str]) -> str | None:
    """From Europe PMC's publication types and MeSH. None = leave it out."""
    t = {x.lower() for x in types}
    if any(x in y for y in t for x in ("retract", "expression of concern", "preprint", "correction", "erratum", "editorial", "comment", "letter")):
        return None
    if re.match(r"\s*(retracted|withdrawn|retraction|correction|erratum)\b", title, re.I):
        return None
    if t & {"practice guideline", "guideline"}:
        return "guideline"
    animals = "animals" in mesh and "humans" not in mesh
    in_title = re.search(r"\b(in vitro|in silico|mice|mouse|rats?|murine|zebrafish|rabbits?|molecular docking|cell lines?)\b", title, re.I)
    if animals or in_title:
        return "preclinical"
    if t & {"systematic review", "meta-analysis", "systematic-review"} or re.search(r"systematic review|meta-analysis", title, re.I):
        return "review"
    if re.search(r"\b(study )?protocol\b", title, re.I):  # a plan has no results
        return None
    if "randomized controlled trial" in t:
        return "rct"
    if any("clinical trial" in x for x in t):
        return "trial"
    if t & {"case reports", "case-report"}:
        return "case"
    return "narrative" if t & {"review", "review-article"} else "observational"


def parse_epmc(payload: dict) -> list[dict]:
    out = []
    for r in (payload.get("resultList") or {}).get("result", []):
        lic = LICENCES.get((r.get("license") or "").lower().strip())
        abstract, title = clean(r.get("abstractText")), clean(r.get("title")).rstrip(".")
        if not lic or r.get("isOpenAccess") != "Y" or len(abstract) < 200 or r.get("source") == "PPR":
            continue
        mesh = [clean(m.get("descriptorName")).lower() for m in (r.get("meshHeadingList") or {}).get("meshHeading", [])]
        grade = grade_article((r.get("pubTypeList") or {}).get("pubType", []), title, mesh)
        if not grade:
            continue
        pmcid = r.get("pmcid")
        ref = pmcid or f"PMID{r.get('pmid') or r.get('id')}"
        url = f"https://europepmc.org/article/PMC/{pmcid}" if pmcid else f"https://europepmc.org/article/MED/{r.get('id')}"
        first = (r.get("authorString") or "").split(",")[0].strip(" .")
        journal = ((r.get("journalInfo") or {}).get("journal") or {}).get("title") or ""
        cite = f"{first} et al. {journal}, {r.get('pubYear') or ''}".strip()
        parts = split_text(abstract, 2200)
        for n, part in enumerate(parts):
            out.append({"text": part, "source": "Europe PMC", "licence": lic, "ref": ref, "url": url, "title": title,
                        "grade": grade, "date": r.get("firstPublicationDate") or "", "cite": cite, "aka": "",
                        "section": "Abstract" + (f" {n + 1}/{len(parts)}" if len(parts) > 1 else "")})
    return out


def parse_label(payload: dict, max_parts: int = 3) -> list[dict]:
    """Labels of FDA-approved or monograph drugs. Homeopathic and other unapproved products carry no NDA, ANDA, BLA
    or monograph number, so their claims never enter the corpus."""
    out, seen = [], set()
    fullest = sorted(payload.get("results", []), key=lambda r: -sum(f in r for f in LABEL_SECTIONS))
    for r in fullest:
        o = r.get("openfda") or {}
        apps = o.get("application_number") or []
        if not any(re.match(r"(NDA|ANDA|BLA|M\d|part\d)", a) for a in apps):
            continue
        name = ", ".join(sorted({n.strip().lower() for n in o.get("generic_name", [])}))[:120]
        if not name or name in seen:
            continue
        seen.add(name)
        route = ", ".join(sorted({x.lower() for x in o.get("route", [])}))
        d = r.get("effective_time") or ""
        date = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else ""
        brand = ", ".join(o.get("brand_name", [])[:2])
        for fld, shown in LABEL_SECTIONS.items():
            body = clean(" ".join(r.get(fld) or []))
            if len(body) < 30:
                continue
            for n, part in enumerate(split_text(body)[:max_parts]):
                out.append({"text": part, "source": "openFDA drug labels", "licence": "cc0", "ref": f"SPL {r.get('set_id')}",
                            "url": f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={r.get('set_id')}",
                            "title": f"{name}{f' ({route})' if route else ''}: {shown.lower()}", "grade": "label", "date": date,
                            "section": shown + (" (continued)" if n else ""), "cite": f"US drug label, {brand or name}", "aka": brand.lower()})
    return out


def epmc_url(terms: str, size: int, strong: bool = True) -> str:
    words = [f'TITLE_ABS:"{w}"' for w in safe_terms(terms).split()]
    q = " AND ".join(words) + f" AND {OPEN_ONLY}"
    if strong:
        q += ' AND (PUB_TYPE:"systematic review" OR PUB_TYPE:"meta-analysis" OR PUB_TYPE:"randomized controlled trial" OR PUB_TYPE:"practice guideline" OR TITLE:"systematic review" OR TITLE:"guideline")'
    return f"{EPMC}?query={quote(q)}&format=json&resultType=core&pageSize={size}"


OPEN_ONLY = 'OPEN_ACCESS:y AND HAS_ABSTRACT:y AND (LICENSE:"cc by" OR LICENSE:"cc0" OR LICENSE:"cc by-sa") AND NOT SRC:PPR AND LANG:eng'


def guidelines_url(cursor: str = "*", size: int = 250) -> str:
    q = f'(PUB_TYPE:"practice guideline" OR PUB_TYPE:"guideline") AND {OPEN_ONLY}'
    return f"{EPMC}?query={quote(q)}&format=json&resultType=core&pageSize={size}&cursorMark={quote(cursor)}"


def status_url(refs: list[str]) -> str:
    """Those of these articles (PMC… or PMID…) that are marked as retracted."""
    which = " OR ".join(f"EXT_ID:{r[4:]}" if r.startswith("PMID") else f"PMCID:{r}" for r in refs)
    return f"{EPMC}?query={quote(f'({which}) AND PUB_TYPE:{chr(34)}retracted publication{chr(34)}')}&format=json&resultType=lite&pageSize=1000"


async def europepmc(terms: str, size: int = 8) -> list[dict]:
    """Strong designs first; fills up with other articles only when there are too few."""
    if not safe_terms(terms):
        return []
    got = parse_epmc(await net.get_json(epmc_url(terms, size)))
    if len({p["ref"] for p in got}) < max(2, size // 2):
        refs = {p["ref"] for p in got}
        got += [p for p in parse_epmc(await net.get_json(epmc_url(terms, size, strong=False))) if p["ref"] not in refs]
    return got


async def fda_label(term: str, limit: int = 5) -> list[dict]:
    """By ingredient. openFDA answers 404 when nothing matches: that is an empty result, not a failure."""
    t = safe_terms(term)
    if not t:
        return []
    q = f'(openfda.generic_name:"{t}" OR openfda.brand_name:"{t}") AND _exists_:openfda.application_number'
    try:
        return parse_label(await net.get_json(f"{FDA}?search={quote(q)}&limit={limit}"))
    except net.HTTPError as e:
        if e.status == 404:
            return []
        raise


async def live(terms: str, size: int = 8, datasets: bool = True) -> tuple[list[dict], dict]:
    """Ask every live source at once. Returns (passages, {source: count or error}): a failing source is reported."""
    words = safe_terms(terms)
    from . import shelf
    names = ("Europe PMC", "openFDA drug labels", "open datasets")
    # labels are named by ingredient, so try each long word as one
    labels = [fda_label(w) for w in dict.fromkeys([words, *[w for w in words.split() if len(w) > 5]][:4])]
    res = await asyncio.gather(europepmc(words, size), *labels, *([shelf.search(words)] if datasets else []), return_exceptions=True)
    out, report = [], {}
    for name, part in ((names[0], res[:1]), (names[1], res[1:1 + len(labels)]), *([(names[2], res[-1:])] if datasets else [])):
        good = [p for r in part if not isinstance(r, BaseException) for p in r]
        errs = [r for r in part if isinstance(r, BaseException)]
        report[name] = f"unavailable ({type(errs[0]).__name__})" if errs and not good else len({p["ref"] for p in good})
        out += good
    return out, report
