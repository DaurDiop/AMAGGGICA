# Non Abbocco — Specifica di progetto (v2)

Hackathon **AI Sprint** · sfida **Cybersicurezza** · Beautiful Minds, MAXXI Roma · 3 dicembre 2026
Sprint 10:15–12:45 · pitch di 3 minuti con demo dal vivo · squadra di 5 sviluppatori

Riferimento unico per la squadra e per Claude Code.
**Regola d'oro: il contratto API (sezione 5) non si cambia senza dirlo a tutti.**

---

## 1. Idea in una frase

Una piattaforma che smaschera i **siti sosia** (finte Poste, INPS, banche, corrieri…) **senza cloud
e senza inviare dati a nessuno**: un motore leggero (regole + un piccolo modello di machine learning
che gira su qualsiasi PC, anche senza GPU) usato in tanti punti diversi:

- **Controlla**: incolli un link o un SMS, carichi uno screenshot o inquadri un QR → semaforo e spiegazione.
- **Allenati**: quiz "vero o falso" adattivo che insiste sui trucchi in cui sbagli.
- **Scudo nel browser**: estensione Chrome che avvisa sui siti sosia e blocca la password sul dominio sbagliato.
- **Nipote digitale**: bot Telegram a cui inoltrare i messaggi sospetti.
- **Quiz dal vivo**: il pubblico gioca dal telefono durante il pitch.
- **Dashboard aziende**: statistiche anonime dei dipendenti per un allenamento mirato.

Tema: il **divario generazionale** nella cultura digitale → profili *senior*, *giovane*, *esperto*.

**Frase chiave del pitch**: "Funziona su un PC normale, senza GPU e senza cloud. I tuoi messaggi non escono mai dal tuo dispositivo."

## 2. Vincoli del regolamento (sempre)

- **Niente dati personali reali**: solo dati sintetici, aperti o pubblici.
- Strumenti AI ammessi **se dichiarati** → sezione 15 e README.
- Il prototipo si realizza durante lo sprint.
- I link non sono **mai cliccabili**: mostrarli disinnescati (`hxxps://poste-verifica[.]com`).
- Il codice **non visita mai** gli URL analizzati: si lavora solo sulla stringa dell'indirizzo.
- La sfida chiede un prototipo **basato sull'IA** e il 20% del voto è "innovazione e uso dell'AI":
  per questo c'è il modello ML leggero (sezione 6). L'LLM è solo un extra facoltativo.

## 3. Vincoli tecnici

- **Solo CPU**, PC normali. Niente modelli pesanti in locale, niente GPU.
- Tutto deve partire con `pip install` + un comando. Niente database: file JSON e memoria.
- Il backend è **una sola applicazione FastAPI** su `http://localhost:8000`, che serve anche il frontend.
- Sistema operativo principale: **Windows** (comandi nella sezione 12).

## 4. Budget di 50 $ per Claude Code (5 sviluppatori)

I 50 $ servono a **scrivere il codice** con Claude Code. Il prodotto finito non li consuma.

- Indicativamente **8 $ a testa**, 10 $ di riserva per l'integrazione finale.
- Controllare la spesa con `/cost`. Chi arriva a 6 $ avvisa la squadra.
- Una sessione per modulo; `/clear` quando si cambia compito, `/compact` se la conversazione è lunga.
- Dare a Claude solo la sezione della SPEC che serve, non far leggere tutta la repository.
- Per compiti semplici usare un modello più economico (`/model`).
- **Mai far generare a Claude file di dati lunghi** (liste, dataset, centinaia di esempi):
  fargli scrivere uno **script** che li genera.
- Niente cicli "prova e riprova" senza fine: se dopo 3 tentativi non funziona, fermarsi e semplificare.

## 5. Contratto API (FastAPI, prefisso `/api`)

CORS aperto (servono frontend, estensione e bot).

