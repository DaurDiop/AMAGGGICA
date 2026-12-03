// Pagina "Controlla": testo, foto dello schermo (OCR), codice QR → /api/analyze (o motore locale).
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const { esc } = NA;

  // Esempi sintetici (50): nessun dato reale.
  const EXAMPLES = [
    ["Pacco in giacenza", "Gentile cliente, il suo pacco è in giacenza. Conferma l'indirizzo entro 24 ore: https://poste-it.giacenza-pacchi.top/ritiro"],
    ["Rimborso INPS", "INPS: rimborso di 230€ in attesa, conferma i dati su inps-rimborsi.com/conferma"],
    ["Banca, lettera cambiata", "Il tuo conto è stato sospeso. Accedi subito per sbloccarlo: https://bancaesemplo.it/accesso"],
    ["Poste con zero (0/o)", "Poste Italiane: verifica urgente della tua carta Postepay su https://p0ste.it/sicurezza"],
    ["Conto bloccato (solo testo)", "URGENTE: il tuo conto è bloccato. Rispondi con il codice OTP che hai ricevuto per sbloccarlo immediatamente."],
    ["Finto figlio (solo testo)", "Ciao mamma, ho rotto il telefono e ti scrivo da un numero provvisorio. Devo fare un pagamento urgente entro 24 ore, mi mandi un bonifico subito?"],
    ["Messaggio normale", "Ciao! Domani la riunione è alle 18 in sala workshop. Porta il portatile."],
    ["Sito ufficiale INPS", "Il tuo documento è disponibile nell'area personale su https://www.inps.it"],
    ["PayPal con numero 1", "PayPal: attività insolita sul tuo conto. Conferma subito le credenziali su https://paypa1.com/login"],
    ["Amazon caratteri sosia (rn/m)", "Amazon: il tuo ordine risulta bloccato per dati incompleti. Aggiorna entro 24 ore su https://arnazon.it/consegna"],
    ["Intesa lettera doppia", "Intesa Sanpaolo: accesso anomalo rilevato. Sblocca l'operatività su https://intesasanpaoolo.com/clienti"],
    ["UniCredit sottodominio", "UniCredit: per evitare la sospensione della carta conferma i dati su https://unicredit.it.verifica-conto.online/accedi"],
    ["Agenzia Entrate rimborso", "Agenzia delle Entrate: hai un rimborso fiscale di 410€ in scadenza. Inserisci l'IBAN su https://agenziaentrate-rimborsi.info/accredito"],
    ["BRT riconsegna pacco", "BRT Corriere: tentativo di consegna fallito. Paga 2,90€ di svincolo giacenza su https://brt-consegne-pacchi.xyz/ritiro"],
    ["Enel bolletta scaduta", "Enel Energia: ultimo avviso di distacco fornitura per fattura insoluta. Regolarizza subito su https://enel-servizio-clienti.top/paga"],
    ["Poste parole extra", "PosteInfo: nuovo messaggio importante in bacheca. Leggilo subito su https://posteitaliane-verifica.click/bacheca"],
    ["Amazon premio fedeltà", "Congratulazioni! Hai vinto un buono premio da 250€. Richiedilo entro oggi stesso su https://amazon-premi.shop/riscatta"],
    ["PayPal pagamento sospetto", "PayPal: addebito di 189€ autorizzato. Se non riconosci l'operazione annulla su https://verifica-paypal.icu/annulla"],
    ["Intesa sicurezza carta", "Avviso sicurezza: la tua carta è stata temporaneamente sospesa. Riattivala su https://intesasanpaolo-sicurezza.live/carta"],
    ["UniCredit omoglifo (1/i)", "UniCredit: aggiorna immediatamente il certificato di sicurezza su https://un1credit.it/aggiorna"],
    ["INPS sottodominio esca", "INPS: verifica obbligatoria dei requisiti per non perdere l'assegno mensile su https://inps.it.area-utenti.cfd/modulo"],
    ["Entrate cartella esattoriale", "Ultimo avviso sanzione amministrativa: consulta l'atto ed evita la mora su https://agenzia-entrate-atti.sbs/verbale"],
    ["Banca Esempio con zero", "Banca Esempio: tentativo di bonifico bloccato. Verifica subito l'identità su https://bancaesempi0.it/login"],
    ["Punycode camuffato (xn--)", "Avviso sicurezza PayPal: conferma subito l'account su https://xn--pypal-4ve.com/login"],
    ["Indirizzo IP numerico", "URGENTE: accesso sospetto rilevato, inserisci password e codice su http://185.220.101.42/login"],
    ["Link accorciato + esca", "URGENTE Polizia: multa non pagata, effettua subito il bonifico entro 24 ore su https://poste-it.cutt.ly/paga-multa"],
    ["Poste lettera mancante", "Poste Italiane: aggiorna i documenti in scadenza nell'area clienti su https://posteitalane.it/documenti"],
    ["Amazon ordine sospeso", "Amazon: pagamento rifiutato per l'ultimo ordine, aggiorna la carta su https://amaz0n-ordini.buzz/pagamento"],
    ["PayPal sottodominio falso", "PayPal: il tuo conto è limitato. Ripristina subito l'accesso da https://paypal.com.sblocco-conto.net/verifica"],
    ["Enel rimborso bolletta", "Enel: risulta un conguaglio a tuo favore di 145€. Richiedi l'accredito su https://enel-rimborsi-bolletta.xyz/iban"],
    ["BRT sottodominio .top", "BRT: indirizzo illeggibile sulla spedizione IT849201, correggi subito su https://brt.it.ritiro-pacco.top/conferma"],
    ["Intesa annulla bonifico", "Intesa Sanpaolo: disposto bonifico istantaneo di 980€. Se non sei stato tu blocca subito su https://intesasanpaolo-bonifico.com/blocco"],
    ["Banca Esempio verifica", "Banca Esempio: conferma obbligatoria dei dati della carta entro 24 ore su https://bancaesempio-verifica.online/sicurezza"],
    ["INPS lettera doppia", "INPS: comunicazione urgente sulla pensione, accedi subito al fascicolo su https://innps.it/fascicolo"],
    ["Troppi trattini + TLD .top", "Verifica urgente pratica amministrativa in scadenza su https://portale-verifica-pratica-utente.top/accesso"],
    ["Finta Polizia (solo testo)", "URGENTE Polizia Postale: rilevata violazione, paga subito la sanzione con bonifico entro 24 ore per evitare denuncia al tribunale."],
    ["Richiesta PIN (solo testo)", "Servizio sicurezza banca: la tua carta è bloccata. Rispondi subito a questo SMS indicando PIN e password per riattivarla."],
    ["Lavoro facile (solo testo)", "Offerta urgente: guadagna 300€ al giorno da casa! Invia subito IBAN e codice di verifica entro 24 ore per attivare l'accredito."],
    ["Multa tribunale (solo testo)", "Ultimo avviso tribunale: sanzione non saldata. Effettua immediatamente il pagamento tramite ricarica o bonifico oggi stesso."],
    ["Finto premio (solo testo)", "Complimenti, hai vinto un premio esclusivo! Paga subito 9€ di spedizione con i dati della carta entro 24 ore per riceverlo."],
    ["Finto fisco (solo testo)", "URGENTE Agenzia delle Entrate: pratica di rimborso sospesa, rispondi immediatamente con IBAN e codice OTP per sbloccare il pagamento."],
    ["Emergenza papà (solo testo)", "Ciao papà, mi è caduto il telefono e il conto è bloccato: puoi farmi subito un bonifico urgente oggi stesso? Ti spiego dopo."],
    ["Carabinieri esca (solo testo)", "Carabinieri: convocazione urgente per accertamenti, conferma immediatamente il tuo codice di sicurezza rispondendo a questo messaggio."],
    ["Sito ufficiale Poste", "Poste Italiane: puoi consultare gli orari dell'ufficio postale sul sito ufficiale https://www.poste.it"],
    ["Sito ufficiale Entrate", "Agenzia delle Entrate: la dichiarazione precompilata è consultabile nell'area riservata di https://www.agenziaentrate.gov.it"],
    ["Sito ufficiale Amazon", "Amazon: la tua spedizione è stata consegnata. Trovi la ricevuta nel tuo profilo su https://www.amazon.it"],
    ["Sito ufficiale Intesa", "Intesa Sanpaolo: l'estratto conto trimestrale è disponibile nella tua area clienti su https://www.intesasanpaolo.com"],
    ["Sito ufficiale UniCredit", "UniCredit: consulta i fogli informativi aggiornati sul portale ufficiale https://www.unicredit.it"],
    ["Sito ufficiale Enel", "Enel: la nuova bolletta è consultabile nell'area clienti ufficiale su https://www.enel.it"],
    ["Cena tra amici", "Stasera passo a prenderti verso le 20:15, ho già prenotato il tavolo per quattro in pizzeria!"],
  ];

  const TEXT_LABELS = {
    urgency: "Ti mette fretta per non farti ragionare",
    threat: "Minaccia un problema con il conto o un account",
    data_request: "Chiede dati riservati",
    bait_keywords: "Usa parole-esca tipiche delle truffe",
    money_request: "Parla di pagamenti o soldi da inviare",
    authority: "Si presenta come un'autorità per spaventarti",
  };
  const STAMP = { rosso: "Truffa", giallo: "Sospetto", verde: "Sembra a posto" };

  let lastSpeech = "";

  // ---------- analisi ----------
  async function analyze(text) {
    text = text.trim();
    if (!text) { $("status").textContent = "Incolla prima un messaggio o un link."; $("msg").focus(); return; }
    const body = { text, url: null, profile: NA.getProfile() };
    $("btn-go").disabled = true;
    $("status").textContent = "Controllo in corso…";
    let res;
    try {
      res = await NA.api("/api/analyze", { method: "POST", body: JSON.stringify(body) });
    } catch {
      res = LocalEngine.analyze(body);
    }
    $("btn-go").disabled = false;
    $("status").textContent = "";
    render(res);
  }

  // ---------- disegno del risultato ----------
  function letters(diff) {
    // Convenzione del backend: lettera in più → expected "", lettera mancante → char "".
    return diff.map(d => {
      const kind = d.char === "" ? "missing"
        : d.expected === "" ? "added"
        : d.status === "same" || d.expected === undefined || d.expected === d.char ? "same" : "changed";
      const shown = kind === "missing" ? d.expected : d.char;
      const exp = kind === "changed" ? ` data-exp="${esc(d.expected)}"` : "";
      const title = { changed: `doveva essere “${d.expected}”`, added: "lettera in più", missing: "lettera mancante" }[kind];
      return `<span class="${kind}"${exp}${title ? ` title="${esc(title)}"` : ""}>${esc(shown)}</span>`;
    }).join("");
  }

  function proof(r) {
    const b = r.closest_brand;
    if (!b) return r.url_safe ? `<p class="safe-url">${esc(r.url_safe)}</p>` : "";
    const isOfficial = r.registered_domain === b.official_domain || r.official;
    const rows = isOfficial
      ? `<div class="proof-row"><small>Sito ufficiale</small><span class="letters official">${esc(b.official_domain)}</span></div>`
      : `<div class="proof-row"><small>Questo sito</small><span class="letters">${b.diff ? letters(b.diff) : esc(r.registered_domain)}</span></div>
         <div class="proof-row"><small>Sito vero di ${esc(b.name)}</small><span class="letters official">${esc(b.official_domain)}</span></div>`;
    return `<div class="proof">${rows}
      <p class="safe-url">Link completo (disattivato): ${esc(r.url_safe)}
      <span class="tech"> · dominio registrato ${esc(r.registered_domain)} · similarità ${b.similarity}%</span></p></div>`;
  }

  function signalsList(r, ts) {
    const items = [];
    for (const s of (r ? r.signals : [])) {
      items.push(`<li><span class="w">+${s.weight}</span><span>${esc(s.label)}
        <span class="d">${s.detail ? "· " + esc(s.detail) : ""}</span> <span class="d tech">(${esc(s.id)})</span></span></li>`);
    }
    for (const t of ts) {
      const det = Array.isArray(t.detail) ? t.detail.join(", ") : t.detail;
      items.push(`<li><span class="w">testo</span><span>${esc(t.label || TEXT_LABELS[t.id] || t.id)}
        <span class="d">· “${esc(det)}”</span> <span class="d tech">(${esc(t.id)})</span></span></li>`);
    }
    return items.length ? `<ul class="signals">${items.join("")}</ul>` : "<p>Nessun segnale di allarme trovato.</p>";
  }

  function mlBlock(r) {
    if (!r || !r.ml) {
      return NA.isOffline() ? `<div class="ml tech"><p>Punteggio calcolato dalle sole regole.</p></div>` : "";
    }
    const feats = r.ml.top_features || [];
    const max = Math.max(...feats.map(f => Math.abs(f.contribution)), 0.01);
    const bars = feats.map(f => `<div class="bar"><span>${esc(f.feature)}</span>
      <div><i style="width:${Math.round(100 * Math.abs(f.contribution) / max)}%"></i></div></div>`).join("");
    return `<div class="ml"><p>Il modello di intelligenza artificiale stima una probabilità di truffa del
      <b>${Math.round(r.ml.probability * 100)}%</b>. Ecco cosa ha pesato di più:</p>${bars}
      <p class="tech">Regole ${r.rules_score} · ML ${Math.round(r.ml.probability * 100)} → punteggio ${r.score}</p></div>`;
  }

  function render(res) {
    const lvl = res.overall.level;
    const worst = res.results.slice().sort((a, b) => b.score - a.score)[0];
    const ex = res.explanation || { text: "", what_to_do: [] };
    const others = res.results.filter(r => r !== worst);

    $("out").innerHTML = `
      <article class="result" data-level="${esc(lvl)}">
        <div class="verdict">
          <span class="stamp">${esc(STAMP[lvl] || lvl)}</span>
          <span class="score">Rischio <b>${res.overall.score}</b>/100</span>
          <span class="light" aria-hidden="true"><i></i><i></i><i></i></span>
        </div>
        <p class="explain">${esc(ex.text)}</p>
        <button type="button" class="btn speak" id="btn-speak">Leggi ad alta voce</button>
        ${worst ? proof(worst) : ""}
        ${ex.what_to_do && ex.what_to_do.length ? `<div class="todo"><h2>Cosa fare</h2><ul>${ex.what_to_do.map(w => `<li>${esc(w)}</li>`).join("")}</ul></div>` : ""}
        <details class="why">
          <summary>Perché lo diciamo</summary>
          ${signalsList(worst, res.text_signals || [])}
          ${mlBlock(worst)}
        </details>
        ${others.length ? `<p class="multi">Altri link nel messaggio: ${others.map(r => `${esc(r.url_safe)} (${esc(r.level)})`).join(" · ")}</p>` : ""}
      </article>`;

    lastSpeech = [STAMP[lvl], ex.text, ...(lvl === "verde" ? [] : ["Cosa fare:", ...(ex.what_to_do || [])])].join(". ");
    $("btn-speak").addEventListener("click", () => NA.speak(lastSpeech));
    if (!("speechSynthesis" in window)) $("btn-speak").hidden = true;
    $("out").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
  }

  // ---------- foto dello schermo → testo (Tesseract.js, nel browser) ----------
  async function ocr(file) {
    $("status").textContent = "Leggo il testo dalla foto… (la prima volta può richiedere qualche secondo)";
    try {
      await NA.loadScript(["vendor/tesseract.min.js", "https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js"]);
      const { data } = await Tesseract.recognize(file, "ita");
      const text = data.text.replace(/\s+\n/g, "\n").trim();
      if (!text) throw new Error("vuoto");
      $("msg").value = text;
      analyze(text);
    } catch {
      $("status").textContent = "Non riesco a leggere il testo da questa foto. Prova a incollarlo a mano.";
    }
  }

  // ---------- codice QR ----------
  let stream = null, scanning = false;

  async function decodeQR(source, w, h) {
    if ("BarcodeDetector" in window) {
      try {
        const codes = await new BarcodeDetector({ formats: ["qr_code"] }).detect(source);
        if (codes.length) return codes[0].rawValue;
        return null;
      } catch { /* passa a jsQR */ }
    }
    if (!window.jsQR) {
      try { window.jsQR = (await import("../vendor/jsQR.js")).j.default; } // copia locale: funziona senza rete
      catch { /* sotto si prova la rete */ }
      if (!window.jsQR) await NA.loadScript(["https://cdn.jsdelivr.net/npm/jsqr@1.4.0/dist/jsQR.js"]);
    }
    const c = document.createElement("canvas");
    c.width = w; c.height = h;
    const ctx = c.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(source, 0, 0, w, h);
    const code = jsQR(ctx.getImageData(0, 0, w, h).data, w, h);
    return code ? code.data : null;
  }

  function gotQR(value) {
    closeQR();
    $("msg").value = value;
    analyze(value);
  }

  // Messaggi chiari per ogni caso: cosa è successo e come rimediare.
  const CAM_MSG = {
    ask: "Per leggere il codice QR serve la fotocamera. Il browser ti chiederà il permesso: le immagini restano sul tuo dispositivo e non vengono salvate.",
    insecure: "Il browser permette la fotocamera solo su pagine sicure (https o localhost). Apri il sito da http://localhost:8000 su questo computer, oppure fotografa il QR e usa \"Usa un'immagine\".",
    denied: "Hai bloccato la fotocamera per questo sito. Per riattivarla clicca sul lucchetto o sull'icona a sinistra dell'indirizzo, consenti la fotocamera e ricarica la pagina. Oppure usa un'immagine del QR.",
    NotFoundError: "Non trovo nessuna fotocamera su questo dispositivo. Puoi usare un'immagine del codice QR.",
    NotReadableError: "La fotocamera è già usata da un'altra app (per esempio una videochiamata). Chiudila e riprova.",
    other: "Non riesco ad avviare la fotocamera. Puoi usare un'immagine del codice QR.",
    scanning: "Inquadra il codice QR. Il link verrà solo letto e controllato, mai aperto.",
  };

  function qrMsg(key) {
    $("qr-msg").textContent = CAM_MSG[key] || CAM_MSG.other;
    $("qr-allow").hidden = key !== "ask" && key !== "NotReadableError";
    $("qr-allow").textContent = key === "ask" ? "Usa la fotocamera" : "Riprova";
    $("qr-video").hidden = key !== "scanning";
  }

  async function openQR() {
    $("qr-dialog").showModal();
    if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return qrMsg("insecure");
    let state = "prompt";
    try { state = (await navigator.permissions.query({ name: "camera" })).state; } catch { /* non supportato: chiediamo */ }
    if (state === "granted") return startCamera();
    qrMsg(state === "denied" ? "denied" : "ask");
    $("qr-allow").focus();
  }

  async function startCamera() {
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
    } catch (e) {
      return qrMsg(e.name === "NotAllowedError" || e.name === "SecurityError" ? "denied" : e.name);
    }
    qrMsg("scanning");
    const v = $("qr-video");
    v.srcObject = stream;
    await v.play();
    scanning = true;
    const loop = async () => {
      if (!scanning) return;
      if (v.videoWidth) {
        try {
          const val = await decodeQR(v, v.videoWidth, v.videoHeight);
          if (val) return gotQR(val);
        } catch { /* riprova */ }
      }
      setTimeout(loop, 250);
    };
    loop();
  }

  function closeQR() {
    scanning = false;
    if (stream) stream.getTracks().forEach(t => t.stop());
    stream = null;
    if ($("qr-dialog").open) $("qr-dialog").close();
  }

  async function qrFromFile(file) {
    closeQR();
    $("status").textContent = "Cerco il codice QR nell'immagine…";
    try {
      const img = await createImageBitmap(file);
      const val = await decodeQR(img, img.width, img.height);
      if (!val) throw new Error();
      gotQR(val);
    } catch {
      $("status").textContent = "Nessun codice QR trovato in questa immagine.";
    }
  }

  // ---------- collegamenti ----------
  document.addEventListener("DOMContentLoaded", () => {
    let showAll = false;
    const renderExamples = () => {
      const shown = showAll ? EXAMPLES : EXAMPLES.slice(0, 8);
      $("examples").innerHTML = shown.map((e, i) => `<button type="button" data-i="${i}">${esc(e[0])}</button>`).join("") +
        `<button type="button" data-rand="1">Esempio a caso</button>` +
        `<button type="button" data-more="1">${showAll ? "Mostra meno" : `Tutti gli esempi (${EXAMPLES.length})`}</button>`;
    };
    renderExamples();
    $("examples").addEventListener("click", e => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.more) { showAll = !showAll; renderExamples(); return; }
      const idx = b.dataset.rand ? Math.floor(Math.random() * EXAMPLES.length) : Number(b.dataset.i);
      $("msg").value = EXAMPLES[idx][1];
      analyze($("msg").value);
    });

    $("form").addEventListener("submit", e => { e.preventDefault(); analyze($("msg").value); });
    $("msg").addEventListener("keydown", e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) analyze($("msg").value); });

    $("btn-shot").addEventListener("click", () => $("file-shot").click());
    $("file-shot").addEventListener("change", e => { if (e.target.files[0]) ocr(e.target.files[0]); e.target.value = ""; });

    $("btn-qr").addEventListener("click", openQR);
    $("qr-close").addEventListener("click", closeQR);
    $("qr-allow").addEventListener("click", startCamera);
    $("qr-dialog").addEventListener("close", closeQR);
    $("qr-from-file").addEventListener("click", () => $("file-qr").click());
    $("file-qr").addEventListener("change", e => { if (e.target.files[0]) qrFromFile(e.target.files[0]); e.target.value = ""; });

    // incolla o trascina una foto dello schermo direttamente nella casella
    $("msg").addEventListener("paste", e => {
      const img = [...(e.clipboardData?.items || [])].find(i => i.type.startsWith("image/"));
      if (img) { e.preventDefault(); ocr(img.getAsFile()); }
    });
    const drop = $("drop");
    drop.addEventListener("dragover", e => { e.preventDefault(); drop.classList.add("drop"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("drop"));
    drop.addEventListener("drop", e => {
      drop.classList.remove("drop");
      const f = [...(e.dataTransfer?.files || [])].find(f => f.type.startsWith("image/"));
      if (f) { e.preventDefault(); ocr(f); }
    });
  });
})();
