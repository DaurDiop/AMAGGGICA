"""Quiz dal vivo per il pubblico durante il pitch (Ruolo C).

Espone il router FastAPI per:
- POST /api/live/session
- POST /api/live/{live_id}/join
- GET  /api/live/{live_id}/state
- POST /api/live/{live_id}/answer
- POST /api/live/{live_id}/next

Polling ogni secondo, stato in memoria, nickname liberi, nessun dato personale.
"""
from __future__ import annotations

import base64
import io
import random
import socket
import time
import uuid
from typing import Any

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel

from backend.training.generator import (
    TRICKS,
    generate_legitimate,
    generate_lookalike,
    load_brands,
)
from backend.training.quiz import _build_explanation, record_global_answer
from backend.training.sms_templates import render_sms

router = APIRouter(prefix="/api/live", tags=["live"])

# Sessioni live in memoria: live_id -> stato completo
_LIVE_SESSIONS: dict[str, dict[str, Any]] = {}

_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class CreateLiveSessionRequest(BaseModel):
    n: int = 5
    seconds_per_question: int = 15
    profile: str = "senior"
    port: int = 8000


class JoinLiveRequest(BaseModel):
    nickname: str


class LiveAnswerRequest(BaseModel):
    player_id: str
    answer_is_scam: bool


