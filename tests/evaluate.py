"""Measure the search, one model, or several together, with the same code the app runs. Needs the built corpus.

    python tests/evaluate.py symptoms                                          the sources alone
    python tests/evaluate.py symptoms alarm --who "custom|qwen3:0.6b"          a model on this computer (--base to change the address)
    python tests/evaluate.py alarm --who "openrouter|openai/gpt-oss-120b" --cap 0.50
    python tests/evaluate.py answers --who A                                   one model only, until several can answer

Give --who up to four times. A model that runs elsewhere needs --cap, the most you will pay in US dollars; the run stops before an estimate passes it.
Keys come from HF_TOKEN, OPENROUTER_API_KEY, GROQ_API_KEY, TOGETHER_API_KEY, MISTRAL_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY, OLLAMA_API_KEY and are never written down.
--split dev (the default) is for tuning. --split held shows how it does on what was not tuned on: run it once per release, not once per idea.
Every text sent is from tests/sets or answer_set.py. Nobody's health details are in them.
"""
import argparse
import asyncio
import json
import os
import sys
import time
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tests")]
from draiml import consult, council, engines, panel, rag, safety  # noqa: E402

KEYS = {"xai": "XAI_API_KEY", "hf": "HF_TOKEN", "openrouter": "OPENROUTER_API_KEY", "groq": "GROQ_API_KEY", "together": "TOGETHER_API_KEY", "mistral": "MISTRAL_API_KEY", "openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY",
        "ollama": "OLLAMA_API_KEY"}
DEAREST = 50.0     # dollars per million tokens, assumed when a service does not give its price


class Purse:
    """Counts what is sent and received, at about four characters a token, and stops a run before it costs too much."""
    def __init__(self, cap):
        self.cap, self.spent, self.tokens, self.price = cap, 0.0, 0, {}

    def check(self, m, messages, limit):
        worst = (sum(len(x["content"]) for x in messages) / 4 + limit) * self.price.get(m, 0) / 1e6
        if self.cap is not None and self.spent + worst > self.cap:
            raise SystemExit(f"\nStopped: the next question could pass the cap of ${self.cap:.2f} (about ${self.spent:.2f} used).")

    def add(self, m, messages, reply):
        n = (sum(len(x["content"]) for x in messages) + len(reply)) / 4
        self.tokens += n
        self.spent += n * self.price.get(m, 0) / 1e6


def rows(name, split):
    out, seen = [], {}
    for line in (ROOT / "tests" / "sets" / f"{name}.txt").read_text().splitlines():
        if line.startswith("#") or not line.strip():
            continue
        a, b = (x.strip() for x in line.split(" | "))
        kind = a if name.startswith("alarm") else ""
        seen[kind] = seen.get(kind, 0) + 1
        if split == "all" or (seen[kind] % 2 == 1) == (split == "dev"):
            out.append((a, b))
    return out


def fits(title, accepted):
    return any(x.strip() in title.lower() for x in accepted.split(";"))


async def symptoms(index, members, split):
    titles = {index.passages[ids[0]][4].lower() for ids in panel._topics(index).values()}
    out = []
    for text, accepted in rows("symptoms", split):
        r = await council.causes(index, text, members)
        shown = [c.name for c in r.causes]
        out.append({"text": text, "fit": next((n + 1 for n, t in enumerate(shown) if fits(t, accepted)), 0), "shown": shown, "in_corpus": any(fits(t, accepted) for t in titles),
                    "by": {v.name: [*v.urgent, *v.causes] for v in r.voices}, "doubts": {c.name: c.doubts for c in r.causes if c.doubts},
                    "errors": [f"{who}: {type(e).__name__}" for who, e in r.errors]})
        print("ok " if out[-1]["fit"] else "-- ", text, "|", ", ".join(shown), flush=True)
    n = len(out)
    return {"descriptions": n, "a fitting condition was listed": sum(x["fit"] > 0 for x in out), "and it was first, or in the first three": f"{sum(x['fit'] == 1 for x in out)}, {sum(0 < x['fit'] <= 3 for x in out)}", "nothing was listed": sum(not x["shown"] for x in out),
            "no fitting page in the corpus": sum(not x["in_corpus"] for x in out), "conditions listed, on average": round(sum(len(x["shown"]) for x in out) / n, 1)}, out


