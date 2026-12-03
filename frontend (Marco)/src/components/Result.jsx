import { canSpeak, speak } from "../lib/api.js";

const STAMP = { rosso: "Truffa", giallo: "Sospetto", verde: "Sembra a posto" };
const TEXT_LABELS = {
  urgency: "Ti mette fretta per non farti ragionare",
  threat: "Minaccia un problema con il conto o un account",
  data_request: "Chiede dati riservati",
  bait_keywords: "Usa parole-esca tipiche delle truffe",
  money_request: "Parla di pagamenti o soldi da inviare",
  authority: "Si presenta come un'autorità per spaventarti",
};

// Convenzione del backend: lettera in più → expected "", lettera mancante → char "".
function kindOf(d) {
  if (d.char === "") return "missing";
  if (d.expected === "") return "added";
  if (d.status === "same" || d.expected === undefined || d.expected === d.char) return "same";
  return "changed";
}

function Letters({ diff }) {
  return (
    <span className="letters">
      {diff.map((d, i) => {
        const k = kindOf(d);
        const title = { changed: `doveva essere “${d.expected}”`, added: "lettera in più", missing: "lettera mancante" }[k];
        return (
          <span key={i} className={k} title={title} data-exp={k === "changed" ? d.expected : undefined}>
            {k === "missing" ? d.expected : d.char}
          </span>
        );
      })}
    </span>
  );
}

function Proof({ r }) {
  const b = r.closest_brand;
  if (!b) return <p className="safe-url">Link (disattivato): {r.url_safe}</p>;
  const official = r.official || r.registered_domain === b.official_domain || (r.level === "verde" && b.similarity === 100);
  return (
    <div className="proof">
      {official ? (
        <div className="proof-row"><small>Sito ufficiale</small><span className="letters official">{b.official_domain}</span></div>
      ) : (
        <>
          <div className="proof-row"><small>Questo sito</small>
            {b.diff ? <Letters diff={b.diff} /> : <span className="letters">{r.registered_domain}</span>}</div>
          <div className="proof-row"><small>Sito vero di {b.name}</small><span className="letters official">{b.official_domain}</span></div>
        </>
      )}
      <p className="safe-url">Link completo (disattivato): {r.url_safe}</p>
    </div>
  );
}

function Ml({ r }) {
  if (!r?.ml) return null;
  const feats = r.ml.top_features || [];
  const max = Math.max(...feats.map(f => Math.abs(f.contribution)), 0.01);
  return (
    <div className="ml">
      <p>Il modello di intelligenza artificiale stima una probabilità di truffa del <b>{Math.round(r.ml.probability * 100)}%</b>. Ecco cosa ha pesato di più:</p>
      {feats.map((f, i) => (
        <div className="bar" key={i}>
          <span>{f.feature}</span>
          <div><i style={{ width: `${Math.round(100 * Math.abs(f.contribution) / max)}%` }} /></div>
        </div>
      ))}
    </div>
  );
}

export default function Result({ res }) {
  const lvl = res.overall.level;
  const worst = [...res.results].sort((a, b) => b.score - a.score)[0];
  const others = res.results.filter(r => r !== worst);
  const ex = res.explanation || { text: "", what_to_do: [] };
  const todo = ex.what_to_do || [];
  const speech = [STAMP[lvl], ex.text, ...(lvl === "verde" ? [] : ["Cosa fare:", ...todo])].join(". ");

  return (
    <article className="result" data-level={lvl}>
      <div className="verdict">
        <span className="stamp" key={res.request_id}>{STAMP[lvl] || lvl}</span>
        <span className="score">Rischio <b>{res.overall.score}</b>/100</span>
        <span className="light" aria-hidden="true"><i /><i /><i /></span>
      </div>
      <p className="explain">{ex.text}</p>
      {canSpeak() && <button type="button" className="btn speak" onClick={() => speak(speech)}>Leggi ad alta voce</button>}
      {worst && <Proof r={worst} />}
      {todo.length > 0 && (
        <div className="todo"><h2>Cosa fare</h2><ul>{todo.map((w, i) => <li key={i}>{w}</li>)}</ul></div>
      )}
      <details className="why">
        <summary>Perché lo diciamo</summary>
        {(worst?.signals?.length || res.text_signals?.length) ? (
          <ul className="signals">
            {(worst?.signals || []).map(s => (
              <li key={s.id}><span className="w">+{s.weight}</span>
                <span>{s.label} {s.detail && <span className="d">· {String(s.detail)}</span>}</span></li>
            ))}
            {(res.text_signals || []).map(t => (
              <li key={"t" + t.id}><span className="w">testo</span>
                <span>{t.label || TEXT_LABELS[t.id] || t.id} <span className="d">· “{[].concat(t.detail).join(", ")}”</span></span></li>
            ))}
          </ul>
        ) : <p>Nessun segnale di allarme trovato.</p>}
        <Ml r={worst} />
      </details>
      {others.length > 0 && (
        <p className="multi">Altri link nel messaggio: {others.map(r => `${r.url_safe} (${r.level})`).join(" · ")}</p>
      )}
    </article>
  );
}
