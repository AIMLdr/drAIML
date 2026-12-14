"""Exercises as steps a person can follow, for the physiotherapy side of the corpus.

    python scripts/exercises.py fetch [--refresh]    copy the pages and the manual into build/cache/exercises
    python scripts/exercises.py show [words]         print the passages whose title holds these words
    python scripts/corpus.py grow exercises          put them in the corpus

NHS website, Live Well: exercise, pain and bone health pages. Open Government Licence v3.0 (text only). The wording is not changed. Steps under
a picture are read too, and each exercise carries its own page's caution, because a passage is shown on its own.
US Army, ATP 7-22.02, Holistic Health and Fitness Drills and Exercises: a US government work, "approved for public release; distribution
unlimited". Parade commands and mentions of figures are taken out. Left out: formations, climbing, carrying, landmine, military movement, and
pregnancy, where the NHS and NIH pages are the better source.
"""
from __future__ import annotations

import gzip
import json
import re
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import firstaid  # noqa: E402
import nhs  # noqa: E402

CACHE = nhs.ROOT / "build/cache/exercises"
HUBS = ("live-well/exercise", "live-well/pain", "live-well/bone-health")
SKIP = re.compile(r"how-to-videos|about-our-videos")
MANUAL = "https://armypubs.army.mil/epubs/DR_pubs/DR_a/ARN45013-ATP_7-22.02-001-WEB-4.pdf"
CARE = re.compile(r"\b(injur\w+|pain|pregnan\w+|medical advice|GP|health professional|healthcare professional|physiotherapist|suitable)\b")
STEPS = ("balance-exercises", "sitting-exercises", "strength-exercises", "flexibility-exercises", "how-to-stretch-after-exercising", "how-to-warm-up-before-exercising", "knee-exercises-for-runners")   # pages where every part is an exercise


class Page(firstaid.Page):
    """The same reader, but the words under a picture are text: on these pages they are the steps."""
    def handle_starttag(self, tag, attrs):
        if tag == "figure":
            return
        super().handle_starttag("p" if tag == "figcaption" else tag, attrs)

    def handle_endtag(self, tag):
        if tag != "figure":
            super().handle_endtag("p" if tag == "figcaption" else tag)


def fetch(refresh: bool = False, wait: float = 1.0) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    robots = nhs.urllib.robotparser.RobotFileParser()
    robots.parse(nhs.get(f"{nhs.SITE}/robots.txt").decode("utf-8", "replace").splitlines())
    paths = []
    for hub in HUBS:
        raw = nhs.get(f"{nhs.SITE}/{hub}/").decode("utf-8")
        paths += re.findall(rf'href="(?:{nhs.SITE})?/({hub}/[a-z0-9-]+)/"', raw)
    for path in dict.fromkeys(paths):
        f = CACHE / (path.replace("/", "~") + ".json.gz")
        if SKIP.search(path) or f.exists() and not refresh or not robots.can_fetch("drAIML", f"{nhs.SITE}/{path}/"):
            continue
        time.sleep(wait)
        raw = nhs.get(f"{nhs.SITE}/{path}/").decode("utf-8")
        main = re.search(r"(?s)<main.*?</main>", raw)
        f.write_bytes(gzip.compress(json.dumps({"path": path, "copied": date.today().isoformat(), "main": main[0] if main else "", "names": [], "also": []}, ensure_ascii=False).encode()))
        print(path, flush=True)
    pdf = CACHE / "atp.pdf"
    if refresh or not pdf.exists():
        pdf.write_bytes(nhs.get(MANUAL))
    (CACHE / "atp.txt").write_bytes(subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True).stdout)


def live_well() -> list[dict]:
    out = []
    for f in sorted(CACHE.glob("live-well~*.json.gz")):
        page = json.loads(gzip.decompress(f.read_bytes()))
        rows = nhs.passages(page, reader=Page())
        about = "\n".join(r["text"] for r in rows if r["section"].startswith("About"))
        care = " ".join(x for x in re.split(r"(?<=[.!?])\s+", about) if CARE.search(x) and re.search(r"\b(stop|check|not suitable|talk to|get advice|should not|if you have|before)\b", x, re.I))
        for r in rows:
            name = re.sub(r"^\d+\. | \d+/\d+$|[:–?].*$", "", r["section"]).strip()
            r["text"] = r["text"].replace("Shot by NHS Choices\n", "")
            if r["section"].startswith(("About", "Couch")) or not page["path"].endswith(STEPS):
                r["aka"] = "exercise" if name == "About" else f"{name}; exercise"
            else:
                r["grade"], r["aka"] = "exercise", f"{name}; exercise"
                r["text"] = f"{re.sub(r' [0-9]+/[0-9]+$', '', r['section'])}:\n{r['text']}" + (f"\n{care}" if care and care not in r["text"] else "")
            out.append(r)
    return out


