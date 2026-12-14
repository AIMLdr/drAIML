// SPDX-License-Identifier: Apache-2.0
// RAGE in the page: ragesearch/1 over drAIML's corpus, for the RAGEbar. The same formula, legs and fusion as
// app/draiml/rag.py (tests/test_rage_js.mjs compares them). What is typed here is searched in this page and not sent.

const K1 = 1.2, B = 0.75, RRF_K = 60;
const STOP = new Set(("the and for are was were this that with from what which who whom how why when where does did doing " +
  "done can could would should will shall may might must have has had having been being into onto over " +
  "under about your yours you its they them their there here then than also just only very more most " +
  "some any all not but yes our ours ask tell me my mine please").split(" "));
export const toks = (t) => (t || "").toLowerCase().match(/[a-z0-9]+/g) || [];
export const queryTerms = (q) => [...new Set(toks(q).filter((w) => w.length > 2 && !STOP.has(w)))];
const ROOTS = ("haemo/hemo haema/hema aemia/emia rrhoea/rrhea pnoea/pnea oedema/edema oesoph/esoph paedi/pedi coeliac/celiac tumour/tumor anaesth/anesth gynaec/gynec " +
  "foet/fet fibre/fiber colour/color orthopaed/orthoped leukaem/leukem caesar/cesar sterilis/steriliz sanitis/sanitiz").split(" ").map((x) => x.split("/"));
export function respell(w) {                                           // British and American spellings
  if (w.length < 5) return w;
  const us = ROOTS.reduce((x, [a, b]) => x.replaceAll(a, b), w);
  return us !== w ? us : ROOTS.reduce((x, [a, b]) => x.replaceAll(b, a), w);
}
export const variants = (w) => [...new Set([...forms(w), ...forms(respell(w))])];
function forms(w) {
  const out = [w];
  if (w.length > 4) {
    if (w.endsWith("ies")) out.push(w.slice(0, -3) + "y");
    else if (/(ches|shes|sses|xes)$/.test(w)) out.push(w.slice(0, -2));
    else if (w.endsWith("s") && !/(ss|us|is)$/.test(w)) out.push(w.slice(0, -1));
    else if (!w.endsWith("s")) out.push(w + "s");
  }
  return out;
}

const PAIR = /\b(hepatitis|vitamin|influenza|flu|type|factor|group|stage|grade|covid|omega|phase|hpv|hiv)[ -]?([a-z]\d{0,2}|\d{1,2})\b/g;
export const pairs = (q) => [...new Set([...q.toLowerCase().matchAll(PAIR)].filter((m) => m[2] !== "i" && (m[2] !== "a" || ["hepatitis", "vitamin", "influenza"].includes(m[1]))).map((m) => `${m[1]} ${m[2]}`))];

