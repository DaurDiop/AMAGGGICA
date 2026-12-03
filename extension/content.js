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

// Scudo password: blocca l'invio di moduli con campo password su un sito sosia
function armShield(name, official) {
  document.addEventListener(
    "submit",
    (e) => {
      const form = e.target;
      if (form.querySelector && form.querySelector('input[type="password"]')) {
        e.preventDefault();
        e.stopImmediatePropagation();
        const box = document.createElement("div");
        box.style.cssText =
          "position:fixed;inset:0;background:rgba(0,0,0,.85);z-index:2147483647;" +
          "display:flex;align-items:center;justify-content:center;";
        const card = document.createElement("div");
        card.style.cssText =
          "background:#fff;color:#222;padding:32px;max-width:520px;border-radius:12px;" +
          "font:20px sans-serif;text-align:center;";
        const msg = document.createElement("p");
        msg.textContent = `STOP! Invio bloccato. Questo sito imita ${name}. Il sito vero e' ${official}. Non inserire la password qui.`;
        const btn = document.createElement("button");
        btn.textContent = "Ho capito";
        btn.style.cssText = "font-size:18px;padding:10px 24px;margin-top:12px;cursor:pointer;";
        btn.onclick = () => box.remove();
        card.append(msg, btn);
        box.append(card);
        (document.body || document.documentElement).appendChild(box);
      }
    },
    true
  );
}

function showBanner(name, official) {
  armShield(name, official);
  const banner = document.createElement("div");
  banner.textContent = `Attenzione: questo sito imita ${name}. Il sito vero e' ${official}.`;
  banner.style.cssText =
    "position:fixed;top:0;left:0;width:100%;padding:14px;" +
    "background:#c0392b;color:#fff;font:bold 18px sans-serif;" +
    "text-align:center;z-index:2147483647;";
  (document.body || document.documentElement).appendChild(banner);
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
      if (b) chrome.runtime.sendMessage({ type: "badge", level: "rosso" });
    }
  });
}
