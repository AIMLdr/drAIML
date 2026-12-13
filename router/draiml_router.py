#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""drAIML.dmind — a host/router for inference maintenance and delegation.

The router does no inference. It sits between those who need answers and those who lend compute:

  clients  ──POST /v1/chat/completions──▶  router  ◀──join · pull · result──  workers
  (drAIML, any OpenAI-compatible app)      (queue, leases, receipts,          (browsers running browseML's
                                            cross-checks, ledger)              Bonsai, or bankml serve)

Delegation: each request becomes a job in a queue; a worker long-polls /sharedcpu/pull, runs the job exactly as
sent on its own engine, and returns the text with its bankML receipt. The router checks the receipt (the answer's
sha256 and the pinned model sha256) before the client sees anything.

Maintenance: a worker registry with heartbeats and TTLs; leases, so a job whose worker vanishes goes back to the
queue (up to MAX_TRIES); declined and failed jobs re-queued; an occasional cross-check (a temperature-0 job sent to
two workers in the same engine group must come back token-identical, else both are marked); health and insight
endpoints; and a ledger: SHAMBA LUV at 1 LUV per generated token (dmind's paymint, priced by drAIML, 18-decimal SCIEN·TIFIC
measurement), appended to a JSONL file per wallet. The router signs nothing and pays nothing: payment is a separate,
operator-run step over the ledger.

The wire protocol for workers is dmind's as browseML's share module speaks it (github.com/browseML/browseML):
POST /sharedcpu/join · /update · /pull · /result · /decline · /fail · /leave.

Python standard library only (asyncio). One process, a few MB of memory, idle between requests: built to live on a
busy one-core VPS under systemd's CPUQuota.
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import hashlib
import hmac
import json
import os
import random
import re
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

import siwe

VERSION = "0.3.0"
HOST_LABEL = "drAIML.dmind"
BONSAI_SHA256 = "3d7c6c90dd98717a203adb22d5eacd2581850e40aa5327e144b97766cae5f7e3"
MODELS = {  # what workers may serve: name -> pinned sha256 and engine group (members must agree token for token)
    "Bonsai-1.7B-Q1_0": {"sha256": BONSAI_SHA256, "group": "bankml-q1"},
}
ALLOWED_ORIGINS = ("https://pythai-draiml.static.hf.space", "https://huggingface.co")
SESSION_TTL_S = 90          # a worker silent this long (no pull/update) is dropped
PULL_WAIT_S = 25            # long-poll
LEASE_S = 300               # a job held this long without a result goes back to the queue
MAX_TRIES = 3
MAX_QUEUE = 64
MAX_TOKENS = 600
MAX_BODY = 64 * 1024
CLIENT_WAIT_S = 600         # how long a client request may wait for a worker's answer
CROSS_CHECK = 0.05          # share of temperature-0 jobs also sent to a second worker
RATE = (6, 60)              # client requests per IP: 6 per 60 s
WEI_PER_TOKEN = 10**18   # 1 SHAMBA LUV per generated token
SIWE_DOMAINS = ("pythai-draiml.static.hf.space", "127.0.0.1:8766", "localhost:8766")
TOKEN_DAYS = 7
DAILY_TOKENS = 10 ** 12     # credit ceiling per wallet per UTC day: 1 trillion LUV (operator set 2026-11-27)
SIWE_MAX = 1024             # a sign-in message is a few hundred bytes; hashing big ones in pure Python is a CPU sink
AUTH_RATE = (10, 60)        # /auth/nonce and /auth/verify per IP
NONCES_PER_ADDRESS = 3
MAX_NONCES = 2000
MAX_WORKERS = 512
WORKERS_PER_IP = 8
MAX_CONNECTIONS = 256
BODY_TIMEOUT_S = 15
STRIKES_BAR = 3
_ORIGIN_DEV = re.compile(r"^http://(127\.0\.0\.1|localhost)(:\d{1,5})?$")


def now() -> float:
    return time.monotonic()


@dataclass
class Worker:
    session: str
    model: str
    engine: str
    share_pct: int
    wallet: str
    contributor: str
    ip: str
    seen: float = field(default_factory=now)
    paused: bool = False
    jobs: int = 0
    tokens: int = 0
    strikes: int = 0
    waiter: asyncio.Future | None = None


