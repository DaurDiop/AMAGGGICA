import asyncio
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

pytest.importorskip("telegram")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from telegram import Message, MessageEntity, Update  # noqa: E402

from backend.core.analyzer import analyze_text  # noqa: E402

spec = importlib.util.spec_from_file_location("telegram_bot", ROOT / "bot" / "telegram_bot.py")
bot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bot)


@pytest.fixture
def sent(monkeypatch):
    """Motore vero, Telegram finto: raccoglie risposte, avvisi e testi analizzati."""
    log = NS(replies=[], family=[], analyzed=[], options=[])

    async def analizza(testo):
        log.analyzed.append(testo)
        return analyze_text(testo)

    async def reply(text, link_preview_options=None):
        log.replies.append(text)
        log.options.append(link_preview_options)

    async def send(chat_id, text, link_preview_options=None):
        log.family.append(text)
        log.options.append(link_preview_options)

    def message(text=None, caption=None, entities=(), caption_entities=()):
        return NS(text=text, caption=caption, entities=entities,
                  caption_entities=caption_entities, reply_text=reply)

    def run(handler, msg):
        update = NS(message=None, effective_message=msg)  # come per un messaggio modificato
        asyncio.run(handler(update, NS(bot=NS(send_message=send))))

    log.message, log.run = message, run
    monkeypatch.setattr(bot, "analizza", analizza)
    monkeypatch.setattr(bot, "FAMILY_CHAT_ID", "123")
    return log


def hidden(url):
    return MessageEntity(type="text_link", offset=0, length=5, url=url)


def test_family_alert_uses_worst_link(sent):
    sent.run(bot.on_text, sent.message("Vedi poste.it oppure bancaesempi0.it"))
    assert "bancaesempi0[.]it" in sent.family[0] and "poste" not in sent.family[0]


def test_family_alert_without_links():
    assert "Link" not in bot.format_family_alert({"results": []})
    assert "Link" not in bot.format_family_alert({})


def test_hidden_link_in_text(sent):
    msg = sent.message("Clicca qui", entities=(hidden("https://inps-rimborsi.com/x"),))
    sent.run(bot.on_text, msg)
    assert "https://inps-rimborsi.com/x" in sent.analyzed[0]
    assert sent.replies[0].startswith("🔴") and len(sent.family) == 1


def test_hidden_link_in_caption(sent):
    msg = sent.message(caption="Guarda", caption_entities=(hidden("https://p0ste.it"),))
    sent.run(bot.on_photo, msg)
    assert sent.replies[-1].startswith("🔴")


def test_photo_without_caption(sent):
    sent.run(bot.on_photo, sent.message())
    assert sent.analyzed == [] and "non leggo" in sent.replies[0]


def test_other_entities_are_ignored(sent):
    bold = MessageEntity(type="bold", offset=0, length=4)
    assert bot.testo_completo(sent.message("Ciao", entities=(bold,))) == "Ciao"


@pytest.mark.parametrize("text", [
    "inps-rimborsi.com", "https://poste-it.giacenza-pacchi.top/ritiro", "https://www.inps.it",
    "http://1.2.3.4/login.php", "agenziaentrate-rimborsi.it"])
def test_replies_have_no_clickable_links(sent, text):
    import re

    sent.run(bot.on_text, sent.message(text))
    for out in sent.replies + sent.family:
        assert not re.search(r"\w\.\w|http", out)
    assert all(o.is_disabled for o in sent.options)


def test_defang_official_domain():
    assert bot.disinnesca("Il sito è poste.it. Fine.") == "Il sito è poste[.]it. Fine."
    assert bot.disinnesca("https://agenziaentrate.gov.it") == "hxxps://agenziaentrate[.]gov[.]it"
    assert bot.disinnesca("poste[.]it") == "poste[.]it"


def test_real_edited_update_has_effective_message():
    raw = {"update_id": 1, "edited_message": {
        "message_id": 2, "date": 0, "chat": {"id": 1, "type": "private"}, "text": "ciao"}}
    update = Update.de_json(raw, None)
    assert update.message is None and isinstance(update.effective_message, Message)
    assert bot.testo_completo(update.effective_message) == "ciao"


def test_server_down(sent, monkeypatch):
    async def down(testo):
        raise OSError

    monkeypatch.setattr(bot, "analizza", down)
    sent.run(bot.on_text, sent.message("ciao"))
    assert "Non riesco" in sent.replies[0] and sent.family == []


def test_start(sent):
    sent.run(bot.start, sent.message("/start"))
    assert "nipote digitale" in sent.replies[0]


def test_empty_and_none_messages(sent):
    sent.run(bot.on_text, sent.message("   "))
    assert sent.analyzed == [] and len(sent.replies) == 1
    sent.run(bot.on_text, None)
    sent.run(bot.on_photo, None)
    sent.run(bot.start, None)
    assert len(sent.replies) == 1


def test_photo_whitespace_caption(sent):
    sent.run(bot.on_photo, sent.message(caption="   "))
    assert sent.analyzed == [] and len(sent.replies) == 1 and "non leggo" in sent.replies[0]
