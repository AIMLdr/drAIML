// SPDX-License-Identifier: MIT
// drAIML · keys and choices kept on this device when the person turns on "Remember on this device" (app/draiml/remember.py).
// They are encrypted in IndexedDB with a key that the browser never shows to any page, this one included. That keeps them out of a copied
// profile's plain text. It does not protect them from someone who can use this browser: they can use the keys as you can.

const DB = "draiml-remember", STORE = "kept";

const run = (mode, f) => new Promise((yes, no) => {
  const q = indexedDB.open(DB, 1);
  q.onupgradeneeded = () => q.result.createObjectStore(STORE);
  q.onerror = () => no(q.error);
  q.onsuccess = () => {
    const db = q.result, t = db.transaction(STORE, mode), r = f(t.objectStore(STORE));
    t.oncomplete = () => { db.close(); yes(r?.result); };
    t.onabort = t.onerror = () => { db.close(); no(t.error); };
  };
});

export async function read() {
  const kept = await run("readonly", (s) => s.get("sealed")), key = await run("readonly", (s) => s.get("key"));
  if (!kept || !key) return "";
  try { return new TextDecoder().decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: kept.iv }, key, kept.data)); } catch { return ""; }
}
export async function save(text) {
  let key = await run("readonly", (s) => s.get("key"));
  if (!key) {
    key = await crypto.subtle.generateKey({ name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);       // false: it cannot be taken out
    await navigator.storage?.persist?.().catch(() => false);
  }
  const iv = crypto.getRandomValues(new Uint8Array(12)), data = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, new TextEncoder().encode(text));
  await run("readwrite", (s) => { s.put(key, "key"); return s.put({ iv, data }, "sealed"); });
  return true;
}
export const clear = () => run("readwrite", (s) => s.clear()).then(() => true);

export async function answer(m) {
  if (m.op === "read") return read();
  if (m.op === "save") return save(m.text);
  if (m.op === "clear") return clear();
  throw new Error(`unknown: ${m.op}`);
}
