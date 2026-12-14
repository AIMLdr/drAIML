// SPDX-License-Identifier: MIT
// drAIML · the library on this device: what live searches found, filed by subject, so the corpus grows where this person needs it.
// The page owns it (Cache Storage), because the RAGEbar searches it here and Python (app/draiml/library.py) asks over the bridge.
// Nothing in this file sends anything. It also answers how much room and how much data drAIML has used.

const CACHE = "draiml-library", AT = "https://library.draiml.invalid/";      // names only: nothing is ever asked of this address
export const LIMITS = [100, 500, 2000];                                        // MB a person can allow
const FRESH = { on: false, limit: 500, subjects: {} };

const squeeze = (text) => new Response(new Blob([text]).stream().pipeThrough(new CompressionStream("gzip"))).blob();
const open_ = async (r) => new Response((await r.blob()).stream().pipeThrough(new DecompressionStream("gzip"))).text();
const store = () => caches.open(CACHE);
let chain = Promise.resolve();
const oneAtATime = (f) => (chain = chain.then(f, f));                          // two writers must not lose each other's subjects

export async function state() {
  try { if (!(await caches.has(CACHE))) return { ...FRESH, subjects: {} }; const r = await (await store()).match(AT + "index"); return r ? { ...FRESH, ...(await r.json()) } : { ...FRESH, subjects: {} }; } catch { return { ...FRESH, subjects: {}, broken: true }; }
}
const write = async (s) => { await (await store()).put(AT + "index", new Response(JSON.stringify(s))); return s; };

/** What the browser allows, in bytes. The quota counts the whole disk, not what is free on it, so it is never taken as room to fill. */
export async function space() {
  const e = await navigator.storage?.estimate?.().catch(() => null), kept = await navigator.storage?.persisted?.().catch(() => false);
  return { quota: e?.quota || 0, usage: e?.usage || 0, persisted: !!kept };
}

export const setOn = (on, limit) => oneAtATime(async () => {
  const s = await state();
  if (on && !s.on) await navigator.storage?.persist?.().catch(() => false);    // asks the browser not to clear it when the disk fills
  return write({ ...s, on: !!on, limit: LIMITS.includes(limit) ? limit : s.limit });
});

/** Passages of these subjects, as they were saved. */
export async function read(slugs) {
  const c = await store(), out = [];
  for (const x of slugs) { const r = await c.match(AT + "s/" + encodeURIComponent(x)); if (r) out.push(...JSON.parse(await open_(r))); }
  return out;
}

/** Save one subject whole. The least recently used ones go when the library passes its limit. */
export const save = (slug, info, rows) => oneAtATime(async () => {
  const c = await store(), s = await state(), blob = await squeeze(rows), key = (x) => AT + "s/" + encodeURIComponent(x);
  const room = Math.min(s.limit * 1e6, Math.max(0, ((await space()).quota || Infinity) / 2));
  if (blob.size > room) return { saved: false, dropped: [] };
  await c.put(key(slug), new Response(blob));
  s.subjects[slug] = { ...info, bytes: blob.size, used: Date.now() };
  const dropped = [];
  while (Object.values(s.subjects).reduce((n, x) => n + x.bytes, 0) > room) {
    const last = Object.entries(s.subjects).filter(([k]) => k !== slug).sort((a, b) => a[1].used - b[1].used)[0];
    if (!last) break;
    await c.delete(key(last[0])); delete s.subjects[last[0]]; dropped.push(last[0]);
  }
  await write(s);
  return { saved: true, dropped };
});
export const touch = (slugs) => oneAtATime(async () => { const s = await state(); for (const x of slugs) if (s.subjects[x]) s.subjects[x].used = Date.now(); return write(s); });
export const remove = (slug) => oneAtATime(async () => { const s = await state(); await (await store()).delete(AT + "s/" + encodeURIComponent(slug)); delete s.subjects[slug]; return write(s); });
/** Everything goes, and the switch goes off. */
export const clear = () => oneAtATime(async () => { await caches.delete(CACHE); return { ...FRESH, subjects: {} }; });

/** Data this page has used in this visit. Files that do not say their size are counted, not guessed. */
export function usage(model = 0) {
  let bytes = 0, unknown = 0;
  for (const e of [...performance.getEntriesByType("navigation"), ...performance.getEntriesByType("resource")]) {
    if (/\.gguf(\?|$)|\/resolve\//.test(e.name)) continue;                     // the model is counted as it arrives
    bytes += e.transferSize || 0;
    if (!e.transferSize && !e.decodedBodySize && /^https?:/.test(e.name)) unknown++;
  }
  return { page: bytes, model, unknown };
}

/** The bridge: one request from Python. Rows travel as text, which is far quicker than converting each passage. */
export async function answer(m, model) {
  switch (m.op) {
    case "state": return { ...(await state()), ...(await space()), data: usage(model) };
    case "on": return setOn(m.on, m.limit);
    case "read": { touch(m.slugs); return JSON.stringify(await read(m.slugs)); }
    case "save": return save(m.slug, m.info, m.rows);
    case "remove": return remove(m.slug);
    case "clear": return clear();
    default: throw new Error(`unknown: ${m.op}`);
  }
}
