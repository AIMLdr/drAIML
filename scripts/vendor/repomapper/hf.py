"""Snapshot a Hugging Face organization (or user) from the Hub API, gently.

Writes <out>/huggingface/<owner>/:
  owner.json    the account: login, name, description, type
  repos.json    models, datasets and spaces: type, name, dates, likes, downloads, task, sdk, licence, base models
  graph.json    [{type, name, parent, parent_status}]: the upstream of every copy whose card names one
  snapshot.json {owner, host, taken, mode, api_calls, private_included}

Standard library only. Public repositories are read without logging in; HF_TOKEN is read and sent only with
include_private. All calls go through the bottleneck in pace.py: one per 100 repositories of each type, plus two for
each copy (its card, and whether its upstream is still there).

The Hub keeps no record of forks. A copy is a repository whose name says so (fork, mirror, copy, clone, duplicate)
or a Space with duplicated_from; its upstream is the one its card links: "fork of [owner/name](https://huggingface.co/...)".
base_model is kept apart: it says what a model was trained from, which is not what a repository was copied from.
"""
import datetime, json, os, re, urllib.error, urllib.parse, urllib.request

from . import __version__
from .pace import DEFAULT_MODE, Bottleneck, Reply

HUB = "https://huggingface.co"
TYPES = ("model", "dataset", "space")
PREFIX = {"model": "", "dataset": "datasets/", "space": "spaces/"}
COMMON = ("author", "cardData", "createdAt", "disabled", "lastModified", "likes", "private", "tags")
EXPAND = {"model": COMMON + ("downloads", "gated", "library_name", "pipeline_tag"),
          "dataset": COMMON + ("downloads", "gated", "description"),
          "space": COMMON + ("sdk",)}
COPY_NAME = re.compile(r"(^|[-_.])(fork|mirror|copy|clone|duplicate)([-_.]|$)", re.I)
COPY_CARD = re.compile(r"\b(?:fork|mirror|copy|clone|duplicate)\W{0,4}\s+of\s+\W{0,4}\[[^\]]*\]\("
                       r"https://(?:huggingface\.co|hf\.co)/((?:datasets/|spaces/)?[\w.-]+/[\w.-]+)", re.I)
CARD_BYTES = 512 * 1024


class _SameHost(urllib.request.HTTPRedirectHandler):
    """Follow redirects on the Hub only, so a token never leaves it."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith(HUB + "/"):
            raise urllib.error.HTTPError(req.full_url, code, f"redirect off the Hub refused: {newurl}", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _ratelimit(h):
    """Read the Hub's headers: RateLimit: "api";r=499;t=39 and RateLimit-Policy: "fixed window";"api";q=500;w=300"""
    def num(name, key):
        m = re.search(rf";\s*{key}=(\d+)", h.get(name) or "")
        return int(m.group(1)) if m else None
    after = h.get("Retry-After") or ""
    return dict(remaining=num("RateLimit", "r"), reset_in=num("RateLimit", "t"), limit=num("RateLimit-Policy", "q"),
                retry_after=int(after) if after.isdigit() else None)


class Hub:
    def __init__(self, pace=None, log=print, mode=DEFAULT_MODE, token=None):
        self.neck, self.token = Bottleneck(mode, gap=pace, log=log), token
        self._open = urllib.request.build_opener(_SameHost).open

    @property
    def calls(self):
        return self.neck.calls

    def get(self, url, missing_ok=False):
        """Return (status, text, next page URL or None)."""
        if not url.startswith(HUB + "/"):
            raise RuntimeError(f"not a Hub address: {url}")

        def request():
            headers = {"User-Agent": f"repomapper/{__version__}"}
            if self.token:
                headers["Authorization"] = f"Bearer {self.token}"
            try:
                with self._open(urllib.request.Request(url, headers=headers), timeout=60) as res:
                    text = res.read() if "/api/" in url else res.read(CARD_BYTES)
                    return Reply((text.decode("utf-8", "replace"), res.headers), res.status, **_ratelimit(res.headers))
            except urllib.error.HTTPError as e:
                return Reply((str(e.reason), e.headers), e.code, e.code == 429, **_ratelimit(e.headers))
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                return Reply((str(e), {}), 599)
        r = self.neck.call("api" if "/api/" in url else "files", request)
        text, headers = r.value
        if r.status >= 400 and not (missing_ok and r.status in (401, 403, 404)):
            raise RuntimeError(f"{url}: {r.status} {text}")
        m = re.search(r'<([^>]+)>;\s*rel="next"', headers.get("Link") or "")
        return r.status, text, m.group(1) if m else None

    def json(self, path, missing_ok=False):
        status, text, _ = self.get(f"{HUB}/api/{path}", missing_ok)
        return json.loads(text) if status < 400 else None

    def pages(self, path):
        url = f"{HUB}/api/{path}"
        while url:
            _, text, url = self.get(url)
            yield from json.loads(text)

    def card(self, rtype, repo):
        status, text, _ = self.get(f"{HUB}/{PREFIX[rtype]}{repo}/raw/main/README.md", missing_ok=True)
        return text if status < 400 else ""