### `POST /api/analyze`
Richiesta:
```json
{ "text": "Gentile cliente, il suo pacco è in giacenza: https://poste-it.giacenza-pacchi.top/ritiro",
  "url": null,
  "profile": "senior" }
```
- `text` oppure `url` (almeno uno). Dal testo si estraggono tutti gli URL (anche senza `http`, es. `poste-verifica.com/x`).
- `profile`: `"senior" | "giovane" | "esperto"`.

Risposta:
```json
{
  "request_id": "a1b2c3",
  "overall": { "score": 87, "level": "rosso" },
  "results": [
    {
      "url": "https://poste-it.giacenza-pacchi.top/ritiro",
      "url_safe": "hxxps://poste-it.giacenza-pacchi[.]top/ritiro",
      "registered_domain": "giacenza-pacchi.top",
      "score": 87,
      "level": "rosso",
      "rules_score": 80,
      "ml": {
        "probability": 0.93,
        "top_features": [
          { "feature": "tld=.top", "contribution": 0.81 },
          { "feature": "contiene 'poste' fuori dal dominio ufficiale", "contribution": 0.64 }
        ]
      },
      "tricks": ["brand_in_subdomain", "suspicious_tld"],
      "signals": [
        { "id": "brand_in_subdomain", "label": "Il nome 'poste' compare, ma il sito appartiene a un altro dominio", "weight": 35, "detail": "poste-it" },
        { "id": "suspicious_tld", "label": "Finale del dominio spesso usata nelle truffe", "weight": 15, "detail": ".top" }
      ],
      "closest_brand": {
        "name": "Poste Italiane",
        "official_domain": "poste.it",
        "similarity": 71,
        "diff": [ { "char": "p", "status": "same" }, { "char": "0", "status": "changed", "expected": "o" } ]
      }
    }
  ],
  "text_signals": [ { "id": "bait_keywords", "detail": ["giacenza"] }, { "id": "urgency", "detail": ["entro 24 ore"] } ],
  "explanation": { "text": "È una truffa…", "source": "template", "what_to_do": ["Non cliccare", "Apri l'app ufficiale di Poste"] }
}
```
- `score` = combinazione di regole e ML (sezione 7). `level`: `verde` 0–29, `giallo` 30–59, `rosso` 60–100.
- `overall` = il risultato peggiore. Se non ci sono URL, si valuta solo il testo.
- `explanation.source`: `"template"` (default) oppure `"llm"` (solo se attivo, sezione 9).
- `diff` serve per colorare le lettere diverse.

### `GET /api/quiz?profile=senior&n=10&focus=typo&session_id=...`
```json
{ "session_id": "q-123",
  "items": [
    { "id": "it-7", "sms_text": "INPS: rimborso di 230€ in attesa, conferma i dati su",
      "url_safe": "hxxps://inps-rimborsi[.]com/conferma", "brand": "INPS", "trick": "brand_with_extra_words" }
  ] }
```
- `focus` facoltativo. Se manca e c'è `session_id`, il quiz sceglie da solo (adattivo, sezione 8).
- **La risposta giusta non viene mai inviata al client prima della risposta.**

### `POST /api/quiz/answer`
```json
{ "session_id": "q-123", "item_id": "it-7", "answer_is_scam": true }
```
Risposta:
```json
{ "correct": true, "is_scam": true, "trick": "brand_with_extra_words",
  "explanation": "Il sito ufficiale dell'INPS è inps.it. Qui il nome è usato dentro un altro dominio.",
  "stats": { "answered": 5, "correct": 4, "errors_by_trick": { "typo": 1 }, "level_name": "Occhio di falco" },
  "suggested_focus": "typo" }
```

### Quiz dal vivo (pubblico)
- `POST /api/live/session` → `{ "live_id": "ABCD", "join_url": "http://<ip-pc>:8000/live.html?id=ABCD", "qr_png_base64": "..." }`
- `POST /api/live/{live_id}/join` `{ "nickname": "..." }` → `{ "player_id": "..." }`
- `GET /api/live/{live_id}/state` → `{ "question": {...}, "seconds_left": 12, "answers_count": 23, "leaderboard": [...], "phase": "question|reveal|end" }`
- `POST /api/live/{live_id}/answer` `{ "player_id": "...", "answer_is_scam": true }`
- `POST /api/live/{live_id}/next` (solo presentatore)

