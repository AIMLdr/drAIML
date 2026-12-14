// SPDX-License-Identifier: MIT
// drAIML · the two buttons in the header that lead to Admin: the model in use, and Admin itself.
// Admin is a page of the app (app/views/admin.py). Opening it while an answer is being written would end that answer, so the buttons wait.

let root = null, waiting = 0, pulse = "off", model = { name: "Bonsai 1.7B", engine: "bonsai", ready: true, away: false, where: "" };

const running = () => root.querySelector('[data-testid="stApp"]')?.dataset.testScriptState === "running";
const hidden = () => root.querySelector(".st-key-open_admin button");

/** Open Admin now, or as soon as the app has finished what it is doing. */
export function openAdmin() {
  if (waiting) return;
  const say = document.getElementById("admin-open"), go = () => {
    const b = hidden();
    if (!b || running()) return false;
    clearInterval(waiting); waiting = 0; say.textContent = "Admin"; say.removeAttribute("aria-busy");
    b.click();
    return true;
  };
  if (go()) return;
  say.textContent = root.querySelector(".asked") ? "Opens after this answer" : "Opening…"; say.setAttribute("aria-busy", "true");
  waiting = setInterval(go, 250);
}

function draw() {
  const chip = document.getElementById("model-chip");
  if (!chip) return;
  const own = model.engine === "bonsai", state = !model.ready ? "unset" : own ? pulse : "on";
  chip.querySelector("[data-name]").textContent = model.name;
  chip.dataset.state = state;
  chip.dataset.away = String(!!model.away);
  const now = !model.ready ? "Not set up yet." : !own ? "" : pulse === "busy" ? "Working now." : pulse === "on" ? "Running." : "Starts with your next question.";
  chip.title = `${model.name} answers your questions. ${[now, model.where].filter(Boolean).join(" ")} Press to change.`;
  chip.setAttribute("aria-label", chip.title);
}
/** Python says which model is in use. */
export function showModel(m) { model = { ...model, ...m }; draw(); window.dispatchEvent(new CustomEvent("draiml:voices", { detail: m.voices || [] })); }
/** desk.js says what Bonsai is doing: off, busy or on. */
export function engineIs(state) { if (state !== pulse) { pulse = state; draw(); } }

export function startAdmin(app) {
  root = app;
  for (const id of ["model-chip", "admin-open"]) document.getElementById(id).addEventListener("click", openAdmin);
  draw();
}
