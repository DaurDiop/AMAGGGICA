// Dashboard aziende: numeri anonimi e barre in puro CSS (nessuna libreria, funziona offline).
(function () {
  "use strict";
  const { esc } = NA;
  const API = localStorage.getItem("na_api") || "";
  const PROFILES = { senior: "Senior", giovane: "Giovane", esperto: "Esperto" };
  const pct = x => Math.round(100 * x);
  const root = document.getElementById("dashboard");
  // Dati inventati, uguali a quelli di esempio del server: servono quando il server non c'è.
  const DEMO = {"source": "demo_seed", "total_answers": 325, "total_errors": 110, "error_rate": 0.338, "most_dangerous_trick": {"trick": "homoglyph", "label": "Caratteri sosia (es. 0 al posto di o)", "answered": 42, "errors": 24, "error_rate": 0.571}, "by_trick": [{"trick": "homoglyph", "label": "Caratteri sosia (es. 0 al posto di o)", "answered": 42, "errors": 24, "error_rate": 0.571}, {"trick": "brand_in_subdomain", "label": "Marchio nel sottodominio", "answered": 38, "errors": 19, "error_rate": 0.5}, {"trick": "brand_with_extra_words", "label": "Marchio con parole esca (-verifica, -rimborsi)", "answered": 45, "errors": 16, "error_rate": 0.356}, {"trick": "typo", "label": "Lettere scambiate o mancanti (typosquatting)", "answered": 40, "errors": 13, "error_rate": 0.325}, {"trick": "suspicious_tld", "label": "Estensione dominio sospetta (.top, .xyz, ...)", "answered": 36, "errors": 10, "error_rate": 0.278}, {"trick": "official_domain", "label": "Messaggi veri scambiati per truffe", "answered": 90, "errors": 21, "error_rate": 0.233}, {"trick": "many_hyphens", "label": "Troppi trattini nel dominio", "answered": 34, "errors": 7, "error_rate": 0.206}], "by_profile": {"senior": {"answered": 120, "correct": 70, "errors": 50, "error_rate": 0.417}, "giovane": {"answered": 110, "correct": 75, "errors": 35, "error_rate": 0.318}, "esperto": {"answered": 95, "correct": 70, "errors": 25, "error_rate": 0.263}}, "recommended_training": "Allenamento prioritario consigliato su: Caratteri sosia (es. 0 al posto di o) (tasso di errore 57%)."};
  let last = "";

  function bar(label, item, cls) {
    return `<div class="hbar ${cls}">
      <p><span>${esc(label)}</span><small>${pct(item.error_rate)}% · ${esc(item.errors)} errori su ${esc(item.answered)}</small></p>
      <div><i style="width:${pct(item.error_rate)}%"></i></div></div>`;
  }
  const kpi = (label, value, cls = "") => `<div class="kpi ${cls}"><small>${esc(label)}</small><b>${esc(value)}</b></div>`;

  function render(d) {
    const worst = d.most_dangerous_trick;
    root.innerHTML = `<h1>Dove sbagliamo di più</h1>
      <p class="lead">Solo conteggi anonimi: nessun nome, nessun messaggio.</p>
      ${d.source === "demo_seed" ? `<p class="mode">Dati di esempio inventati: spariranno alla prima risposta vera del quiz Allenati.</p>` : ""}
      <div class="kpis">
        ${kpi("Risposte totali", d.total_answers)}
        ${kpi("Tasso di errore", pct(d.error_rate) + "%")}
        ${kpi("Trucco più pericoloso", worst ? worst.label : "Nessuno per ora", "long")}
      </div>
      <section class="panel"><h2>Errori per trucco</h2>${d.by_trick.map(t => bar(t.label, t, "")).join("")}</section>
      <section class="panel"><h2>Errori per profilo</h2>${Object.entries(PROFILES).map(([k, v]) => bar(v, d.by_profile[k], "calm")).join("")}</section>
      <p class="lead" style="margin-top:1.5rem">${esc(d.recommended_training)}</p>`;
  }

  async function load() {
    if (NA.isOffline()) return render(DEMO); // sito statico: nessuna richiesta
    try {
      const r = await fetch(API + "/api/dashboard/stats");
      if (!r.ok) throw 0;
      const d = await r.json(), now = JSON.stringify(d);
      NA.showNotice(false);
      if (now !== last) { last = now; render(d); }
    } catch {
      NA.showNotice(true);
      if (!last) render(DEMO); // se ci sono già numeri veri, restano quelli
    }
    setTimeout(load, 3000);
  }
  load();
})();
