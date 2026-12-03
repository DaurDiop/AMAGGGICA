# Frontend (ruolo E)

HTML + CSS + JS, senza framework né build. Servito da FastAPI su `/`.

| File | Cosa fa |
|---|---|
| `index.html` + `js/check.js` | **Controlla**: testo/link, foto dello schermo (OCR Tesseract.js, anche con Ctrl+V o trascinando), codice QR (fotocamera o immagine) |
| `quiz.html` + `js/quiz.js` | **Allenati**: vero o falso, adattivo, livelli, "allenati sui tuoi errori" |
| `live.html` + `js/live.js` | **Quiz dal vivo**: presentatore, oppure giocatore con `?id=ABCD` |
| `dashboard.html` + `js/dashboard.js` | **Dashboard** anonima, barre in CSS |
| `demo-sosia.html` | finta Banca Esempio per provare l'estensione |
| `js/common.js` | profilo (senior/giovane/esperto), chiamate API, lettura ad alta voce |
| `js/engine.js` | **motore locale = Piano B + regole del Piano A**, stesso formato di `/api/analyze` |
| `js/quiz-local.js` | quiz locale, stesso formato di `/api/quiz` e `/api/quiz/answer` |

## Piano B integrato
Se il server non risponde (o la pagina è aperta come file), le pagine non si rompono:
analisi e quiz passano al motore locale nel browser e compare un avviso giallo.
Senza server manca solo il modello ML: il punteggio viene dalle sole regole.

## Provare senza backend
Aprire `index.html` con un doppio clic (prova `http://localhost:8000`, poi passa al motore locale).
Per puntare a un altro server: in console `localStorage.na_api = "http://192.168.1.20:8000"`.

## Librerie (facoltativo, per non dipendere dalla rete)
Copiare in `vendor/` `tesseract.min.js` e `jsQR.js`: vengono usati prima del CDN.
