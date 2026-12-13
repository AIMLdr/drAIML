"""Response actions: copy to clipboard and export as .txt. Built as a row so share targets
(social, email) can be added beside them later."""
from __future__ import annotations

import time


DISCLAIMER = ("drAIML provides information, not diagnosis, and does not replace a clinician. "
              "In an emergency call your local emergency number.")


def response_text(m: dict, question: str = "") -> str:
    """Plain-text export of one answer, with its question, model and cited sources."""
    lines = ["drAIML 3 — consultation response",
             f"Date: {time.strftime('%Y-%m-%d %H:%M')}",
             f"Model: {m.get('model', '')}", ""]
    if question:
        lines += ["Question:", question, ""]
    lines += ["Answer:", m.get("content", ""), ""]
    if m.get("hits"):
        lines.append("Evidence:")
        for h in m["hits"]:
            url = f" {h['url']}" if h.get("url") else ""
            lines.append(f"  [{h['rank']}] {h['title']}. {h['cite']}. {h['ref']} ({h['licence']}){url}")
        lines.append("")
    lines += ["—", DISCLAIMER, "https://huggingface.co/spaces/PYTHAI/drAIML"]
    return "\n".join(lines)
