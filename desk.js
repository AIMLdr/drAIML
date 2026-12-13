// SPDX-License-Identifier: MIT
// drAIML · the model strip: Bonsai arriving in this browser, what it is using while it works, and the person's controls over it.
// It sits between the header and the page and covers nothing. bonsai.js says what is happening; this file draws it and passes on what was pressed.

const PREFS = "draiml-engine";
const PIECES = 15;                       // the download comes in this many parts (browseml.js PIECE, 16 MB each)
export const reported = () => navigator.hardwareConcurrency || 2;
const canThread = () => !!(globalThis.crossOriginIsolated && typeof SharedArrayBuffer !== "undefined");
/** One core is always left for the page: all of them at once crashed a 4-core, 6 GB laptop while the engine opened. */
export const mostCores = () => (canThread() ? Math.max(1, Math.min(8, reported() - 1)) : 1);

export function prefs() {
  let p = {};
  try { p = JSON.parse(localStorage.getItem(PREFS) || "{}") || {}; } catch {}
  const half = Math.max(1, Math.min(4, Math.floor(reported() / 2)));
  return { cores: Math.max(1, Math.min(mostCores(), Math.round(+p.cores) || half)), free: !!p.free };
}
function keep(p) { try { localStorage.setItem(PREFS, JSON.stringify({ ...prefs(), ...p })); } catch {} }

export const mb = (n) => Math.round(n / 1e6);
export function left(seconds) {
  if (!isFinite(seconds) || seconds <= 0) return "";
  return seconds < 60 ? `about ${Math.max(5, Math.ceil(seconds / 5) * 5)} s left` : `about ${Math.ceil(seconds / 60)} min left`;
}
/** How full each of the arriving parts is, 0 to 1. */
export const filled = (got, total, n = PIECES) => Array.from({ length: n }, (_, i) => Math.max(0, Math.min(1, (got / total) * n - i)));

const $ = (s) => document.querySelector(`#desk ${s}`);
let act = {}, s = { phase: "away" }, open = false, hide = 0, tick = 0, sure = 0;

/** What each phase says, and which buttons it offers. */
function words() {
  const cores = `${s.threads || prefs().cores} of ${reported()} processor cores`;
  const secs = s.since ? Math.round((Date.now() - s.since) / 1000) : 0;
  const size = `${mb(s.got || 0)} of ${mb(s.total || 0)} MB`;
  switch (s.phase) {
    case "download": return ["Bonsai is arriving in your browser", [size, s.speed ? `${(s.speed / 1e6).toFixed(1)} MB a second` : "", s.speed ? left((s.total - s.got) / s.speed) : ""], ["pause", "cancel"]];
    case "retry": return ["The connection dropped. Bonsai is picking up where it stopped", [size], ["pause", "cancel"]];
    case "paused": return ["Paused. Nothing is downloading", [size], ["resume", "cancel"]];
    case "open": return ["Checking Bonsai and starting it", ["comparing it with its published fingerprint", secs > 2 ? `${secs} s` : ""], ["cancel"]];
    case "ready": return ["Bonsai is ready in this browser", [s.memory ? `${mb(s.memory)} MB of memory` : ""], []];
    case "reading": return ["Bonsai is reading the sources", [`using ${cores}`, `${secs} s`], ["stop"]];
    case "writing": return ["Bonsai is choosing", [`using ${cores}`, `${secs} s`], ["stop"]];
    case "stopped": return ["Bonsai is stopped and its memory is free", ["it starts again with your next question"], []];
    case "asleep": return ["Bonsai is saved in this browser", ["not running, and using no memory", "it starts with your next question"], []];
    case "failed": return ["Bonsai could not start", [/download|fetch/i.test(s.error || "") ? "The download did not get through. Check your connection, then ask again." : s.error || ""], []];
    default: return ["Bonsai is not in this browser", ["it downloads once, 248 MB, after you agree"], []];
  }
}
const ARRIVING = ["download", "retry", "paused"], WORKING = ["reading", "writing"], LOADED = ["ready", ...WORKING];

function draw() {
  const box = document.getElementById("desk");
  if (!box) return;
  const [title, detail, offers] = words(), put = (el, t) => { if (el.textContent !== t) el.textContent = t; };
  box.dataset.phase = s.phase;
  put($("[data-title]"), title);                                   // read aloud when it changes, so it holds no counter
  put($("[data-detail]"), detail.filter(Boolean).join(", "));
  for (const b of box.querySelectorAll("[data-do]")) b.hidden = !offers.includes(b.dataset.do);
  const cells = $(".cells"), parts = ARRIVING.includes(s.phase) ? filled(s.got || 0, s.total || 1) : s.phase === "open" ? Array(PIECES).fill(1)
    : WORKING.includes(s.phase) ? Array.from({ length: reported() }, (_, i) => +(i < (s.threads || 1))) : [];
  cells.hidden = !parts.length;
  while (cells.children.length > parts.length) cells.lastChild.remove();
  while (cells.children.length < parts.length) cells.append(document.createElement("i"));
  parts.forEach((f, i) => cells.children[i].style.setProperty("--f", f));
  if (ARRIVING.includes(s.phase)) { cells.setAttribute("role", "progressbar"); cells.setAttribute("aria-label", "Download"); cells.setAttribute("aria-valuenow", Math.round(100 * (s.got || 0) / (s.total || 1))); }
  else ["role", "aria-label", "aria-valuenow"].forEach((a) => cells.removeAttribute(a));
  const chip = document.getElementById("bonsai-chip");
  if (chip) { chip.hidden = s.phase === "away"; put(chip, LOADED.includes(s.phase) ? "Bonsai is on" : "Bonsai"); chip.dataset.state = LOADED.includes(s.phase) ? "ready" : "busy"; }
  if (open) controls();
}