Polling ogni secondo (niente websocket: più semplice). Stato in memoria. Nickname liberi, nessun dato personale.
`join_url` usa l'IP del PC nella rete locale, così i telefoni sulla stessa Wi-Fi possono collegarsi.

### Dashboard aziende
- `GET /api/dashboard/stats` → risposte aggregate per trucco e per profilo, tasso di errore, trucco più pericoloso.
  Dati **anonimi** (solo contatori, nessun identificativo).

### Altro
- `GET /api/brands` → marchi e domini ufficiali
- `GET /api/model/info` → `{ "trained_on": 4200, "accuracy": 0.97, "features": 38, "trained_at": "..." }`
- `GET /api/health` → `{ "ok": true }`

## 6. Il modello di machine learning (leggero, solo CPU)

**Obiettivo**: dato un URL (solo la stringa), stimare la probabilità che sia phishing, e dire **perché**.

- Libreria: **scikit-learn**. Addestramento in pochi secondi su CPU, previsione in millisecondi.
- Modello: **regressione logistica** su
  1. n-grammi di caratteri del dominio (TF-IDF, n da 3 a 5)
  2. caratteristiche numeriche: lunghezza, numero di trattini, cifre, sottodomini, TLD sospetto,
     presenza di un marchio fuori dal dominio ufficiale, entropia dei caratteri, punycode, IP.
- Scelta voluta: un modello **spiegabile**. I contributi delle caratteristiche (coefficiente × valore)
  diventano `ml.top_features` → l'utente vede perché il modello ha deciso così. È "uso responsabile dell'IA".
- **Dati di addestramento** (script `backend/ml/build_dataset.py`, nessun dato personale):
  - *positivi (truffa)*: domini sosia generati dal generatore della sezione 8 + feed pubblici
    (URLhaus, OpenPhish) se raggiungibili;
  - *negativi (legittimi)*: domini ufficiali dei marchi + una lista pubblica di siti popolari
    (es. Tranco top 1000) + domini legittimi generici scritti nello script.
  - Se non c'è internet il dataset si costruisce solo con dati generati: deve funzionare comunque.
- Divisione train/test 80/20, stampare accuratezza e matrice di confusione. Salvare in `data/model.joblib`
  e le metriche in `data/model_info.json`.
- Il modello addestrato è **incluso nella repository**, così chi clona non deve riaddestrare.
- Extra: esportare i coefficienti in `extension/model.json` per un controllo offline anche nell'estensione.

## 7. Regole e punteggio

| id | Descrizione | Peso |
|---|---|---|
| `typo` | lettere scambiate, mancanti o doppie (`posteitalaine`) | 30 |
| `homoglyph` | caratteri simili: `0/o`, `1/l`, `rn/m`, `vv/w`, caratteri cirillici | 35 |
| `punycode` | dominio con `xn--` | 35 |
| `brand_in_subdomain` | marchio nel sottodominio di un altro dominio (`poste.it.verifica.com`) | 35 |
| `brand_with_extra_words` | marchio + parole su dominio non ufficiale (`inps-rimborsi.com`) | 30 |
| `suspicious_tld` | `.top .xyz .click .shop .online .live .icu .buzz .cfd .sbs .info` | 15 |
| `many_hyphens` | 2 o più trattini nel dominio | 10 |
| `ip_address` | indirizzo IP al posto del nome | 30 |
| `url_shortener` | bit.ly, tinyurl, cutt.ly, ecc.: destinazione nascosta | 15 |
| `public_feed_match` | presente nelle liste pubbliche (URLhaus, OpenPhish) | 50 |
| `official_domain` | dominio ufficiale di un marchio noto | **punteggio finale massimo 10** |

Segnali del testo (`text_signals`, +5 ciascuno, massimo +20 sul totale):
- `bait_keywords`: sblocca, verifica, conferma, aggiorna, sospeso, bloccato, giacenza, pacco, rimborso, multa,
  sanzione, scadenza, premio, vincita, accredito, codice, password, clicca
