// SPDX-License-Identifier: MIT
// drAIML · Bonsai in this browser. The page side of draiml/bonsai.py: it owns the browseML engine (bankML compiled to
// WebAssembly, browseml/ — MIT OR Apache-2.0) and the drAIML agreement. Python (Streamlit, in a Web Worker on this
// origin) asks over a BroadcastChannel; nothing here talks to any server except the model's own download.

const CHANNEL = "draiml-bonsai";
const AGREE_KEY = "draiml-bonsai-agreement";
const AGREEMENT_VERSION = 2;               // 2: your health data belongs to you. A new text is agreed to again

import { Donor } from "./dmind.js";
import * as desk from "./desk.js";
import * as library from "./library.js";
import * as remembered from "./remember.js";
import { showModel } from "./admin.js";

let engine = null;              // the browseml.js module, imported on first use
let visitorBusy = false;        // the visitor's own question is being answered: lending waits
const mod = async () => (engine ||= await import("./browseml/browseml.js"));

const agreed = () => {
  try { const a = JSON.parse(localStorage.getItem(AGREE_KEY) || "null"); return !!a && a.v === AGREEMENT_VERSION; }
  catch { return false; }
};
const remember = () => { try { localStorage.setItem(AGREE_KEY, JSON.stringify({ v: AGREEMENT_VERSION, at: new Date().toISOString() })); } catch {} };

async function sha256hex(text) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

// ── the Agreement ─────────────────────────────────────────────────────────────────────────────────────────────────
// It closes as soon as it is answered: the strip under the header (desk.js) shows the model arriving.
function agreement(cachedAlready) {
  return new Promise((resolve) => {
    const dlg = document.getElementById("bonsai-agreement");
    const go = dlg.querySelector("[data-agree]"), no = dlg.querySelector("[data-decline]");
    go.textContent = cachedAlready ? "Agree and start Bonsai" : "Agree and download 248 MB";
    dlg.querySelector("[data-use]").textContent = `${desk.prefs().cores} of ${desk.reported()}`;
    const done = (yes) => { go.onclick = no.onclick = dlg.onclose = null; if (yes) remember(); if (dlg.open) dlg.close(); resolve(yes); };
    go.onclick = () => done(true);
    no.onclick = () => done(false);
    dlg.onclose = () => done(false);          // Escape, or anything else that closes it
    if (!dlg.open) dlg.showModal();
    dlg.querySelector(".agree").scrollTop = 0;
    go.focus({ preventScroll: true });
  });
}

// ── what the person can do to the model ─────────────────────────────────────────────────────────────────────────────
let cancel = null;                            // ends the load in progress
let paused = null, resume = null;             // a promise while the download is paused
let halted = false;                           // the person pressed Stop: what is still asked of this answer is refused
let idleTimer = 0;
const IDLE_MS = 5 * 60 * 1000;

const controls = {
  pause() { if (!paused) { paused = new Promise((ok) => { resume = ok; }); desk.tell({ phase: "paused" }); } },
  resume() { if (paused) { resume(); paused = resume = null; desk.tell({ phase: "download" }); } },
  cancel() { controls.resume(); if (cancel) cancel(); },
  /** Ends the engine, whatever it is doing. While it reads, nothing else would stop it before it has read everything. */
  async stop() { halted = true; (await mod()).exit(); if (donor.running) donor.stop(); desk.tell({ phase: "stopped", memory: 0 }); },
  async unload() {
    const b = await mod();
    if (visitorBusy || b.isBusy()) return;
    if (donor.running) donor.stop();
    b.unload(); desk.tell({ phase: "asleep", memory: 0 });
  },
  async forget() {
    const b = await mod();
    halted = visitorBusy; if (donor.running) donor.stop();
    try { b.exit(); } catch {}
    await b.forget();
    try { localStorage.removeItem(AGREE_KEY); } catch {}
    desk.tell({ phase: "away", memory: 0 });
  },
  restart: () => reloadEngine().catch((e) => desk.tell({ phase: "failed", error: String((e && e.message) || e) })),
  graphics: () => ({ gpu: donor.ledger.gpu, gpuPct: donor.ledger.gpuPct }),
  setGraphics: (gpu, gpuPct) => donor.settings({ gpu, gpuPct }),
  /** Frees the memory after five quiet minutes, if the person chose that. */
  idle() {
    clearTimeout(idleTimer);
    if (desk.prefs().free) idleTimer = setTimeout(async () => { if ((await mod()).isReady() && !donor.running) controls.unload(); }, IDLE_MS);
  },
};
/** Draw what is already true: Bonsai may be saved here from an earlier visit. */
export async function showDesk() {
  desk.startDesk(controls);
  if (await (await mod()).isCached()) desk.tell({ phase: "asleep" });
}

