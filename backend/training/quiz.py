"""Quiz adattivo 'Allenati' (Ruolo C).

Espone il router FastAPI per:
- GET  /api/quiz
- POST /api/quiz/answer

Regole rispettate:
- La risposta giusta (is_scam) non viene MAI inviata al client prima della risposta.
- Tutti i link sono disinnescati (url_safe).
- Stato in memoria (nessun database, nessun dato personale).
"""
from __future__ import annotations

import random
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.training.generator import (
    TRICKS,
    generate_legitimate,
    generate_lookalike,
    load_brands,
)
from backend.training.sms_templates import brand_for_scenario, choose_scenario, render_sms

router = APIRouter(prefix="/api", tags=["quiz"])

# Sessioni quiz in memoria: session_id -> stato sessione
_SESSIONS: dict[str, dict[str, Any]] = {}

# Contatori anonimi globali (riutilizzati da dashboard.py)
GLOBAL_STATS: dict[str, Any] = {
    "by_trick": {trick: {"answered": 0, "errors": 0} for trick in TRICKS},
    "by_profile": {
        "senior": {"answered": 0, "correct": 0},
        "giovane": {"answered": 0, "correct": 0},
        "esperto": {"answered": 0, "correct": 0},
    },
}

_FALLBACK_EXPLANATIONS: dict[str, dict[str, str]] = {
    "typo": {
        "senior": "Attenzione: è una truffa. L'indirizzo sembra {brand}, ma ha una lettera sbagliata ({domain} invece di {official}). Non cliccare.",
        "giovane": "Fake! Guarda bene l'indirizzo: {domain} non è {official}, c'è una lettera modificata.",
        "esperto": "Typosquatting su {official}: il dominio registrato è {domain}.",
    },
    "homoglyph": {
        "senior": "Attenzione: è una truffa. Usa caratteri che sembrano uguali (come 0 al posto di o) in {domain}. Il sito vero è {official}.",
        "giovane": "Truffa con caratteri sosia: {domain} scambia lettere e numeri per sembrare {official}.",
        "esperto": "Attacco omoglifo su {official}: sostituzione visiva di caratteri nel dominio {domain}.",
    },
    "brand_in_subdomain": {
        "senior": "Il sito ufficiale di {brand} è {official}. Qui il nome è usato dentro un altro dominio ({domain}).",
        "giovane": "Trucco del sottodominio: {domain} mette '{brand}' davanti, ma il sito vero non è {official}.",
        "esperto": "Brand spoofing nel sottodominio: il dominio controllato dall'attaccante è {domain}, non {official}.",
    },
    "brand_with_extra_words": {
        "senior": "Il sito ufficiale di {brand} è {official}. Qui il nome è usato con parole aggiunte in un altro dominio ({domain}).",
        "giovane": "Fake: {domain} aggiunge parole come 'verifica' o 'rimborsi', ma il sito ufficiale è solo {official}.",
        "esperto": "Combosquatting su {official}: dominio registrato con parole esca ({domain}).",
    },
    "suspicious_tld": {
        "senior": "Attenzione: il sito {domain} usa un finale insolito spesso usato nelle truffe. Il sito vero di {brand} è {official}.",
        "giovane": "Occhio al finale del dominio in {domain}: quello vero di {brand} è {official}.",
        "esperto": "TLD ad alto abuso su marchio noto ({domain} invece di {official}).",
    },
    "many_hyphens": {
        "senior": "L'indirizzo {domain} ha troppi trattini: è un segnale tipico di truffa. Il sito vero di {brand} è {official}.",
        "giovane": "Troppi trattini in {domain}: classico dominio creato apposta per ingannare invece di {official}.",
        "esperto": "Dominio con trattini multipli che imita {official} ({domain}).",
    },
    "official_domain": {
        "senior": "Questo messaggio rimanda al dominio ufficiale di {brand} ({official}). Verifica comunque sempre dall'app ufficiale.",
        "giovane": "Tutto ok: il link punta al dominio ufficiale {official} di {brand}.",
        "esperto": "Dominio legittimo corrispondente al dominio ufficiale registrato ({official}).",
    },
}


