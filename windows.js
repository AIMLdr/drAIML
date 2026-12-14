// Response windows: fold, fill the screen, copy, save and listen. The markup comes from app/draiml/ui.py.
let speaking = null;
const hush = () => { speechSynthesis.cancel(); if (speaking) { speaking.textContent = "Listen"; speaking = null; } };

function say(button, name) { const was = button.dataset.was ||= button.textContent; button.textContent = name; setTimeout(() => { button.textContent = was; }, 1600); }

async function copy(text) {
  try { await navigator.clipboard.writeText(text); return; } catch (_) { /* a frame may forbid it */ }
  const a = document.createElement("textarea"); a.value = text; document.body.append(a); a.select(); document.execCommand("copy"); a.remove();
}

function listen(button, win) {
  if (speaking === button) return hush();
  hush();
  // only voices that work on this device: others send the text to a speech service
  const voice = speechSynthesis.getVoices().filter((v) => v.localService).sort((a, b) => b.lang.startsWith("en") - a.lang.startsWith("en"))[0];
  if (!voice) return say(button, "No voice on this device");
  const parts = [...win.querySelectorAll(".conclusion, .leaflet .care h4, .leaflet .care li, .leaflet .care p:not(.from), .leaflet .says, .leaflet h3, .leaflet .flag, .leaflet mark")];
  const words = (parts.length ? parts : [...win.querySelectorAll('[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li')]).map((x) => x.textContent);
  words.forEach((w, i) => {                                    // sentence by sentence: long ones stop early in some browsers
    const u = new SpeechSynthesisUtterance(w); u.voice = voice; u.rate = 0.95;
    if (i === words.length - 1) u.onend = () => { if (speaking === button) hush(); };
    speechSynthesis.speak(u);
  });
  speaking = button; button.textContent = "Stop";
}

function full(win, on) {
  // state is kept in data attributes: Streamlit rewrites class names when it redraws
  document.querySelectorAll('#root [data-full="1"]').forEach((w) => { delete w.dataset.full; const b = w.querySelector('[data-act="full"]'); b.textContent = "Full screen"; b.setAttribute("aria-pressed", "false"); });
  document.body.classList.toggle("reading", on);
  if (on) { win.dataset.full = "1"; const b = win.querySelector('[data-act="full"]'); b.textContent = "Close"; b.setAttribute("aria-pressed", "true"); win.scrollTop = 0; }
}

export function startWindows(root) {
  root.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-act]"); if (!b) return;
    const win = b.closest('[data-testid="stChatMessage"]'), src = b.parentElement.querySelector("pre");
    if (b.dataset.act === "fold") { const on = win.dataset.fold !== "1"; if (on) win.dataset.fold = "1"; else delete win.dataset.fold; b.textContent = on ? "Unfold" : "Fold"; b.setAttribute("aria-expanded", String(!on)); if (on) full(win, false); }
    else if (b.dataset.act === "full") { const on = win.dataset.full !== "1"; if (win.dataset.fold) win.querySelector('[data-act="fold"]').click(); full(win, on); }
    else if (b.dataset.act === "from") {
      const all = [...root.querySelectorAll(".asked")].filter((h) => h.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
      full(win, false);
      dispatchEvent(new CustomEvent("draiml:from", { detail: { id: b.dataset.id, question: all.at(-1)?.textContent || "" } }));
    }
    else if (b.dataset.act === "copy") copy(src.textContent).then(() => say(b, "Copied"));
    else if (b.dataset.act === "save") { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([src.textContent], { type: "text/plain" })); a.download = src.dataset.name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); say(b, "Saved"); }
    else if (b.dataset.act === "listen") listen(b, win);
  });
  addEventListener("keydown", (e) => { if (e.key === "Escape") { const w = document.querySelector('#root [data-full="1"]'); if (w) full(w, false); } });
  new MutationObserver(() => {                                 // a window that was filling the screen may have gone
    if (document.body.classList.contains("reading") && !document.querySelector('#root [data-full="1"]')) document.body.classList.remove("reading");
    if (speaking && !speaking.isConnected) hush();
  }).observe(root, { childList: true, subtree: true });
  speechSynthesis.getVoices();                                 // some browsers load them on the first call
}