function controls() {
  const loaded = LOADED.includes(s.phase), cores = $("#dk-cores"), gpu = $("#dk-gpu"), share = $("#dk-share"), set = (el, t) => { if (el.textContent !== t) el.textContent = t; };
  set($("[data-cores]"), `${cores.value} of ${reported()}`);
  set($("[data-share]"), `${share.value}% of its time`);
  share.disabled = !gpu.checked;
  const g = act.graphics(), changed = +cores.value !== (loaded ? s.threads || prefs().cores : prefs().cores) || gpu.checked !== g.gpu || (gpu.checked && +share.value !== g.gpuPct);
  const go = $("[data-apply]"); go.hidden = !changed; set(go, loaded ? "Apply and restart Bonsai" : "Save");
  go.disabled = WORKING.includes(s.phase) || ARRIVING.includes(s.phase) || s.phase === "open";
  $("[data-unload]").hidden = s.phase !== "ready";
  $("[data-forget]").hidden = !(loaded || ["asleep", "stopped"].includes(s.phase));
  set($("[data-using]"), loaded ? `Now: ${s.threads || 1} core${s.threads > 1 ? "s" : ""} while answering, none between questions. ${s.memory ? mb(s.memory) + " MB of memory. " : ""}${s.tps ? `Last answer: ${s.tps.toFixed(1)} tokens a second. ` : ""}${s.card || ""}`
    : "Now: nothing. Bonsai is not running.");
}
function fill() {
  const p = prefs(), g = act.graphics(), cores = $("#dk-cores");
  cores.max = mostCores(); cores.value = p.cores; cores.disabled = mostCores() < 2;
  $("#dk-gpu").checked = g.gpu; $("#dk-share").value = g.gpuPct; $("#dk-free").checked = p.free;
  $("[data-graphics]").hidden = !navigator.gpu;
  $("[data-forget]").textContent = "Remove from this browser"; clearTimeout(sure); sure = 0;
}

/** Show the strip, and its controls if asked. */
export function show(withControls = open) {
  const box = document.getElementById("desk");
  clearTimeout(hide); box.hidden = false;
  if (withControls && !open) fill();
  open = withControls;
  $(".more").hidden = !open;
  $("[data-more]").setAttribute("aria-expanded", String(open));
  $("[data-more]").textContent = open ? "Close" : "Controls";
  draw();
}
function rest(ms) { clearTimeout(hide); hide = setTimeout(() => { if (!open) document.getElementById("desk").hidden = true; }, ms); }

/** bonsai.js reports here. */
export function tell(change) {
  const was = s.phase;
  if (change.phase === "download" && change.got != null) {          // speed over the last seconds, so a pause does not count
    const now = performance.now(), m = was === "download" ? s.marks || [] : [];
    m.push([now, change.got]); while (m.length > 2 && now - m[0][0] > 6000) m.shift();
    const dt = (now - m[0][0]) / 1000;
    change = { ...change, marks: m, speed: dt > 1 ? (change.got - m[0][1]) / dt : 0 };
  }
  s = { ...s, ...change };
  if (change.phase && change.phase !== was && !(WORKING.includes(was) && s.phase === "writing")) s.since = ["open", "reading"].includes(s.phase) ? Date.now() : 0;
  clearInterval(tick); tick = 0;
  if (s.since) tick = setInterval(draw, 1000);
  if (change.phase && change.phase !== was) {
    if (["asleep", "away"].includes(s.phase)) { if (!open) document.getElementById("desk").hidden = true; }
    else show();
    if (["ready", "stopped"].includes(s.phase)) rest(5000);
    if (s.phase === "failed") rest(20000);
  }
  draw();
}

/** @param actions pause, resume, cancel, stop, unload, forget, restart, graphics, setGraphics */
export function startDesk(actions) {
  act = actions;
  const box = document.getElementById("desk");
  box.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    if (b.dataset.do) act[b.dataset.do]();
    else if ("more" in b.dataset) { const to = !open; show(to); if (!to && !ARRIVING.includes(s.phase) && !WORKING.includes(s.phase) && s.phase !== "open") box.hidden = true; }
    else if ("apply" in b.dataset) { keep({ cores: +$("#dk-cores").value }); act.setGraphics($("#dk-gpu").checked, +$("#dk-share").value); if (LOADED.includes(s.phase)) act.restart(); draw(); }
    else if ("unload" in b.dataset) act.unload();
    else if ("forget" in b.dataset) {
      if (sure) { clearTimeout(sure); sure = 0; act.forget(); b.textContent = "Remove from this browser"; }
      else { b.textContent = "Press again to remove 248 MB"; sure = setTimeout(() => { sure = 0; b.textContent = "Remove from this browser"; }, 5000); }
    }
  });
  box.addEventListener("input", (e) => { if (e.target.id === "dk-free") { keep({ free: e.target.checked }); act.idle(); } draw(); });
  document.getElementById("bonsai-chip").addEventListener("click", () => show(true));
}
