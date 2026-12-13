"""Evidence retrieval over PYTHAI/drAIML-evidence.

BM25 (Okapi) over openly licensed health passages, computed in the browser. When the index ships
pubmedbert embeddings and the visitor has an HF token, the query is embedded via hf-inference and the
dense ranking is fused with BM25 by reciprocal-rank fusion.
"""
from __future__ import annotations

import gzip
import io
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np

from . import net

EVIDENCE_REPO = "PYTHAI/drAIML-evidence"
BASE = __import__("os").environ.get("DRAIML_EVIDENCE_BASE") or \
    f"https://huggingface.co/datasets/{EVIDENCE_REPO}/resolve/main"  # dev override: a locally built index
EMBED_URL = "https://router.huggingface.co/hf-inference/models/{model}/pipeline/feature-extraction"

STOP = set("""a an the and or of to in on for with without by from at as is are was were be been being this that
these those it its into than then there their them they he she his her you your we our i me my not no nor do does
did done can could should would may might will shall must have has had having which who whom whose what when where
why how all any both each few more most other some such only own same so too very s t just also about above after
again against below between during further here once over under until up down out off q answer finding evidence
case assessment explanation subject""".split())
TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    out = []
    for t in TOKEN.findall(text.lower()):
        if t in STOP or len(t) < 2:
            continue
        if len(t) > 4 and t.endswith("s") and not t.endswith(("ss", "us", "is")):
            t = t[:-1]
        out.append(t)
    return out


def bm25_arrays(passages) -> dict:
    """Inverted index as flat arrays (vocab, offsets, doc ids, term freqs, doc lengths)."""
    postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
    lengths = np.zeros(len(passages), dtype=np.uint16)
    for i, p in enumerate(passages):
        toks = tokenize(p[0])
        lengths[i] = min(len(toks), 65535)
        for t, c in Counter(toks).items():
            postings[t].append((i, min(c, 65535)))
    vocab = sorted(postings)
    offsets = np.zeros(len(vocab) + 1, dtype=np.int64)
    for j, t in enumerate(vocab):
        offsets[j + 1] = offsets[j] + len(postings[t])
    ids = np.empty(offsets[-1], dtype=np.int32)
    tf = np.empty(offsets[-1], dtype=np.uint16)
    for j, t in enumerate(vocab):
        lst = postings[t]
        ids[offsets[j]:offsets[j + 1]] = [i for i, _ in lst]
        tf[offsets[j]:offsets[j + 1]] = [c for _, c in lst]
    return {"vocab": np.array(vocab), "offsets": offsets, "ids": ids, "tf": tf, "lengths": lengths}


def save_bm25(path, arrays: dict) -> None:
    np.savez_compressed(path, **arrays)


def read_bm25(data) -> dict:
    z = np.load(data if not isinstance(data, (bytes, bytearray)) else io.BytesIO(data), allow_pickle=False)
    return {k: z[k] for k in ("vocab", "offsets", "ids", "tf", "lengths")} | {"vocab": z["vocab"].tolist()}


@dataclass
class Hit:
    rank: int
    score: float
    text: str
    source: str
    licence: str
    ref: str
    url: str