CHAPTERS = {2: "Positions", 3: "Warm-up (preparation drill)", 4: "Hip, shoulder and core stability", 5: "Conditioning", 7: "Running drills", 9: "Medicine ball", 10: "Suspension trainer",
            13: "Strength circuit", 14: "Free weights", 15: "Strength machines", 16: "Cool-down and stretching (recovery drill)", 17: "Joint checks and mobility"}
GRIPS = ("CLOSED", "OPEN", "UNDERHAND", "OVERHAND", "NEUTRAL", "HOOK")
NOT_USED = re.compile(r"DRILL|^(HANDS |INFANTRY|BATTLE|POSITIONS|GRIPS|STRENGTH TRAINING|FREE WEIGHT|PREVENTIVE)")      # introductions, and games of the drill square
HEADING = re.compile(r"^\s{0,12}\+?(?:\d{1,2}\. ?)?\+?([A-Z0-9][A-Z0-9 \-’'¼½()/]{2,})$")
FURNITURE = re.compile(r"ATP 7-22\.02|^\s*Chapter \d+\s*$|^\s*\+?Figures? \d+-\d+\.|^\s*\+?[A-Z][\w ,-]*(?:Drills?|Training|Machines?|Circuit|Grips|Exercises)\s*$|intentionally left blank|^\s*\d{2} \w+ 20\d\d|^\s*\d+-\d+\s*$|^\s*(PMCS )?CAUTION\s*$")
COMMAND = re.compile(r"(?:On the commands?(?: of)?|When commanded|At the command),? ?“[^”]*”,? ?(?:and )?|\(?(?:see|See) figures? [^).]*\)?|^\+?\d+-\d+\. |[^.:\n]*\bconduct (?:the|this) (?:movement|exercise)[^.:\n]*formation[^.:\n]*[.:]", re.M)
ABOUT_FIGURES = re.compile(r"[^.:]*\b[Ff]igures? \d+-\d+[^.:]*[.:] ?|[^.]*\b(?:[Dd]emonstration videos|Army Registry|https?:)[^.]*\.(?:[a-z/].*)?")


def manual(text: str | None = None) -> list[dict]:
    """The exercises of the US Army manual, one passage or more each."""
    text = text if text is not None else (CACHE / "atp.txt").read_text(encoding="utf-8")
    found, name, modified, lines = [], "", False, []

    def done():
        body = "\n".join(lines)
        if m := re.search(r"^\+?(\d+)-\d+\. ", body, re.M):
            chapter = int(m[1])
            if chapter in CHAPTERS and name:
                found.append((chapter, name, body))

    for line in re.split(r"\n\s*\+?Glossary\s*\n(?=\s*SECTION I\b)", text)[0].split("\n"):
        if FURNITURE.search(line) or not line.strip():
            continue
        line = line.replace("\f", "")
        if m := HEADING.match(line.rstrip()):
            done()
            name, lines = m[1].strip(), []
            continue
        x = line.strip()
        if x.startswith("⚫") or re.match(r"\+?\d+-\d+\. ", x) or not lines:
            lines.append(x.lstrip("⚫ "))
        else:
            lines[-1] += ("" if re.search(r"[a-z]-$", lines[-1]) else " ") + x
    done()
    out, seen = [], set()
    for chapter, name, body in found:
        steps = []
        for x in body.split("\n"):
            x = re.sub(r"\s+", " ", ABOUT_FIGURES.sub("", COMMAND.sub("", x))).strip(" ,")
            x = re.sub(r"([a-z])\.([A-Z])", r"\1. \2", x)
            if len(x) > 12:
                steps.append(x[0].upper() + x[1:])
        title = re.sub(r"\b(Bmi|Aft|I-t-y)\b", lambda m: m[0].upper(), name.capitalize())
        title = re.sub(r"^([iltwyv])([ -])", lambda m: m[1].upper() + m[2], title, flags=re.I)
        if chapter == 2 and name != "POSITIONS":
            title += " grip" if name in GRIPS else " position"
        if chapter == 17:
            title = f"{title}: joint check and mobility exercise"
        if sum(map(len, steps)) < 120 or NOT_USED.search(name) or (title, chapter) in seen:
            continue
        seen.add((title, chapter))
        parts = [""]
        for x in steps:                                        # the steps stay whole lines, and in order
            if parts[-1] and len(parts[-1]) + len(x) > nhs.SIZE:
                parts.append("")
            parts[-1] = f"{parts[-1]}\n{x}".strip()
        for n, part in enumerate(parts):
            out.append({"text": part, "source": "US Army fitness manual", "licence": "us-public-domain", "ref": f"ATP 7-22.02 {chapter} {title}", "url": MANUAL, "title": title, "grade": "exercise",
                        "date": "2025-05-28", "aka": "exercise", "section": CHAPTERS[chapter] + (f" {n + 1}/{len(parts)}" if len(parts) > 1 else ""),
                        "cite": "US Army, ATP 7-22.02, written for fit soldiers. Parade commands left out"})
    return out


