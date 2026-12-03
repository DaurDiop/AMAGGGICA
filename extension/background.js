// Chiede al server locale (FastAPI) di analizzare l'URL. Non visita mai l'URL.
const API = "http://localhost:8000/api/analyze";

const BADGE = {
  verde: ["OK", "#16a34a"],
  giallo: ["?", "#eab308"],
  rosso: ["!", "#dc2626"],
};

// Colora l'icona della scheda; senza un livello valido toglie il segno.
function setBadge(tabId, level) {
  if (tabId === undefined) return;
  const [text, color] = BADGE[level] || ["", "#6b7280"];
  const ignore = () => {}; // la scheda può essere già stata chiusa
  chrome.action.setBadgeText({ tabId, text }).catch(ignore);
  chrome.action.setBadgeBackgroundColor({ tabId, color }).catch(ignore);
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  const tabId = sender.tab && sender.tab.id;
  // Solo la pagina principale decide il colore, non i riquadri interni.
  const main = sender.frameId === 0;
  if (msg.type === "badge" && main) setBadge(tabId, msg.level);
  if (msg.type !== "analyze") return;
  fetch(API, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: null, url: msg.url, profile: "senior" }),
  })
    .then((r) => {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    })
    .then((data) => {
      if (main) setBadge(tabId, data.overall && data.overall.level);
      sendResponse({ ok: true, data });
    })
    .catch(() => sendResponse({ ok: false }));
  return true; // risposta asincrona
});