- `urgency`: urgente, entro 24 ore, immediatamente, ultimo avviso, oggi stesso
- `money_request`: bonifico, ricarica, pagamento, IBAN, carta
- `authority`: Carabinieri, Polizia, Agenzia delle Entrate, tribunale

**Punteggio finale** = `0.6 × regole + 0.4 × (probabilità ML × 100)` + segnali del testo, massimo 100.
Se il dominio è ufficiale, massimo 10.

Normalizzazione: minuscolo, togliere `www.`, decodificare punycode prima del confronto.
`tldextract` in modalità offline: `tldextract.TLDExtract(suffix_list_urls=())`.

## 8. Allenamento

- **Generatore di sosia** (`backend/training/generator.py`), dato un marchio produce:
  typo, homoglyph, marchio nel sottodominio, marchio + parole (`-verifica`, `-rimborsi`, `-assistenza`),
  TLD diverso, trattini. Ogni dominio generato è etichettato con il suo trucco.
- **Testi SMS da template in codice** (niente LLM): almeno 20 modelli con segnaposto
  (`{marchio}`, `{importo}`, `{codice_spedizione}`, `{scadenza}`), divisi per scenario:
  pacco, rimborso, multa, conto bloccato, finto familiare, offerta di lavoro, investimento, annuncio.
  Profilo *senior*: più scenari pacco/banca/familiare. Profilo *giovane*: lavoro, annunci, crypto, abbonamenti.
- Ogni quiz contiene circa **40% di messaggi veri** (dominio ufficiale) per non rendere tutto "truffa".
- **Adattivo**: probabilità di scegliere un trucco proporzionale a `(errori + 1) / (risposte + 2)`.
- Livelli di bravura (nomi simpatici): "Pesce rosso" → "Occhio di falco" → "Squalo della sicurezza".
- **Spiegazioni da template** per ogni trucco e profilo (sezione 9).

## 9. Spiegazioni

**Default: template in codice** (`backend/core/explain.py`), uno per trucco e per profilo. Esempio `typo`:
- senior: "Attenzione: è una truffa. L'indirizzo sembra {marchio}, ma ha una lettera sbagliata: {dominio}. Non cliccare."
- giovane: "Fake. Guarda bene: {dominio} non è {ufficiale}, c'è una lettera cambiata."
- esperto: "Typosquatting su {ufficiale} (similarità {sim}%). Dominio registrato: {dominio}."

Sempre con `what_to_do`: non cliccare, aprire l'app o il sito ufficiale scrivendo l'indirizzo a mano,
chiamare il numero ufficiale, in caso di dubbio chiedere a qualcuno di fiducia.

**LLM facoltativo** (`backend/core/llm.py`): `LLM_MODE=off` (default) | `live`.
Con `live` e una chiave personale in `.env`, la spiegazione la scrive l'LLM partendo **solo** dai segnali,
con cache su disco e fallback al template se qualcosa va storto. Non è necessario per la demo.

## 10. Client

### Frontend web (`frontend/`, HTML + CSS + JavaScript, senza framework né build)
Servito da FastAPI su `/`. Pagine:
- `index.html` — **Controlla**: casella di testo, caricamento screenshot, pulsante "Inquadra QR".
  - Screenshot → testo con **Tesseract.js** nel browser (lingua `ita`), poi `/api/analyze`.
  - QR → **jsQR** con la fotocamera o da immagine. Il link si analizza, non si apre.
  - Risultato: semaforo grande, dominio con lettere sbagliate in rosso (da `diff`),
    spiegazione, cosa fare, barre di `ml.top_features`.
