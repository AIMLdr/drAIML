"""Write the two files the page needs from the Python sources: app/manifest.json (what stlite loads, with a
cache-busting build id) and rage/words.json (the search vocabulary the RAGEbar shares with rag.py)."""
import hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
sys.path.insert(0, str(APP))
from draiml.rag import GENERIC, GRADES  # noqa: E402

files = sorted(str(p.relative_to(APP)) for p in APP.rglob("*")
               if p.is_file() and p.suffix in {".py", ".json", ".txt"} and "__pycache__" not in p.parts and p.name != "manifest.json")
h = hashlib.sha256(b"".join((APP / f).read_bytes() for f in files)).hexdigest()[:12]
(APP / "manifest.json").write_text(json.dumps({"build": h, "requirements": [], "files": files}, indent=1) + "\n")
(ROOT / "rage" / "words.json").write_text(json.dumps({"generic": sorted(GENERIC), "ranks": {g: r for g, (r, _) in GRADES.items()},
                                                      "grades": {g: n for g, (_, n) in GRADES.items()}}, indent=1) + "\n")
print(f"{len(files)} files, build {h}")
