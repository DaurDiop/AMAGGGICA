// Comune a tutte le pagine: profilo, chiamate API con riserva locale, voce, utilità.
(function (global) {
  "use strict";

  // Servito da FastAPI → stessa origine. Aperto come file → prova localhost:8000.
  const API = localStorage.getItem("na_api") || (location.protocol === "file:" ? "http://localhost:8000" : "");
  // Su GitHub Pages il server non c'è: niente richieste, così nessun messaggio lascia il dispositivo.
  let offline = !API && location.hostname.endsWith(".github.io");
  let notice = false; // avviso temporaneo: una chiamata non è riuscita

  async function api(path, opts = {}, ms = 3000) {
    if (offline) throw new Error("offline");
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), ms);
    try {
      const r = await fetch(API + path, {
        ...opts, signal: ctrl.signal,
        headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      });
      if (!r.ok) {
        // 404/405 non JSON = sito statico senza API; gli altri errori valgono solo per questa chiamata
        const json = (r.headers.get("content-type") || "").includes("json");
        const noApi = (r.status === 404 || r.status === 405) && !json;
        if (r.status >= 500) showNotice(true);
        throw Object.assign(new Error("HTTP " + r.status), { http: !noApi });
      }
      const data = await r.json();
      showNotice(false);
      return data;
    } catch (e) {
      // server irraggiungibile → motore locale per il resto della visita; errore HTTP singolo → solo questa volta
      if (!e.http || location.protocol === "file:") { offline = true; setMode(); }
      throw e;
    } finally {
      clearTimeout(t);
    }
  }

  function setMode() {
    const el = document.getElementById("mode");
    if (!el) return;
    el.hidden = !offline && !notice;
    el.textContent = "Modalità demo statica — avvia il server locale per il motore ML completo";
  }
  function showNotice(on) { notice = on; setMode(); }

  // ---------- profilo ----------
  const PROFILES = ["senior", "giovane", "esperto"];
  function getProfile() {
    const p = localStorage.getItem("na_profile");
    return PROFILES.includes(p) ? p : "senior";
  }
  function setProfile(p) {
    localStorage.setItem("na_profile", p);
    document.documentElement.dataset.profile = p;
    document.querySelectorAll("[data-set-profile]").forEach(b =>
      b.setAttribute("aria-pressed", String(b.dataset.setProfile === p)));
    document.dispatchEvent(new CustomEvent("profilechange", { detail: p }));
  }
  function initProfile() {
    document.querySelectorAll("[data-set-profile]").forEach(b =>
      b.addEventListener("click", () => setProfile(b.dataset.setProfile)));
    setProfile(getProfile());
  }

  // ---------- voce (sintesi del browser, gratis e offline) ----------
  function speak(text) {
    if (!("speechSynthesis" in window)) return false;
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = "it-IT";
    u.rate = getProfile() === "senior" ? 0.9 : 1;
    const v = speechSynthesis.getVoices().find(v => v.lang && v.lang.startsWith("it"));
    if (v) u.voice = v;
    speechSynthesis.speak(u);
    return true;
  }

  // ---------- utilità ----------
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function loadScript(srcs) {
    // prova vendor/ locale, poi CDN
    return srcs.reduce((p, src) => p.catch(() => new Promise((ok, ko) => {
      const s = document.createElement("script");
      s.src = src; s.onload = ok; s.onerror = () => { s.remove(); ko(); };
      document.head.appendChild(s);
    })), Promise.reject());
  }

  // Carattere web facoltativo: caricato dopo, così senza rete la pagina appare subito.
  function loadFont() {
    const l = document.createElement("link");
    l.rel = "stylesheet";
    l.href = "https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Atkinson+Hyperlegible+Mono:wght@400;700&display=swap";
    document.head.appendChild(l);
  }

  document.addEventListener("DOMContentLoaded", () => { initProfile(); setMode(); });
  window.addEventListener("load", loadFont);

  global.NA = { api, getProfile, setProfile, speak, esc, loadScript, showNotice, isOffline: () => offline };
})(window);
