// Chiede al server locale (FastAPI) di analizzare l'URL. Non visita mai l'URL.
const API = "http://localhost:8000/api/analyze";

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type !== "analyze") return;
  fetch(API, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: null, url: msg.url, profile: "senior" }),
  })
    .then((r) => r.json())
    .then((data) => sendResponse({ ok: true, data }))
    .catch(() => sendResponse({ ok: false }));
  return true; // risposta asincrona
});
