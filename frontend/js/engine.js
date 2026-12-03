// Motore locale di riserva = Piano B (regole sul testo) + regole URL del Piano A (SPEC sez. 7).
// Restituisce lo STESSO formato di POST /api/analyze, così la UI non sa se parla col server o no.
// Lavora solo sulla stringa: non visita mai gli URL.
(function (global) {
  "use strict";

  const BRANDS = [
    { name: "Poste Italiane", official_domain: "poste.it", keys: ["poste", "posteitaliane"] },
    { name: "INPS", official_domain: "inps.it", keys: ["inps"] },
    { name: "Agenzia delle Entrate", official_domain: "agenziaentrate.gov.it", keys: ["agenziaentrate", "agenzia-entrate"] },
    { name: "Intesa Sanpaolo", official_domain: "intesasanpaolo.com", keys: ["intesasanpaolo", "intesa"] },
    { name: "UniCredit", official_domain: "unicredit.it", keys: ["unicredit"] },
    { name: "BRT", official_domain: "brt.it", keys: ["brt"] },
    { name: "Amazon", official_domain: "amazon.it", also: ["amazon.com", "amazon.eu", "amazon.de", "amazon.co.uk"], keys: ["amazon"] },
    { name: "PayPal", official_domain: "paypal.com", also: ["paypal.it", "paypal.me"], keys: ["paypal"] },
    { name: "Enel", official_domain: "enel.it", keys: ["enel"] },
    { name: "Banca Esempio", official_domain: "bancaesempio.it", keys: ["bancaesempio"] },
  ];

  const IMPERSONATION = ["typo", "homoglyph", "punycode", "brand_in_subdomain", "brand_with_extra_words"];
  const SUSPICIOUS_TLD =["top", "xyz", "click", "shop", "online", "live", "icu", "buzz", "cfd", "sbs", "info"];
  const SHORTENERS = ["bit.ly", "tinyurl.com", "cutt.ly", "is.gd", "t.co", "rb.gy", "t.ly", "shorturl.at", "goo.gl"];
  const SECOND_LEVEL = ["gov", "co", "com", "org", "edu", "net", "ac"];
  const HOMO = [["rn", "m"], ["vv", "w"], ["0", "o"], ["1", "l"], ["3", "e"], ["4", "a"], ["5", "s"], ["8", "b"],
    ["а", "a"], ["е", "e"], ["о", "o"], ["р", "p"], ["с", "c"], ["х", "x"], ["у", "y"], ["і", "i"]];

  const RULES = {
    typo: [30, "Una lettera è sbagliata, mancante o doppia rispetto al sito ufficiale"],
    homoglyph: [35, "Usa caratteri che sembrano lettere (0 al posto di o, rn al posto di m…)"],
    punycode: [35, "L'indirizzo contiene caratteri stranieri camuffati (xn--)"],
    brand_in_subdomain: [35, "Il nome del marchio compare, ma il sito appartiene a un altro dominio"],
    brand_with_extra_words: [30, "Il nome del marchio è mescolato ad altre parole su un sito non ufficiale"],
    suspicious_tld: [15, "Finale del dominio spesso usata nelle truffe"],
    many_hyphens: [10, "Troppi trattini nel nome del sito"],
    ip_address: [30, "Al posto del nome c'è un indirizzo numerico"],
    url_shortener: [15, "Link accorciato: la destinazione vera è nascosta"],
  };

  // Segnali del testo. pts = punti del Piano B quando NON ci sono link (si valuta solo il testo).
  const TEXT = [
    { id: "urgency", pts: 25, label: "Ti mette fretta per non farti ragionare",
      rx: /\b(urgente|subito|immediatamente|entro \d+ ?(ore|h)|entro 24 ore|ultimo avviso|oggi stesso)\b/gi },
    { id: "threat", pts: 20, label: "Minaccia un problema con il conto o un account",
      rx: /\b(bloccat[oaie]|sospes[oaie]|disattivat[oaie]|chius[oa]|addebito|penale)\b/gi },
    { id: "data_request", pts: 30, label: "Chiede dati riservati: banche e Poste non lo fanno mai via messaggio",
      rx: /\b(password|pin|otp|codice di verifica|codice di sicurezza|credenziali|dati della carta)\b/gi },
    { id: "bait_keywords", pts: 15, label: "Usa parole-esca tipiche delle truffe",
      rx: /\b(sblocca|verifica|conferma|aggiorna|giacenza|pacco|rimborso|multa|sanzione|scadenza|premio|vincita|hai vinto|accredito|clicca)\b/gi },
    { id: "money_request", pts: 20, label: "Parla di pagamenti o soldi da inviare",
      rx: /\b(bonifico|ricarica|pagamento|iban|carta di credito|paga)\b/gi },
    { id: "authority", pts: 15, label: "Si presenta come un'autorità per spaventarti",
      rx: /\b(carabinieri|polizia|agenzia delle entrate|tribunale|guardia di finanza)\b/gi },
  ];

  // ---------- utilità ----------
  function lev(a, b) {
    const d = Array.from({ length: a.length + 1 }, (_, i) => [i]);
    for (let j = 1; j <= b.length; j++) d[0][j] = j;
    for (let i = 1; i <= a.length; i++)
      for (let j = 1; j <= b.length; j++)
        d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    return d;
  }
  const dist = (a, b) => lev(a, b)[a.length][b.length];

  // Allineamento lettera per lettera: per colorare le lettere diverse.
  function diff(got, expected) {
    const d = lev(got, expected), out = [];
    let i = got.length, j = expected.length;
    while (i > 0 || j > 0) {
      if (i > 0 && j > 0 && d[i][j] === d[i - 1][j - 1] + (got[i - 1] === expected[j - 1] ? 0 : 1)) {
        const same = got[i - 1] === expected[j - 1];
        out.push(same ? { char: got[i - 1], status: "same" } : { char: got[i - 1], status: "changed", expected: expected[j - 1] });
        i--; j--;
      } else if (i > 0 && d[i][j] === d[i - 1][j] + 1) {
        out.push({ char: got[i - 1], status: "added", expected: "" }); i--;
      } else {
        out.push({ char: "", status: "missing", expected: expected[j - 1] }); j--;
      }
    }
    return out.reverse();
  }

  function defang(url) {
    const m = String(url).replace(/^http/i, "hxxp").match(/^([a-z]+:\/\/)?([^\/?#]*)(.*)$/i);
    return m ? (m[1] || "") + m[2].replace(/\./g, "[.]") + m[3] : String(url);
  }

  function extractUrls(text) {
    text = String(text || "").replace(/\[\.\]|\(\.\)|\[dot\]/gi, ".").replace(/\bhxxp(s?)(?=:\/\/)/gi, "http$1");
    const rx = /(?:https?:\/\/)?(?:\d{1,3}(?:\.\d{1,3}){3}|(?:[a-z0-9¡-￿-]+\.)+[a-z¡-￿]{2,})(?::\d+)?(?:\/[^\s"'<>]*)?/gi;
    const out = [];
    let m;
    while ((m = rx.exec(text))) {
      if (m.index > 0 && text[m.index - 1] === "@") continue; // e-mail, non link
      const u = m[0].replace(/[.,;:!?)\]]+$/, "");
      if (!/\.[a-z¡-￿]{2,}|\d+\.\d+/i.test(u)) continue;
      if (!out.includes(u)) out.push(u);
    }
    return out;
  }

  function parseHost(url) {
    let host = url.replace(/^[a-z]+:\/\//i, "").split(/[\/?#]/)[0].split(":")[0].toLowerCase();
    if (host.startsWith("www.")) host = host.slice(4);
    const isIp = /^\d{1,3}(\.\d{1,3}){3}$/.test(host);
    const parts = host.split(".");
    let n = 2;
    if (!isIp && parts.length >= 3 && SECOND_LEVEL.includes(parts[parts.length - 2]) && parts[parts.length - 1].length === 2) n = 3;
    const registered = isIp ? host : parts.slice(-n).join(".");
    const sub = isIp ? "" : parts.slice(0, -n).join(".");
    const tld = isIp ? "" : parts[parts.length - 1];
    const name = isIp ? host : parts[parts.length - n]; // es. "poste-verifica"
    return { host, registered, sub, tld, name, isIp };
  }

  function unHomoglyph(s) {
    let r = s;
    for (const [a, b] of HOMO) r = r.split(a).join(b);
    return r;
  }

  function level(score) {
    return score >= 60 ? "rosso" : score >= 30 ? "giallo" : "verde";
  }

  // ---------- analisi di un URL ----------
  function analyzeUrl(url) {
    const h = parseHost(url);
    const signals = [];
    const add = (id, detail) => { if (!signals.some(s => s.id === id)) signals.push({ id, label: RULES[id][1], weight: RULES[id][0], detail }); };

    const official = BRANDS.find(b => [b.official_domain, ...(b.also || [])].some(d => h.registered === d || h.host.endsWith("." + d)));
    const nameFlat = h.name.replace(/-/g, "");
    const clean = unHomoglyph(nameFlat);

    if (h.isIp) add("ip_address", h.host);
    if (h.host.includes("xn--")) add("punycode", h.host);
    if (SHORTENERS.includes(h.registered)) add("url_shortener", h.registered);
    if (SUSPICIOUS_TLD.includes(h.tld)) add("suspicious_tld", "." + h.tld);
    if ((h.name.match(/-/g) || []).length >= 2) add("many_hyphens", h.name);

    let best = null;
    if (!official && !h.isIp) {
      for (const b of BRANDS) {
        for (const k of b.keys) {
          const kf = k.replace(/-/g, "");
          if (h.sub && h.sub.split(/[.-]/).some(p => p === kf || unHomoglyph(p) === kf)) add("brand_in_subdomain", h.sub);
          if (nameFlat !== kf && nameFlat.includes(kf)) add("brand_with_extra_words", h.name);
          else if (clean !== nameFlat && (clean === kf || clean.includes(kf))) add("homoglyph", h.name);
          else if (kf.length >= 4 && nameFlat !== kf) {
            // typo: confronto con il nome intero o con una sua parte (poste-italaine → italaine)
            const pieces = [nameFlat, ...h.name.split("-")];
            if (pieces.some(p => { const dd = dist(p, kf); return dd >= 1 && dd <= (kf.length >= 8 ? 2 : 1); })) add("typo", h.name);
          }
        }
      }
    }

    // marchio più vicino (per il confronto lettera per lettera)
    for (const b of BRANDS) {
      const offName = b.official_domain.split(".")[0];
      const sim = Math.round(100 * (1 - dist(h.registered, b.official_domain) / Math.max(h.registered.length, b.official_domain.length)));
      const hit = b.keys.some(k => {
        const kf = k.replace(/-/g, "");
        const near = kf.length >= 8 ? 2 : kf.length >= 4 ? 1 : 0; // nomi corti (brt) solo se identici
        return (h.host.replace(/-/g, "") + unHomoglyph(h.host)).includes(kf) || dist(nameFlat, kf) <= near;
      }) || (offName.length >= 4 && nameFlat.includes(offName));
      if (hit && (!best || sim > best.similarity)) best = { name: b.name, official_domain: b.official_domain, similarity: sim };
    }
    if (official) best = { name: official.name, official_domain: h.registered, similarity: 100 };
    if (best) best.diff = diff(h.registered, best.official_domain);

    signals.sort((a, b) => b.weight - a.weight); // il trucco più grave per primo
    let rules = Math.min(100, signals.reduce((t, s) => t + s.weight, 0));
    if (official) { signals.length = 0; rules = 0; }
    // Senza il modello ML (che sul server pesa il 40%), un marchio noto imitato su un dominio
    // non ufficiale basta da solo per il rosso: è la definizione stessa di sito sosia.
    let score = rules;
    if (signals.some(s => IMPERSONATION.includes(s.id))) score = Math.max(score, 65);
    return {
      url, url_safe: defang(url), registered_domain: h.registered,
      score, level: level(score), rules_score: rules,
      ml: null, tricks: signals.map(s => s.id), signals, closest_brand: best,
      official: !!official,
    };
  }

  // ---------- analisi completa (stesso formato di /api/analyze) ----------
  function analyze({ text = "", url = null, profile = "senior" }) {
    const urls = url ? [url] : extractUrls(text);
    const text_signals = [];
    for (const t of TEXT) {
      const found = [...new Set((text.match(t.rx) || []).map(w => w.toLowerCase()))];
      if (found.length) text_signals.push({ id: t.id, label: t.label, detail: found, pts: t.pts });
    }

    const results = urls.map(analyzeUrl);
    let overall;
    if (results.length) {
      const bonus = Math.min(20, 5 * text_signals.length);
      for (const r of results) if (!r.official) { r.score = Math.min(100, r.score + bonus); r.level = level(r.score); }
      const worst = results.reduce((a, b) => (b.score > a.score ? b : a));
      overall = { score: worst.score, level: worst.level };
    } else {
      // nessun link: punteggio del Piano B sul solo testo
      let s = Math.min(100, text_signals.reduce((t, x) => t + x.pts, 0));
      if (text_signals.length >= 2) s = Math.max(s, 35); // come il backend: almeno giallo
      overall = { score: s, level: level(s) };
    }

    return {
      request_id: "local-" + Math.random().toString(36).slice(2, 8),
      overall, results, text_signals,
      explanation: explain(overall, results, text_signals, profile),
      source: "local",
    };
  }

  // ---------- spiegazioni da template (riserva di backend/core/explain.py) ----------
  function explain(overall, results, ts, profile) {
    const worst = results.slice().sort((a, b) => b.score - a.score)[0];
    const b = worst && worst.closest_brand;
    const dom = worst ? worst.registered_domain : "";
    const off = b ? b.official_domain : "";
    const trick = worst && worst.tricks[0];
    const T = {
      senior: {
        typo: `Attenzione: è una truffa. L'indirizzo sembra ${b && b.name}, ma ha una lettera sbagliata: ${dom}. Non cliccare.`,
        homoglyph: `Attenzione: è una truffa. ${dom} usa numeri o simboli che sembrano lettere per imitare ${b && b.name}. Non cliccare.`,
        brand_in_subdomain: `Attenzione: il nome ${b && b.name} è usato come esca. Il sito vero è ${off}, questo è ${dom}. Non cliccare.`,
        brand_with_extra_words: `Attenzione: ${dom} non è il sito di ${b && b.name}. Il sito vero è solo ${off}. Non cliccare.`,
        _url: `Questo link ha segnali di pericolo. Non cliccare e non inserire dati.`,
        _text: `Questo messaggio usa i trucchi tipici delle truffe. Non rispondere e non inviare dati.`,
        _ok: `Non vedo segnali di truffa. Se hai dubbi, chiedi comunque a una persona di fiducia.`,
        _official: `L'indirizzo è quello ufficiale di ${b && b.name}. Controlla comunque che il messaggio sia atteso.`,
      },
      giovane: {
        typo: `Fake. Guarda bene: ${dom} non è ${off}, c'è una lettera cambiata.`,
        homoglyph: `Fake. ${dom} usa caratteri sosia per sembrare ${off}.`,
        brand_in_subdomain: `Fake. Il dominio vero è ${dom}: "${b && b.name}" è solo un'etichetta davanti.`,
        brand_with_extra_words: `Fake. ${b && b.name} usa solo ${off}, non ${dom}.`,
        _url: `Link sospetto: troppi segnali rossi per fidarsi.`,
        _text: `Classico copione da truffa: fretta, esca e richiesta di dati.`,
        _ok: `Sembra pulito. Occhi aperti lo stesso.`,
        _official: `Dominio ufficiale di ${b && b.name}. Ok.`,
      },
      esperto: {
        typo: `Typosquatting su ${off} (similarità ${b && b.similarity}%). Dominio registrato: ${dom}.`,
        homoglyph: `Attacco omografo su ${off}. Dominio registrato: ${dom}.`,
        brand_in_subdomain: `Brand nel sottodominio di un dominio terzo. Registrato: ${dom}, ufficiale: ${off}.`,
        brand_with_extra_words: `Combosquatting: brand + parole su ${dom} (ufficiale: ${off}).`,
        _url: `Più indicatori di rischio sull'URL: ${worst ? worst.tricks.join(", ") : ""}.`,
        _text: `Social engineering: ${ts.map(t => t.id).join(", ")}.`,
        _ok: `Nessun indicatore rilevante.`,
        _official: `Dominio ufficiale (${off}). Punteggio limitato a 10.`,
      },
    }[profile] || {};
    let text;
    if (worst && worst.official && overall.level === "verde") text = T._official;
    else if (overall.level === "verde") text = worst && worst.signals.length ? "Nessun segnale grave, ma qualcosa non torna: leggi sotto il perché. Nel dubbio, non cliccare." : T._ok;
    else if (trick && T[trick]) text = T[trick];
    else text = results.length ? T._url : T._text;

    const what = overall.level === "verde"
      ? ["In caso di dubbio, chiedi a una persona di fiducia"]
      : ["Non cliccare sul link e non rispondere",
         b ? `Apri l'app ufficiale o scrivi a mano ${off} nel browser` : "Apri l'app o il sito ufficiale scrivendo l'indirizzo a mano",
         "Chiama il numero ufficiale, non quello scritto nel messaggio",
         "In caso di dubbio, chiedi a una persona di fiducia"];
    return { text, source: "template", what_to_do: what };
  }

  global.LocalEngine = { analyze, analyzeUrl, extractUrls, defang, BRANDS, RULES, level };
})(window);
