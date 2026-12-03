import { useEffect, useState } from "react";
import { api } from "../lib/api.js";

const pct = x => `${Math.round((x || 0) * 100)}%`;

function Bars({ rows }) {
  return (
    <div className="stat-bars">
      {rows.map(r => (
        <div className="stat-bar" key={r.key}>
          <span className="stat-label">{r.label}</span>
          <div className="stat-track" role="img" aria-label={`${r.label}: ${pct(r.rate)} di errori su ${r.answered} risposte`}>
            <i style={{ width: pct(r.rate) }} />
          </div>
          <span className="stat-val"><b>{pct(r.rate)}</b> <small>su {r.answered}</small></span>
        </div>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const [demo, setDemo] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    setError(false);
    api("/api/dashboard/stats" + (demo ? "?demo=1" : ""))
      .then(setData)
      .catch(() => setError(true));
  }, [demo]);

  if (error) return (
    <>
      <h1>Allenamento in azienda</h1>
      <p className="lead">Le statistiche arrivano dal server, che ora non risponde. Avvialo e ricarica la pagina.</p>
    </>
  );
  if (!data) return <p className="status">Carico le statistiche…</p>;

  const empty = !data.total_answers;
  const worst = data.most_dangerous_trick;

  return (
    <>
      <h1>Allenamento in azienda</h1>
      <p className="lead">Come se la cavano i dipendenti nel quiz. Solo contatori anonimi: nessun nome, nessun identificativo.</p>
      <label className="toggle">
        <input type="checkbox" checked={demo} onChange={e => setDemo(e.target.checked)} /> Mostra dati di esempio
      </label>

      {empty ? (
        <div className="empty">
          <p>Nessuna risposta ancora. Fai qualche domanda in <a href="#/allenati">Allenati</a> e torna qui, oppure guarda i dati di esempio.</p>
        </div>
      ) : (
        <>
          {demo && <p className="mode">Dati sintetici di esempio, non reali.</p>}
          <div className="kpis">
            <p><b>{data.total_answers}</b> risposte</p>
            <p><b>{pct(data.error_rate)}</b> di errori</p>
          </div>
          {worst && (
            <p className="alarm">Il trucco più pericoloso è <b>{worst.label.toLowerCase()}</b>: inganna il {pct(worst.error_rate)} delle persone. Conviene partire da qui.</p>
          )}
          <h2>Errori per trucco</h2>
          <Bars rows={data.by_trick.filter(t => t.answered).map(t => ({ key: t.trick, label: t.label, rate: t.error_rate, answered: t.answered }))} />
        </>
      )}
    </>
  );
}