class EvidenceIndex:
    def __init__(self, payload: dict, emb: np.ndarray | None = None, scale: np.ndarray | None = None,
                 meta: dict | None = None, k1: float = 1.4, b: float = 0.75, bm25: dict | None = None):
        self.sources = payload["sources"]
        self.passages = payload["passages"]
        self.meta = meta or {}
        self.emb, self.scale = emb, scale
        self.k1, self.b = k1, b
        self._build_bm25(bm25)

    def _build_bm25(self, arrays: dict | None = None):
        a = arrays or bm25_arrays(self.passages)
        self.vocab = {t: j for j, t in enumerate(a["vocab"])}
        self.offsets, self.ids, self.tf = a["offsets"], a["ids"], a["tf"].astype(np.float32)
        lengths = a["lengths"].astype(np.float32)
        self.N = len(self.passages)
        self.avgdl = float(lengths.mean()) if self.N else 1.0
        self.norm = self.k1 * (1 - self.b + self.b * lengths / max(self.avgdl, 1e-6))

    def _postings(self, t: str):
        j = self.vocab.get(t)
        if j is None:
            return None
        lo, hi = int(self.offsets[j]), int(self.offsets[j + 1])
        df = hi - lo
        return self.ids[lo:hi], self.tf[lo:hi], math.log(1 + (self.N - df + 0.5) / (df + 0.5))

    def bm25(self, query: str, k: int = 50) -> list[tuple[int, float]]:
        scores = np.zeros(self.N, dtype=np.float32)
        for t in set(tokenize(query)):
            p = self._postings(t)
            if p is not None:
                ids, tf, idf = p
                scores[ids] += idf * tf * (self.k1 + 1) / (tf + self.norm[ids])
        if not scores.any():
            return []
        top = np.argpartition(-scores, min(k, self.N - 1))[:k]
        top = top[np.argsort(-scores[top])]
        return [(int(i), float(scores[i])) for i in top if scores[i] > 0]

    @property
    def has_dense(self) -> bool:
        return self.emb is not None and self.scale is not None

    def dense(self, qvec: np.ndarray, k: int = 50) -> list[tuple[int, float]]:
        q = qvec.astype(np.float32)
        q /= np.linalg.norm(q) + 1e-9
        sims = (self.emb.astype(np.float32) @ q) * self.scale
        top = np.argpartition(-sims, min(k, self.N - 1))[:k]
        top = top[np.argsort(-sims[top])]
        return [(int(i), float(sims[i])) for i in top]

    def hit(self, rank: int, i: int, score: float) -> Hit:
        text, sidx, ref, url = self.passages[i]
        s = self.sources[sidx]
        return Hit(rank, score, text, s["repo"], s["licence"], ref, url)


def rrf(rankings: list[list[tuple[int, float]]], k: int = 60) -> list[tuple[int, float]]:
    fused: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for r, (i, _) in enumerate(ranking):
            fused[i] += 1.0 / (k + r + 1)
    return sorted(fused.items(), key=lambda x: -x[1])


async def embed_query(text: str, token: str, model: str) -> np.ndarray:
    j = await net.post_json(EMBED_URL.format(model=model), {"inputs": [text]}, {"Authorization": f"Bearer {token}"})
    v = np.asarray(j, dtype=np.float32)
    while v.ndim > 1:
        v = v[0] if v.shape[0] == 1 else v.mean(axis=0)
    return v


async def search(index: EvidenceIndex, query: str, k: int = 6, token: str | None = None) -> tuple[list[Hit], str]:
    """Return the top-k hits and the method used ("bm25" or "hybrid")."""
    lexical = index.bm25(query, 50)
    method = "bm25"
    ranking = lexical
    if index.has_dense and token:
        try:
            qv = await embed_query(query, token, index.meta.get("embed_model"))
            ranking = rrf([lexical, index.dense(qv, 50)])
            method = "hybrid"
        except Exception:  # credits exhausted, provider down — BM25 still answers
            ranking = lexical
    return [index.hit(r + 1, i, s) for r, (i, s) in enumerate(ranking[:k])], method


async def load(base: str = BASE) -> EvidenceIndex:
    import asyncio
    meta = json.loads(await net.get_bytes(f"{base}/meta.json"))
    names = ["passages.json.gz"] + (["bm25.npz"] if meta.get("bm25") else []) + \
            (["emb_int8.npy", "emb_scale.npy"] if meta.get("dim") else [])
    blobs = dict(zip(names, await asyncio.gather(*(net.get_bytes(f"{base}/{n}") for n in names))))
    payload = json.loads(gzip.decompress(blobs["passages.json.gz"]))
    emb = np.load(io.BytesIO(blobs["emb_int8.npy"])) if "emb_int8.npy" in blobs else None
    scale = np.load(io.BytesIO(blobs["emb_scale.npy"])) if "emb_scale.npy" in blobs else None
    arrays = read_bm25(blobs["bm25.npz"]) if "bm25.npz" in blobs else None
    return EvidenceIndex(payload, emb, scale, meta, bm25=arrays)


def load_local(folder) -> EvidenceIndex:
    from pathlib import Path
    f = Path(folder)
    meta = json.loads((f / "meta.json").read_text())
    with gzip.open(f / "passages.json.gz", "rt", encoding="utf-8") as fh:
        payload = json.load(fh)
    emb = scale = None
    if meta.get("dim") and (f / "emb_int8.npy").exists():
        emb, scale = np.load(f / "emb_int8.npy"), np.load(f / "emb_scale.npy")
    arrays = read_bm25(f / "bm25.npz") if (f / "bm25.npz").exists() else None
    return EvidenceIndex(payload, emb, scale, meta, bm25=arrays)