// ── the engine, shared by the bridge (Python) and the donation panel ─────────────────────────────────────────────
/** Donate compute to drAIML.dmind: lends the engine Bonsai already loaded (so it starts after the drAIML agreement). */
export const donor = new Donor(async () => { const b = await mod(); if (!b.isReady()) throw new Error("Bonsai is not loaded"); return b; }, () => visitorBusy,
  (text, state) => { const c = document.getElementById("dmind-chip"); if (!c) return; c.hidden = !text; c.textContent = text; c.dataset.state = state === "sharing" ? "ready" : "busy"; });
export { mod as engineModule };

let ensuring = null;
/** Load Bonsai, after the drAIML agreement when this browser has not agreed or holds no copy. Resolves to what bankML
 *  verified, or null when the visitor declines. One load at a time. */
export function ensureEngine(onProgress = () => {}) {
  ensuring ||= ensureOnce(onProgress).finally(() => { ensuring = null; });
  return ensuring;
}
async function ensureOnce(onProgress) {
  const b = await mod();
  halted = false;
  if (b.isReady()) return { model: b.MODEL.title, threads: b.loadStats && b.loadStats.threads };
  const cachedAlready = await b.isCached();
  if (!(agreed() && cachedAlready) && !(await agreement(cachedAlready))) return null;

  let said = "", frac = 0, last = 0;
  const say = (text, f, always) => {            // Python redraws its page for each of these, so not for every chunk
    said = text; frac = f;
    if (always || performance.now() - last > 400) { last = performance.now(); onProgress(text, f); }
  };
  const beat = setInterval(() => say(said, frac, true), 30000);      // a long pause is not a lost page
  const ended = new AbortController();
  const cancelled = new Promise((_, no) => { cancel = () => { ended.abort(); b.exit(); no(new DOMException("cancelled", "AbortError")); }; });
  cancelled.catch(() => {});
  const before = b.data.received;
  const e = donor.engineOptions();   // the visitor's GPU choice (off unless they turned it on)
  try {
    const info = await Promise.race([cancelled, b.load((got, total, phase) => {
      if (ended.signal.aborted) return;
      if (phase === "download" || phase === "retry") {
        if (!paused) desk.tell({ phase, got, total, used: b.data.received - before });
        say(paused ? "download paused" : phase === "retry" ? "connection dropped, trying again" : `${desk.mb(got)} of ${desk.mb(total)} MB`, got / total);
      } else if (phase === "verify") { desk.tell({ phase: "open" }); say("checking and starting", null, true); }
    }, () => {}, { threads: desk.prefs().cores, signal: ended.signal, hold: () => paused, ...e })]);
    desk.tell({ phase: "ready", threads: info.threads, memory: b.memoryBytes, card: b.gpuStatus ? "The graphics card helps." : "" });
    controls.idle();
    if (donor.ledger.on && !donor.running) donor.start();   // a donation pledged earlier resumes with the engine
    return { model: b.MODEL.title, sha256: info.sha256, threads: info.threads };
  } catch (err) {
    if (ended.signal.aborted) { desk.tell({ phase: (await b.isCached()) ? "asleep" : "away" }); return null; }
    desk.tell({ phase: "failed", error: String((err && err.message) || err) });
    throw err;
  } finally {
    clearInterval(beat); cancel = null; controls.resume();
  }
}
/** Stop pressed beside the question: every model stops, Bonsai with its engine. */
export function stopAnswers() { if (visitorBusy) controls.stop(); return tellPython({ type: "halt" }); }
/** Start the engine again with new options (the GPU share): waits for the answer being written, if any. */
export async function reloadEngine(onProgress = () => {}) {
  const b = await mod();
  for (let i = 0; i < 600 && (b.isBusy() || visitorBusy); i++) await new Promise((r) => setTimeout(r, 500));
  const wasOn = donor.running;
  if (wasOn) donor.stop();
  if (b.isReady()) b.unload();
  const info = await ensureEngine(onProgress);
  if (info && wasOn) donor.settings({ on: true });
  return info;
}

/** Admin's side of the controls that the strip has. */
async function engineAnswer(m) {
  if (m.op === "set") { desk.keep({ cores: m.cores, free: m.free }); controls.setGraphics(m.gpu, m.gpuPct); controls.idle(); }
  else if (m.op === "restart") await reloadEngine();
  else if (m.op === "unload") await controls.unload();
  else if (m.op === "forget") await controls.forget();
  const b = await mod();
  return { ...desk.reading(), ...controls.graphics(), hasGpu: !!navigator.gpu, loaded: b.isReady(), cached: await b.isCached() };
}

