"""Sanitation, hygiene and the sterile environment: safe water, clean hands, waste, and what studies say about sterilising where there is little.

    python scripts/sanitation.py fetch [--refresh]   copy the EPA page into build/cache/sanitation
    python scripts/sanitation.py show [words]        print the passages whose title holds these words
    python scripts/corpus.py grow sanitation         put them in the corpus
    python scripts/corpus.py grow cleanstudies       the studies, from Europe PMC

US Environmental Protection Agency, Emergency Disinfection of Drinking Water: a US government work. The wording is not changed.
US Army, TC 4-02.3, Field Hygiene and Sanitation (2015): a US government work, "approved for public release; distribution is unlimited".
  Its site closes itself to crawlers, so nothing here fetches it. Download the manual yourself and save it as build/cache/sanitation/tc.pdf:
  https://armypubs.army.mil/epubs/DR_pubs/DR_a/pdf/web/tc4_02x3.pdf
  Only its hygiene, waste and pest parts are used, with asides for units abroad taken out. Its water treatment is left out: the EPA's is newer, and the two differ on boiling time.
CDC's guides are the natural next source. Its site refuses this builder, so they are not here.
"""
from __future__ import annotations

import gzip
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import firstaid  # noqa: E402
import nhs  # noqa: E402

CACHE = nhs.ROOT / "build/cache/sanitation"
EPA = "https://www.epa.gov/ground-water-and-drinking-water/emergency-disinfection-drinking-water"
MANUAL = "https://armypubs.army.mil/epubs/DR_pubs/DR_a/pdf/web/tc4_02x3.pdf"
# heading in the manual: (title, other names)
PARTS = {
    "SKIN CARE": ("Keeping skin clean in the field", "washing; body hygiene; camp"),
    "SHOWERING": ("Washing when there is no shower", "shower; bathing; menstruation; camp; field"),
    "LAUNDERING CLOTHING REGULARLY": ("Preventing lice", "head lice; body lice; laundry; camp"),
    "HAND WASHING AND SANITIZING": ("Hand washing in the field", "wash hands; hand hygiene; hand sanitiser; germs"),
    "BRUSHING": ("Cleaning teeth without running water", "toothbrush; oral hygiene; field"),
    "SANITATION": ("Sanitation in the field", "waste; sewage; camp hygiene"),
    "COLLECTION, HANDLING , AND DISPOSAL OF LIQUID AND SOLID HUMAN WASTE": ("Disposing of human waste", "latrine; toilet; faeces; feces; flies; camp"),
    "MAINTENANCE OF INDIVIDUAL LIVING AND WORK SPACES": ("Keeping living spaces clean", "camp; shelter; pests; rats"),
    "MOSQUITO BED NETS": ("Mosquito bed nets", "malaria prevention; insect bites; net"),
    "PLAN FOR FIELD HYGIENE AND SANITATION FACILITIES": ("Planning field hygiene and sanitation", "camp; latrine; handwashing station; field hospital"),
    "PLAN FOR SAFE FOOD": ("Safe food in the field", "food hygiene; food poisoning; camp; kitchen"),
}
STUDIES = """sterilization reprocessing low-income countries|sterile processing surgical instruments|autoclave sterilization low-resource|surgical instrument decontamination|surgical site infection prevention low-income|
surgical hand antisepsis|skin antisepsis surgery chlorhexidine|sterile gloves wound repair|tap water wound cleansing|operating room ventilation infection|austere surgery|field hospital infection|forward surgical damage control|
hand hygiene healthcare workers|alcohol hand rub|handwashing diarrhoea|handwashing respiratory infection|environmental cleaning hospital|surface disinfection hospital|chlorine disinfection ebola|ultraviolet disinfection hospital|
water sanitation hygiene healthcare facilities|water sanitation hygiene diarrhoea|household water treatment|water chlorination|solar water disinfection|water filter diarrhoea|latrine sanitation|shared sanitation|
sanitation soil-transmitted helminth|cholera outbreak control|outbreak humanitarian camp|refugee camp sanitation|hygiene emergency humanitarian|healthcare waste management|medical waste treatment|sharps injury prevention|
infection prevention control low-income|clean birth kit|umbilical cord chlorhexidine|neonatal sepsis hygiene|personal protective equipment doffing|respirator decontamination|endoscope reprocessing""".replace("\n", "").split("|")


def fetch(refresh: bool = False) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / "epa.json.gz"
    if refresh or not f.exists():
        raw = nhs.get(EPA).decode("utf-8")
        f.write_bytes(gzip.compress(json.dumps({"copied": date.today().isoformat(), "main": re.search(r"(?s)<main.*?</main>", raw)[0]}, ensure_ascii=False).encode()))
        print("copied", EPA)
    if not (CACHE / "tc.pdf").exists():
        print(f"not here: {CACHE / 'tc.pdf'}\n  download it yourself from {MANUAL}")


