// Quiz dal vivo. Senza ?id → schermo del presentatore. Con ?id=ABCD → vista giocatore (telefono).
// Polling ogni secondo, nessun websocket. Serve il server: i telefoni devono raggiungere il PC.
(function () {
  "use strict";
  const { esc } = NA;
  const $ = () => document.getElementById("live");
  const liveId = new URLSearchParams(location.search).get("id");
  const API = localStorage.getItem("na_api") || "";
  // fetch diretto: in diretta un errore isolato (voto fuori tempo, rete) non deve bloccare la pagina
  const post = (path, body, headers) => fetch(API + path, {
    method: "POST", headers: { "Content-Type": "application/json", ...headers }, body: JSON.stringify(body || {}),
  }).then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });

  const STAMP = { true: "Truffa", false: "Messaggio vero" };
  const isScam = q => (q && (q.is_scam ?? q.answer_is_scam));
  const board = lb => (lb || []).map(p => ({ name: p.nickname ?? p.name ?? "?", pts: p.score ?? p.points ?? 0 }));

  function sms(q) {
    return `<div class="sms"><span class="from">${esc(q.brand || "Messaggio")}</span>
      ${esc(q.sms_text || q.text || "")} <span class="link">${esc(q.url_safe || "")}</span></div>`;
  }

  function serverDown() {
    $().innerHTML = `<h1>Il quiz dal vivo ha bisogno del server</h1>
      <p class="lead">Avvia il backend con <code>uvicorn backend.app:app --host 0.0.0.0 --port 8000</code>
      e apri questa pagina da <code>http://localhost:8000/live.html</code>. I telefoni devono essere sulla stessa Wi-Fi del PC.</p>
      <button class="btn primary" onclick="location.reload()">Riprova</button>`;
  }

  // poll robusto: un errore di rete isolato non blocca il gioco
  function poll(fn) {
    let fails = 0;
    const warn = on => {
      const old = document.getElementById("net");
      if (!on && old) old.remove();
      if (on && !old) $().insertAdjacentHTML("afterbegin", `<p class="mode" id="net">Connessione instabile, riprovo…</p>`);
    };
    const tick = async () => {
      try {
        const who = me.id ? `?player_id=${encodeURIComponent(me.id)}` : "";
        const r = await fetch(API + `/api/live/${encodeURIComponent(liveId || state.id)}/state${who}`);
        if (r.status === 404) return sessionGone();
        if (!r.ok) throw 0;
        const s = await r.json();
        if (liveId && !s.you) { forget(); return joinForm("Scegli di nuovo un soprannome."); }
        fails = 0;
        warn(false);
        fn(s);
        if (s.phase === "end") return;
      } catch { if (++fails >= 5) warn(true); }
      setTimeout(tick, 1000);
    };
    tick();
  }

  // ================= PRESENTATORE =================
  const state = { id: null, token: null, qKey: null, busy: false };

  function sessionGone() {
    sessionStorage.removeItem("na_host");
    forget();
    $().innerHTML = `<h1>Questo quiz non c'è più</h1>
      <p class="lead">Il codice è sbagliato oppure il server è stato riavviato.</p>
      ${liveId ? "" : `<button class="btn primary big" onclick="location.reload()">Nuovo quiz</button>`}`;
  }

  function host(s) {
    state.id = s.live_id;
    state.token = s.host_token;
    const code = document.getElementById("code");
    code.hidden = false;
    code.textContent = "Codice " + s.live_id;
    lobby(s);
  }

  async function presenter() {
    // pagina ricaricata per sbaglio: il quiz continua
    try {
      const saved = JSON.parse(sessionStorage.getItem("na_host"));
      if (saved && saved.live_id) return host(saved);
    } catch { /* nessun quiz salvato */ }
    $().innerHTML = `<h1>Quiz dal vivo</h1>
      <p class="lead">Il pubblico gioca dal telefono: inquadra il QR, sceglie un soprannome e vota. Nessun dato personale.</p>
      <button class="btn primary big" id="start">Avvia Quiz dal Vivo</button>`;
    document.getElementById("start").addEventListener("click", async () => {
      let s;
      try { s = await post("/api/live/session"); } catch { NA.showNotice(true); return serverDown(); }
      sessionStorage.setItem("na_host", JSON.stringify(s));
      host(s);
    });
  }

  function lobby(s) {
    $().innerHTML = `<div class="lobby">
        ${s.qr_png_base64 ? `<img class="qr" alt="Codice QR per partecipare" src="data:image/png;base64,${esc(s.qr_png_base64)}">` : "<p>QR non disponibile: usa il link.</p>"}
        <div>
          <h1>Inquadra e gioca</h1>
          <p class="lead">Oppure apri <b class="join">${esc(s.join_url)}</b></p>
          <p class="players" id="players">In attesa dei giocatori…</p>
          <button class="btn primary big" id="next">Prossima fase: prima domanda</button>
          <p class="hint">Tasto spazio o freccia destra per andare avanti.</p>
        </div>
      </div>`;
    document.getElementById("next").addEventListener("click", next);
    poll(renderPresenter);
  }

  async function next() {
    if (state.busy) return; // un doppio clic non salta una fase
    state.busy = true;
    try { renderPresenter(await post(`/api/live/${encodeURIComponent(state.id)}/next`, {}, { "X-Host-Token": state.token })); }
    catch { /* il poll mostrerà lo stato */ }
    setTimeout(() => { state.busy = false; }, 600);
  }

  document.addEventListener("keydown", e => {
    if (!liveId && state.id && (e.key === " " || e.key === "ArrowRight") && !["INPUT", "BUTTON"].includes(e.target.tagName)) {
      e.preventDefault(); next();
    }
  });

  function leaderboard(lb, n) {
    const rows = board(lb).slice(0, n);
    return rows.length
      ? `<ol class="board">${rows.map(p => `<li><span>${esc(p.name)}</span><b>${esc(p.pts)}</b></li>`).join("")}</ol>`
      : `<p class="hint">Nessun punteggio ancora.</p>`;
  }

  function renderPresenter(s) {
    const q = s.question;
    if (!q && s.phase !== "end") {
      const el = document.getElementById("players");
      const n = (s.players_count ?? board(s.leaderboard).length);
      if (el) el.textContent = n ? `${n} giocatori collegati` : "In attesa dei giocatori…";
      return;
    }
    const key = (q && (q.id || q.sms_text)) + s.phase;
    if (key === state.qKey) {
      // aggiorna solo i numeri che cambiano, senza ridisegnare
      const t = document.getElementById("secs"), a = document.getElementById("count");
      if (t) t.textContent = Math.max(0, s.seconds_left ?? 0);
      if (a) a.textContent = s.answers_count ?? 0;
      const tot = document.getElementById("tot");
      if (tot) tot.textContent = s.players_count;
      return;
    }
    state.qKey = key;

    if (s.phase === "end") {
      $().innerHTML = `<h1>Classifica finale</h1>${leaderboard(s.leaderboard, 5)}
        <p class="lead">Grazie a tutti! Ora provate Non Abbocco sui vostri messaggi.</p>
        <button class="btn" onclick="location.reload()">Nuovo quiz</button>`;
      sessionStorage.removeItem("na_host");
      return;
    }
    if (s.phase === "reveal") {
      const scam = isScam(q);
      $().innerHTML = `<div class="stage" data-level="${scam ? "rosso" : "verde"}">
          ${sms(q)}
          ${scam === undefined ? "" : `<span class="stamp">${STAMP[scam]}</span>`}
          ${q.explanation ? `<p class="explain">${esc(q.explanation)}</p>` : ""}
        </div>
        <h2>Classifica</h2>${leaderboard(s.leaderboard, 5)}
        <button class="btn primary big" id="next">Prossima fase</button>`;
    } else {
      $().innerHTML = `<div class="stage">
          <p class="q-meta"><span><b id="secs">${esc(Math.max(0, s.seconds_left ?? 0))}</b> secondi</span>
            <span><b id="count">${esc(s.answers_count ?? 0)}</b> risposte su <span id="tot">${esc(s.players_count)}</span></span>
            <span>Domanda ${esc(q.index)} di ${esc(q.total)}</span></p>
          <h1>Truffa o messaggio vero?</h1>
          ${sms(q)}
        </div>
        <button class="btn big" id="next">Prossima fase: mostra la risposta</button>`;
    }
    document.getElementById("next").addEventListener("click", next);
  }

  // ================= GIOCATORE =================
  const me = { id: liveId && sessionStorage.getItem("na_live_" + liveId), qKey: null };
  function forget() {
    if (liveId) sessionStorage.removeItem("na_live_" + liveId);
    me.id = null;
    me.qKey = null;
  }

  function joinForm(msg) {
    $().innerHTML = `<h1>Truffa o messaggio vero?</h1>
      <p class="lead">Scegli un soprannome (non il tuo nome vero) e gioca.</p>
      <form id="join" class="join-form">
        <label for="nick">Soprannome</label>
        <input id="nick" maxlength="20" autocomplete="off" required placeholder="es. Volpe Rossa">
        <button class="btn primary big">Entra</button>
        ${msg ? `<p class="status">${esc(msg)}</p>` : ""}
      </form>`;
    document.getElementById("nick").focus();
    document.getElementById("join").addEventListener("submit", async e => {
      e.preventDefault();
      const nickname = document.getElementById("nick").value.trim().slice(0, 20);
      if (!nickname) return;
      try {
        const r = await post(`/api/live/${encodeURIComponent(liveId)}/join`, { nickname });
        me.id = r.player_id;
        sessionStorage.setItem("na_live_" + liveId, me.id);
        $().innerHTML = `<h1>Ci sei, ${esc(nickname)}!</h1><p class="lead">Guarda lo schermo: la prima domanda arriva tra poco.</p>`;
        poll(renderPlayer);
      } catch { joinForm("Non riesco a collegarmi. Controlla di essere sulla stessa Wi-Fi e riprova."); }
    });
  }

  function renderPlayer(s) {
    const q = s.question;
    if (s.phase === "end") {
      $().innerHTML = `<h1>Fine! Sei ${esc(s.you.rank)}° con ${esc(s.you.score)} punti</h1>${leaderboard(s.leaderboard, 10)}
        <p class="lead">Allenati ancora quando vuoi: <a href="quiz.html">quiz personale</a>.</p>`;
      return;
    }
    if (!q) {
      if (me.qKey !== "lobby") {
        me.qKey = "lobby";
        $().innerHTML = `<h1>Ci sei, ${esc(s.you.nickname)}!</h1><p class="lead">Guarda lo schermo: la prima domanda arriva tra poco.</p>`;
      }
      return;
    }
    const key = (q.id || q.sms_text) + s.phase;
    if (key === me.qKey) return;
    me.qKey = key;

    if (s.phase === "reveal") {
      const scam = isScam(q);
      const right = s.you.correct;
      $().innerHTML = `<div class="feedback ${right === false ? "ko" : "ok"}">
          <h2>${right === null ? (scam === undefined ? "Guarda lo schermo" : "Era: " + STAMP[scam]) : right ? "Giusto!" : "Sbagliato: era " + STAMP[scam].toLowerCase()}</h2>
          ${q.explanation ? `<p>${esc(q.explanation)}</p>` : ""}
          <p>Sei <b>${esc(s.you.rank)}°</b> con <b>${esc(s.you.score)}</b> punti.</p>
        </div>`;
      return;
    }
    if (s.you.answered) {
      $().innerHTML = `${sms(q)}<p class="status">Risposta già inviata. Guarda lo schermo!</p>`;
      return;
    }
    $().innerHTML = `${sms(q)}
      <div class="choices">
        <button class="btn scam big" data-a="1">TRUFFA</button>
        <button class="btn legit big" data-a="0">VERO</button>
      </div>`;
    $().querySelector(".choices").addEventListener("click", async e => {
      const b = e.target.closest("button");
      if (!b) return;
      $().querySelectorAll(".choices button").forEach(x => (x.disabled = true));
      b.classList.add("chosen");
      let note = "Risposta inviata. Guarda lo schermo!";
      try { await post(`/api/live/${encodeURIComponent(liveId)}/answer`, { player_id: me.id, answer_is_scam: b.dataset.a === "1" }); }
      catch {
        note = "Risposta non arrivata: tempo scaduto o rete assente. Riprova.";
        b.classList.remove("chosen");
        $().querySelectorAll(".choices button").forEach(x => (x.disabled = false));
      }
      const old = document.getElementById("sent");
      if (old) old.remove();
      if (me.qKey === key) $().insertAdjacentHTML("beforeend", `<p class="status" id="sent">${esc(note)}</p>`);
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (NA.isOffline()) return serverDown();
    if (!liveId) return presenter();
    document.body.classList.add("player");
    if (me.id) { $().innerHTML = `<p class="lead">Ricollegamento…</p>`; poll(renderPlayer); }
    else joinForm();
  });
})();