def _get_local_ip() -> str:
    """Rileva l'IP del PC nella rete locale (Wi-Fi) per il QR del quiz dal vivo."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(0.2)
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass

    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass

    return "localhost"


def _make_qr_base64(data: str) -> str:
    """Genera un QR code PNG codificato in base64 (richiede qrcode[pil])."""
    try:
        import qrcode  # type: ignore

        img = qrcode.make(data)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return ""


def _generate_live_questions(n: int, profile: str) -> list[dict[str, Any]]:
    rng = random.Random()
    brands = load_brands()
    n_legit = max(1, round(n * 0.4)) if n >= 2 else 0
    n_scam = n - n_legit
    flags = [True] * n_scam + [False] * n_legit
    rng.shuffle(flags)

    questions: list[dict[str, Any]] = []
    for idx, is_scam in enumerate(flags, start=1):
        brand = rng.choice(brands)
        if is_scam:
            trick = rng.choice(TRICKS)
            gen = generate_lookalike(brand, trick=trick, rng=rng, with_path=True)
        else:
            gen = generate_legitimate(brand, rng=rng, with_path=True)

        sms_text, _ = render_sms(brand, is_scam=is_scam, profile=profile, rng=rng)
        item = {
            "id": f"live-q-{idx}",
            "index": idx,
            "total": n,
            "sms_text": sms_text,
            "url_safe": gen["url_safe"],
            "domain": gen["domain"],
            "brand": brand["name"],
            "official_domain": brand["official_domain"],
            "trick": gen["trick"],
            "is_scam": is_scam,
        }
        item["explanation"] = _build_explanation(item, profile)
        questions.append(item)
    return questions


def _get_session_or_404(live_id: str) -> dict[str, Any]:
    session = _LIVE_SESSIONS.get(live_id.upper())
    if session is None:
        raise HTTPException(status_code=404, detail="Sessione live non trovata")
    return session


def _sync_phase(session: dict[str, Any]) -> int:
    """Aggiorna automaticamente la fase se il timer è scaduto e restituisce seconds_left."""
    if session["phase"] != "question":
        return 0
    elapsed = time.monotonic() - session["question_started_at"]
    remaining = max(0, int(session["seconds_per_question"] - elapsed))
    if remaining == 0:
        session["phase"] = "reveal"
    return remaining


def _build_state(session: dict[str, Any]) -> dict[str, Any]:
    seconds_left = _sync_phase(session)
    phase = session["phase"]
    q_idx = session["current_index"]
    questions = session["questions"]

    if phase == "end" or q_idx >= len(questions):
        public_q = None
        answers_count = 0
    else:
        q = questions[q_idx]
        public_q = {
            "id": q["id"],
            "index": q["index"],
            "total": q["total"],
            "sms_text": q["sms_text"],
            "url_safe": q["url_safe"],
            "brand": q["brand"],
        }
        if phase == "reveal":
            public_q["is_scam"] = q["is_scam"]
            public_q["trick"] = q["trick"]
            public_q["explanation"] = q["explanation"]
        answers_count = len(session["answers"].get(q["id"], {}))

    leaderboard = sorted(
        (
            {
                "player_id": pid,
                "nickname": p["nickname"],
                "score": p["score"],
                "correct": p["correct"],
            }
            for pid, p in session["players"].items()
        ),
        key=lambda x: (-x["score"], -x["correct"], x["nickname"]),
    )[:10]

    return {
        "question": public_q,
        "seconds_left": seconds_left,
        "answers_count": answers_count,
        "players_count": len(session["players"]),
        "leaderboard": leaderboard,
        "phase": phase,
    }


@router.post("/session")
def create_live_session(
    payload: CreateLiveSessionRequest | None = Body(default=None),
) -> dict[str, Any]:
    """Crea una nuova sessione di quiz dal vivo con URL di accesso e QR code."""
    cfg = payload or CreateLiveSessionRequest()
    n = max(1, min(cfg.n, 20))
    seconds = max(5, min(cfg.seconds_per_question, 60))
    profile = cfg.profile if cfg.profile in ("senior", "giovane", "esperto") else "senior"

    rng = random.Random()
    live_id = "".join(rng.choices(_CODE_ALPHABET, k=4))
    while live_id in _LIVE_SESSIONS:
        live_id = "".join(rng.choices(_CODE_ALPHABET, k=4))

    questions = _generate_live_questions(n=n, profile=profile)
    _LIVE_SESSIONS[live_id] = {
        "live_id": live_id,
        "profile": profile,
        "seconds_per_question": seconds,
        "questions": questions,
        "current_index": 0,
        "phase": "question",
        "question_started_at": time.monotonic(),
        "players": {},  # player_id -> {"nickname": str, "score": int, "correct": int}
        "answers": {},  # question_id -> {player_id: bool}
    }

    local_ip = _get_local_ip()
    join_url = f"http://{local_ip}:{cfg.port}/live.html?id={live_id}"
    qr_png_base64 = _make_qr_base64(join_url)

    return {
        "live_id": live_id,
        "join_url": join_url,
        "qr_png_base64": qr_png_base64,
    }


@router.post("/{live_id}/join")
def join_live_session(live_id: str, payload: JoinLiveRequest) -> dict[str, Any]:
    """Registra un partecipante con nickname libero nella sessione live."""
    session = _get_session_or_404(live_id)
    nickname = payload.nickname.strip()[:24] or f"Giocatore {len(session['players']) + 1}"
    player_id = f"p-{uuid.uuid4().hex[:8]}"
    session["players"][player_id] = {
        "nickname": nickname,
        "score": 0,
        "correct": 0,
    }
    return {"player_id": player_id}


@router.get("/{live_id}/state")
def get_live_state(live_id: str) -> dict[str, Any]:
    """Restituisce lo stato corrente della sessione live (polling ogni secondo)."""
    session = _get_session_or_404(live_id)
    return _build_state(session)


@router.post("/{live_id}/answer")
def submit_live_answer(live_id: str, payload: LiveAnswerRequest) -> dict[str, Any]:
    """Registra la risposta di un giocatore alla domanda corrente."""
    session = _get_session_or_404(live_id)
    player = session["players"].get(payload.player_id)
    if player is None:
        raise HTTPException(status_code=404, detail="Giocatore non trovato")

    seconds_left = _sync_phase(session)
    if session["phase"] != "question":
        raise HTTPException(status_code=400, detail="Tempo scaduto o domanda non attiva")

    q = session["questions"][session["current_index"]]
    q_answers = session["answers"].setdefault(q["id"], {})
    if payload.player_id in q_answers:
        return {"accepted": False, "already_answered": True}

    q_answers[payload.player_id] = payload.answer_is_scam
    correct = payload.answer_is_scam == q["is_scam"]
    if correct:
        player["correct"] += 1
        player["score"] += 100 + seconds_left * 5

    record_global_answer(session["profile"], q["trick"], correct)
    return {"accepted": True, "already_answered": False}


@router.post("/{live_id}/next")
def next_live_step(live_id: str) -> dict[str, Any]:
    """Avanza il quiz dal vivo (solo presentatore): question -> reveal -> prossima domanda -> end."""
    session = _get_session_or_404(live_id)
    _sync_phase(session)

    if session["phase"] == "question":
        session["phase"] = "reveal"
    elif session["phase"] == "reveal":
        if session["current_index"] + 1 < len(session["questions"]):
            session["current_index"] += 1
            session["phase"] = "question"
            session["question_started_at"] = time.monotonic()
        else:
            session["phase"] = "end"

    return _build_state(session)
