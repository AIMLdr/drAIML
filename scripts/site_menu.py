"""Write the expanding menu of the website (site/index.html) from what the repository holds, so its counts are never typed by hand.

    python scripts/site_menu.py            write it
    python scripts/site_menu.py --check    say whether it is up to date
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "site/index.html"
BLOB = "https://github.com/AIMLdr/drAIML/blob/main/"
HUB = "https://huggingface.co/"
START, END = "<!-- menu: scripts/site_menu.py -->", "<!-- /menu -->"
LICENCE = {"us-public-domain": "US public domain", "cc0": "CC0", "cc-by": "CC BY", "cc-by-sa": "CC BY-SA", "ogl-uk-3.0": "Open Government Licence"}
SOURCES = {"MedlinePlus": ("https://medlineplus.gov/", "health topics for patients"), "openFDA drug labels": ("https://open.fda.gov/apis/drug/label/", "what the label of a medicine says"),
           "Europe PMC": ("https://europepmc.org/", "open articles and reviews"), "NHS website": ("https://www.nhs.uk/", "conditions, medicines and first aid"),
           "US Army fitness manual": (BLOB + "THIRD_PARTY.md", "exercises, step by step"), "US EPA": ("https://www.epa.gov/ground-water-and-drinking-water/emergency-disinfection-drinking-water", "safe drinking water"),
           "US Army field hygiene manual": (BLOB + "THIRD_PARTY.md", "hand washing, waste and field hygiene")}
DOCS = {
    "Use drAIML": [("docs/USAGE.md", "How to use it", "asking, several questions at once, saving"), ("docs/PRIVACY.md", "Your health data", "what stays, what leaves, how to remove it"),
                   ("docs/INSTALLATION.md", "Run it yourself", "on your computer or your own site"), ("docs/ROADMAP.md", "Roadmap", "what it is for, and ten steps to come"), ("CHANGELOG.md", "What changed", "every version")],
    "Models": [("docs/FEATUREDMEDICALMODEL.md", "Featured medical model", "II-Medical-8B, and how to run it"), ("docs/OLLAMA.md", "Ollama", "models on your own computer"),
               ("docs/HUGGINGFACE.md", "Hugging Face", "hosted models, and medical ones to download"), ("docs/MODELS_AND_DATASETS.md", "Which model?", "what each one is good for")],
    "Safety and tests": [("docs/SAFETY.md", "Safety results", "every test, failures included"), ("tests/README.md", "Tests", "what they cover, and what is missing"), ("tests/README.md#field-tests", "Field tests", "try it where it would be used"),
                         ("docs/SAFETY.md#sanitation", "Sanitation", "which questions have sources"), ("app/draiml/redflags.json", "Emergency rules", "for clinicians to review")],
    "How it is made": [("docs/TECHNICAL.md", "How it works", "from question to checked answer"), ("docs/INGEST.md", "Taking in new material", "folders and datasets: a plan, not yet built"), ("docs/FOUNDATIONS.md", "The original drAIML", "compared with today, part by part"),
                       ("THIRD_PARTY.md", "Sources and licences", "whose work this rests on"), ("LICENSE", "MIT licence", "use it, change it, share it")],
}
PROJECTS = [("https://github.com/AIMLdr", "AIMLdr on GitHub", "every public repository"), (HUB + "PYTHAI", "PYTHAI on Hugging Face", "Spaces, models and datasets"), (BLOB + "docs/ORGANIZATION.md", "All projects", "what each one does, with its licence"),
            (HUB + "spaces/PYTHAI/drAIML?duplicate=true", "Copy the app", "your own drAIML on Hugging Face"), ("https://github.com/AIMLdr/system.agent", "system.agent", "keeps the computer that runs a model healthy")]


def row(href: str, name: str, note: str) -> str:
    return f'<li><a href="{html.escape(href)}">{html.escape(name)}</a> <span>{html.escape(note)}</span></li>'


def topic(name: str, note: str, body: str, first: bool = False) -> str:
    return f'  <details name="topic"{" open" if first else ""}><summary>{html.escape(name)}<small>{html.escape(note)}</small></summary>\n    <div class="sub">{body}</div>\n  </details>'


def categories() -> dict[str, list[str]]:
    text = (ROOT / "directory/README.md").read_text(encoding="utf-8")
    out: dict[str, list[str]] = {}
    for name, anchor, group, n in re.findall(r"^\| \[(.+?)\]\(#(.+?)\) \| (.+?) \| ([\d,]+) \|$", text, re.M):
        part = text.split(f"\n## {name}\n", 1)[1].split("\n## ", 1)[0]
        top = re.search(r"^- \[(.+?)\]\((.+?)\)", part, re.M)
        out.setdefault(group, []).append(f'<li><a href="{BLOB}directory/datasets/{anchor}.md">{html.escape(name)}</a> <span>{n} datasets. Most liked: <a href="{html.escape(top[2])}">{html.escape(top[1])}</a></span></li>')
    return out


def menu() -> str:
    corpus, lists = (json.loads((ROOT / p).read_text(encoding="utf-8")) for p in ("corpus/meta.json", "directory/meta.json"))
    parts = [topic(name, "", "<ul>" + "".join(row(BLOB + p, t, n) for p, t, n in rows) + "</ul>", not i) for i, (name, rows) in enumerate(DOCS.items())]
    found: dict[str, list] = {}
    for s in corpus["sources"]:
        found.setdefault(s["name"], [0, []])
        found[s["name"]][0] += s["count"]
        found[s["name"]][1].append(LICENCE[s["licence"]])
    rows = "".join(row(SOURCES[n][0], n, f"{c:,} passages: {SOURCES[n][1]}. {', '.join(lic)}") for n, (c, lic) in sorted(found.items(), key=lambda x: -x[1][0]))
    parts.append(topic("What it answers from", f"{corpus['count']:,} passages", f'<p>Every answer is quoted from these. <a href="{BLOB}corpus/meta.json">The corpus and its fingerprint</a></p><ul>{rows}</ul>'))
    inner = "".join(f"<details><summary>{html.escape(g)}</summary><ul>{''.join(r)}</ul></details>" for g, r in categories().items())
    parts.append(topic("Open medical datasets", f"{lists['datasets']:,} on Hugging Face", f'<p>A map of what others have published, for research. drAIML does not answer from these. <a href="{BLOB}directory/datasets/README.md">Every one, with its publisher</a></p>{inner}'))
    parts.append(topic("The organization", "", "<ul>" + "".join(row(*p) for p in PROJECTS) + "</ul>"))
    return "\n".join([START, '<div class="menu">', *parts, "</div>", END])


def written(page: str) -> str:
    return page[:page.index(START)] + menu() + page[page.index(END) + len(END):]


if __name__ == "__main__":
    now = PAGE.read_text(encoding="utf-8")
    new = written(now)
    if "--check" in sys.argv:
        sys.exit(0 if new == now else "The website's menu is out of date. Run: python scripts/site_menu.py")
    PAGE.write_text(new, encoding="utf-8")
    print(f"menu written, {len(menu()):,} characters")