class QuizAnswerRequest(BaseModel):
    session_id: str
    item_id: str
    answer_is_scam: bool


def _compute_level(answered: int, correct: int) -> str:
    if answered < 3:
        return "Pesce rosso"
    accuracy = correct / answered
    if accuracy >= 0.85 and answered >= 6:
        return "Squalo della sicurezza"
    if accuracy >= 0.60:
        return "Occhio di falco"
    return "Pesce rosso"


def _suggest_focus(session: dict[str, Any]) -> str | None:
    trick_stats: dict[str, dict[str, int]] = session["trick_stats"]
    best_trick: str | None = None
    best_rate = 0.0
    for trick, counts in trick_stats.items():
        if counts["errors"] > 0 and counts["answered"] > 0:
            rate = counts["errors"] / counts["answered"]
            if rate > best_rate:
                best_rate = rate
                best_trick = trick
    return best_trick


def _choose_trick(session: dict[str, Any], focus: str | None, rng: random.Random) -> str:
    if focus and focus in TRICKS:
        return focus
    # Selezione adattiva (sezione 8): peso proporzionale a (errori + 1) / (risposte + 2)
    trick_stats: dict[str, dict[str, int]] = session["trick_stats"]
    weights = [
        (trick_stats[t]["errors"] + 1) / (trick_stats[t]["answered"] + 2)
        for t in TRICKS
    ]
    return rng.choices(list(TRICKS), weights=weights, k=1)[0]


def _engine_agrees(domain: str) -> bool:
    """Il quiz e la pagina Controlla devono dire la stessa cosa: un sosia che il motore
    giudica verde (es. 'timm.it' su marchi dal nome corto) confonderebbe chi si allena."""
    try:
        from backend.core.analyzer import analyze_url

        return analyze_url(domain)["level"] != "verde"
    except Exception:
        return True  # motore non disponibile: il quiz funziona lo stesso


def _build_explanation(item: dict[str, Any], profile: str) -> str:
    # Prova a usare backend.core.explain (Ruolo B) se disponibile, altrimenti fallback locale.
    try:
        from backend.core import explain as core_explain  # type: ignore

        if hasattr(core_explain, "explain_trick"):
            text = core_explain.explain_trick(
                trick=item["trick"],
                brand=item["brand"],
                domain=item["domain"],
                official_domain=item["official_domain"],
                profile=profile,
            )
            if text:
                return str(text)
    except Exception:
        pass

    trick_templates = _FALLBACK_EXPLANATIONS.get(
        item["trick"], _FALLBACK_EXPLANATIONS["brand_with_extra_words"]
    )
    tpl = trick_templates.get(profile, trick_templates["senior"])
    return tpl.format(
        brand=item["brand"],
        domain=item["domain"],
        official=item["official_domain"],
    )


def _get_or_create_session(session_id: str | None, profile: str) -> tuple[str, dict[str, Any]]:
    if session_id and session_id in _SESSIONS:
        session = _SESSIONS[session_id]
        session["profile"] = profile
        return session_id, session

    sid = session_id or f"q-{uuid.uuid4().hex[:6]}"
    session = {
        "profile": profile,
        "answered": 0,
        "correct": 0,
        "errors_by_trick": {},
        "trick_stats": {t: {"answered": 0, "errors": 0} for t in TRICKS},
        "items": {},  # item_id -> dati completi (incluso is_scam, mai inviato in GET)
    }
    _SESSIONS[sid] = session
    return sid, session


def record_global_answer(profile: str, trick: str, correct: bool) -> None:
    """Registra una risposta in modo anonimo nei contatori globali per la dashboard."""
    if trick in GLOBAL_STATS["by_trick"]:
        GLOBAL_STATS["by_trick"][trick]["answered"] += 1
        if not correct:
            GLOBAL_STATS["by_trick"][trick]["errors"] += 1

    prof = profile if profile in GLOBAL_STATS["by_profile"] else "esperto"
    GLOBAL_STATS["by_profile"][prof]["answered"] += 1
    if correct:
        GLOBAL_STATS["by_profile"][prof]["correct"] += 1