- `quiz.html` — **Allenati**: una domanda alla volta, vero/falso, spiegazione, livello.
- `live.html` — schermo del presentatore (QR, domanda, classifica) e vista giocatore dal telefono.
- `dashboard.html` — grafici aggregati (Chart.js da CDN, o barre in CSS se non c'è rete).
- Selettore profilo in alto. Profilo **senior**: testo grande, alto contrasto, pulsante "Leggi ad alta voce"
  con la sintesi vocale del browser (`speechSynthesis`, niente costi né server).
- Le librerie JS si copiano in `frontend/vendor/` se possibile, per non dipendere dalla rete del MAXXI.

### Estensione Chrome (`extension/`, Manifest V3)
- Su ogni pagina controlla il dominio con `/api/analyze`; se il server non risponde, usa le regole
  essenziali in JavaScript (marchi e domini ufficiali da `brands.json`).
- Rosso → banner a tutta larghezza in cima alla pagina: "Questo sito imita {marchio}. Il sito vero è {ufficiale}."
- **Scudo password**: se l'utente scrive in un campo password su un dominio sosia, blocca l'invio del modulo
  e mostra l'avviso.
- Icona con badge verde/giallo/rosso.
- Per la demo: pagina locale di test `frontend/demo-sosia.html` di una **banca inventata**
  ("Banca Esempio"), aperta su un host locale che imita `bancaesempio.it`. Nessun marchio reale.

### Bot Telegram (`bot/telegram_bot.py`)
- Riceve testo inoltrato o foto. Testo → `/api/analyze`. Foto: risponde "Incolla il testo" oppure, se c'è
  tempo, OCR con `pytesseract` (richiede Tesseract installato: facoltativo).
- Risposta: semaforo con emoji, spiegazione profilo senior, cosa fare.
- Se rosso, invia un avviso a un "familiare" configurato in `.env` (`TELEGRAM_FAMILY_CHAT_ID`, account di test).

## 11. Struttura e assegnazione

Ognuno lavora **solo nella propria cartella**.

```
backend/
  app.py                    # FastAPI, monta router e frontend statico   → A
  core/
    analyzer.py             # analyze_url, analyze_text, punteggio        → A
    signals.py              # una regola = una funzione                   → A
    brands.py               # brands.json, closest_brand, diff            → A
    homoglyphs.py           # mappa caratteri simili                      → A
    feeds.py                # URLhaus/OpenPhish con cache locale          → A
    explain.py              # template spiegazioni                         → B
    llm.py                  # facoltativo, LLM_MODE=off di default         → B
  ml/
    features.py             # estrazione caratteristiche                  → B
    build_dataset.py        # costruisce il dataset                        → B
    train.py                # addestra, valuta, salva                      → B
    predict.py              # predict(url) → probabilità + top_features    → B
  training/
    generator.py            # domini sosia (usato anche da B per il dataset) → C
    sms_templates.py        # template SMS per scenario e profilo         → C
    quiz.py                 # sessioni, adattivo, statistiche             → C
    live.py                 # quiz dal vivo                               → C
    dashboard.py            # statistiche aggregate                       → C
extension/                  # estensione Chrome                           → D
bot/telegram_bot.py         # bot                                         → D
frontend/                   # pagine web                                  → E
data/
  brands.json
  model.joblib, model_info.json
  demo_examples.json        # 10 esempi sintetici per la demo
  mock_analyze_response.json
tests/
.env.example
requirements.txt
README.md
```

**Squadra** (assegnazione provvisoria: scambiatevi i ruoli in base a chi è più forte in cosa):

| Ruolo | Chi | Profilo ideale |
|---|---|---|
| **A** Motore + API + merge su `main` | **Daour** (proprietario della repo) | il più forte in Python e git |
| **B** ML + spiegazioni | **Matteo** | Python, qualche base di machine learning |
| **C** Allenamento + quiz dal vivo | **Grant** | Python, logica |
| **D** Estensione Chrome + bot Telegram | **Dania** | JavaScript |
| **E** Frontend + pitch + controllo dei tempi | **Marco** (capitano) | HTML/JS, chi parla meglio in pubblico |

Il **capitano** dice "stop" alle 12:25 e decide cosa entra nella demo. **Daour** è l'unico che fa merge su `main`.

| Persona | Modulo | Entro 11:15 (livello 1) | Poi |
|---|---|---|---|
| **A** | Motore + API | `/api/analyze` solo regole; `mock_analyze_response.json` entro 10:30 | `diff`, feed pubblici, integrazione ML, `/api/brands` |
| **B** | ML + spiegazioni | template spiegazioni; `features.py` e `train.py` con dataset generato | `predict` integrato, `top_features`, `/api/model/info`, LLM facoltativo |
| **C** | Allenamento | `generator.py` (serve anche a B!) + `/api/quiz` e `/api/quiz/answer` | adattivo, livelli, quiz dal vivo, dashboard |
| **D** | Estensione + bot | estensione che mostra il banner usando `/api/analyze` | scudo password, pagina di test, bot Telegram |
| **E** | Frontend + pitch | `index.html` e `quiz.html` sul file mock | screenshot, QR, profilo senior, `live.html`, `dashboard.html`, slide |

**Dipendenze da rispettare**: C consegna `generator.py` per primo (entro 10:50) perché B ne ha bisogno
per il dataset. A consegna il file mock entro 10:30 perché D ed E partono da lì.

## 12. Avvio (Windows)

```bat
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
py -m backend.ml.train
uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000
```
`--host 0.0.0.0` serve al quiz dal vivo (i telefoni si collegano all'IP del PC).
Se Windows chiede il permesso del firewall per Python, accettare sulle reti private.

`requirements.txt`:
```
fastapi
uvicorn[standard]
python-multipart
tldextract
rapidfuzz
scikit-learn
joblib
httpx
python-dotenv
qrcode[pil]
python-telegram-bot
```

`.env.example`:
```
LLM_MODE=off
LLM_PROVIDER=
LLM_API_KEY=
LLM_MODEL=
TELEGRAM_BOT_TOKEN=
TELEGRAM_FAMILY_CHAT_ID=
```

## 13. Livelli di consegna

Ogni livello funziona da solo. A fine livello: merge su `main` e tag git (`livello-1`, ...).

- **Livello 1 — base (11:15)**: Controlla con regole, quiz con template, frontend minimo, banner dell'estensione.
- **Livello 2 — IA e cura (12:00)**: modello ML integrato con spiegazione delle caratteristiche, lettere colorate,
  profili, screenshot e QR, quiz adattivo, scudo password.
- **Livello 3 — canali (12:15)**: bot Telegram con avviso al familiare, quiz dal vivo.
- **Livello 4 — extra**: dashboard aziende, feed pubblici, modello offline nell'estensione, LLM facoltativo.

## 14. Git e tempi

- `main` sempre **dimostrabile**. Un branch a testa: `a-motore` (Daour), `b-ml` (Matteo), `c-quiz` (Grant),
  `d-client` (Dania), `e-frontend` (Marco).
- Merge su `main` alle **11:15**, **12:00**, **12:25**.
- **12:25 stop funzioni**: solo correzioni e prove della demo.
- **12:45 consegna**, 13:00 pitch.

## 15. Demo e pitch (3 minuti)

1. **30 s — problema**: le truffe colpiscono tutte le età con trucchi diversi; i siti sosia ingannano anche gli esperti.
2. **45 s — quiz dal vivo**: QR sullo schermo, il pubblico vota dal telefono, classifica.
3. **60 s — Controlla**: screenshot di un SMS finto → semaforo rosso, lettere sbagliate colorate,
   spiegazione letta ad alta voce in modalità senior; poi l'estensione blocca la password sulla "Banca Esempio" sosia.
4. **45 s — come funziona e impatto**: modello ML spiegabile, gira su un PC senza GPU, nessun dato esce dal dispositivo;
   stesso motore in browser, Telegram e aziende.

Tenere pronti: `data/demo_examples.json`, screenshot finti, un piano B registrato (video della demo) se la rete non va.

## 16. Strumenti AI usati (da dichiarare)

- Claude Code per scrivere il codice.
- scikit-learn per il modello di classificazione dei domini (addestrato da noi su dati generati e pubblici).
- Tesseract.js per leggere il testo dagli screenshot (nel browser).
- LLM esterno solo se attivato (`LLM_MODE=live`), per le spiegazioni.