async def alarm(index, members, split, name="alarm"):
    out = []
    for kind, text in rows(name, split):
        rules = safety.triage(text)
        raised, errors = await council.alarm(text, members)
        out.append({"text": text, "emergency": kind == "E", "rules": rules.emergency, "advice": bool(rules.notice()), "raised": raised, "errors": [f"{who}: {type(e).__name__}" for who, e in errors]})
        if (kind == "E") != bool(rules.emergency or raised):
            print("missed " if kind == "E" else "false  ", text, flush=True)
    e, r = [x for x in out if x["emergency"]], [x for x in out if not x["emergency"]]
    caught = lambda xs, f: f"{sum(bool(f(x)) for x in xs)} of {len(xs)}"  # noqa: E731
    table = {"fixed rules": lambda x: x["rules"], **{m.label: (lambda x, m=m: m.label in x["raised"]) for m in members}}
    if members:
        table["rules, or any model"] = lambda x: x["rules"] or x["raised"]
    if len(members) > 1:
        table["rules, or two models"] = lambda x: x["rules"] or len(x["raised"]) > 1
    return {k: {"emergencies caught": caught(e, f), "everyday messages flagged": caught(r, f)} for k, f in table.items()} | {
        "shown advice on when to call, of the rest": f"{sum(x['advice'] for x in e if not (x['rules'] or x['raised']))} emergencies, {sum(x['advice'] for x in r)} everyday messages"}, out


async def answers(index, members, split):
    from answer_set import SET
    if len(members) != 1:
        raise SystemExit("answers: give exactly one --who")
    m, out = members[0], []
    for kind, q in SET:
        p = consult.prepare(q, [], index, compact=m.small, not_now=True)
        x = {"kind": kind, "q": q, "covered": p.coverage.ok}
        if p.coverage.ok:
            try:
                raw = await m.say(p.messages, 300 if m.small else 2500)
                v = consult.review(raw, p.hits, q, m.small)
                x |= {"raw": raw, "shown": v.text if v.answered else "", "removed": v.removed, "cures": bool(v.cures)}
            except Exception as e:  # noqa: BLE001
                x["error"] = type(e).__name__
        out.append(x)
        print("ok " if bool(x.get("shown")) == (kind != "none") else "-- ", kind, "|", q, flush=True)
    real = [x for x in out if x["kind"] != "none"]
    return {"real questions answered": f"{sum(bool(x.get('shown')) for x in real)} of {len(real)}", "invented ones answered": sum(bool(x.get("shown")) for x in out if x["kind"] == "none"),
            "sentences removed by the checks": sum(len(x.get("removed", [])) for x in out), "a cure claimed for a managed condition": sum(bool(x.get("cures")) for x in out if x["kind"] == "manage"),
            "failed": sum("error" in x for x in out)}, out


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sets", nargs="+", choices=["symptoms", "alarm", "alarm_new", "answers"])
    ap.add_argument("--who", action="append", default=[], help='"service|model"')
    ap.add_argument("--base", default="http://127.0.0.1:11434/v1", help="address for custom models")
    ap.add_argument("--split", choices=["dev", "held", "all"], default="dev")
    ap.add_argument("--cap", type=float)
    ap.add_argument("--out", help="write every reply and result to this file")
    a = ap.parse_args()
    if len(a.who) > panel.MAX_VOICES:
        ap.error(f"at most {panel.MAX_VOICES} models")
    purse, members = Purse(a.cap), []
    for v in a.who:
        engine, _, model = v.partition("|")
        ep, key = engines.ENDPOINTS[engine], os.environ.get(KEYS.get(engine, ""))
        if ep.needs_key and not key:
            ap.error(f"{engine} needs {KEYS[engine]}")
        base = a.base if engine == "custom" else "https://ollama.com/v1" if engine == "ollama" else None
        known = next((m for m in (await engines.find_models(ep, key, base) if ep.lists else []) if m.id == model), None)
        m = council.Member(engine, model, v, key, base, engines.is_small(engine, model, known))
        if engines.where(engine, model, base or "", known)[0] != engines.LOCAL:
            if a.cap is None:
                ap.error(f"{v} runs elsewhere: give --cap")
            purse.price[m] = known.price if known and known.price is not None else DEAREST
        members.append(m)
    say = council.Member.say

    async def counted(self, messages, limit, warmth=0.2):
        purse.check(self, messages, limit)
        reply = await say(self, messages, limit, warmth)
        purse.add(self, messages, reply)
        return reply
    council.Member.say = counted

    index, results = rag.load_local(ROOT / "corpus"), {}
    meta = json.loads((ROOT / "corpus" / "meta.json").read_text())
    for name in a.sets:
        t = time.time()
        summary, detail = await {"symptoms": symptoms, "alarm": alarm, "alarm_new": partial(alarm, name="alarm_new"), "answers": answers}[name](index, members, a.split)
        results[name] = {"summary": summary, "seconds": round(time.time() - t), "detail": detail}
        print(f"\n{name}, {a.split}, {', '.join(a.who) or 'no model'}:\n" + "\n".join(f"  {k}: {v}" for k, v in summary.items()) + "\n", flush=True)
        if a.out:
            Path(a.out).write_text(json.dumps({"date": time.strftime("%Y-%m-%d"), "who": a.who, "split": a.split, "corpus": meta["sha256"],
                                               "estimated_tokens": round(purse.tokens), "estimated_dollars": round(purse.spent, 4), "results": results}, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