export class Rage {
  constructor({ sources, passages }, generic = new Set()) {
    this.p = passages; this.sources = sources; this.generic = generic;
    this.n = passages.length; this.post = new Map(); this.len = new Float64Array(this.n);
    this.titles = new Array(this.n);
    let total = 0;
    passages.forEach((p, i) => {
      const tf = new Map(), t = toks(`${p[4]} ${p[4]} ${p[0]}`);
      for (const w of t) tf.set(w, (tf.get(w) || 0) + 1);
      for (const [w, c] of tf) { let l = this.post.get(w); if (!l) this.post.set(w, (l = [])); l.push(i, c); }
      this.len[i] = t.length; total += t.length;
      this.titles[i] = ` ${toks(`${p[4]} ${p[9] || ""}`).join(" ")} `;
    });
    this.avg = total / (this.n || 1);
  }
  bm25(words, k = 60) {
    const s = new Map();
    for (const w of words) {
      const l = this.post.get(w); if (!l) continue;
      const df = l.length / 2, idf = Math.log(1 + (this.n - df + 0.5) / (df + 0.5));
      for (let j = 0; j < l.length; j += 2) {
        const i = l[j], f = l[j + 1];
        s.set(i, (s.get(i) || 0) + idf * f * (K1 + 1) / (f + K1 * (1 - B + B * this.len[i] / this.avg)));
      }
    }
    return [...s].sort((a, b) => b[1] - a[1] || a[0] - b[0]).slice(0, k);
  }
  subject(q) { return queryTerms(q).filter((w) => !this.generic.has(w) && !/^\d+$/.test(w)); }
  atlas(subject, ranks, k = 60) {
    if (!subject.length) return [];
    const out = [];
    this.titles.forEach((t, i) => {
      if (subject.every((w) => variants(w).some((v) => t.includes(` ${v} `)))) out.push([ranks[this.p[i][5]] || 9, t.length, i]);
    });
    return out.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2]).slice(0, k).map((x) => x[2]);
  }
  named(wanted, ranks, k = 60) {
    const out = [], first = wanted[0].split(" ")[0];
    this.p.forEach((p, i) => {
      const t = this.titles[i];
      if (!p[0].toLowerCase().includes(first) && !t.includes(first)) return;
      const body = ` ${toks(p[0]).join(" ")} `;
      if (wanted.every((w) => t.includes(` ${w} `) || body.includes(` ${w} `))) out.push([wanted.every((w) => t.includes(` ${w} `)) ? 0 : 1, ranks[p[5]] || 9, i]);
    });
    return out.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2]).slice(0, k).map((x) => x[2]);
  }
  /** The ragesearch/1 envelope. */
  search(q, ranks = {}, k = 8) {
    const words = [...new Set(queryTerms(q).flatMap(variants))], legs = {}, lists = {};
    const named = pairs(q);
    const extra = named.length ? [["named", "exact names that hang on a letter or number", () => this.named(named, ranks)]] : [];
    for (const [name, algorithm, run] of [["bm25", "BM25 k1=1.2 b=0.75 over the corpus", () => this.bm25(words).map((x) => x[0])],
      ["atlas", "subject words in a title or topic name", () => this.atlas(this.subject(q), ranks)], ...extra]) {
      const t0 = performance.now();
      try { lists[name] = run(); legs[name] = { algorithm, ok: true, ms: +(performance.now() - t0).toFixed(1), n: lists[name].length }; }
      catch (e) { legs[name] = { algorithm, ok: false, ms: 0, n: 0, error: String(e) }; }
    }
    const acc = new Map();
    for (const [leg, ids] of Object.entries(lists)) ids.forEach((i, r) => {
      const e = acc.get(i) || { id: i, rrf: 0, ranks: {} };
      e.rrf += 1 / (RRF_K + r + 1); e.ranks[leg] = r + 1; acc.set(i, e);
    });
    const seen = new Set(), results = [];
    for (const e of [...acc.values()].map((e) => ({ ...e, rrf: +e.rrf.toFixed(6) })).sort((a, b) => b.rrf - a.rrf || (String(a.id) < String(b.id) ? -1 : 1))) {
      const [text, source, ref, url, title, grade, date, section] = this.p[e.id];
      if (seen.has(ref)) continue;                                   // one line per document
      seen.add(ref);
      results.push({ ...e, title, url, date, snippet: text.slice(0, 200), grade, section, ref, licence: this.sources[source].licence });
      if (results.length >= k) break;
    }
    return { standard: "ragesearch/1", version: "1.0.0", query: q, fusion: { method: "rrf", k: RRF_K }, legs,
      complete: Object.values(legs).every((l) => l.ok), corpus: { name: "drAIML", passages: this.n }, results };
  }
}

