// Mostra un banner rosso se il sito imita un marchio noto.
// 1) prova il server locale; 2) se non risponde, usa regole essenziali.

// Regole di riserva (verranno sostituite da brands.json)
const BRANDS = [
  { name: "Poste Italiane", official: "poste.it", keyword: "poste" },
  { name: "INPS", official: "inps.it", keyword: "inps" },
  { name: "Banca Esempio", official: "bancaesempio.it", keyword: "bancaesempio" },
];
const BAD_TLDS = [".top", ".xyz", ".click", ".shop", ".online", ".live", ".icu", ".buzz", ".cfd", ".sbs", ".info"];

function localCheck(hostname) {
  const host = hostname.toLowerCase().replace(/^www\./, "");
  // normalizza lettere simili: 0->o, 1->l, rn->m, vv->w
  const norm = host.replace(/0/g, "o").replace(/1/g, "l").replace(/rn/g, "m").replace(/vv/g, "w");
  for (const b of BRANDS) {
    const isOfficial = host === b.official || host.endsWith("." + b.official);
    if (isOfficial) continue;
    if (norm.includes(b.keyword)) return b;
  }
  return null;
}

function showBanner(name, official) {
  const banner = document.createElement("div");
  banner.textContent = `Attenzione: questo sito imita ${name}. Il sito vero e' ${official}.`;
  banner.style.cssText =
    "position:fixed;top:0;left:0;width:100%;padding:14px;" +
    "background:#c0392b;color:#fff;font:bold 18px sans-serif;" +
    "text-align:center;z-index:2147483647;";
  document.body.appendChild(banner);
}

// Non analizzare la nostra stessa app
if (location.origin !== "http://localhost:8000" && /^https?:$/.test(location.protocol)) {
  chrome.runtime.sendMessage({ type: "analyze", url: location.href }, (res) => {
    if (res && res.ok && res.data && res.data.overall) {
      if (res.data.overall.level === "rosso") {
        const r = (res.data.results || [])[0] || {};
        const b = r.closest_brand || {};
        showBanner(b.name || "un sito conosciuto", b.official_domain || "il sito ufficiale");
      }
    } else {
      // server spento: regole di riserva
      const b = localCheck(location.hostname);
      if (b) showBanner(b.name, b.official);
    }
  });
}
