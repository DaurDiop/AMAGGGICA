# Non Abbocco

Non Abbocco riconosce i **siti sosia**: finte Poste, finto INPS, finte banche, finti corrieri.
Incolli un messaggio o un link e vedi un semaforo, il motivo e cosa fare.

Progetto per l'hackathon **AI Sprint**, sfida Cybersicurezza (AMAGGGICA).

## Cosa contiene

| Parte | A cosa serve |
|---|---|
| **Controlla** | Analizza un testo, un link, una foto dello schermo o un codice QR |
| **Allenati** | Quiz "truffa o vero?" che insiste sui tuoi errori |
| **Quiz dal vivo** | Il pubblico gioca dal telefono |
| **Dashboard** | Mostra gli errori più comuni, con soli conteggi anonimi |
| **Estensione Chrome** | Avvisa sui siti sosia e blocca l'invio della password |
| **Bot Telegram** | Controlla i messaggi inoltrati e, se sono rossi, può avvisare un familiare |

## Come funziona

Un server FastAPI gira sul tuo PC. Usa **solo la CPU** e nessun database.

1. Trova i link nel testo. Li legge come testo e **non li apre mai**.
2. Applica le regole: lettere scambiate, caratteri simili, marchio usato nel dominio sbagliato.
3. Un modello di machine learning stima il rischio e mostra i motivi.
4. Regole e modello danno un punteggio: verde (0-29), giallo (30-59), rosso (60-100).

I link mostrati sono disattivati, per esempio `hxxps://esempio[.]com`.

### Privacy

Nel **sito** e nell'**estensione** l'analisi è 100% locale: con le impostazioni di base, messaggi e link
**non vengono inviati al cloud**.

Il **bot Telegram** è diverso: l'analisi avviene sempre sul tuo PC, ma i messaggi **passano dai server di Telegram**.

Sito, estensione e server usano Internet solo per scaricare:

- le liste pubbliche di siti pericolosi (si spengono con `FEEDS_REFRESH=off` nel file `.env`);
- il carattere tipografico delle pagine;
- le librerie per leggere foto e QR, quando servono.

Anche in questi casi messaggi, foto e link non vengono inviati. Senza rete l'analisi dei testi funziona lo stesso.

## Avvio rapido

Serve Python 3.

```bash
pip install -r requirements.txt
```

```bash
uvicorn backend.app:app --host 0.0.0.0 --port 8000 --no-access-log
```

Poi apri <http://localhost:8000>.

Su Windows conviene creare prima un ambiente virtuale:

```bat
py -m venv .venv
.venv\Scripts\activate
```

Per il quiz dal vivo apri <http://localhost:8000/live.html>. I telefoni devono usare la stessa Wi-Fi del PC.
Se il QR mostra un indirizzo sbagliato, copia `.env.example` in `.env` e scrivi l'IP giusto in `LIVE_HOST`.

## Estensione Chrome

1. Avvia il server.
2. Apri `chrome://extensions` e attiva la **modalità sviluppatore**.
3. Scegli **Carica estensione non pacchettizzata** e seleziona la cartella `extension`.
4. Apri <http://bancaesempio.it.localhost:8000/demo-sosia.html>.
5. Scrivi una password **finta** e premi **Accedi**: l'estensione blocca l'invio.

La Banca Esempio è inventata e la pagina non invia dati.

## Bot Telegram

1. Crea un bot con `@BotFather` su Telegram e copia il token.
2. Copia `.env.example` in `.env` e completa:

```
TELEGRAM_BOT_TOKEN=il-token-del-bot
TELEGRAM_FAMILY_CHAT_ID=
```

`TELEGRAM_FAMILY_CHAT_ID` è facoltativo: è la chat che riceve l'avviso. Il familiare deve prima scrivere `/start` al bot.

3. Con il server acceso, avvia il bot in un altro terminale:

```bash
python bot/telegram_bot.py
```

Su Windows: `py bot\telegram_bot.py`. Serve Internet. Non caricare mai il file `.env` su GitHub.

Il bot non legge le foto, ma solo il testo e le didascalie. Trova anche i link nascosti dietro parole come "clicca qui".

## Test e modello

```bash
pytest -v
```

Il modello è già incluso. Per addestrarlo di nuovo:

```bash
python -m backend.ml.train
```

L'addestramento salva il modello in `data/model.joblib` e ne scrive una copia in `extension/model.json`.
L'estensione per ora **non usa** questa copia: chiede l'analisi al server, oppure usa poche regole semplici se il server è spento.

Il modello indovina il **98,8%** degli esempi di test, che però sono in gran parte creati da noi.
Su 300 link di phishing veri ne riconosce circa il **66%**: un verde non è una garanzia.

## Strumenti AI utilizzati

| Strumento | Uso |
|---|---|
| **Claude Code** | Aiuto nello sviluppo: codice, test e documentazione |
| **scikit-learn** | Addestramento del classificatore spiegabile (regressione logistica) su dati sintetici e domini pubblici |
| **Tesseract.js** | Lettura del testo dalle foto, nel browser |
| **LLM esterno** | Facoltativo e **spento di default** (`LLM_MODE=off`). Se acceso, riceve solo profilo, livello di rischio, segnali e marchio: mai il messaggio o il link |

Nel progetto non ci sono dati personali reali.

## Squadra

Daour (motore, API, ML e integrazione), Matteo (esportazione del modello), Grant (allenamento), Dania (estensione e bot), Marco (frontend e pitch).