@router.get("/quiz")
def get_quiz(
    profile: str = Query(default="senior", pattern="^(senior|giovane|esperto)$"),
    n: int = Query(default=10, ge=1, le=30),
    focus: str | None = Query(default=None),
    session_id: str | None = Query(default=None),
) -> dict[str, Any]:
    """Genera una serie di domande del quiz senza inviare la soluzione al client."""
    sid, session = _get_or_create_session(session_id, profile)
    rng = random.Random()
    brands = load_brands()

    # Circa 40% di messaggi veri e 60% truffe (sezione 8 di SPEC.md).
    n_legit = round(n * 0.4)
    n_scam = n - n_legit
    flags = [True] * n_scam + [False] * n_legit
    rng.shuffle(flags)

    public_items: list[dict[str, Any]] = []
    for is_scam in flags:
        if is_scam:
            trick = _choose_trick(session, focus, rng)
            for _ in range(10):  # tiene solo sosia che anche "Controlla" segnala
                scenario = choose_scenario(profile, rng)
                brand = brand_for_scenario(scenario, brands, rng)
                generated = generate_lookalike(brand, trick=trick, rng=rng, with_path=True)
                if _engine_agrees(generated["domain"]):
                    break
        else:
            scenario = None
            brand = rng.choice(brands)
            generated = generate_legitimate(brand, rng=rng, with_path=True)

        sms_text, scenario = render_sms(brand, is_scam=is_scam, profile=profile, rng=rng, scenario=scenario)
        item_id = f"it-{uuid.uuid4().hex[:6]}"

        session["items"][item_id] = {
            "id": item_id,
            "sms_text": sms_text,
            "url_safe": generated["url_safe"],
            "domain": generated["domain"],
            "brand": brand["name"],
            "official_domain": brand["official_domain"],
            "trick": generated["trick"],
            "is_scam": is_scam,
            "scenario": scenario,
            "answered": False,
        }

        # La risposta giusta NON viene mai inclusa: niente is_scam e niente trick
        # (un trick nullo solo per i messaggi veri rivelerebbe la soluzione).
        public_items.append(
            {
                "id": item_id,
                "sms_text": sms_text,
                "url_safe": generated["url_safe"],
                "brand": brand["name"],
            }
        )

    return {
        "session_id": sid,
        "items": public_items,
    }


@router.post("/quiz/answer")
def answer_quiz(payload: QuizAnswerRequest) -> dict[str, Any]:
    """Verifica la risposta dell'utente e aggiorna le statistiche adattive."""
    session = _SESSIONS.get(payload.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Sessione quiz non trovata")

    item = session["items"].get(payload.item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Domanda non trovata nella sessione")

    is_scam: bool = item["is_scam"]
    correct = payload.answer_is_scam == is_scam
    trick: str = item["trick"]

    if not item["answered"]:
        item["answered"] = True
        session["answered"] += 1
        if correct:
            session["correct"] += 1
        elif trick in TRICKS:
            session["errors_by_trick"][trick] = session["errors_by_trick"].get(trick, 0) + 1

        if trick in TRICKS:
            session["trick_stats"][trick]["answered"] += 1
            if not correct:
                session["trick_stats"][trick]["errors"] += 1

        record_global_answer(session["profile"], trick, correct)

    explanation = _build_explanation(item, session["profile"])
    level_name = _compute_level(session["answered"], session["correct"])
    suggested_focus = _suggest_focus(session)

    return {
        "correct": correct,
        "is_scam": is_scam,
        "trick": trick,
        "explanation": explanation,
        "stats": {
            "answered": session["answered"],
            "correct": session["correct"],
            "errors_by_trick": dict(session["errors_by_trick"]),
            "level_name": level_name,
        },
        "suggested_focus": suggested_focus,
    }
