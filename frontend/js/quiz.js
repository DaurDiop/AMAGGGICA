// Pagina "Allenati": vero o falso, una domanda alla volta, adattivo.
(function () {
  "use strict";
  const { esc } = NA;
  const N = 10;
  const root = () => document.getElementById("quiz");
  const name = t => LocalQuiz.TRICK_NAMES[t] || "Altro trucco";

  let st = { sid: null, items: [], i: 0, last: null, local: false, falseAlarms: 0 };

  async function load(focus) {
    root().innerHTML = `<p class="status">Preparo le domande…</p>`;
    const p = { profile: NA.getProfile(), n: N, focus, session_id: st.sid };
    let res;
    if (!st.local) {
      try {
        const q = new URLSearchParams({ profile: p.profile, n: N });
        if (focus) q.set("focus", focus);
        if (st.sid) q.set("session_id", st.sid);
        res = await NA.api("/api/quiz?" + q, { method: "GET" });
      } catch { st.local = true; }
    }
    if (st.local) res = LocalQuiz.quiz(p);
    st = { ...st, sid: res.session_id, items: res.items, i: 0, last: null };
    show();
  }

  function progress() {
    const s = st.last && st.last.stats;
    return `Domanda ${Math.min(st.i + 1, st.items.length)} di ${st.items.length}` +
      (s ? ` · ${esc(s.correct)} giuste su ${esc(s.answered)} · <span class="rank">${esc(s.level_name)}</span>` : "");
  }

  function header() {
    return `<div class="q-head"><h1>Truffa o messaggio vero?</h1><span class="progress">${progress()}</span></div>`;
  }

  function show() {
    const it = st.items[st.i];
    if (!it) return end();
    // il link è testo disattivato, mai cliccabile
    root().innerHTML = `${header()}
      <p class="lead">Leggi con calma, guarda bene l'indirizzo e scegli.</p>
      <div class="sms"><span class="from">${esc(it.brand || "Messaggio")}</span>
        ${esc(it.sms_text)} <span class="link">${esc(it.url_safe)}</span></div>
      <div class="choices">
        <button class="btn scam" data-a="1">È una truffa</button>
        <button class="btn legit" data-a="0">È un messaggio vero</button>
      </div>`;
    root().querySelector(".choices").addEventListener("click", e => {
      const b = e.target.closest("button");
      if (b) answer(it, b.dataset.a === "1");
    });
    root().querySelector(".scam").focus();
  }

  async function answer(it, isScam) {
    root().querySelectorAll(".choices button").forEach(b => (b.disabled = true));
    const body = { session_id: st.sid, item_id: it.id, answer_is_scam: isScam };
    let r;
    if (!st.local) {
      try { r = await NA.api("/api/quiz/answer", { method: "POST", body: JSON.stringify(body) }); }
      catch { st.local = true; }
    }
    if (!r) r = LocalQuiz.answer({ ...body, item: it });
    st.last = r;
    if (!r.correct && !r.is_scam) st.falseAlarms++; // messaggio vero scambiato per truffa

    const title = r.correct
      ? (r.is_scam ? "Giusto, è una truffa!" : "Giusto, è un messaggio vero.")
      : (r.is_scam ? "Attenzione: era una truffa." : "No, questo era un messaggio vero.");
    const fb = document.createElement("div");
    fb.className = "feedback " + (r.correct ? "ok" : "ko");
    fb.innerHTML = `<h2>${esc(title)}</h2><p>${esc(r.explanation)}</p>
      ${r.is_scam ? `<p class="d">Trucco: <b>${esc(name(r.trick))}</b></p>` : ""}
      <button class="btn" id="speak">Leggi ad alta voce</button>
      <button class="btn primary" id="next">${st.i + 1 < st.items.length ? "Prossima domanda" : "Vedi il risultato"}</button>`;
    root().appendChild(fb);
    root().querySelector(".progress").innerHTML = progress();
    fb.querySelector("#speak").addEventListener("click", () => NA.speak(title + " " + r.explanation));
    if (!("speechSynthesis" in window)) fb.querySelector("#speak").hidden = true;
    fb.querySelector("#next").addEventListener("click", () => { st.i++; show(); });
    fb.querySelector("#next").focus();
  }

  function end() {
    const s = st.last ? st.last.stats : { answered: 0, correct: 0, level_name: "Pesce rosso", errors_by_trick: {} };
    const focus = st.last && st.last.suggested_focus;
    const fa = st.falseAlarms;
    const notes = [];
    if (focus) notes.push(`Il trucco che ti frega di più: <b>${esc(name(focus))}</b>.`);
    if (fa) notes.push(`Hai scambiato ${fa} ${fa === 1 ? "messaggio vero per truffa" : "messaggi veri per truffe"}: ottimo istinto prudente, ma impara a riconoscere i domini ufficiali.`);
    if (!notes.length) notes.push("Nessun trucco ti ha fregato. Ottimo!");
    const errs = Object.entries(s.errors_by_trick || {}).filter(([, v]) => v > 0);
    root().innerHTML = `
      <h1>${esc(s.correct)} giuste su ${esc(s.answered)}</h1>
      <p class="lead">Il tuo livello: <b>${esc(s.level_name)}</b>.
        ${notes.join(" ")}</p>
      <div class="choices">
        ${focus ? `<button class="btn primary" id="focus">Allenati su: ${esc(name(focus))}</button>` : ""}
        <button class="btn" id="again">Altre ${N} domande</button>
      </div>
      ${errs.length ? `<p class="weak">Errori per trucco: ${errs.map(([k, v]) => `${esc(name(k))} <b>${v}</b>`).join(", ")}</p>` : ""}`;
    const f = document.getElementById("focus");
    if (f) f.addEventListener("click", () => load(focus));
    document.getElementById("again").addEventListener("click", () => load(null)); // adattivo: sceglie da solo
  }

  document.addEventListener("DOMContentLoaded", () => {
    load(new URLSearchParams(location.search).get("focus"));
    document.addEventListener("profilechange", () => { st.sid = null; st.falseAlarms = 0; load(null); });
  });
})();
