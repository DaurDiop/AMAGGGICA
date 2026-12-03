import { useEffect, useRef, useState } from "react";
import { api, canSpeak, speak } from "../lib/api.js";
import { LocalQuiz } from "../lib/quizLocal.js";
import { PROFILE } from "../lib/profile.js";

const N = 10;
const TRICK_NAMES = {
  ...LocalQuiz.TRICK_NAMES,
  many_hyphens: "troppi trattini",
  official_domain: "messaggi veri",
};
const name = t => TRICK_NAMES[t] || t;

export default function Quiz() {
  const [q, setQ] = useState({ sid: null, items: [], i: 0 });
  const [last, setLast] = useState(null);       // ultima risposta del server
  const [shown, setShown] = useState(null);     // esito della domanda corrente
  const [loading, setLoading] = useState(true);
  const local = useRef(false);
  const nextBtn = useRef(null);

  async function load(focus, sid) {
    setLoading(true); setShown(null);
    const p = { profile: PROFILE, n: N, focus, session_id: sid };
    let res;
    if (!local.current) {
      try {
        const qs = new URLSearchParams({ profile: PROFILE, n: N });
        if (focus) qs.set("focus", focus);
        if (sid) qs.set("session_id", sid);
        res = await api("/api/quiz?" + qs);
      } catch { local.current = true; }
    }
    if (local.current) res = LocalQuiz.quiz(p);
    setQ({ sid: res.session_id, items: res.items, i: 0 });
    setLoading(false);
  }

  useEffect(() => { load(null, null); /* eslint-disable-next-line */ }, []);
  useEffect(() => { if (shown) nextBtn.current?.focus(); }, [shown]);

  async function answer(isScam) {
    const it = q.items[q.i];
    const body = { session_id: q.sid, item_id: it.id, answer_is_scam: isScam };
    let r;
    if (!local.current) {
      try { r = await api("/api/quiz/answer", { method: "POST", body }); }
      catch { local.current = true; }
    }
    if (!r) r = LocalQuiz.answer({ ...body, item: it });
    setLast(r); setShown(r);
  }

  if (loading) return <p className="status">Preparo le domande…</p>;

  const s = last?.stats;
  const it = q.items[q.i];

  if (!it) {
    const focus = last?.suggested_focus;
    const errs = Object.entries(s?.errors_by_trick || {}).filter(([, v]) => v > 0);
    return (
      <>
        <h1>{s?.correct ?? 0} giuste su {s?.answered ?? 0}</h1>
        <p className="lead">Il tuo livello: <b>{s?.level_name || "Pesce rosso"}</b>.{" "}
          {focus ? <>Il trucco che ti frega di più: <b>{name(focus)}</b>.</> : "Nessun trucco ti ha fregato. Ottimo!"}</p>
        <div className="choices">
          {focus && <button className="btn primary" onClick={() => load(focus, q.sid)}>Allenati su: {name(focus)}</button>}
          <button className="btn" onClick={() => load(null, q.sid)}>Altre {N} domande</button>
        </div>
        {errs.length > 0 && <p className="weak">Errori per trucco: {errs.map(([k, v]) => `${name(k)} ${v}`).join(", ")}</p>}
      </>
    );
  }

  const title = shown && (shown.correct
    ? (shown.is_scam ? "Giusto, è una truffa!" : "Giusto, è un messaggio vero.")
    : (shown.is_scam ? "Attenzione: era una truffa." : "No, questo era un messaggio vero."));

  return (
    <>
      <div className="q-head">
        <h1>Truffa o messaggio vero?</h1>
        <span className="progress">Domanda {q.i + 1} di {q.items.length}
          {s && <> · {s.correct} giuste su {s.answered} · <span className="rank">{s.level_name}</span></>}</span>
      </div>
      <p className="lead">Leggi con calma, guarda bene l'indirizzo e scegli.</p>
      <div className="sms">
        <span className="from">{it.brand || "Messaggio"}</span>
        {it.sms_text} <span className="link">{it.url_safe}</span>
      </div>
      <div className="choices">
        <button className="btn scam" disabled={!!shown} onClick={() => answer(true)}>È una truffa</button>
        <button className="btn legit" disabled={!!shown} onClick={() => answer(false)}>È un messaggio vero</button>
      </div>
      {shown && (
        <div className={"feedback " + (shown.correct ? "ok" : "ko")} aria-live="polite">
          <h2>{title}</h2>
          <p>{shown.explanation}</p>
          {shown.is_scam && <p className="d">Trucco: <b>{name(shown.trick)}</b></p>}
          <div className="choices">
            {canSpeak() && <button className="btn" onClick={() => speak(title + " " + shown.explanation)}>Leggi ad alta voce</button>}
            <button ref={nextBtn} className="btn primary" onClick={() => { setShown(null); setQ({ ...q, i: q.i + 1 }); }}>
              {q.i + 1 < q.items.length ? "Prossima domanda" : "Vedi il risultato"}
            </button>
          </div>
        </div>
      )}
    </>
  );
}
