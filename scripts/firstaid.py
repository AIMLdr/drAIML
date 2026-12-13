"""Build app/data/firstaid.json: what to do now, and when to get help, in the NHS website's own words.

    python scripts/firstaid.py            fetch the pages and rebuild
    python scripts/firstaid.py --show     print what each card says

The wording is never changed, and each card keeps its link and the date it was copied, as the NHS website's terms ask:
https://www.nhs.uk/our-policies/terms-and-conditions/ (text: Open Government Licence v3.0; pictures and logos are not covered, and not taken).
Which questions lead to which card is decided in app/draiml/firstaid.py.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app/data/firstaid.json"
DO = r"Do|Don.t"
# page: the headings whose text says what to do. A heading that appears twice is taken the first time only.
PAGES = {
    "conditions/sprains-and-strains": r"How to treat sprains and strains yourself",
    "conditions/oedema": DO,
    "conditions/burns-and-scalds": rf"What to do if you have a burn or scald|{DO}",
    "conditions/nosebleed": r"How to stop a nosebleed yourself",
    "conditions/cuts-and-grazes": r"What to do if the wound is bleeding a lot|How to clean and dress a cut or graze",
    "conditions/insect-bites-and-stings": rf"Removing stingers, ticks or caterpillars|Easing your symptoms|{DO}",
    "conditions/animal-and-human-bites": DO,
    "conditions/jellyfish-and-other-sea-creature-stings": rf"Important: Get help if possible|{DO}",
    "conditions/head-injury-and-concussion": DO,
    "conditions/broken-ankle": r"While you're waiting to see a doctor",
    "conditions/broken-arm-or-wrist": DO,
    "conditions/broken-toe": DO,
    "conditions/blisters": DO,
    "conditions/sunburn": DO,
    "conditions/heat-exhaustion-heatstroke": r"Things you can do to cool someone down",
    "conditions/hypothermia": DO,
    "conditions/frostbite": DO,
    "conditions/chilblains": DO,
    "conditions/dehydration": r"Things you can do to treat dehydration",
    "conditions/eye-injuries": rf"{DO}|How to wash your eye",
    "conditions/knocked-out-tooth": r"What to do if a tooth has been knocked out|Important",
    "symptoms/fainting": r"If you see someone faint",
    "symptoms/diarrhoea-and-vomiting": DO,
    "conditions/food-poisoning": DO,
    "symptoms/fever-in-adults": DO,
    "symptoms/fever-in-children": DO,
    "conditions/common-cold": DO,
    "symptoms/cough": r"How you can treat a cough yourself",
    "symptoms/sore-throat": r"How to treat a sore throat yourself",
    "symptoms/headaches": DO,
    "symptoms/earache": DO,
    "symptoms/toothache": DO,
    "conditions/back-pain": DO,
    "symptoms/neck-pain-and-stiff-neck": DO,
    "symptoms/shoulder-pain": DO,
    "symptoms/knee-pain": r"How to ease knee pain and swelling",
    "conditions/leg-cramps": r"During a cramp|Preventing cramps",
    "conditions/constipation": r"Make changes to your diet|Improve your toilet routine|Consider increasing your activity",
    "conditions/indigestion": DO,
    "conditions/heartburn-and-acid-reflux": DO,
    "conditions/hives": r"A pharmacist can help with hives",
    "conditions/hay-fever": DO,
    "conditions/conjunctivitis": rf"How to treat conjunctivitis yourself|{DO}",
    "conditions/stye": r"How you can treat a stye yourself|Important: Do not burst a stye",
    "conditions/cold-sores": DO,
    "symptoms/hiccups": DO,
}
BLOCKS = ("h1", "h2", "h3", "h4", "p", "li", "summary")
NOT_ADVICE = re.compile(r"Stock Photo|^Find your nearest|^Get NHS help for|^Read more about|^Find out more")      # credits and links that lead nowhere here
SILENT = ("script", "style", "svg", "nav", "figure", "figcaption", "table")
VOID = ("br", "img", "input", "meta", "link", "hr", "source", "path")


class Page(HTMLParser):
    """The main text as (tag, kind of box, words)."""
    def __init__(self):
        super().__init__()
        self.out, self.open, self.words, self.tag, self.skip = [], [], None, "", 0

    def box(self) -> str:
        for _, c in reversed(self.open):
            for k in ("emergency", "non-urgent", "urgent"):
                if f"care--{k}" in c:
                    return k
            if "details" in c:
                return "details"
        return ""

    def flush(self):
        if self.words is not None and (x := re.sub(r" ([.,;:)])", r"\1", re.sub(r"\s+", " ", self.words).strip())):
            self.out.append((self.tag, self.box(), x))
        self.words = None

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            if tag == "br" and self.words is not None:
                self.words += " "
            return
        self.open.append((tag, dict(attrs).get("class") or ""))
        self.skip += tag in SILENT
        if tag in BLOCKS and not self.skip:
            self.flush()
            self.tag, self.words = tag, ""

    def handle_endtag(self, tag):
        if tag in BLOCKS:
            self.flush()
        while self.open:
            t, _ = self.open.pop()
            self.skip -= t in SILENT
            if t == tag:
                break

    def handle_data(self, data):
        if self.words is not None and not self.skip:
            self.words += data


def card(html: str, url: str, steps: str, today: str) -> dict:
    page = Page()
    page.feed(re.search(r"(?s)<main.*?</main>", html)[0])
    out = {"url": url, "title": "", "about": "", "reviewed": "", "copied": today, "steps": [], "emergency": [], "urgent": [], "gp": []}
    part, taken = None, set()
    for tag, box, x in page.out:
        if m := re.search(r"Page last reviewed: (.+?)(?: Next|$)", x):
            out["reviewed"] = m[1]
        elif tag == "h1":
            out["title"] = x
        elif tag.startswith("h"):
            part, name = None, {"emergency": "emergency", "urgent": "urgent", "non-urgent": "gp"}.get(box, "")
            if name and (x.startswith("Refer yourself") or (name != "gp" and out[name])):     # a second list is about recovering from treatment
                continue
            if name:
                part = [re.sub(r"^(Immediate action required|Urgent advice|Non-urgent advice): ", "", x), []]
                out[name].append(part)
            elif not box and x not in taken and re.fullmatch(steps, x):
                taken.add(x)
                part = [x, []]
                out["steps"].append(part)
        elif part is not None and box != "details" and not NOT_ADVICE.search(x):
            part[1].append([tag, x])
        elif not out["about"] and tag == "p" and part is None:
            out["about"] = x
    out["steps"] = [s for s in out["steps"] if s[1]]
    return out


def build() -> dict:
    cards = {}
    for path, steps in PAGES.items():
        url = f"https://www.nhs.uk/{path}/"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; drAIML corpus builder)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            c = card(r.read().decode("utf-8"), url, steps, date.today().isoformat())
        if not (c["steps"] and c["title"] and c["reviewed"] and (c["emergency"] or c["urgent"] or c["gp"])):
            sys.exit(f"{path}: the page has changed, so nothing was written. Found: {[s[0] for s in c['steps']]}, reviewed {c['reviewed'] or 'not said'}")
        cards[path.split("/")[1]] = c
    return cards


if __name__ == "__main__":
    if "--show" not in sys.argv:
        OUT.write_text(json.dumps({"source": "NHS website", "licence": "ogl-uk-3.0", "cards": build()}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, c in json.loads(OUT.read_text(encoding="utf-8"))["cards"].items():
        print(f"\n=== {k} | {c['title']} | {c['reviewed']}\n{c['about']}")
        for name in ("steps", "emergency", "urgent", "gp"):
            for head, rows in c[name]:
                print(f"[{name}] {head}\n" + "\n".join(("  - " if t == "li" else "  ") + x for t, x in rows))
