"""List every open medical model and dataset on the Hugging Face Hub → directory/directory.json.gz

    python3 scripts/build_directory.py            about 30 minutes; standard library only, no token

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
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from draiml.licences import is_open, licence_of  # noqa: E402

HUB = "https://huggingface.co/api/"
CACHE = ROOT / "build" / "cache" / "hub"
TAGS = ["medical", "medicine", "healthcare", "health", "clinical", "biomedical", "radiology", "pathology", "medical-imaging",
        "mental-health", "drug-discovery", "pubmed", "ehr"]
WORDS = ["medical", "clinical", "biomed", "radiology", "pubmed", "medicine", "healthcare", "meditron", "dermatology", "oncology",
         "pathology", "ecg", "x-ray", "icd10", "physiotherapy", "mental-health", "drug", "dental", "disease", "cancer", "nursing"]
NAME = re.compile(r"medic|clinic|biomed|biobert|biogpt|health|radiolog|patholog|pubmed|\bpmc|mimic-?(iii|iv|cxr|3|4)|meditron|patient|disease|cancer|"
                  r"tumou?r|diagnos|surg|dermat|\becg|x-?ray|\bmri\b|psychiat|psycholog|psychother|nurs(e|ing)|pharma|\bdrug|dental|retina|"
                  r"histolog|histopath|icd-?(9|10|11)|physio|hospital|therap|symptom|oncolog|healthbench|doctor", re.I)
UNSUITED = re.compile(r"abliterat|uncensor|heretic|roleplay|\brp\b|personalityengine|nsfw|derestrict", re.I)
COPY = re.compile(r"gguf|ggml|gptq|\bawq\b|exl2|-mlx|mlx-|[-_](4|8|6)bit|bnb|onnx|openvino|[-_]i1$|fp8|imatrix", re.I)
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


def crawl(kind: str, **params) -> list[dict]:
    expand = ["cardData", "tags", "downloads", "likes", "gated", "lastModified"] + (["pipeline_tag"] if kind == "models" else [])
    url = f"{HUB}{kind}?{urllib.parse.urlencode({**params, 'sort': 'downloads', 'limit': 500})}" + "".join(f"&expand[]={e}" for e in expand)
    out = []
    while url:
        rows, link = get(url)
        out += rows or []
        m = re.search(r'<([^>]+)>; rel="next"', link)
        url = m.group(1) if m else None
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


def collect(kind: str) -> dict[str, dict]:
    f = CACHE / f"{kind}.json"
    if f.exists() and time.time() - f.stat().st_mtime < 2 * 86400:
        return json.loads(f.read_text())
    found: dict[str, dict] = {}
    for params in [{"filter": t} for t in TAGS] + [{"search": w} for w in WORDS]:
        rows = crawl(kind, **params)
        found.update({r["id"]: r for r in rows})
        print(f"  {kind} {params}: {len(rows)}, {len(found)} in all", flush=True)
    f.write_text(json.dumps(found))
    return found


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    out = {"built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "fields": ["id", "licence", "downloads", "likes", "task", "updated", "named", "bases_known"],
           "left_out": {}}
    for kind in ("models", "datasets"):
        found, one, left, rows = collect(kind), kind[:-1], Counter(), []
        chain = Chain(found) if one == "model" else None
        for x in found.values():
            named = bool(NAME.search(x["id"].split("/")[-1]))
            if not named and not set(TAGS) & set(x.get("tags") or []):
                left["not medical"] += 1
            elif UNSUITED.search(x["id"]):
                left["uncensored or role-play"] += 1
            elif one == "model" and (COPY.search(x["id"]) or any(t.startswith("base_model:quantized:") for t in x.get("tags") or [])):
                left["quantised copies"] += 1
            elif not licence_of(x):
                left["no licence stated"] += 1
            elif not is_open(licence_of(x), one):
                left["licence not open"] += 1
            elif x.get("gated"):
                left["gated"] += 1
            else:
                state = chain.ok(x) if chain else "open"
                if state == "closed":
                    left["base model not open"] += 1
                    continue
                task = x.get("pipeline_tag") or next((t.split(":", 1)[1] for t in x.get("tags") or [] if t.startswith("task_categories:")), "")
                rows.append([x["id"], licence_of(x), x.get("downloads") or 0, x.get("likes") or 0, task, (x.get("lastModified") or "")[:7], int(named), int(state == "open")])
        if chain:
            chain.save()
        rows.sort(key=lambda r: (-r[3], -r[2], r[0]))
        out[kind], out["left_out"][kind] = rows, dict(left.most_common())
        print(f"{kind}: {len(rows)} listed; left out {dict(left.most_common())}", flush=True)
    (ROOT / "directory").mkdir(exist_ok=True)
    p = ROOT / "directory" / "directory.json.gz"
    p.write_bytes(gzip.compress(json.dumps(out, separators=(",", ":"), ensure_ascii=False).encode(), 9, mtime=0))
    (ROOT / "directory" / "meta.json").write_text(json.dumps({"built": out["built"], "models": len(out["models"]), "datasets": len(out["datasets"]), "left_out": out["left_out"]}, indent=1) + "\n")
    print(f"wrote {p.name}: {p.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