// ── emergency rules, shared with app/draiml/safety.py ──
export function makeTriage(r) {
  const c = (l) => l.map((p) => new RegExp(p, "g"));
  const rules = Object.entries(r.rules).map(([k, v]) => [k, [...c(v).map((p) => [p]), ...(r.together[k] || []).map(c)]]), bg = c(r.background), acute = c(r.acute), neg = new RegExp(r.negation);
  const any = (l, t) => l.some((p) => { p.lastIndex = 0; return p.test(t); });
  return (text) => {
    const t = (text || "").toLowerCase().replace(/[‘’ʼ`']/g, "").replace(/\s+/g, " ").trim();
    const found = (p) => [...t.matchAll(p)].some((m) => !neg.test(t.slice(0, m.index)));
    const cats = rules.filter(([, groups]) => groups.some((g) => g.every(found))).map(([k]) => k);
    const mention = cats.length > 0 && any(bg, t) && !any(acute, t) && !cats.some((k) => r.always.includes(k));
    return { emergency: cats.length > 0 && !mention, mention, categories: cats };
  };
}

async function unpack(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  const b = await r.arrayBuffer(), u = new Uint8Array(b);
  if (u[0] !== 0x1f || u[1] !== 0x8b) return JSON.parse(new TextDecoder().decode(u));   // already unpacked by the host
  return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).json();
}

const at = (p) => new URL(p, document.baseURI).href;
let engine = null, words = null, triage = null, flags = null;          // one corpus in memory, however many bars use it
const load = () => (engine ||= (async () => {
  words = await (await fetch(at("rage/words.json"))).json();
  const meta = await (await fetch(at("corpus/meta.json"), { cache: "no-cache" })).json();
  return new Rage(await unpack(at(`corpus/passages.json.gz?v=${meta.sha256.slice(0, 12)}`)), new Set(words.generic));
})().catch((e) => { engine = null; throw e; }));

/** The person's own library (library.js), searched beside the corpus: subjects that hold a word of the question. */
async function fromLibrary(library, q, ranks, k = 3) {
  const s = await library.state(), want = queryTerms(q).flatMap(variants);
  const slugs = Object.entries(s.subjects).filter(([, x]) => x.terms.split(" ").some((w) => want.includes(w))).slice(0, 4).map(([slug]) => slug);
  if (!slugs.length) return [];
  const rows = await library.read(slugs), licences = [...new Set(rows.map((p) => p.licence))];
  const mine = new Rage({ sources: licences.map((licence) => ({ licence })), passages: rows.map((p) => [p.text, licences.indexOf(p.licence), p.ref, p.url, p.title, p.grade, p.date, p.section, p.cite, p.aka || ""]) }, new Set(words.generic));
  return mine.search(q, ranks, k).results.map((r) => ({ ...r, own: true }));
}

/** @param opts.library library.js; @param opts.finished called with the words when a search was finished: Enter, or a result opened */
export function attachRage(input, sos, { perPage = 8, library = null, finished = null } = {}) {
  flags ||= fetch(at("app/draiml/redflags.json")).then((r) => r.json()).then((r) => { triage = makeTriage(r); }).catch(() => {});
  input.addEventListener("focus", () => { load().catch(() => {}); }, { once: true });
  window.Ragebar.attach(input, {
    perPage, debounce: 250,
    source: async (q) => {
      await flags;
      const env = (await load()).search(q, words.ranks, perPage), own = library ? await fromLibrary(library, q, words.ranks).catch(() => []) : [];
      const refs = new Set(env.results.map((r) => r.ref)), extra = own.filter((r) => !refs.has(r.ref));
      return extra.length ? { ...env, results: [...env.results.slice(0, perPage - extra.length), ...extra] } : env;
    },
    parse: (env) => env.results.map((r) => ({ title: r.title, url: r.url, detail: [r.own ? "Your library" : "", words.grades[r.grade], r.section, r.date.slice(0, 4)].filter(Boolean).join(", ") })),
    onquery: (q) => {
      const t = triage ? triage(q) : { emergency: false };
      sos.hidden = !t.emergency;
      sos.textContent = t.emergency ? `This may be an emergency (${t.categories.join(", ")}). Call your local emergency number now: 911, 112, 999 or 000. Suicidal thoughts: 988 (US, Canada), 116 123 (UK, Ireland).` : "";
    },
  });
  const box = input.parentNode;
  const done = () => { const q = input.value.trim(); if (finished && q.length > 3 && !(triage && triage(q).emergency)) finished(q); };
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing) done(); });
  box.addEventListener("click", (e) => { if (e.target.closest("a")) done(); });
  document.addEventListener("click", (e) => { if (!box.contains(e.target)) box.classList.add("closed"); });
  input.addEventListener("focus", () => box.classList.remove("closed"));
}
