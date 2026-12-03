// Dashboard aziende: numeri anonimi e barre in puro CSS (nessuna libreria, funziona offline).
(function () {
  "use strict";
  const { esc } = NA;
  const API = localStorage.getItem("na_api") || "";
  const PROFILES = { senior: "Senior", giovane: "Giovane", esperto: "Esperto" };
  const pct = x => Math.round(100 * x);
  const root = document.getElementById("dashboard");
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
    try {
      const r = await fetch(API + "/api/dashboard/stats");
      if (!r.ok) throw 0;
      const d = await r.json(), now = JSON.stringify(d);
      if (now !== last) { last = now; render(d); }
    } catch {
      if (!last) root.innerHTML = `<h1>Dashboard non disponibile</h1><p class="lead">Avvia il server: riprovo tra poco.</p>`;
    }
    setTimeout(load, 3000);
  }
  load();
})();
