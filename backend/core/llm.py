"""LLM facoltativo (LLM_MODE=off di default). Non blocca mai la risposta.

Con LLM_MODE=live la prima richiesta usa il template; intanto, in background, l'LLM scrive il
testo e lo salva in cache: le richieste uguali successive usano quello. Riceve SOLO i segnali
(regole, livello, marchio), mai il messaggio, l'indirizzo o il dominio dell'utente.
Serve `pip install anthropic`.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading

from .brands import DATA_DIR

log = logging.getLogger(__name__)

CACHE_FILE = DATA_DIR / "llm_cache.json"
DEFAULT_MODEL = "claude-opus-5-5"
SYSTEM = (
    "Spieghi in italiano, in 2 o 3 frasi, perché un link è rischioso oppure no. "
    "Usa solo i segnali ricevuti, non inventare nulla, non scrivere indirizzi web. "
    "Adatta il tono al profilo: senior = parole semplici; giovane = informale e breve; "
    "esperto = tecnico."
)
_lock = threading.Lock()
_pending: set = set()


def enabled() -> bool:
    return (
        os.getenv("LLM_MODE", "off").strip().lower() == "live"
        and os.getenv("LLM_PROVIDER", "").strip().lower() in ("", "anthropic")
        and bool(os.getenv("LLM_API_KEY", "").strip())
    )


def _key(facts: dict) -> str:
    return hashlib.sha256(json.dumps(facts, sort_keys=True).encode()).hexdigest()


def _read_cache() -> dict:
    try:
        data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _acceptable(text: str) -> bool:
    return bool(text) and len(text) <= 1000 and not re.search(r"https?:|www\.|\w\.\w{2,}", text, re.I)


def _call(facts: dict) -> str:
    import anthropic

    client = anthropic.Anthropic(
        api_key=os.environ["LLM_API_KEY"].strip(), timeout=20.0, max_retries=0
    )
    response = client.beta.messages.create(
        model=os.getenv("LLM_MODEL", "").strip() or DEFAULT_MODEL,
        max_tokens=4000,
        output_config={"effort": "low"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM,
        messages=[{"role": "user", "content": json.dumps(facts, ensure_ascii=False)}],
    )
    if response.stop_reason != "end_turn":
        return ""
    return "".join(b.text for b in response.content if b.type == "text").strip()


def _generate(facts: dict, key: str) -> None:
    try:
        text = _call(facts)
        if _acceptable(text):
            with _lock:
                cache = _read_cache()
                cache[key] = text
                tmp = CACHE_FILE.with_suffix(".tmp")
                tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
                os.replace(tmp, CACHE_FILE)
    except Exception as exc:
        log.warning("LLM non disponibile, resta il template: %s", type(exc).__name__)
    finally:
        with _lock:
            _pending.discard(key)


def cached_text(facts: dict):
    """Testo già pronto oppure None (e in quel caso lo prepara in background)."""
    if not enabled():
        return None
    key = _key(facts)
    text = _read_cache().get(key)
    if isinstance(text, str) and _acceptable(text):
        return text
    with _lock:
        if key in _pending or len(_pending) >= 4:
            return None
        _pending.add(key)
    threading.Thread(target=_generate, args=(facts, key), name="llm", daemon=True).start()
    return None
