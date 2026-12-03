# Frontend (Marco) — sorgente React

Qui c'è il **sorgente**. I file pronti stanno in `../frontend/` e FastAPI li serve su `http://localhost:8000`.
**Chi non modifica il frontend non ha bisogno di Node**: la build è già nel repository.

## Modificare il frontend
```bat
cd "frontend (Marco)"
npm install
npm run dev      :: http://localhost:5173, le chiamate /api vanno al backend su :8000
npm run build    :: rigenera ../frontend — da fare prima di ogni commit
```

## Pagine (navigazione `#/...`, in alto su PC e in basso su telefono)
| Pagina | File | Cosa fa |
|---|---|---|
| Controlla `#/` | `src/pages/Check.jsx` | testo/link, foto dello schermo (OCR, anche Ctrl+V o trascinando), codice QR |
| Allenati `#/allenati` | `src/pages/Quiz.jsx` | vero o falso adattivo, livelli, "allenati sui tuoi errori" |
| Aziende `#/aziende` | `src/pages/Dashboard.jsx` | errori per trucco, solo contatori anonimi; "dati di esempio" per la demo |

## Piano B integrato
`src/lib/engine.js` e `src/lib/quizLocal.js` rispondono con lo stesso formato del server.
Se le API non rispondono, Controlla e Allenati continuano a funzionare nel browser (senza il modello ML)
e compare un avviso giallo. Aziende invece ha bisogno del server.

## Da sapere
- Il sito compilato va aperto tramite un server (FastAPI, o `npm run preview`), non con doppio clic sul file.
- La lettura delle foto (Tesseract.js) scarica i dati della lingua italiana da internet la prima volta.
- La fotocamera per il QR funziona solo su `https` o `localhost`.
