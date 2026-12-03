import { useRef, useState } from "react";
import { api } from "../lib/api.js";
import { LocalEngine } from "../lib/engine.js";
import { PROFILE } from "../lib/profile.js";
import Result from "../components/Result.jsx";
import QrScanner from "../components/QrScanner.jsx";

// Esempi sintetici: nessun dato reale.
const EXAMPLES = [
  ["Pacco in giacenza", "Gentile cliente, il suo pacco è in giacenza. Conferma l'indirizzo entro 24 ore: https://poste-it.giacenza-pacchi.top/ritiro"],
  ["Rimborso INPS", "INPS: rimborso di 230€ in attesa, conferma i dati su inps-rimborsi.com/conferma"],
  ["Banca, lettera cambiata", "Il tuo conto è stato sospeso. Accedi subito per sbloccarlo: https://bancaesemplo.it/accesso"],
  ["Conto bloccato (solo testo)", "URGENTE: il tuo conto è bloccato. Rispondi con il codice OTP che hai ricevuto per sbloccarlo immediatamente."],
  ["Messaggio normale", "Ciao! Domani la riunione è alle 18 in sala workshop. Porta il portatile."],
  ["Sito ufficiale", "Il tuo documento è disponibile nell'area personale su https://www.inps.it"],
];

export default function Check() {
  const [text, setText] = useState("");
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [qr, setQr] = useState(false);
  const [drag, setDrag] = useState(false);
  const shot = useRef(null), out = useRef(null), area = useRef(null);

  async function analyze(value = text) {
    const t = value.trim();
    if (!t) { setStatus("Incolla prima un messaggio o un link."); area.current.focus(); return; }
    const body = { text: t, url: null, profile: PROFILE };
    setBusy(true); setStatus("Controllo in corso…");
    let r;
    try { r = await api("/api/analyze", { method: "POST", body }); }
    catch { r = LocalEngine.analyze(body); }
    setBusy(false); setStatus(""); setRes(r);
    requestAnimationFrame(() => out.current?.scrollIntoView({
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start",
    }));
  }

  async function ocr(file) {
    setStatus("Leggo il testo dalla foto… (la prima volta può richiedere qualche secondo)");
    try {
      const { default: Tesseract } = await import("tesseract.js");
      const { data } = await Tesseract.recognize(file, "ita");
      const t = data.text.replace(/\s+\n/g, "\n").trim();
      if (!t) throw new Error("vuoto");
      setText(t);
      analyze(t);
    } catch {
      setStatus("Non riesco a leggere il testo da questa foto. Prova a incollarlo a mano.");
    }
  }

  const imageFrom = list => [...list].find(i => i.type.startsWith("image/"));

  return (
    <>
      <h1>Ti è arrivato un messaggio strano?</h1>
      <p className="lead">Incolla qui l'SMS, l'email o il link. Ti diciamo se è una truffa e perché. Il link non viene mai aperto.</p>

      <form onSubmit={e => { e.preventDefault(); analyze(); }}>
        <div className={"input" + (drag ? " drop" : "")}
          onDragOver={e => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={e => { setDrag(false); const f = imageFrom(e.dataTransfer.files); if (f) { e.preventDefault(); ocr(f); } }}>
          <label htmlFor="msg" className="sr">Messaggio o link da controllare</label>
          <textarea id="msg" ref={area} value={text} placeholder="Incolla qui il messaggio o il link…"
            onChange={e => setText(e.target.value)}
            onKeyDown={e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) analyze(); }}
            onPaste={e => { const f = [...e.clipboardData.items].find(i => i.type.startsWith("image/")); if (f) { e.preventDefault(); ocr(f.getAsFile()); } }} />
          <div className="tools">
            <button type="button" className="btn" onClick={() => shot.current.click()}>Foto dello schermo</button>
            <button type="button" className="btn" onClick={() => setQr(true)}>Codice QR</button>
            <button type="submit" className="btn primary" disabled={busy}>Controlla</button>
          </div>
        </div>
        <input ref={shot} type="file" accept="image/*" hidden onChange={e => { if (e.target.files[0]) ocr(e.target.files[0]); e.target.value = ""; }} />
        <p className="status" aria-live="polite">{status}</p>
        <div className="examples" aria-label="Esempi da provare">
          {EXAMPLES.map(([label, t]) => (
            <button key={label} type="button" onClick={() => { setText(t); analyze(t); }}>{label}</button>
          ))}
        </div>
      </form>

      <section ref={out} aria-live="polite">{res && <Result res={res} />}</section>

      {qr && <QrScanner onClose={() => setQr(false)} onResult={v => { setQr(false); setText(v); analyze(v); }} />}
    </>
  );
}
