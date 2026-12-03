// Chiamate al server con ricaduta sul motore locale (Piano B) se il server non risponde.
const API = localStorage.getItem("na_api") || (location.protocol === "file:" ? "http://localhost:8000" : "");

let offline = false;
const listeners = new Set();

export const isOffline = () => offline;
export function onOfflineChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export async function api(path, { method = "GET", body, timeout = 4000 } = {}) {
  if (offline) throw new Error("offline");
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), timeout);
  try {
    const r = await fetch(API + path, {
      method,
      signal: ctrl.signal,
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (!r.ok) throw Object.assign(new Error("HTTP " + r.status), { http: r.status });
    return await r.json();
  } catch (e) {
    // server irraggiungibile → motore locale per il resto della visita; errore HTTP singolo → solo questa volta
    if (!e.http) {
      offline = true;
      listeners.forEach(fn => fn(true));
    }
    throw e;
  } finally {
    clearTimeout(t);
  }
}

// Sintesi vocale del browser: gratis e senza server.
export function speak(text, slow) {
  if (!("speechSynthesis" in window)) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "it-IT";
  u.rate = slow ? 0.9 : 1;
  const v = speechSynthesis.getVoices().find(v => v.lang && v.lang.startsWith("it"));
  if (v) u.voice = v;
  speechSynthesis.speak(u);
}
export const canSpeak = () => "speechSynthesis" in window;
