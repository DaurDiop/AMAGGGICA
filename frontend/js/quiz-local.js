// Quiz locale di riserva: stesse risposte di GET /api/quiz e POST /api/quiz/answer.
// Domande generate da codice (sosia + template SMS). Solo dati sintetici.
(function (global) {
  "use strict";

  const TRICK_NAMES = {
    typo: "Errore di battitura (typo)", homoglyph: "Caratteri camuffati (omoglifi)",
    punycode: "Dominio Punycode", brand_in_subdomain: "Marchio nel sottodominio",
    brand_with_extra_words: "Marchio con parole extra", suspicious_tld: "Estensione dominio sospetta",
    many_hyphens: "Troppi trattini nel dominio", ip_address: "Indirizzo IP al posto del nome",
    url_shortener: "Link accorciato", public_feed_match: "Sito già segnalato",
    legit: "Messaggio vero", official_domain: "Messaggio vero",
  };
  const TRICKS = ["typo", "homoglyph", "brand_in_subdomain", "brand_with_extra_words", "suspicious_tld", "url_shortener"];

  const B = {
    poste: ["Poste Italiane", "poste.it", "posteitaliane"],
    inps: ["INPS", "inps.it", "inps"],
    entrate: ["Agenzia delle Entrate", "agenziaentrate.gov.it", "agenziaentrate"],
    intesa: ["Intesa Sanpaolo", "intesasanpaolo.com", "intesasanpaolo"],
    unicredit: ["UniCredit", "unicredit.it", "unicredit"],
    brt: ["BRT", "brt.it", "brt"],
    amazon: ["Amazon", "amazon.it", "amazon"],
    paypal: ["PayPal", "paypal.com", "paypal"],
    enel: ["Enel", "enel.it", "enel"],
    esempio: ["Banca Esempio", "bancaesempio.it", "bancaesempio"],
  };

  // [scenario, profili, marchi, testo truffa]
  const SCAMS = [
    ["pacco", "senior", ["poste", "brt", "amazon"], "{brand}: il tuo pacco {code} è in giacenza. Conferma l'indirizzo entro {deadline} su"],
    ["pacco", "senior giovane", ["poste", "brt"], "Consegna non riuscita per il pacco {code}. Paga {amount} di spese di spedizione su"],
    ["rimborso", "senior", ["inps", "entrate"], "{brand}: rimborso di {amount} in attesa. Conferma i dati su"],
    ["rimborso", "senior esperto", ["entrate"], "{brand}: risulta un credito d'imposta di {amount} a tuo favore. Richiedilo entro {deadline} su"],
    ["multa", "senior", ["entrate"], "{brand}: sanzione non pagata di {amount}. Evita la maggiorazione pagando entro {deadline} su"],
    ["conto", "senior", ["poste", "intesa", "unicredit", "esempio"], "{brand}: il tuo conto è stato sospeso per un accesso anomalo. Sbloccalo subito su"],
    ["conto", "senior esperto", ["intesa", "unicredit", "esempio"], "{brand}: è stato richiesto un bonifico di {amount}. Se non sei stato tu, annulla su"],
    ["familiare", "senior", ["amazon", "paypal"], "Ciao mamma, ho rotto il telefono e questo è il mio nuovo numero. Mi fai un pagamento urgente? Ti spiego tutto qui:"],
    ["lavoro", "giovane", ["amazon"], "{brand} cerca persone per lavoro da casa: 250€ al giorno, bastano 30 minuti. Candidati su"],
    ["annuncio", "giovane", ["paypal"], "Ciao, ho visto il tuo annuncio e lo compro. Ti ho già pagato con {brand}: conferma la ricezione su"],
    ["abbonamento", "giovane", ["amazon", "enel"], "{brand}: il pagamento del tuo abbonamento non è andato a buon fine. Aggiorna la carta entro {deadline} su"],
    ["investimento", "giovane esperto", ["paypal", "amazon"], "Con le crypto collegate a {brand} hai guadagnato {amount}. Ritira la vincita su"],
    ["premio", "giovane senior", ["amazon", "enel"], "Congratulazioni! Sei tra i 100 clienti {brand} estratti per un premio da {amount}. Ritiralo su"],
    ["account", "esperto giovane", ["paypal", "amazon"], "{brand}: abbiamo rilevato un accesso da un nuovo dispositivo. Verifica la tua identità su"],
  ];
  const LEGIT = [
    ["poste", "{brand}: la tua spedizione {code} è stata consegnata. Puoi vedere i dettagli nell'app o su"],
    ["inps", "{brand}: è disponibile un nuovo documento nella tua area personale. Accedi dall'app o da"],
    ["entrate", "{brand}: la tua dichiarazione precompilata è disponibile nell'area riservata di"],
    ["amazon", "{brand}: il tuo ordine è stato spedito. Segui la consegna dall'app o da"],
    ["enel", "{brand}: la tua bolletta di {amount} è disponibile nell'area clienti di"],
    ["esempio", "{brand}: ricordati di attivare la nuova app. Le istruzioni sono su"],
    ["brt", "{brand}: il collo {code} arriverà domani tra le 9 e le 13. Dettagli su"],
    ["unicredit", "{brand}: il tuo estratto conto mensile è disponibile nell'app o su"],
  ];

  const pick = a => a[Math.floor(Math.random() * a.length)];
  const rint = (a, b) => a + Math.floor(Math.random() * (b - a + 1));

  function fill(t, brand) {
    return t.replace("{brand}", brand)
      .replace("{code}", "IT" + rint(100000, 999999))
      .replace("{amount}", rint(19, 480) + "€")
      .replace("{deadline}", pick(["24 ore", "oggi stesso", "48 ore"]));
  }

  // generatore di domini sosia (riserva di backend/training/generator.py)
  function lookalike(key, trick) {
    const w = pick(["verifica", "rimborsi", "assistenza", "sicurezza", "clienti", "accesso"]);
    const tld = pick(["com", "net", "info", "online"]);
    switch (trick) {
      case "typo": {
        const i = rint(1, key.length - 2);
        const ops = [
          key.slice(0, i) + key[i + 1] + key[i] + key.slice(i + 2),
          key.slice(0, i) + key.slice(i + 1),
          key.slice(0, i) + key[i] + key.slice(i),
        ];
        return pick(ops.filter(o => o !== key)) + "." + pick(["it", "com"]);
      }
      case "homoglyph": {
        for (const [a, b] of [["o", "0"], ["l", "1"], ["m", "rn"], ["i", "1"], ["a", "4"], ["e", "3"]]) {
          if (key.includes(a)) return key.replace(a, b) + "." + pick(["it", "com"]);
        }
        return key + "-" + w + ".com";
      }
      case "brand_in_subdomain": return `${key}.it.${w}-${pick(["online", "servizi", "area"])}.${tld}`;
      case "brand_with_extra_words": return `${key}-${w}.${tld}`;
      case "suspicious_tld": return `${key}-${w}.${pick(["top", "xyz", "click", "icu", "buzz", "sbs"])}`;
      case "url_shortener": return pick(["bit.ly", "cutt.ly", "tinyurl.com"]) + "/" + Math.random().toString(36).slice(2, 8);
    }
  }

  const EXPLAIN = {
    typo: (b, d) => `Il sito vero di ${b[0]} è ${b[1]}. Qui c'è una lettera sbagliata, mancante o doppia: ${d}.`,
    homoglyph: (b, d) => `${d} usa numeri o simboli che sembrano lettere (0 al posto di o, 1 al posto di l…). Il sito vero è ${b[1]}.`,
    brand_in_subdomain: (b, d) => `Conta solo la parte finale dell'indirizzo. Qui il sito vero è ${d.split(".").slice(-2).join(".")}, non ${b[1]}.`,
    brand_with_extra_words: (b, d) => `Il sito ufficiale di ${b[0]} è ${b[1]}. Qui il nome è usato dentro un altro dominio: ${d}.`,
    suspicious_tld: (b, d) => `${d} finisce in modo insolito e non è ${b[1]}. Quei finali sono molto usati nelle truffe.`,
    url_shortener: () => `È un link accorciato: non puoi sapere dove porta. Nessun ente serio ti chiede dati così.`,
    legit: (b) => `È l'indirizzo ufficiale ${b[1]} e il messaggio non chiede dati né soldi. Nel dubbio, apri comunque l'app ufficiale.`,
  };

  const sessions = {};

  function level(st) {
    const acc = st.answered ? st.correct / st.answered : 0;
    if (st.answered >= 5 && acc >= 0.9) return "Squalo della sicurezza";
    if (acc >= 0.6) return "Occhio di falco";
    return "Pesce rosso";
  }

  function chooseTrick(s, focus) {
    if (focus && TRICKS.includes(focus)) return focus;
    // adattivo: peso = (errori + 1) / (risposte + 2) per trucco
    const w = TRICKS.map(t => ((s.err[t] || 0) + 1) / ((s.seen[t] || 0) + 2));
    let r = Math.random() * w.reduce((a, b) => a + b, 0);
    for (let i = 0; i < TRICKS.length; i++) { r -= w[i]; if (r <= 0) return TRICKS[i]; }
    return TRICKS[0];
  }

  function makeItem(s, profile, focus) {
    const id = "loc-" + (++s.counter);
    let item, answer;
    if (Math.random() < 0.4 && !focus) {
      const [bk, t] = pick(LEGIT), b = B[bk];
      item = { id, sms_text: fill(t, b[0]), url_safe: LocalEngine.defang("https://www." + b[1]), brand: b[0] };
      answer = { is_scam: false, trick: "legit", explanation: EXPLAIN.legit(b) };
    } else {
      const pool = SCAMS.filter(x => x[1].includes(profile));
      const [, , brands, t] = pick(pool.length ? pool : SCAMS), b = B[pick(brands)];
      const trick = chooseTrick(s, focus);
      const dom = lookalike(b[2], trick);
      const path = trick === "url_shortener" ? "" : "/" + pick(["login", "conferma", "ritiro", "verifica", "area"]);
      item = { id, sms_text: fill(t, b[0]), url_safe: LocalEngine.defang("https://" + dom + path), brand: b[0] };
      answer = { is_scam: true, trick, explanation: EXPLAIN[trick](b, dom) };
    }
    s.answers[id] = answer;
    return item;
  }

  function newSession() {
    return { counter: 0, answers: {}, answered: 0, correct: 0, err: {}, seen: {} };
  }

  function quiz({ profile = "senior", n = 10, focus = null, session_id = null }) {
    const sid = session_id && sessions[session_id] ? session_id : "loc-" + Math.random().toString(36).slice(2, 8);
    const s = sessions[sid] || (sessions[sid] = newSession());
    return { session_id: sid, items: Array.from({ length: n }, () => makeItem(s, profile, focus)) };
  }

  function answer({ session_id, item_id, answer_is_scam, item }) {
    const s = sessions[session_id] || (sessions[session_id] = newSession());
    let a = s.answers[item_id];
    if (!a) {
      // domanda arrivata dal server ma il server ora non risponde: giudica il motore locale
      const raw = item && item.url_safe ? item.url_safe.replace(/^hxxp/i, "http").replace(/\[\.\]/g, ".") : "";
      const r = LocalEngine.analyze({ text: raw });
      a = { is_scam: r.overall.level !== "verde", trick: (item && item.trick) || (r.results[0] && r.results[0].tricks[0]) || "legit", explanation: r.explanation.text };
    }
    const correct = a.is_scam === answer_is_scam;
    s.answered++;
    if (correct) s.correct++;
    s.seen[a.trick] = (s.seen[a.trick] || 0) + 1;
    if (!correct && a.trick !== "legit" && a.trick !== "official_domain") s.err[a.trick] = (s.err[a.trick] || 0) + 1;
    const errors = Object.entries(s.err).filter(([, v]) => v > 0).sort((x, y) => y[1] - x[1]);
    return {
      correct, is_scam: a.is_scam, trick: a.trick, explanation: a.explanation,
      stats: { answered: s.answered, correct: s.correct, errors_by_trick: { ...s.err }, level_name: level(s) },
      suggested_focus: errors.length ? errors[0][0] : null,
    };
  }

  global.LocalQuiz = { quiz, answer, TRICK_NAMES };
})(window);
