# drAIML.dmind — host / router for inference maintenance and delegation

drAIML.dmind is a **router, not an inference server**. The host machine does no thinking: it keeps a queue and
a ledger, and hands every question to someone who lends compute.

```
 clients                         drAIML.dmind (router)                      workers
 ───────                         ─────────────────────                      ───────
 drAIML "drAIML.dmind" source ─▶ POST /v1/chat/completions                  browsers running Bonsai-1.7B
 any OpenAI-compatible app       │  queue ─ lease ─ re-queue                 (drAIML's ❤️ Donate compute,
                                 │  receipt + model-pin check                 browseML), bankml serve
                                 │  occasional cross-check  ◀── join · pull · result · decline · fail · leave
                                 └─ ledger: 1 LUV per generated token
```

## Delegation
- A client's chat request becomes a **job** (max 600 tokens). Without workers the router answers 503 with
  `Retry-After: 30` at once, so nobody waits for nothing.
- Workers **long-poll** `/sharedcpu/pull` (25 s) and run the job exactly as sent on their own engine.
- The answer reaches the client only after the router checks its **bankML receipt**: `response_sha256`
  must be the sha256 of the text, and `model_sha256` must be the pinned model
  (Bonsai-1.7B Q1_0, `3d7c6c90…f7e3`).
- `stream: true` is accepted: the whole answer comes as one SSE event, then `[DONE]`.

## Maintenance
- **Worker registry:** a session silent for 90 s is dropped. Heartbeats come via `/sharedcpu/update`, and the
  donor's `share_pct` and pauses are recorded.
- **Leases:** a job held 300 s without a result goes back to the queue, up to 3 tries.
  - Declined jobs are re-queued without counting a try (the donor's own question came first).
  - A failed job counts a try.
  - If the client gives up, the job is withdrawn (`cancelled` on the next heartbeat).
- **Trust:** a receipt shows only that the text hashes to what the worker said. The worker holds no key, so a receipt is
  not proof of work, and credit is bounded by what the router itself can see:
  - Tokens credited are capped at the job's `max_tokens` and at the answer's length in characters.
  - Answering a question asked from your own IP earns nothing.
  - Each wallet has a daily ceiling of 1 trillion tokens (1 trillion LUV). `payout.py review` flags any day over 150,000.
  - A bad receipt is refused, the job is re-queued and the worker gets a strike.
  - 5% of temperature-0 jobs also go to a second worker with a different session, IP and wallet. If the two disagree, a
    third worker breaks the tie and the odd one out gets a strike. A copy earns credit only once it agrees with someone.
  - Strikes are kept per wallet and per IP, so a new session does not clear them. Three bar the worker.
  - Payout stays a human step: the operator reviews claims before paying.
- **Ledger:** `ledger.jsonl` records wallet, job, tokens, `luv_wei` (1 SHAMBA LUV = 10^18 wei per generated token,
  dmind's paymint rule, SCIEN·TIFIC 18-decimal measurement) and the answer's sha256.
  - `GET /sharedcpu/me?wallet=0x…` sums it.
  - The router signs and pays nothing: payout is a separate, operator-run step.
- **Visibility:** `GET /health` and `GET /insight/sharedcpu` (workers, lending, queue, counters); `GET /v1/models`.
- **Abuse limits:**
  - Open clients get 6 requests per minute per IP (or pass `--keys` for keyed clients). The client IP is the last
    X-Forwarded-For entry, the one Apache appends.
  - Sign-in: 10 nonce or verify requests per minute per IP, messages of at most 1 KB, 3 open codes per address, and
    the oldest code is evicted when the table is full.
  - Workers: 8 sessions per IP, 512 in all.
  - Connections and requests: 256 connections at once, a 15 s limit to send headers and another to send the body, a
    64 KB body cap, and a queue cap of 64. Malformed requests get a 400.
  - CORS only for drAIML's exact origins, plus `http://127.0.0.1` / `localhost` on any port for development.
  - Earnings are summed in memory, not by re-reading the ledger.

## login333 · drAIML sign-in, earnings and payouts
- `GET /auth/nonce?address=0x…` issues a one-time code, valid for 5 minutes.
- `POST /auth/verify {message, signature}` checks the Sign-In with Ethereum message (EIP-4361) and its
  personal_sign signature (EIP-191). The domain, the URI's host, chain 1, the issue time (within 10 minutes) and any
  expiry are all checked.
  - Recovery runs offline in `siwe.py`: keccak-256 and secp256k1, standard library only, about 30 ms of CPU.
  - The message must be for drAIML's domain and chain 1, and the code must be unused.
  - It returns a 7-day token.
- A donor who joins with that token earns to that wallet; without one, its work is counted but no wallet earns it.
- `GET /sharedcpu/me` (token) shows LUV earned, claimed, paid and available.
- `POST /sharedcpu/claim` (token) records a payout claim for everything available.
- `payout.py` is the operator's side. It holds no key and sends nothing: the operator pays from their own wallet.
  - `review` shows each claiming wallet's work with flags to look at before paying: strikes, a day near the ceiling,
    short answers, many uncredited jobs, never cross-checked, or a large first day. The router records strikes in
    `strikes.jsonl`, by wallet only.
  - `list` shows open claims.
  - `batch` writes a CSV (address, amount in wei).
  - `mark ID 0xTX` records a payment, which donors then see in the panel with its transaction link.

## Footprint
Python standard library only (asyncio), one process, about 14 MB of memory, idle between requests. It runs on
the busy one-core VPS as a sandboxed systemd service:

- dynamic user
- `CPUQuota=5%`, `CPUWeight=100` (a lower weight starved it behind mindX), `Nice=19`
- idle I/O
- `MemoryMax=64M`
- read-only system

Live at **https://deltaverse.pythai.net/draiml-dmind/**, proxied by Apache to `127.0.0.1:4041`.

## Run it
```bash
python3 draiml_router.py --bind 127.0.0.1 --port 4041 --ledger ledger.jsonl --trust-proxy
```
Tests: `pytest tests/test_router.py`. The worker wire protocol is dmind's, as browseML's share module speaks it.
