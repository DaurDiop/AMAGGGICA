"""Nipote digitale: bot Telegram che controlla i messaggi sospetti.
Usa l'API locale /api/analyze. Non visita mai i link: lavora solo sul testo.
Avvio (con il server acceso):  py bot\\telegram_bot.py
Token e chat del familiare vanno SOLO nel file .env (mai nel codice).
"""
import os

import httpx
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
FAMILY_CHAT_ID = os.getenv("TELEGRAM_FAMILY_CHAT_ID", "")
API = "http://localhost:8000/api/analyze"

SEMAFORO = {"verde": "🟢", "giallo": "🟡", "rosso": "🔴"}
TITOLO = {
    "verde": "Sembra tutto a posto",
    "giallo": "Attenzione, c'è qualcosa di strano",
    "rosso": "È molto probabile che sia una truffa",
}


def format_reply(data):
    """Trasforma la risposta dell'API in un messaggio semplice (profilo senior)."""
    level = data.get("overall", {}).get("level", "giallo")
    expl = data.get("explanation") or {}
    righe = [f"{SEMAFORO.get(level, '🟡')} {TITOLO.get(level, '')}"]
    if expl.get("text"):
        righe.append(expl["text"])
    todo = expl.get("what_to_do") or []
    if todo:
        righe.append("Cosa fare:")
        righe += [f"• {x}" for x in todo]
    return "\n".join(righe), level


def format_family_alert(data):
    """Avviso breve per il familiare. Il link è sempre disinnescato (hxxps://...)."""
    risultati = data.get("results") or []
    link = risultati[0].get("url_safe") if risultati else None
    testo = "🔴 Allarme: tuo familiare ha ricevuto un messaggio che sembra una truffa."
    if link:
        testo += f"\nLink (non cliccare): {link}"
    return testo


async def analizza(testo):
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(API, json={"text": testo, "url": None, "profile": "senior"})
        r.raise_for_status()
        return r.json()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Ciao! Sono il tuo nipote digitale. 👋\n"
        "Inoltrami un messaggio o un link che ti sembra strano, e ti dico se è una truffa.\n"
        "Non apro mai i link: guardo solo come sono scritti."
    )


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        data = await analizza(update.message.text)
    except Exception:
        await update.message.reply_text(
            "Non riesco a controllare in questo momento. Non cliccare sul link e chiedi a una persona di fiducia."
        )
        return
    messaggio, level = format_reply(data)
    await update.message.reply_text(messaggio)
    if level == "rosso" and FAMILY_CHAT_ID:
        try:
            await context.bot.send_message(chat_id=FAMILY_CHAT_ID, text=format_family_alert(data))
        except Exception:
            pass  # l'avviso al familiare è un extra: non deve bloccare la risposta


async def on_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Per ora non leggo le immagini. Incolla qui il testo del messaggio, per favore.")


def main():
    if not TOKEN:
        raise SystemExit("Manca TELEGRAM_BOT_TOKEN nel file .env")
    # Timeout lunghi: la rete dell'evento puo' essere lenta
    app = (
        Application.builder()
        .token(TOKEN)
        .connect_timeout(30)
        .read_timeout(30)
        .write_timeout(30)
        .pool_timeout(30)
        .get_updates_connect_timeout(30)
        .get_updates_read_timeout(30)
        .build()
    )
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    print("Bot attivo. Ctrl+C per fermare.")
    app.run_polling()


if __name__ == "__main__":
    main()
