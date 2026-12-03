"""Nipote digitale: bot Telegram che controlla i messaggi sospetti.
Usa l'API locale /api/analyze. Non visita mai i link: lavora solo sul testo.
Avvio (con il server acceso):  py bot\\telegram_bot.py
Token e chat del familiare vanno SOLO nel file .env (mai nel codice).
"""
import os
import re

import httpx
from dotenv import load_dotenv
from telegram import LinkPreviewOptions, Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
FAMILY_CHAT_ID = os.getenv("TELEGRAM_FAMILY_CHAT_ID", "")
API = "http://localhost:8000/api/analyze"

NO_PREVIEW = LinkPreviewOptions(is_disabled=True)

SEMAFORO = {"verde": "🟢", "giallo": "🟡", "rosso": "🔴"}
TITOLO = {
    "verde": "Sembra tutto a posto",
    "giallo": "Attenzione, c'è qualcosa di strano",
    "rosso": "È molto probabile che sia una truffa",
}


def disinnesca(testo):
    """Spezza ogni dominio, anche ufficiale: Telegram rende cliccabile un semplice poste.it."""
    testo = re.sub(r"\bhttp(s?)(?=:)", r"hxxp\1", testo, flags=re.I)
    return re.sub(r"(?<=\w)\.(?=\w)", "[.]", testo)


def testo_completo(message):
    """Testo o didascalia, più gli URL nascosti dietro parole come "clicca qui"."""
    entita = list(message.entities or []) + list(message.caption_entities or [])
    nascosti = [e.url for e in entita if e.type == "text_link" and e.url]
    return "\n".join([message.text or message.caption or "", *nascosti])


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
    return disinnesca("\n".join(righe)), level


def format_family_alert(data):
    """Avviso breve per il familiare. Il link è sempre disinnescato (hxxps://...)."""
    risultati = data.get("results") or []
    peggiore = max(risultati, key=lambda r: r.get("score", 0), default={})
    link = peggiore.get("url_safe")
    testo = "🔴 Allarme: un tuo familiare ha ricevuto un messaggio che sembra una truffa."
    if link:
        testo += f"\nLink (non cliccare): {link}"
    return disinnesca(testo)


async def analizza(testo):
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(API, json={"text": testo, "url": None, "profile": "senior"})
        r.raise_for_status()
        return r.json()


async def rispondi(message, testo):
    await message.reply_text(testo, link_preview_options=NO_PREVIEW)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_message:
        return
    await rispondi(
        update.effective_message,
        "Ciao! Sono il tuo nipote digitale. 👋\n"
        "Inoltrami un messaggio o un link che ti sembra strano, e ti dico se è una truffa.\n"
        "Non apro mai i link: guardo solo come sono scritti.",
    )


async def controlla(message, context):
    if not message:
        return
    testo_msg = testo_completo(message).strip()
    if not testo_msg:
        await rispondi(message, "Incolla qui il testo o il link del messaggio da controllare.")
        return
    try:
        data = await analizza(testo_msg)
    except Exception:
        await rispondi(
            message,
            "Non riesco a controllare in questo momento. Non cliccare sul link e chiedi a una persona di fiducia.",
        )
        return
    testo, level = format_reply(data)
    await rispondi(message, testo)
    if level == "rosso" and FAMILY_CHAT_ID:
        try:
            await context.bot.send_message(
                chat_id=FAMILY_CHAT_ID, text=format_family_alert(data), link_preview_options=NO_PREVIEW
            )
        except Exception:
            pass  # l'avviso al familiare è un extra: non deve bloccare la risposta


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # effective_message vale anche per i messaggi modificati
    await controlla(update.effective_message, context)


async def on_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message:
        return
    if testo_completo(message).strip():  # la foto non si legge, ma la didascalia sì
        await rispondi(message, "Non leggo le immagini: controllo solo la didascalia.")
        await controlla(message, context)
        return
    await rispondi(message, "Per ora non leggo le immagini. Incolla qui il testo del messaggio, per favore.")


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