def water(page: dict) -> list[dict]:
    reader = firstaid.Page()
    reader.feed(page["main"])
    blocks, name = {}, "Disinfecting water"
    for tag, _, x in reader.out:
        if re.match(r"More Information|Ground Water and Drinking Water|Contact us", x):
            break
        if tag in ("h2", "h3", "h4"):
            name = x.rstrip(":")
        elif tag != "h1" and len(x) > 30 and not NOT_USED.search(x):
            blocks.setdefault(name, []).append(x)
    out = []
    for name, xs in blocks.items():
        parts = [""]
        for x in xs:
            if parts[-1] and len(parts[-1]) + len(x) > nhs.SIZE:
                parts.append("")
            parts[-1] = f"{parts[-1]}\n{x}".strip()
        for n, text in enumerate(parts):
            out.append({"text": text, "source": "US EPA", "licence": "us-public-domain", "ref": "EPA emergency disinfection of drinking water", "url": EPA, "title": "Emergency disinfection of drinking water",
                        "grade": "reference", "date": page["copied"], "aka": "safe water; make water safe to drink; purify water; boil water; bleach water; clean water", "section": name[:80] + (f" {n + 1}/{len(parts)}" if len(parts) > 1 else ""),
                        "cite": f"US Environmental Protection Agency, as at {page['copied']}. Boiling and disinfecting do not remove metals, salts or most chemicals"})
    return out


NOISE = re.compile(r"^\s*(\d{1,2} \w+ 20\d\d\s+TC 4-02\.3.*|\d+-\d+\s+TC 4-02\.3.*|TC 4-02\.3.*|Chapter \d+|Individual Preventive Medicine Measures|Leadership Responsibilities.*|\s*)$")
HEAD = re.compile(r"^\s{0,12}([A-Z][A-Z ,\-]{6,}[A-Z])\s*$")
NOT_USED = re.compile(r"local nationals|cultural awareness|treated the same as male|listed below|Improvised Latrines|^[*]|Información|^Print ")      # asides for units abroad, and mentions of lists and tables that are not here
STAFF = re.compile(r"[^.]*\b(refer to|see) (ATP|ATTP|AR|FM|TB|Appendix)[^.]*(?:\.\d+)*[^.]*\. ?", re.I)


def manual(text: str) -> list[dict]:
    text = re.sub(r"(?m)^(\s*COLLECTION, HANDLING\s?, AND DISPOSAL OF LIQUID)\s*\n\s*(AND SOLID HUMAN WASTE)\s*$", r"\1 \2", text)
    found, name = {}, ""
    for line in text.split("\n"):
        line = line.replace("\f", "").rstrip()
        if NOISE.match(line):
            continue
        if m := HEAD.match(line):
            name = re.sub(r"\s+", " ", m[1])
            continue
        if name not in PARTS:
            continue
        x, lines = re.sub(r"\s+", " ", line).strip(), found.setdefault(name, [])
        if re.match(r"\d-\d+\. |Note\. |[\ue000-\uf8ff•]", x) or not lines:
            lines.append(re.sub(r"^\d-\d+\. |^[\ue000-\uf8ff•]\s*", "", x))
        elif re.fullmatch(r"[A-Z][a-z]+ [A-Z][a-z]+", x):
            lines.append(x + ":")
        else:
            lines[-1] += ("" if re.search(r"\w-$", lines[-1]) else " ") + x
    out = []
    for name, (title, aka) in PARTS.items():
        xs = [y for x in found.get(name, []) if len(y := STAFF.sub("", x).strip()) > 8 and not NOT_USED.search(y)]
        parts = [""]
        for x in xs:
            if parts[-1] and len(parts[-1]) + len(x) > nhs.SIZE:
                parts.append("")
            parts[-1] = f"{parts[-1]}\n{x}".strip()
        for n, part in enumerate(parts):
            if len(part) > 100:
                out.append({"text": part, "source": "US Army field hygiene manual", "licence": "us-public-domain", "ref": f"TC 4-02.3 {title}", "url": MANUAL, "title": title, "grade": "reference", "date": "2015-05-06",
                            "aka": aka, "section": "Field hygiene" + (f" {n + 1}/{len(parts)}" if len(parts) > 1 else ""), "cite": "US Army, TC 4-02.3, 2015, written for soldiers. References to other manuals left out"})
    return out


def rows() -> list[dict]:
    out = water(json.loads(gzip.decompress((CACHE / "epa.json.gz").read_bytes())))
    return out + manual(subprocess.run(["pdftotext", "-layout", str(CACHE / "tc.pdf"), "-"], check=True, capture_output=True).stdout.decode("utf-8"))


if __name__ == "__main__":
    if sys.argv[1:2] == ["fetch"]:
        fetch("--refresh" in sys.argv)
    if sys.argv[1:2] == ["show"]:
        for r in rows():
            if " ".join(sys.argv[2:]).lower() in r["title"].lower():
                print(f"\n=== {r['title']} | {r['section']} | {r['aka']}\n{r['text']}")
