"""Write docs/MODELS_AND_DATASETS.md from app/data/catalogue.json. Run after scripts/build_catalogue.py."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def cell(s) -> str:
    return str(s or "").replace("|", "/").replace("\n", " ").strip()


def table(rows: list[dict], kind: str) -> list[str]:
    out = ["| Kind | Repository | Licence | What it is |", "|---|---|---|---|"]
    base = "https://huggingface.co/" + ("datasets/" if kind == "datasets" else "")
    order = list(dict.fromkeys(r["role"] for r in rows))
    for r in sorted(rows, key=lambda r: (order.index(r["role"]), r["id"].lower())):
        role = re.sub(r"\b(qa|vqa|ner)\b", lambda m: m[0].upper(), r["role"].replace("-", " "))
        note = ". ".join(x.rstrip(".") for x in (cell(r.get("specialty")).capitalize(), cell(r.get("note"))) if x)
        out.append(f"| {role[:1].upper() + role[1:]} | [{r['id']}]({base}{r['id']}) | {cell(r['licence'])} | {note} |")
    return out


def build(cat: dict, meta: dict) -> str:
    lines = ["# Open medical models and datasets", "",
             f"{len(cat['models'])} models and {len(cat['datasets'])} datasets, checked against Hugging Face on {cat['built'][:10]}. A model is listed only if it and every "
             "base model it names have an open licence. Licences are as each repository states them.", "",
             "**Listed does not mean safe.** drAIML has not tested these models on medical questions, and answers from only [two of these datasets](INGEST.md#datasets-that-can-answer). "
             "Its answers come from [its own corpus](../README.md#where-answers-come-from).", "",
             f"The app's **Models and datasets** page also searches the full directory: {meta['models']:,} models and {meta['datasets']:,} datasets when this was written. For datasets, the page also asks Hugging Face what was added or changed since.", "",
             "_Written by `scripts/make_lists.py`. Edit `scripts/catalogue.yaml` instead of this file._"]
    for kind in ("datasets", "models"):
        lines += ["", f"## {kind.capitalize()}", "", *table(cat[kind], kind)]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    read = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))  # noqa: E731
    (ROOT / "docs/MODELS_AND_DATASETS.md").write_text(build(read("app/data/catalogue.json"), read("directory/meta.json")), encoding="utf-8")
