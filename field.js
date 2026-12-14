// The question field: Professor Codephreak's ultimate-input-field (github.com/Professor-Codephreak/ultimate-input-field),
// rewritten for drAIML without React. It can be undocked, moved, resized and docked again, it carries a RAGEbar, and it reads
// for emergencies as you type. While answers are being written it sends further questions, each to its own window and, if you
// like, its own model (app/draiml/crew.py). It drives Streamlit's own question box, which stays on the page: without this file, that box shows.
import { attachRage } from "./rage/rage.js";

const el = (tag, cls, attrs = {}) => { const n = document.createElement(tag); if (cls) n.className = cls; for (const k in attrs) n.setAttribute(k, attrs[k]); return n; };
const btn = (text, cls, label) => { const b = el("button", cls, { type: "button" }); b.textContent = text; if (label) b.setAttribute("aria-label", label); return b; };

// the observers below see this field too, so nothing is written unless it changes
const label = (n, words) => { if (n.textContent !== words) n.textContent = words; };

const MARK = "\u2063";       // invisible: what goes between two of these is for the program, not the question

export function startField(root, { tell = () => false, stop = () => {} } = {}) {
  const box = el("div", "dfield", { role: "group", "aria-label": "Ask drAIML" });
  const grip = el("div", "dgrip", { tabindex: "-1", role: "button", "aria-label": "Move the field. Arrow keys move it, Escape docks it." });
  const text = el("textarea", "ragebar-input", { rows: "1", "aria-label": "Your question", enterkeyhint: "send" });
  const sos = el("p", "dsos", { role: "alert" }); sos.hidden = true;
  const bar = el("div", "dbar");
  const show = btn("Matching sources", "dshow"); show.hidden = true; show.setAttribute("aria-expanded", "false");
  const about = el("p", "dabout"), off = btn("Remove", "", "Ask without this window"), aboutText = el("span"); about.hidden = true; about.append(aboutText, off);
  const who = el("select", "dwho", { "aria-label": "Which model answers this question" }); who.hidden = true;
  const keep = btn("Save", "dkeep", "Save the conversation, or finish and remove it"), halt = btn("Stop", "dstop", "Stop the answers being written"); keep.hidden = halt.hidden = true;
  const float = btn("Undock", "dfloat", "Undock the field"), send = btn("Ask", "dsend"), corner = el("div", "dcorner", { "aria-hidden": "true" });
  const hold = el("div", "dhold"); hold.append(text);
  bar.append(show, el("span", "dgap"), who, keep, float, halt, send);
  box.append(grip, sos, about, hold, bar, corner);
  attachRage(text, sos, { perPage: 5 });
  const list = hold.querySelector(".rb-list"), stat = hold.querySelector(".rb-stat");
  bar.prepend(stat);

  const past = []; let at = 0, floating = false, native = null, crew = false, from = null, count = 0;
  const sent = new Map();                                            // questions handed over, until drAIML says it has them
  const running = () => root.querySelector('[data-testid="stApp"]')?.dataset.testScriptState === "running";
  const grow = () => { if (floating && box.style.height) return; text.style.height = "auto"; text.style.height = `${Math.min(text.scrollHeight, innerHeight * 0.3)}px`; };
  const open = (yes) => { hold.classList.toggle("open", yes); show.setAttribute("aria-expanded", String(yes)); label(show, yes ? "Hide sources" : "Matching sources"); };
  const refresh = () => {
    const busy = running();
    send.disabled = (busy && !crew) || !text.value.trim(); label(send, busy && !crew ? "Working" : "Ask");
    halt.hidden = !(busy && crew); keep.hidden = busy || !root.querySelector(".st-key-keep button");
    show.hidden = !list.children.length; if (show.hidden) open(false);
  };

  function ask() {
    const q = text.value.trim(), extra = { ...(from && { about: from.id }), ...(who.value && { who: who.value }) };
    if (!q) return;
    if (!running()) return first(q, extra);
    if (!crew) return;
    const n = ++count;                                              // another window, beside the ones being written
    sent.set(n, 1); tell({ type: "spawn", q, n, ...extra }); took(q);
    const late = setInterval(() => {                                // the answers ended just before it arrived: ask it the usual way
      if (!sent.has(n)) return clearInterval(late);
      if (!running() && native?.isConnected) { clearInterval(late); sent.delete(n); first(q, extra); }
    }, 1500);
  }
  function took(q) { past.push(q); at = past.length; text.value = ""; text.dispatchEvent(new Event("input")); lean(null); grow(); open(false); }
  function lean(w) { from = w; about.hidden = !w; label(aboutText, w ? `About: ${w.question}` : ""); }

  function first(words, extra) {
    if (!native?.isConnected) return;
    const q = Object.keys(extra).length ? MARK + JSON.stringify(extra) + MARK + words : words;
    const area = native.querySelector("textarea");
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value").set.call(area, q);   // React listens for this
    area.dispatchEvent(new Event("input", { bubbles: true }));
    let tries = 0;
    (function press() {                                             // its button wakes once React has the words
      const b = native.querySelector('[data-testid="stChatInputSubmitButton"]');
      if (b && !b.disabled) { b.click(); if (text.value.trim() === words) took(words); }
      else if (tries++ < 40) setTimeout(press, 50);
    })();
  }

  text.addEventListener("input", () => { grow(); refresh(); });
  new MutationObserver(() => { if (!sos.hidden) open(false); }).observe(sos, { attributes: true, attributeFilter: ["hidden"] });   // the warning comes first
  text.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); ask(); }
    else if (e.key === "Escape") open(false);
    else if (e.key === "ArrowUp" && past.length && (!text.value || past[at] === text.value)) { e.preventDefault(); at = Math.max(0, at - 1); text.value = past[at]; grow(); refresh(); }
    else if (e.key === "ArrowDown" && past[at] === text.value && !hold.classList.contains("open")) { at = Math.min(past.length, at + 1); text.value = past[at] || ""; grow(); refresh(); }
  });
  send.addEventListener("click", ask);
  halt.addEventListener("click", () => { stop(); halt.disabled = true; });
  off.addEventListener("click", () => { lean(null); text.focus(); });
  keep.addEventListener("click", () => { root.querySelector(".stMain")?.scrollTo({ top: 0 }); setTimeout(() => root.querySelector(".st-key-keep button")?.click(), 150); });   // after this press, which would close it again
  addEventListener("draiml:from", (e) => { if (e.detail.id) { lean(e.detail); text.focus(); } });
  addEventListener("draiml:crew", (e) => { crew = !!e.detail.on; halt.disabled = false; refresh(); });
  addEventListener("draiml:spawned", (e) => sent.delete(e.detail.n));
  addEventListener("draiml:voices", (e) => {                           // the models that are set up; one needs no choosing
    const was = who.value, v = e.detail, add = (value, words) => { const o = el("option", "", { value }); o.textContent = words; who.append(o); };
    who.replaceChildren(); who.hidden = v.length < 2;
    if (who.hidden) return;
    add("", v[0].label);
    for (const x of v.slice(1)) add(x.v, x.label);
    if (v.length <= 4) add("*", `Each of these ${v.length}`);
    who.value = [...who.options].some((o) => o.value === was) ? was : "";
  });
  show.addEventListener("click", () => open(!hold.classList.contains("open")));
  new MutationObserver(refresh).observe(list, { childList: true });

  // ── undock, move, resize, dock ──
  const put = (x, y) => { box.style.left = `${Math.max(0, Math.min(innerWidth - box.offsetWidth, x))}px`; box.style.top = `${Math.max(0, Math.min(innerHeight - box.offsetHeight, y))}px`; };
  function undock() {
    const r = box.getBoundingClientRect(); floating = true; box.classList.add("floating"); document.body.append(box);
    box.style.width = `${Math.min(r.width, innerWidth - 32)}px`; put(r.left, r.top - 24);
    float.textContent = "Dock"; float.setAttribute("aria-label", "Dock the field"); grip.tabIndex = 0; grip.focus();
  }
  function dock() {
    floating = false; box.classList.remove("floating"); box.removeAttribute("style"); float.textContent = "Undock"; float.setAttribute("aria-label", "Undock the field");
    grip.tabIndex = -1; place(); grow(); text.focus();
  }
  float.addEventListener("click", () => (floating ? dock() : undock()));
  grip.addEventListener("dblclick", dock);
  grip.addEventListener("keydown", (e) => {
    const d = { ArrowLeft: [-16, 0], ArrowRight: [16, 0], ArrowUp: [0, -16], ArrowDown: [0, 16] }[e.key];
    if (d) { e.preventDefault(); put(box.offsetLeft + d[0], box.offsetTop + d[1]); } else if (e.key === "Escape") dock();
  });
  const drag = (handle, move) => handle.addEventListener("pointerdown", (e) => {
    if (!floating) return; e.preventDefault(); handle.setPointerCapture(e.pointerId);
    const from = { x: e.clientX, y: e.clientY, l: box.offsetLeft, t: box.offsetTop, w: box.offsetWidth, h: box.offsetHeight };
    const on = (m) => move(from, m.clientX - from.x, m.clientY - from.y);
    handle.addEventListener("pointermove", on);
    const off = () => handle.removeEventListener("pointermove", on);
    handle.addEventListener("pointerup", off, { once: true }); handle.addEventListener("pointercancel", off, { once: true });
  });
  drag(grip, (f, dx, dy) => put(f.l + dx, f.t + dy));
  drag(corner, (f, dx, dy) => { box.style.width = `${Math.max(300, Math.min(innerWidth - f.l, f.w + dx))}px`; box.style.height = `${Math.max(150, Math.min(innerHeight - f.t, f.h + dy))}px`; text.style.height = ""; });
  addEventListener("resize", () => { if (floating) put(box.offsetLeft, box.offsetTop); });

  // ── keep it beside Streamlit's box, which is rebuilt when a conversation starts and is absent on other pages ──
  function place() {
    const all = root.querySelectorAll('[data-testid="stChatInput"]');
    const now = all[all.length - 1] || null;
    if (now) {
      const area = now.querySelector("textarea");
      if (area && area.placeholder !== text.placeholder) { text.placeholder = area.placeholder; grow(); }
      if (area && area.tabIndex !== -1) { area.tabIndex = -1; now.setAttribute("aria-hidden", "true"); }
      if (!floating && box.previousElementSibling !== now) {
        const had = document.activeElement === text; now.after(box); if (had) text.focus();
        hold.classList.toggle("up", !!now.closest('[data-testid="stBottom"]'));
      }
      native = now; root.classList.add("has-field");
    } else if (native && !now) { native = null; }
    box.hidden = !now; refresh();
  }
  new MutationObserver(place).observe(root, { childList: true, subtree: true, attributes: true, attributeFilter: ["data-test-script-state"] });
  place();
  return { ask, text };
}