// ── the bridge ────────────────────────────────────────────────────────────────────────────────────────────────────
// Python asks over a MessagePort handed to Streamlit's own worker. Inside huggingface.co's frame the browser partitions
// BroadcastChannel (the worker and this page land in different partitions), so the channel stays only as a fallback.
let handler = null, toPython = null;
/** Tell Python something it did not ask for. False until it has spoken first. */
export function tellPython(msg) { if (!toPython) return false; toPython(msg); return true; }
/** Call before stlite mounts: watches the workers this page starts and answers a "draiml:hello" with a port. */
export function captureWorkers(pageId) {
  const Native = window.Worker;
  if (!Native || Native.__draiml) return;
  class Watched extends Native {
    constructor(...args) {
      super(...args);
      this.addEventListener("message", (ev) => {
        const d = ev.data;
        if (!d || d.type !== "draiml:hello" || d.page !== pageId) return;
        const mc = new MessageChannel();
        mc.port1.onmessage = (e) => handler && handler(e.data || {}, (msg) => mc.port1.postMessage(msg));
        this.postMessage({ type: "draiml:bridge", page: pageId }, [mc.port2]);
      });
    }
  }
  Watched.__draiml = true;
  window.Worker = Watched;
}

export function startBridge(pageId, { signin } = {}) {
  const ch = new BroadcastChannel(CHANNEL);
  ch.onmessage = (ev) => {
    const m = ev.data || {};
    if (m.to !== "page:" + pageId) return;
    handler(m, (msg) => ch.postMessage(msg));
  };

  handler = async (m, send) => {
    const { id, type } = m;
    toPython = (msg) => send({ ...msg, to: "py:" + pageId });
    const reply = (rid, msg) => send({ ...msg, id: rid, to: "py:" + pageId });
    const ensure = (rid) => ensureEngine((text, frac) => reply(rid, { type: "progress", text, frac }));
    try {
      if (type === "status") {
        const b = await mod();  // importing the module is small: the engine and the model load only on ensure
        reply(id, { type: "status", agreed: agreed(), loaded: b.isReady(), loading: b.isLoading(), cached: await b.isCached() });
      } else if (type === "ensure") {
        const info = await ensure(id);
        reply(id, info ? { type: "ready", info } : { type: "declined" });
      } else if (type === "chat") {
        const b = await mod();
        if (halted) throw new Error("stopped");
        if (!b.isReady()) throw new Error("Bonsai is not loaded yet");
        let text = "";
        visitorBusy = true; clearTimeout(idleTimer);
        desk.tell({ phase: "reading", threads: b.loadStats && b.loadStats.threads });
        const result = await b.chat({ messages: m.messages, max_tokens: m.max_tokens || 700, temperature: m.temperature ?? 0.3, repeat_penalty: m.repeat_penalty ?? 1.1 },
          (piece) => { if (!text) desk.tell({ phase: "writing" }); text += piece; reply(id, { type: "piece", text: piece }); })
          .catch((e) => { throw halted ? new Error("stopped") : e; }).finally(() => { visitorBusy = false; controls.idle(); if (b.isReady()) desk.tell({ phase: "ready", memory: b.memoryBytes }); });
        const rc = result && result.bankml_receipt;
        const ok = !!rc && (await sha256hex(text)) === rc.response_sha256;
        const t = (result && result.timings) || {};
        desk.tell({ tps: t.predicted_per_second || 0 });
        const speed = t.predicted_per_second ? ` · ${t.predicted_per_second.toFixed(1)} tok/s` : "";
        reply(id, { type: "done", verdict: rc ? `${ok ? "✓" : "✗"} bankML receipt · answer sha256 ${ok ? "matches" : "does NOT match"}${speed}` : "no receipt" });
      } else if (type === "donate") {
        if (m.on && !(await ensure(id))) { reply(id, { type: "status", ...(await donor.status()), declined: true }); return; }
        donor.settings({ on: m.on, pct: m.pct, wallet: m.wallet });
        await new Promise((r) => setTimeout(r, 300));
        reply(id, { type: "status", ...(await donor.status()) });
      } else if (type === "donate_status") {
        reply(id, { type: "status", ...(await donor.status()) });
      } else if (type === "open_donate") {
        window.dispatchEvent(new CustomEvent("draiml:donate"));
        reply(id, { type: "done" });
      } else if (type === "library") {
        reply(id, { type: "done", value: await library.answer(m, engine ? engine.data.received : 0) });
      } else if (type === "remember") {
        reply(id, { type: "done", value: await remembered.answer(m) });
      } else if (type === "fresh") {                 // someone has finished: nothing they asked about stays here
        speechSynthesis.cancel();
        await library.clear();
        await remembered.clear().catch(() => {});
        location.reload();
      } else if (type === "crew" || type === "spawned") {      // questions are being answered, or one more was taken on
        window.dispatchEvent(new CustomEvent("draiml:" + type, { detail: m }));
      } else if (type === "signin") {
        if (signin) signin();
      } else if (type === "model") {
        showModel(m);
      } else if (type === "reader") {
        document.documentElement.dataset.reader = m.reader === "clinician" ? "clinician" : "patient";
      } else if (type === "engine") {
        reply(id, { type: "done", value: await engineAnswer(m) });
      }
    } catch (e) {
      reply(id, { type: "error", message: String((e && e.message) || e) });
    }
  };
}