def _listed(v):
    return [x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and x]


def _short(text, limit=240):
    text = " ".join((text or "").split("See the full description on the dataset page")[0].split()).rstrip("… ")
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def record(rtype, r):
    """Keep what a map needs from one entry of a listing."""
    card = r.get("cardData") or {}
    licence = next((t[8:] for t in r.get("tags") or [] if t.startswith("license:")), "") or next(iter(_listed(card.get("license"))), "")
    return {"type": rtype, "name": r["id"].split("/", 1)[1], "created_at": r["createdAt"], "modified_at": r.get("lastModified"),
            "description": _short(r.get("description") or card.get("short_description")),
            "task": r.get("pipeline_tag") or "", "sdk": r.get("sdk") or "", "library": r.get("library_name") or "",
            "license": licence, "base_model": _listed(card.get("base_model")),
            "duplicated_from": next(iter(_listed(card.get("duplicated_from"))), ""),
            "likes": r.get("likes", 0), "downloads": r.get("downloads"), "gated": bool(r.get("gated")),
            "disabled": bool(r.get("disabled")), "private": bool(r.get("private"))}


def upstream_in(card):
    m = COPY_CARD.search(card)
    return m.group(1).rstrip(".") if m else ""


def fetch(owner, out="snapshots", include_private=False, pace=None, log=print, api=None, mode=DEFAULT_MODE):
    if not re.fullmatch(r"[\w.-]+", owner):
        raise RuntimeError(f"not a Hugging Face account name: {owner}")
    token = os.environ.get("HF_TOKEN") if include_private else None
    if include_private and not token and api is None:
        raise RuntimeError("--include-private needs HF_TOKEN in the environment")
    api = api or Hub(pace=pace, log=log, mode=mode, token=token)

    kind, acct = "Organization", api.json(f"organizations/{owner}/overview", missing_ok=True)
    if not acct:
        kind, acct = "User", api.json(f"users/{owner}/overview", missing_ok=True)
    if not acct:
        raise RuntimeError(f"{owner}: no such organization or user on Hugging Face")
    owner = acct.get("name") or acct.get("user") or owner
    counts = {t: acct.get(f"num{t.capitalize()}s") for t in TYPES}

    repos = []
    for t in TYPES:
        q = urllib.parse.urlencode([("author", owner), ("limit", 100)] + [("expand[]", e) for e in EXPAND[t]])
        mine = [r for r in api.pages(f"{t}s?{q}") if r["id"].split("/")[0].lower() == owner.lower()]
        kept = [r for r in mine if include_private or not r.get("private")]
        repos += [record(t, r) for r in kept]
        log(f"{owner}: {len(kept)} {t}s listed")
        if counts[t] is not None and counts[t] > len(kept):
            log(f"{owner}: the Hub counts {counts[t]} {t}s; {counts[t] - len(kept)} not in the public listing, left out")
    repos.sort(key=lambda r: (TYPES.index(r["type"]), r["name"].lower()))

    graph, status = [], {}
    for r in repos:
        if not (r["duplicated_from"] or COPY_NAME.search(r["name"])):
            continue
        up = r["duplicated_from"] or upstream_in(api.card(r["type"], f"{owner}/{r['name']}"))
        if r["duplicated_from"] and not up.startswith("spaces/"):
            up = "spaces/" + up
        if up and up not in status:
            path = up if up.startswith(("datasets/", "spaces/")) else "models/" + up
            status[up] = "found" if api.json(path, missing_ok=True) else "gone"
        graph.append({"type": r["type"], "name": r["name"], "parent": up, "parent_status": status.get(up, "unnamed")})
    if graph:
        n = {s: sum(g["parent_status"] == s for g in graph) for s in ("found", "gone", "unnamed")}
        log(f"{owner}: {len(graph)} copies: {n['found']} upstream found, {n['gone']} upstream gone or private, "
            f"{n['unnamed']} whose card names no upstream")

    d = os.path.join(out, "huggingface", owner)
    os.makedirs(d, exist_ok=True)
    files = {
        "owner.json": {"login": owner, "name": acct.get("fullname"), "description": acct.get("details") or "",
                       "type": kind, "html_url": f"{HUB}/{owner}"},
        "repos.json": repos,
        "graph.json": graph,
        "snapshot.json": {"owner": owner, "host": "huggingface",
                          "taken": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                          "mode": mode, "api_calls": api.calls, "private_included": include_private},
    }
    for name, obj in files.items():
        with open(os.path.join(d, name), "w") as f:
            json.dump(obj, f, indent=1, ensure_ascii=False)
            f.write("\n")
    log(f"{owner}: snapshot written to {d} ({api.calls} API calls)")
    return d