@dataclass
class Job:
    id: str
    model: str
    messages: list
    max_tokens: int
    temperature: float
    created: float = field(default_factory=now)
    tries: int = 0
    holder: str = ""
    lease_until: float = 0.0
    done: asyncio.Future | None = None
    client_ip: str = ""
    check_of: str = ""           # a cross-check copy points at its original
    compare: dict = field(default_factory=dict)   # cross-check: session -> answer, original first
    who: dict = field(default_factory=dict)       # cross-check: session -> (wallet, ip, engine)


class Router:
    def __init__(self, ledger_path: str, keys_path: str | None = None):
        state = os.path.dirname(os.path.abspath(ledger_path))
        self.claims_path = os.path.join(state, "claims.jsonl")
        secret = os.path.join(state, "secret.key")
        if not os.path.exists(secret):
            with open(os.open(secret, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
                f.write(secrets.token_bytes(32))
        with open(secret, "rb") as f:
            self.secret = f.read()
        self.nonces: dict[str, tuple[str, float]] = {}
        self.workers: dict[str, Worker] = {}
        self.queue: collections.deque[Job] = collections.deque()
        self.jobs: dict[str, Job] = {}
        self.ledger_path = ledger_path
        self.keys = self._load_keys(keys_path)
        self.rate: dict[str, collections.deque] = {}
        self.strikes = collections.Counter()      # by "w:<wallet>" and "ip:<ip>": rejoining does not clear them
        self.stats = collections.Counter()
        self.started = time.time()
        self.totals: dict[str, list] = {}         # wallet -> [tokens, wei, jobs]; loaded once, kept current
        self.daily: dict[tuple, int] = {}         # (wallet, utc day) -> tokens credited
        self._load_totals()
        self._claims_cache: tuple[float, dict] = (-1.0, {})

    # ── helpers ──────────────────────────────────────────────────────────────────────────────────────────────────
    @staticmethod
    def _load_keys(path):
        if not path or not os.path.exists(path):
            return None  # open: rate-limited per IP
        with open(path) as f:
            return {line.strip() for line in f if line.strip() and not line.startswith("#")}

    def _load_totals(self) -> None:
        if not os.path.exists(self.ledger_path):
            return
        with open(self.ledger_path) as f:
            for line in f:
                try:
                    self._count(json.loads(line))
                except (ValueError, TypeError, AttributeError):
                    continue

    def _count(self, e: dict) -> None:
        wallet = str(e.get("wallet", "")).lower()
        if not wallet:
            return
        tok = int(e.get("tokens", 0))
        t = self.totals.setdefault(wallet, [0, 0, 0])
        t[0] += tok
        t[1] += int(e.get("luv_wei", tok * WEI_PER_TOKEN))   # the rate when it was earned
        t[2] += 1
        day = (wallet, int(e.get("t", time.time())) // 86400)
        self.daily[day] = self.daily.get(day, 0) + tok

    def _ledger(self, entry: dict) -> None:
        with open(self.ledger_path, "a") as f:
            f.write(json.dumps(entry, separators=(",", ":")) + "\n")
        self._count(entry)

    def _limited(self, ip: str, rule: tuple = RATE, bucket: str = "") -> bool:
        q = self.rate.setdefault(bucket + ip, collections.deque())
        t = now()
        while q and t - q[0] > rule[1]:
            q.popleft()
        if len(q) >= rule[0]:
            return True
        q.append(t)
        return False

    def _barred(self, w: Worker) -> bool:
        return self.strikes["ip:" + w.ip] >= STRIKES_BAR or (bool(w.wallet) and self.strikes["w:" + w.wallet.lower()] >= STRIKES_BAR)

    def _strike(self, wallet: str, ip: str, why: str = "") -> None:
        self.strikes["ip:" + ip] += 1
        if wallet:
            self.strikes["w:" + wallet.lower()] += 1
            # for the operator's payout review (payout.py); the wallet only, no IP
            with open(os.path.join(os.path.dirname(self.claims_path), "strikes.jsonl"), "a") as f:
                f.write(json.dumps({"t": int(time.time()), "wallet": wallet.lower(), "why": why}, separators=(",", ":")) + "\n")

    def _credit(self, w: Worker, j: Job, text: str, claimed) -> tuple[int, str]:
        """Tokens to credit for an accepted answer, and why fewer than claimed. A receipt proves only that the text
        hashes to what the worker said, so the claim is bounded by what the router can see: the job's limit, the
        answer's length (every token is at least one character), no credit for answering yourself, and a daily ceiling
        per wallet. Payout stays an operator step on top of this."""
        try:
            n = max(0, int(claimed or 0))
        except (TypeError, ValueError):
            n = 0
        n = min(n, j.max_tokens, len(text))
        if j.client_ip and j.client_ip == w.ip:
            return 0, "self-served"
        if w.wallet:
            day = (w.wallet.lower(), int(time.time()) // 86400)
            room = max(0, DAILY_TOKENS - self.daily.get(day, 0))
            if n > room:
                return room, "daily ceiling"
        return n, ""

    def _wake_one(self) -> None:
        for w in self.workers.values():
            if w.waiter and not w.waiter.done() and not w.paused:
                w.waiter.set_result(True)
                return

    def _take(self, w: Worker) -> Job | None:
        for _ in range(len(self.queue)):
            j = self.queue.popleft()
            if j.done is not None and j.done.done() and not j.check_of:
                continue  # the client gave up
            if j.model != w.model:
                self.queue.append(j)
                continue
            if j.check_of and (w.session in j.compare or w.ip in {v[1] for v in j.who.values()}
                               or (w.wallet and w.wallet.lower() in {v[0] for v in j.who.values() if v[0]})):
                self.queue.append(j)  # a cross-check must go to a different worker (session, IP and wallet)
                continue
            j.holder, j.lease_until, j.tries = w.session, now() + LEASE_S, j.tries + 1
            return j
        return None

    def _requeue(self, j: Job, why: str) -> None:
        j.holder = ""
        if j.tries >= MAX_TRIES:
            if j.done and not j.done.done():
                j.done.set_exception(RuntimeError(f"no worker could finish it ({why})"))
            self.jobs.pop(j.id, None)
            self.stats["jobs_failed"] += 1
            return
        self.queue.appendleft(j)
        self._wake_one()

    async def maintain(self) -> None:
        """Every few seconds: drop silent workers, take back expired leases, forget finished jobs."""
        while True:
            await asyncio.sleep(5)
            t = now()
            for s, w in list(self.workers.items()):
                if t - w.seen > SESSION_TTL_S:
                    self.workers.pop(s, None)
                    self.stats["workers_dropped"] += 1
            for k, q in list(self.rate.items()):
                if not q or t - q[-1] > 120:
                    self.rate.pop(k, None)
            for j in list(self.jobs.values()):
                if j.check_of and not j.holder and t - j.created > 3600:
                    self.jobs.pop(j.id, None)       # a cross-check nobody else could take
                    continue
                if j.holder and (t > j.lease_until or j.holder not in self.workers):
                    self._requeue(j, "lease expired")
                elif not j.holder and j.done is not None and j.done.done() and not j.check_of:
                    self.jobs.pop(j.id, None)

    # ── worker API (dmind) ───────────────────────────────────────────────────────────────────────────────────────
    def join(self, b: dict, ip: str, wallet: str = "") -> dict:
        sha = str(b.get("model_sha256", "")).lower()
        model = next((m for m, v in MODELS.items() if v["sha256"] == sha), None)
        if not model:
            return {"ok": False, "reason": "this host serves only pinned models", "models": MODELS}
        if len(self.workers) >= MAX_WORKERS or sum(1 for w in self.workers.values() if w.ip == ip) >= WORKERS_PER_IP:
            return {"ok": False, "reason": "too many workers from here right now; try again later"}
        s = secrets.token_hex(16)  # the wallet comes only from a login333 · drAIML sign-in
        self.workers[s] = Worker(s, model, str(b.get("engine", ""))[:40], max(1, min(100, int(b.get("share_pct") or 10))),
                                 wallet, str(b.get("contributor", ""))[:20], ip)
        self.stats["joins"] += 1
        return {"ok": True, "session": s, "host": HOST_LABEL, "model": model, "engine_group": MODELS[model]["group"],
                "ttl_s": SESSION_TTL_S, "pull_wait_s": PULL_WAIT_S, "lease_s": LEASE_S,
                "wallet": wallet, "trust": {"note": "receipts checked; occasional cross-checks between workers"}}

    def _worker(self, b: dict) -> Worker | None:
        w = self.workers.get(str(b.get("session", "")))
        if w:
            w.seen = now()
        return w

    def update(self, b: dict) -> dict:
        w = self._worker(b)
        if not w:
            return {"ok": False, "reason": "unknown session"}
        if "paused" in b:
            w.paused = bool(b["paused"])
        if b.get("share_pct"):
            w.share_pct = max(1, min(100, int(b["share_pct"])))
        held = [j.id for j in self.jobs.values() if j.holder == w.session]
        out = {"ok": True}
        for jid in held:  # a job its client abandoned is withdrawn
            j = self.jobs[jid]
            if j.done is not None and j.done.done() and not j.check_of:
                out["cancelled"] = jid
            else:
                j.lease_until = now() + LEASE_S
        return out

    async def pull(self, b: dict) -> dict:
        w = self._worker(b)
        if not w:
            return {"ok": False, "reason": "unknown session"}
        if self._barred(w):
            return {"ok": False, "barred": True, "reason": "answers did not match other workers"}
        w.paused = False
        j = self._take(w)
        if not j:
            w.waiter = asyncio.get_running_loop().create_future()
            try:
                await asyncio.wait_for(w.waiter, PULL_WAIT_S)
            except asyncio.TimeoutError:
                pass
            w.waiter, w.seen = None, now()
            j = self._take(w)
        if not j:
            return {"ok": True, "job": None}
        return {"ok": True, "job": {"job": j.id, "messages": j.messages, "max_tokens": j.max_tokens,
                                    "temperature": j.temperature, "model_sha256": MODELS[j.model]["sha256"],
                                    "lease_s": LEASE_S, "kind": "chat", "kind_label": "consultation",
                                    "purpose": "an answer for a drAIML visitor"}}

    def result(self, b: dict) -> dict:
        w = self._worker(b)
        j = self.jobs.get(str(b.get("job", "")))
        if not w or not j or j.holder != w.session:
            return {"ok": False, "reason": "not your job (lease expired?)"}
        text, rc, usage = str(b.get("text", "")), b.get("receipt") or {}, b.get("usage") or {}
        if not isinstance(rc, dict) or not isinstance(usage, dict):
            rc, usage = {}, {}
        good = (hashlib.sha256(text.encode()).hexdigest() == rc.get("response_sha256")
                and str(rc.get("model_sha256", "")).lower() == MODELS[j.model]["sha256"])
        if not good:
            w.strikes += 1
            self._strike(w.wallet, w.ip, "bad receipt")
            self._requeue(j, "receipt did not match")
            self.stats["receipts_bad"] += 1
            return {"ok": False, "reason": "the receipt does not match the text or the pinned model"}
        tokens, why = self._credit(w, j, text, usage.get("completion_tokens"))
        w.jobs += 1
        self.stats["jobs_done"] += 1
        j.holder = ""
        if j.check_of:
            return self._checked(w, j, text, rc, tokens, why)
        w.tokens += tokens
        self.stats["tokens"] += tokens
        self._ledger({"t": int(time.time()), "host": HOST_LABEL, "wallet": w.wallet, "job": j.id, "tokens": tokens,
                      "luv_wei": str(tokens * WEI_PER_TOKEN), "response_sha256": rc.get("response_sha256"),
                      "engine": w.engine, "check": False, **({"uncredited": why} if why else {})})
        if j.done and not j.done.done():
            j.done.set_result({"text": text, "receipt": rc, "usage": usage, "timings": b.get("timings") or {},
                               "worker": {"engine": w.engine, "contributor": w.contributor}})
        if (j.temperature == 0 and random.random() < CROSS_CHECK and len(self.workers) > 1
                and len(self.queue) < MAX_QUEUE):
            c = Job(secrets.token_hex(8), j.model, j.messages, j.max_tokens, 0.0, check_of=j.id,
                    compare={w.session: text}, who={w.session: (w.wallet.lower(), w.ip, w.engine)})
            self.jobs[c.id] = c
            self.queue.append(c)
            self._wake_one()
        return {"ok": True, "credited_tokens": tokens, "luv_wei": str(tokens * WEI_PER_TOKEN), "audit": "receipt",
                **({"uncredited": why} if why else {})}

    def _checked(self, w: Worker, j: Job, text: str, rc: dict, tokens: int, why: str) -> dict:
        """A cross-check copy came back. Agreement credits the checker. A disagreement goes to a third worker; the
        side the third answer agrees with is right, and the other side gets a strike (on its wallet and IP, so a new
        session does not clear it). Copies are credited only once they agree with someone."""
        j.compare[w.session] = text
        j.who[w.session] = (w.wallet.lower(), w.ip, w.engine)
        texts = list(j.compare.values())
        if len(texts) == 2 and texts[0] != texts[1]:
            self.stats["cross_mismatch"] += 1
            j.tries = 0
            if len(self.queue) < MAX_QUEUE:
                self.queue.append(j)      # to a third worker, to break the tie
                self._wake_one()
            else:
                self.jobs.pop(j.id, None)
            return {"ok": True, "credited_tokens": 0, "luv_wei": "0", "audit": "cross-check (tie-break pending)"}
        majority = max(set(texts), key=texts.count)
        agreed = texts.count(majority) >= 2
        self.stats["cross_match" if len(texts) == 2 else "cross_tiebreaks"] += 1
        if agreed and len(texts) == 3:
            for s, t in j.compare.items():
                if t != majority:
                    self._strike(j.who[s][0], j.who[s][1], "lost a cross-check tie-break")
                    if s in self.workers:
                        self.workers[s].strikes += 1
        self.jobs.pop(j.id, None)
        credit = tokens if (agreed and text == majority) else 0
        why = why if credit else (why or "cross-check disagreed")
        if credit:
            w.tokens += credit
            self.stats["tokens"] += credit
        self._ledger({"t": int(time.time()), "host": HOST_LABEL, "wallet": w.wallet, "job": j.id, "tokens": credit,
                      "luv_wei": str(credit * WEI_PER_TOKEN), "response_sha256": rc.get("response_sha256"),
                      "engine": w.engine, "check": True, **({"uncredited": why} if why else {})})
        return {"ok": True, "credited_tokens": credit, "luv_wei": str(credit * WEI_PER_TOKEN), "audit": "cross-check",
                **({"uncredited": why} if why else {})}

    def decline(self, b: dict, failed: bool = False) -> dict:
        w = self._worker(b)
        j = self.jobs.get(str(b.get("job", "")))
        if w and j and j.holder == w.session:
            if not failed:
                j.tries -= 1  # declining is not a failed try
            self._requeue(j, str(b.get("reason", "declined"))[:80])
        return {"ok": True}

    def leave(self, b: dict) -> dict:
        w = self.workers.pop(str(b.get("session", "")), None)
        if w:
            for j in list(self.jobs.values()):
                if j.holder == w.session:
                    self._requeue(j, "worker left")
        return {"ok": True}

    # ── client API (delegation) ─────────────────────────────────────────────────────────────────────────────────
    async def complete(self, b: dict, ip: str, key: str) -> tuple[int, dict]:
        if self.keys is not None and key not in self.keys:
            return 401, {"error": {"message": "a client key is required"}}
        if self.keys is None and self._limited(ip):
            return 429, {"error": {"message": f"at most {RATE[0]} requests per {RATE[1]} s"}}
        model = str(b.get("model") or "Bonsai-1.7B-Q1_0")
        if model not in MODELS:
            return 404, {"error": {"message": f"unknown model; this host serves {list(MODELS)}"}}
        msgs = b.get("messages")
        if not isinstance(msgs, list) or not msgs:
            return 400, {"error": {"message": "messages are required"}}
        if not any(w.model == model for w in self.workers.values()):
            return 503, {"error": {"message": "no worker is lending compute right now; try again soon"}}
        if len(self.queue) >= MAX_QUEUE:
            return 503, {"error": {"message": "the queue is full; try again soon"}}
        j = Job(secrets.token_hex(8), model, msgs, max(1, min(MAX_TOKENS, int(b.get("max_tokens") or 400))),
                float(b.get("temperature") if b.get("temperature") is not None else 0.3))
        j.client_ip = ip
        j.done = asyncio.get_running_loop().create_future()
        self.jobs[j.id] = j
        self.queue.append(j)
        self.stats["requests"] += 1
        self._wake_one()
        try:
            r = await asyncio.wait_for(asyncio.shield(j.done), CLIENT_WAIT_S)
        except asyncio.TimeoutError:
            j.done.cancel()
            return 504, {"error": {"message": "no worker answered in time"}}
        except RuntimeError as e:
            return 502, {"error": {"message": str(e)}}
        u = r["usage"]
        return 200, {"id": "chatcmpl-" + j.id, "object": "chat.completion", "created": int(time.time()), "model": model,
                     "choices": [{"index": 0, "message": {"role": "assistant", "content": r["text"]},
                                  "finish_reason": "stop"}],
                     "usage": u, "timings": r["timings"], "bankml_receipt": r["receipt"],
                     "draiml_dmind": {"host": HOST_LABEL, "worker": r["worker"]}}

    # ── login333 · drAIML: Sign-In with Ethereum ────────────────────────────────────────────────────────────────
    def nonce(self, address: str) -> dict:
        if not (address.startswith("0x") and len(address) == 42):
            return {"ok": False, "reason": "an Ethereum address is required"}
        t, addr = now(), address.lower()
        for k, (_, exp) in list(self.nonces.items()):
            if exp < t:
                self.nonces.pop(k, None)
        mine = [k for k, (a, _) in self.nonces.items() if a == addr]
        for k in mine[:max(0, len(mine) - NONCES_PER_ADDRESS + 1)]:
            self.nonces.pop(k, None)          # an address keeps only its latest few codes
        while len(self.nonces) >= MAX_NONCES:
            self.nonces.pop(next(iter(self.nonces)))   # evict the oldest instead of locking everyone out
        n = secrets.token_hex(8)
        self.nonces[n] = (addr, t + 300)
        return {"ok": True, "nonce": n, "expires_s": 300, "domains": SIWE_DOMAINS, "chain_id": 1}

    def _token(self, address: str) -> str:
        exp = int(time.time()) + TOKEN_DAYS * 86400
        mac = hmac.new(self.secret, f"{address}|{exp}".encode(), "sha256").hexdigest()[:40]
        return f"{address}.{exp}.{mac}"

    def wallet_of(self, auth: str) -> str:
        """The signed-in wallet a bearer token names, or "" if it is missing, forged or expired."""
        try:
            address, exp, mac = auth.removeprefix("Bearer ").strip().split(".")
        except ValueError:
            return ""
        good = hmac.new(self.secret, f"{address}|{exp}".encode(), "sha256").hexdigest()[:40]
        return address if hmac.compare_digest(good, mac) and int(exp) > time.time() else ""

    def verify(self, b: dict) -> dict:
        msg, sig = str(b.get("message", "")), str(b.get("signature", ""))
        if len(msg) > SIWE_MAX or len(sig) > 200:
            return {"ok": False, "reason": "the sign-in message is too long"}
        try:
            f = siwe.parse_siwe(msg)
        except ValueError as e:
            return {"ok": False, "reason": str(e)}
        if f["domain"] not in SIWE_DOMAINS or f["chain"] != "1" or urlsplit(f["uri"]).netloc != f["domain"]:
            return {"ok": False, "reason": "this sign-in is for another site or chain"}
        held = self.nonces.pop(f["nonce"], None)
        if not held or held[0] != f["address"].lower() or held[1] < now():
            return {"ok": False, "reason": "the one-time code is unknown or expired: sign in again"}
        try:
            issued = datetime.fromisoformat(f["issued"].replace("Z", "+00:00"))
            if abs((datetime.now(timezone.utc) - issued).total_seconds()) > 600:
                return {"ok": False, "reason": "the sign-in message is too old"}
            if f.get("expires") and datetime.fromisoformat(f["expires"].replace("Z", "+00:00")) < datetime.now(timezone.utc):
                return {"ok": False, "reason": "the sign-in message has expired"}
            signer = siwe.personal_signer(msg, sig)
        except ValueError as e:
            return {"ok": False, "reason": f"the signature does not check: {e}"}
        if signer.lower() != f["address"].lower():
            return {"ok": False, "reason": "the signature is from another wallet"}
        self.stats["signins"] += 1
        return {"ok": True, "address": signer, "token": self._token(signer), "expires_days": TOKEN_DAYS}

    # ── earnings and payout claims ──────────────────────────────────────────────────────────────────────────────
    def _all_claims(self) -> dict:
        """Claims by id, re-read only when the file changes (payout.py marks payments in it)."""
        try:
            mtime = os.stat(self.claims_path).st_mtime
        except OSError:
            return {}
        if mtime != self._claims_cache[0]:
            rows: dict[str, dict] = {}
            with open(self.claims_path) as f:
                for line in f:
                    try:
                        e = json.loads(line)
                        rows.setdefault(e["id"], {}).update(e)
                    except (ValueError, KeyError, TypeError):
                        continue
            self._claims_cache = (mtime, rows)
        return self._claims_cache[1]

    def _claims(self, wallet: str) -> tuple[int, int, list]:
        claimed = paid = 0
        rows = [c for c in self._all_claims().values() if str(c.get("wallet", "")).lower() == wallet.lower()]
        for c in rows:
            claimed += int(c.get("luv_wei", 0))
            if c.get("status") == "paid":
                paid += int(c.get("luv_wei", 0))
        return claimed, paid, sorted(rows, key=lambda c: c.get("t", 0))[-10:]

    def claim(self, wallet: str) -> dict:
        if not wallet:
            return {"ok": False, "reason": "sign in with login333 · drAIML first"}
        m = self.me(wallet)
        avail = int(m["available_wei"])
        if avail <= 0:
            return {"ok": False, "reason": "nothing to claim yet", **m}
        c = {"id": secrets.token_hex(6), "t": int(time.time()), "wallet": wallet, "luv_wei": str(avail),
             "token": "SHAMBA LUV 0x2711111111683b8708cb9a48cbf36a51315f8254", "status": "requested"}
        with open(self.claims_path, "a") as f:
            f.write(json.dumps(c, separators=(",", ":")) + "\n")
        self.stats["claims"] += 1
        return {"ok": True, "claim": c, **self.me(wallet)}

    def insight(self) -> dict:
        return {"host": HOST_LABEL, "version": VERSION, "up_s": int(time.time() - self.started),
                "workers": len(self.workers), "lending": sum(1 for w in self.workers.values() if not w.paused),
                "queue": len(self.queue), "models": list(MODELS), "stats": dict(self.stats)}

    def me(self, wallet: str) -> dict:
        tokens, wei, jobs = self.totals.get(wallet.lower(), [0, 0, 0]) if wallet else (0, 0, 0)
        claimed, paid, claims = self._claims(wallet) if wallet else (0, 0, [])
        f18 = lambda x: f"{x // 10**18}.{x % 10**18:018d}"  # noqa: E731
        return {"wallet": wallet, "jobs": jobs, "tokens": tokens, "luv_wei": str(wei), "luv": f18(wei),
                "claimed_wei": str(claimed), "paid_wei": str(paid), "available_wei": str(wei - claimed),
                "available": f18(wei - claimed), "claims": claims, "rule": "1 SHAMBA LUV per generated token",
                "daily_ceiling_tokens": DAILY_TOKENS}


# ── a minimal HTTP/1.1 server (stdlib asyncio) ───────────────────────────────────────────────────────────────────
def cors(origin: str) -> dict:
    if origin in ALLOWED_ORIGINS or _ORIGIN_DEV.match(origin):
        return {"Access-Control-Allow-Origin": origin, "Vary": "Origin",
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                "Access-Control-Allow-Headers": "authorization, content-type",
                "Access-Control-Max-Age": "600"}
    return {}


_open_connections = 0


async def handle(router: Router, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, trust_proxy: bool):
    global _open_connections
    if _open_connections >= MAX_CONNECTIONS:
        writer.close()
        return
    _open_connections += 1
    try:
        await _handle(router, reader, writer, trust_proxy)
    except Exception:  # never take the router down, never print a client's garbage as a traceback
        router.stats["connection_errors"] += 1
        writer.close()
    finally:
        _open_connections -= 1


async def _handle(router: Router, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, trust_proxy: bool):
    try:
        head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 15)
    except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionError):
        writer.close()
        return
    lines = head.decode("latin-1").split("\r\n")
    try:
        method, target, _ = lines[0].split(" ", 2)
    except ValueError:
        writer.close()
        return
    h = {k.strip().lower(): v.strip() for k, v in (ln.split(":", 1) for ln in lines[1:] if ":" in ln)
         if "\n" not in v and "\r" not in v}
    status, out, extra = 200, {}, {}
    # Apache appends the address it saw to X-Forwarded-For: the last entry is the real one, earlier ones are the client's
    ip = (h.get("x-forwarded-for", "").split(",")[-1].strip() if trust_proxy else "") or \
        (writer.get_extra_info("peername") or ("?",))[0]
    path = "/"
    try:
        n = int(h.get("content-length") or 0)
        path = urlsplit(target).path.rstrip("/") or "/"
        for prefix in ("/draiml-dmind",):  # served under a path on a shared vhost
            if path.startswith(prefix):
                path = path[len(prefix):] or "/"
        if n < 0:
            raise ValueError("negative length")
        if n > MAX_BODY:
            status, out = 413, {"error": "request too large"}
        elif method == "OPTIONS":
            status = 204
        else:
            try:
                raw = await asyncio.wait_for(reader.readexactly(n), BODY_TIMEOUT_S) if n else b""
            except (asyncio.TimeoutError, asyncio.IncompleteReadError):
                writer.close()
                return
            body = json.loads(raw) if raw else {}
            if not isinstance(body, dict):
                raise ValueError("the body must be a JSON object")
            stream = bool(body.get("stream"))
            if method == "GET" and path in ("/", "/health", "/sharedcpu/health"):
                out = {"ok": True, "host": HOST_LABEL, "version": VERSION}
            elif method == "GET" and path == "/insight/sharedcpu":
                out = router.insight()
            elif method == "GET" and path in ("/v1/models", "/models"):
                out = {"object": "list", "data": [{"id": m, "object": "model", "owned_by": HOST_LABEL} for m in MODELS]}
            elif method == "GET" and path == "/sharedcpu/me":
                out = router.me(router.wallet_of(h.get("authorization", ""))
                                or parse_qs(urlsplit(target).query).get("wallet", [""])[0])
            elif method == "GET" and path == "/auth/nonce":
                if router._limited(ip, AUTH_RATE, "auth:"):
                    status, out = 429, {"ok": False, "reason": "too many sign-in attempts; wait a minute"}
                else:
                    out = router.nonce(parse_qs(urlsplit(target).query).get("address", [""])[0])
            elif method == "POST" and path == "/auth/verify":
                if router._limited(ip, AUTH_RATE, "auth:"):
                    status, out = 429, {"ok": False, "reason": "too many sign-in attempts; wait a minute"}
                else:
                    out = router.verify(body)
            elif method == "POST" and path == "/sharedcpu/claim":
                out = router.claim(router.wallet_of(h.get("authorization", "")))
            elif method == "POST" and path == "/sharedcpu/join":
                out = router.join(body, ip, router.wallet_of(h.get("authorization", "")))
            elif method == "POST" and path == "/sharedcpu/update":
                out = router.update(body)
            elif method == "POST" and path == "/sharedcpu/pull":
                out = await router.pull(body)
            elif method == "POST" and path == "/sharedcpu/result":
                out = router.result(body)
            elif method == "POST" and path in ("/sharedcpu/decline", "/sharedcpu/fail"):
                out = router.decline(body, failed=path.endswith("fail"))
            elif method == "POST" and path == "/sharedcpu/leave":
                out = router.leave(body)
            elif method == "POST" and path in ("/v1/chat/completions", "/chat/completions"):
                key = h.get("authorization", "").removeprefix("Bearer ").strip()
                status, out = await router.complete(body, ip, key)
                if stream and status == 200:  # one SSE event with the whole answer, then [DONE]
                    msg = out["choices"][0]["message"]["content"]
                    chunk = {**out, "object": "chat.completion.chunk",
                             "choices": [{"index": 0, "delta": {"role": "assistant", "content": msg}, "finish_reason": "stop"}]}
                    payload = f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n".encode()
                    hdr = {"Content-Type": "text/event-stream", "Cache-Control": "no-cache", **cors(h.get("origin", ""))}
                    writer.write(("HTTP/1.1 200 OK\r\n" + "".join(f"{k}: {v}\r\n" for k, v in hdr.items())
                                  + f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n").encode() + payload)
                    await writer.drain()
                    writer.close()
                    return
            else:
                status, out = 404, {"error": "not found"}
    except (ValueError, TypeError) as e:
        status, out = 400, {"error": f"bad request: {e}"}
    except Exception as e:  # never take the router down
        status, out = 500, {"error": f"{type(e).__name__}"}
    data = b"" if status == 204 else json.dumps(out).encode()
    reason = {200: "OK", 204: "No Content", 400: "Bad Request", 401: "Unauthorized", 404: "Not Found", 413: "Too Large",
              429: "Too Many Requests", 500: "Error", 502: "Bad Gateway", 503: "Unavailable", 504: "Timeout"}.get(status, "OK")
    hdr = {"Content-Type": "application/json", "Cache-Control": "no-store", **cors(h.get("origin", "")), **extra}
    if status in (429, 503):
        hdr["Retry-After"] = "30"
    try:
        writer.write((f"HTTP/1.1 {status} {reason}\r\n" + "".join(f"{k}: {v}\r\n" for k, v in hdr.items())
                      + f"Content-Length: {len(data)}\r\nConnection: close\r\n\r\n").encode() + data)
        await writer.drain()
    except ConnectionError:
        pass
    writer.close()


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=4041)
    ap.add_argument("--ledger", default="ledger.jsonl")
    ap.add_argument("--keys", default=None, help="file of client keys (one per line); without it: open, rate-limited")
    ap.add_argument("--trust-proxy", action="store_true", help="take the client IP from X-Forwarded-For")
    a = ap.parse_args()
    router = Router(a.ledger, a.keys)
    server = await asyncio.start_server(lambda r, w: handle(router, r, w, a.trust_proxy), a.bind, a.port,
                                        limit=MAX_BODY + 8192)
    asyncio.create_task(router.maintain())
    print(f"{HOST_LABEL} router {VERSION} on {a.bind}:{a.port}", flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
