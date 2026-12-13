#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""drAIML.dmind payouts — the operator's side of a donor's claim.

Donors sign in with login333 · drAIML and press "Request payout"; the router appends a claim (wallet, LUV in wei)
to claims.jsonl. This tool lists the open claims, writes them as a batch a wallet or multisend app can pay, and
records each payment's transaction hash once the operator has made it. It holds no key and sends nothing: moving
LUV is a step the operator takes in their own wallet.

  payout.py review --state /var/lib/draiml-dmind                     # each claiming wallet's work, with flags
  payout.py list   --state /var/lib/draiml-dmind
  payout.py batch  --state /var/lib/draiml-dmind --out batch.csv     # address,amount_wei (SHAMBA LUV, 18 decimals)
  payout.py mark   --state /var/lib/draiml-dmind CLAIM_ID 0xTXHASH   # after paying it
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import re
import sys
import time

LUV = "0x2711111111683b8708cb9a48cbf36a51315f8254"


def claims(state: str) -> dict[str, dict]:
    rows: dict[str, dict] = {}
    path = os.path.join(state, "claims.jsonl")
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                rows.setdefault(e["id"], {}).update(e)
    return rows


def rows(state: str, name: str) -> list[dict]:
    out, path = [], os.path.join(state, name)
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    return out


BIG_DAY = 150_000   # a day this large gets a look (the router's own ceiling is 1 trillion)


def review(state: str, wallets: set[str]) -> list[tuple[str, dict, list[str]]]:
    """What each wallet did, and what looks off. A receipt cannot prove work (the worker computes it), so this is the
    human check: someone asking and answering their own questions from two connections shows up as steady volume,
    short answers, many uncredited or disagreeing jobs, or strikes."""
    led, strikes = rows(state, "ledger.jsonl"), rows(state, "strikes.jsonl")
    out = []
    for w in sorted(wallets):
        mine = [e for e in led if str(e.get("wallet", "")).lower() == w]
        jobs = len(mine)
        tok = sum(int(e.get("tokens", 0)) for e in mine)
        days = {int(e.get("t", 0)) // 86400 for e in mine} or {0}
        per_day = {d: sum(int(e.get("tokens", 0)) for e in mine if int(e.get("t", 0)) // 86400 == d) for d in days}
        unc = collections.Counter(e.get("uncredited") for e in mine if e.get("uncredited"))
        checks = [e for e in mine if e.get("check")]
        st = [x for x in strikes if x.get("wallet") == w]
        first = min((int(e.get("t", 0)) for e in mine), default=0)
        s = {"jobs": jobs, "tokens": tok, "days": len(days), "max_day": max(per_day.values()),
             "avg_tokens": round(tok / jobs, 1) if jobs else 0, "uncredited": dict(unc), "checks": len(checks),
             "strikes": len(st), "first": time.strftime("%Y-%m-%d", time.gmtime(first)) if first else "-"}
        flags = []
        if st:
            flags.append(f"{len(st)} strike(s): " + ", ".join(sorted({x.get('why', '?') for x in st})))
        if s["max_day"] >= BIG_DAY:
            flags.append(f"a large day ({s['max_day']:,} tokens in one day)")
        if jobs >= 20 and s["avg_tokens"] < 20:
            flags.append(f"short answers (average {s['avg_tokens']} tokens over {jobs} jobs)")
        if jobs and sum(unc.values()) / jobs > 0.3:
            flags.append(f"{sum(unc.values())} of {jobs} jobs not or partly credited {dict(unc)}")
        if jobs >= 50 and not checks:
            flags.append("never cross-checked")
        if s["days"] == 1 and tok >= 50_000:
            flags.append("large first-day volume")
        out.append((w, s, flags))
    return out


def f18(wei: int) -> str:
    return f"{wei // 10**18}.{wei % 10**18:018d}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["review", "list", "batch", "mark"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--state", default="/var/lib/draiml-dmind")
    ap.add_argument("--out", default="batch.csv")
    a = ap.parse_args()
    open_ = {k: c for k, c in claims(a.state).items() if c.get("status") == "requested"}
    if a.cmd == "review":
        wallets = {str(c["wallet"]).lower() for c in open_.values()}
        if not wallets:
            print("no open claims")
        for w, s, flags in review(a.state, wallets):
            owed = sum(int(c["luv_wei"]) for c in open_.values() if str(c["wallet"]).lower() == w)
            print(f"{w}  claims {f18(owed)} LUV")
            print(f"    {s['jobs']} jobs · {s['tokens']:,} tokens · avg {s['avg_tokens']} · {s['days']} day(s) since {s['first']}"
                  f" · busiest day {s['max_day']:,} · {s['checks']} cross-check(s) · {s['strikes']} strike(s)")
            print("    " + ("⚠ " + "\n    ⚠ ".join(flags) if flags else "no flags"))
        print("Flags are hints, not verdicts: look before paying, and pay only what you are satisfied with.")
    elif a.cmd == "list":
        total = 0
        for c in sorted(open_.values(), key=lambda c: c["t"]):
            total += int(c["luv_wei"])
            print(f"{c['id']}  {time.strftime('%Y-%m-%d %H:%M', time.gmtime(c['t']))}  {c['wallet']}  {f18(int(c['luv_wei']))} LUV")
        print(f"{len(open_)} open claims · {f18(total)} LUV ({total} wei) · token {LUV}")
    elif a.cmd == "batch":
        by: dict[str, int] = {}
        for c in open_.values():
            by[c["wallet"]] = by.get(c["wallet"], 0) + int(c["luv_wei"])
        with open(a.out, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["address", "amount_wei", "amount_luv", "claims"])
            for addr, wei in sorted(by.items()):
                ids = " ".join(k for k, c in open_.items() if c["wallet"] == addr)
                w.writerow([addr, wei, f18(wei), ids])
        print(f"wrote {a.out}: {len(by)} wallets, {f18(sum(by.values()))} LUV — pay it from your own wallet, "
              f"then `payout.py mark ID TX` for each claim")
    elif a.cmd == "mark":
        if len(a.args) != 2 or a.args[0] not in open_ or not re.fullmatch(r"0x[0-9a-fA-F]{64}", a.args[1]):
            print("usage: payout.py mark CLAIM_ID 0xTXHASH (an open claim id, a 32-byte transaction hash)", file=sys.stderr)
            return 2
        with open(os.path.join(a.state, "claims.jsonl"), "a") as f:
            f.write(json.dumps({"id": a.args[0], "wallet": open_[a.args[0]]["wallet"], "status": "paid",
                                "tx": a.args[1], "paid_t": int(time.time())}, separators=(",", ":")) + "\n")
        print(f"claim {a.args[0]} marked paid by {a.args[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