def rows() -> list[dict]:
    return live_well() + manual()


# What to ask Europe PMC for: the injuries and methods of sports therapy, beyond MedlinePlus's topics.
STUDIES = """ankle sprain exercise rehabilitation|ankle sprain return sport|chronic ankle instability|ankle taping bracing|plantar heel pain exercise|calf strain|hamstring strain rehabilitation|nordic hamstring injury prevention|
medial tibial stress syndrome|patellofemoral pain exercise|knee osteoarthritis exercise|quadriceps strengthening|anterior cruciate ligament rehabilitation|anterior cruciate ligament injury prevention|meniscal tear exercise|
patellar tendinopathy exercise|achilles tendinopathy exercise|iliotibial band syndrome|hip osteoarthritis exercise|greater trochanteric pain exercise|gluteal tendinopathy|groin pain athletes|adductor strengthening groin injury|
hip arthroplasty rehabilitation|knee arthroplasty rehabilitation|low back pain exercise|sciatica exercise|core stability low back pain|neck pain exercise|whiplash exercise|scoliosis exercise|frozen shoulder physiotherapy|adhesive capsulitis exercise|
rotator cuff exercise|subacromial pain exercise|shoulder dislocation rehabilitation|shoulder injury prevention athletes|lateral epicondylitis exercise|medial epicondylitis|ulnar collateral ligament elbow|carpal tunnel nerve gliding|
distal radius fracture rehabilitation|hand osteoarthritis exercise|de quervain tenosynovitis|falls prevention exercise|resistance training older adults|stretching flexibility range motion|warm-up injury prevention|foam rolling|
delayed onset muscle soreness|muscle cramps exercise|sport concussion return|concussion aerobic exercise|bone stress injury runners|running injury prevention|overtraining syndrome athletes|training load injury|couch running beginners|
exercise pregnancy|pelvic floor muscle training|stroke exercise rehabilitation|parkinson disease exercise|osteoporosis exercise|axial spondyloarthritis exercise|fibromyalgia exercise|hypermobility exercise|pulmonary rehabilitation|
cardiac rehabilitation exercise|neuromuscular training youth sport|plyometric training|blood flow restriction training|isometric exercise tendon pain|eccentric exercise tendinopathy|massage sports recovery|cold water immersion recovery|
cryotherapy soft tissue injury|heat therapy musculoskeletal pain|kinesio taping|dry needling|therapeutic ultrasound musculoskeletal|transcutaneous electrical nerve stimulation pain|manual therapy musculoskeletal|protein supplementation muscle|
hydration exercise performance|osgood schlatter|sever calcaneal apophysitis|vestibular rehabilitation vertigo|lymphoedema exercise|piriformis syndrome|temporomandibular exercise|telerehabilitation musculoskeletal|
amputee rehabilitation exercise|spinal cord injury exercise|fracture rehabilitation exercise""".replace("\n", "").split("|")

# Everyday and sporting names for what a title calls something else. They are added as other names, never to the text.
NAMES = [(re.compile(a, re.I), b) for a, b in (
    (r"patellofemoral", "runner's knee"), (r"patellar tendin", "jumper's knee"), (r"medial epicondyl", "golfer's elbow"), (r"lateral epicondyl|lateral elbow", "tennis elbow"),
    (r"iliotibial", "IT band syndrome; ITB"), (r"medial tibial stress", "shin splints"), (r"anterior cruciate|\bACL\b", "ACL; anterior cruciate ligament"), (r"ulnar collateral", "thrower's elbow"),
    (r"subacromial|impingement", "swimmer's shoulder; shoulder impingement"), (r"adductor|groin", "groin strain"), (r"delayed.onset|exercise.induced muscle damage", "DOMS; sore muscles after exercise"),
    (r"bone stress|stress fracture", "stress fracture"), (r"adhesive capsulitis", "frozen shoulder"), (r"plantar (fasci|heel)", "plantar fasciitis; heel pain"), (r"greater trochanteric|gluteal tendin", "outer hip pain"),
    (r"arthroplasty", "joint replacement"), (r"nordic hamstring", "hamstring strengthening"), (r"warm.?up", "warm up"), (r"transcutaneous electrical", "TENS machine"), (r"calcaneal apophysitis", "Sever's disease"))]


def also(title: str) -> str:
    return "; ".join(dict.fromkeys(b for a, b in NAMES if a.search(title) and b.lower() not in title.lower()))


if __name__ == "__main__":
    if sys.argv[1:2] == ["fetch"]:
        fetch("--refresh" in sys.argv)
    if sys.argv[1:2] == ["show"]:
        for r in rows():
            if " ".join(sys.argv[2:]).lower() in r["title"].lower():
                print(f"\n=== {r['ref']} | {r['title']} | {r['section']} | {r['aka']} | {r['grade']}\n{r['text']}")
