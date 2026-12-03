import { useEffect, useRef, useState } from "react";

// Messaggi chiari per ogni caso: cosa è successo e come rimediare.
const MSG = {
  ask: "Per leggere il codice QR serve la fotocamera. Il browser ti chiederà il permesso: le immagini restano sul tuo dispositivo e non vengono salvate.",
  insecure: "Il browser permette la fotocamera solo su pagine sicure (https o localhost). Apri il sito da http://localhost:8000 su questo computer, oppure fotografa il QR e usa \"Usa un'immagine\".",
  denied: "Hai bloccato la fotocamera per questo sito. Per riattivarla tocca il lucchetto o l'icona a sinistra dell'indirizzo, consenti la fotocamera e ricarica la pagina. Oppure usa un'immagine del QR.",
  NotFoundError: "Non trovo nessuna fotocamera su questo dispositivo. Puoi usare un'immagine del codice QR.",
  NotReadableError: "La fotocamera è già usata da un'altra app (per esempio una videochiamata). Chiudila e riprova.",
  other: "Non riesco ad avviare la fotocamera. Puoi usare un'immagine del codice QR.",
  scanning: "Inquadra il codice QR. Il link verrà solo letto e controllato, mai aperto.",
  noqr: "Nessun codice QR trovato in questa immagine. Prova con una foto più nitida.",
};

export async function decodeQR(source, w, h) {
  if ("BarcodeDetector" in window) {
    try {
      const codes = await new window.BarcodeDetector({ formats: ["qr_code"] }).detect(source);
      return codes.length ? codes[0].rawValue : null;
    } catch { /* passa a jsQR */ }
  }
  const { default: jsQR } = await import("jsqr");
  const c = document.createElement("canvas");
  c.width = w; c.height = h;
  const ctx = c.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(source, 0, 0, w, h);
  const code = jsQR(ctx.getImageData(0, 0, w, h).data, w, h);
  return code ? code.data : null;
}

export default function QrScanner({ onResult, onClose }) {
  const dlg = useRef(null), video = useRef(null), file = useRef(null);
  const stream = useRef(null), alive = useRef(true);
  const [state, setState] = useState("ask");

  const stop = () => {
    alive.current = false;
    stream.current?.getTracks().forEach(t => t.stop());
    stream.current = null;
  };

  useEffect(() => {
    if (!dlg.current.open) dlg.current.showModal(); // React in sviluppo monta due volte
    (async () => {
      if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) return setState("insecure");
      let perm = "prompt";
      try { perm = (await navigator.permissions.query({ name: "camera" })).state; } catch { /* non supportato */ }
      if (perm === "granted") start();
      else setState(perm === "denied" ? "denied" : "ask");
    })();
    return stop;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function start() {
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
    } catch (e) {
      return setState(e.name === "NotAllowedError" || e.name === "SecurityError" ? "denied" : MSG[e.name] ? e.name : "other");
    }
    alive.current = true;
    setState("scanning");
    const v = video.current;
    v.srcObject = stream.current;
    await v.play();
    const loop = async () => {
      if (!alive.current) return;
      if (v.videoWidth) {
        try {
          const val = await decodeQR(v, v.videoWidth, v.videoHeight);
          if (val) { stop(); return onResult(val); }
        } catch { /* riprova */ }
      }
      setTimeout(loop, 250);
    };
    loop();
  }

  async function fromFile(f) {
    try {
      const img = await createImageBitmap(f);
      const val = await decodeQR(img, img.width, img.height);
      if (!val) return setState("noqr");
      stop();
      onResult(val);
    } catch { setState("noqr"); }
  }

  return (
    <dialog ref={dlg} className="qr-dialog" onClose={() => { stop(); onClose(); }}>
      <h2 className="qr-title">Inquadra il codice QR</h2>
      <p className="qr-msg">{MSG[state]}</p>
      <video ref={video} playsInline muted hidden={state !== "scanning"} />
      <input ref={file} type="file" accept="image/*" hidden onChange={e => e.target.files[0] && fromFile(e.target.files[0])} />
      <div className="row">
        <button type="button" className="btn ghost" onClick={() => file.current.click()}>Usa un'immagine</button>
        <button type="button" className="btn" onClick={() => dlg.current.close()}>Chiudi</button>
        {(state === "ask" || state === "NotReadableError") && (
          <button type="button" className="btn primary" autoFocus onClick={start}>{state === "ask" ? "Usa la fotocamera" : "Riprova"}</button>
        )}
      </div>
    </dialog>
  );
}
