"""Quiz dal vivo per il pubblico durante il pitch (Ruolo C).

lobby -> question -> reveal -> question ... -> end. Polling ogni secondo, stato in memoria.
- La risposta giusta e i punti si vedono solo da `reveal` in poi.
- `next` è solo del presentatore: serve l'`host_token` dato alla creazione (header X-Host-Token).
- Gli ID dei giocatori non compaiono mai nella classifica.
"""
from __future__ import annotations

import base64
import io
import math
import os
import random
import secrets
import socket
import string
import threading
import time
from typing import Any, Optional

from fastapi import APIRouter, Body, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.core.analyzer import analyze_url, defang
from backend.training.generator import TRICKS, generate_legitimate, generate_lookalike, load_brands
from backend.training.quiz import _build_explanation
from backend.training.sms_templates import render_sms

router = APIRouter(prefix="/api/live", tags=["live"])

MAX_SESSIONS = 50
MAX_PLAYERS = 500
_LIVE_SESSIONS: dict[str, dict[str, Any]] = {}
_lock = threading.RLock()


class CreateLiveSessionRequest(BaseModel):
    n: int = Field(default=5, ge=1, le=20)
    seconds_per_question: int = Field(default=20, ge=5, le=60)


class JoinLiveRequest(BaseModel):
    nickname: str = Field(max_length=200)


class LiveAnswerRequest(BaseModel):
    player_id: str
    answer_is_scam: bool


def _get_local_ip() -> str:
    """IP del PC nella rete locale. La connessione UDP non invia alcun pacchetto."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith(("127.", "0.")):
                return ip
    except OSError:
        pass
    return "localhost"


def _make_qr_base64(data: str) -> str:
    try:
        import qrcode

        buf = io.BytesIO()
        qrcode.make(data).save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return ""  # senza qrcode resta il link scritto


def _scam(brands: list, rng: random.Random) -> tuple:
    """Un sosia che il motore riconosce con certezza: evita siti veri di altri (es. ips.it)."""
    while True:
        brand = rng.choice(brands)
        item = generate_lookalike(brand, trick=rng.choice(TRICKS), rng=rng)
        if analyze_url(item["url"])["level"] == "rosso":
            return brand, item


def _generate_questions(n: int) -> list[dict[str, Any]]:
    rng = random.Random()
    brands = load_brands()
    n_legit = min(len(brands), round(n * 0.4))
    flags = [False] * n_legit + [True] * (n - n_legit)
    rng.shuffle(flags)
    legit = rng.sample(brands, n_legit)
    out: list[dict[str, Any]] = []
    for index, is_scam in enumerate(flags, start=1):
        if is_scam:
            brand, gen = _scam(brands, rng)
        else:
            brand = legit.pop()
            gen = generate_legitimate(brand, rng=rng)
        item = {
            "id": f"q-{index}", "index": index, "total": n,
            "sms_text": render_sms(brand, is_scam=is_scam, profile="esperto", rng=rng)[0],
            "url_safe": defang(gen["url"]), "brand": brand["name"],
            "domain": gen["domain"], "official_domain": brand["official_domain"],
            "trick": gen["trick"], "is_scam": is_scam,
        }
        item["explanation"] = _build_explanation(item, "giovane")
        out.append(item)
    return out


def _session(live_id: str) -> dict[str, Any]:
    session = _LIVE_SESSIONS.get(live_id.upper())
    if session is None:
        raise HTTPException(404, "Sessione live non trovata")
    return session


def _question(session: dict[str, Any]) -> dict[str, Any]:
    return session["questions"][session["current"]]


def _seconds_left(session: dict[str, Any]) -> int:
    if session["phase"] != "question":
        return 0
    left = session["seconds"] - (time.monotonic() - session["started_at"])
    return max(0, math.ceil(left))


def _reveal(session: dict[str, Any]) -> None:
    """Chiude la domanda e solo ora assegna i punti."""
    q = _question(session)
    session["phase"] = "reveal"
    for player_id, (answer, left) in session["answers"].items():
        if answer == q["is_scam"]:
            player = session["players"][player_id]
            player["correct"] += 1
            player["score"] += 100 + round(50 * left / session["seconds"])


def _sync(session: dict[str, Any]) -> None:
    if session["phase"] == "question" and _seconds_left(session) == 0:
        _reveal(session)


def _ranking(session: dict[str, Any]) -> list:
    return sorted(
        session["players"].items(), key=lambda x: (-x[1]["score"], -x[1]["correct"], x[1]["nickname"])
    )


def _state(session: dict[str, Any], player_id: Optional[str] = None) -> dict[str, Any]:
    _sync(session)
    phase = session["phase"]
    question = None
    if phase in ("question", "reveal"):
        q = _question(session)
        keys = ["id", "index", "total", "sms_text", "url_safe", "brand"]
        if phase == "reveal":
            keys += ["is_scam", "trick", "explanation"]
        question = {k: q[k] for k in keys}
    ranking = _ranking(session)
    out = {
        "question": question,
        "seconds_left": _seconds_left(session),
        "answers_count": len(session["answers"]) if question else 0,
        "players_count": len(session["players"]),
        "leaderboard": [
            {k: p[k] for k in ("nickname", "score", "correct")} for _, p in ranking[:10]
        ],
        "phase": phase,
    }
    if player_id in session["players"]:
        player = session["players"][player_id]
        answer = session["answers"].get(player_id)
        out["you"] = {
            "nickname": player["nickname"], "score": player["score"],
            "rank": 1 + [pid for pid, _ in ranking].index(player_id),
            "answered": answer is not None,
        }
        if phase == "reveal":
            out["you"]["correct"] = None if answer is None else answer[0] == question["is_scam"]
    return out


@router.post("/session")
def create_live_session(
    request: Request, payload: Optional[CreateLiveSessionRequest] = Body(default=None)
) -> dict[str, Any]:
    cfg = payload or CreateLiveSessionRequest()
    questions = _generate_questions(cfg.n)
    token = secrets.token_urlsafe(16)
    with _lock:
        while len(_LIVE_SESSIONS) >= MAX_SESSIONS:
            _LIVE_SESSIONS.pop(next(iter(_LIVE_SESSIONS)))  # la più vecchia
        live_id = ""
        while not live_id or live_id in _LIVE_SESSIONS:
            live_id = "".join(secrets.choice(string.ascii_uppercase) for _ in range(4))
        _LIVE_SESSIONS[live_id] = {
            "host_token": token, "seconds": cfg.seconds_per_question, "questions": questions,
            "current": 0, "phase": "lobby", "started_at": 0.0, "players": {}, "answers": {},
        }
    host = os.getenv("LIVE_HOST", "").strip() or _get_local_ip()
    join_url = f"http://{host}:{request.url.port or 8000}/live.html?id={live_id}"
    return {
        "live_id": live_id, "join_url": join_url, "qr_png_base64": _make_qr_base64(join_url),
        "host_token": token,
    }


@router.post("/{live_id}/join")
def join_live_session(live_id: str, payload: JoinLiveRequest) -> dict[str, Any]:
    with _lock:
        session = _session(live_id)
        if session["phase"] == "end":
            raise HTTPException(409, "Il quiz è finito")
        if len(session["players"]) >= MAX_PLAYERS:
            raise HTTPException(409, "Il quiz è pieno")
        clean = "".join(c for c in payload.nickname if c.isprintable()).strip()[:20].strip()
        clean = clean or f"Giocatore {len(session['players']) + 1}"
        taken = {p["nickname"].casefold() for p in session["players"].values()}
        nickname, i = clean, 2
        while nickname.casefold() in taken:
            nickname, i = f"{clean} {i}", i + 1
        player_id = f"p-{secrets.token_urlsafe(12)}"
        session["players"][player_id] = {"nickname": nickname, "score": 0, "correct": 0}
        return {"player_id": player_id}


@router.get("/{live_id}/state")
def get_live_state(live_id: str, player_id: Optional[str] = Query(default=None)) -> dict[str, Any]:
    with _lock:
        return _state(_session(live_id), player_id)


@router.post("/{live_id}/answer")
def submit_live_answer(live_id: str, payload: LiveAnswerRequest) -> dict[str, Any]:
    with _lock:
        session = _session(live_id)
        if payload.player_id not in session["players"]:
            raise HTTPException(404, "Giocatore non trovato")
        _sync(session)
        if session["phase"] != "question":
            raise HTTPException(409, "Tempo scaduto o domanda non attiva")
        if payload.player_id in session["answers"]:
            return {"accepted": False, "already_answered": True}
        session["answers"][payload.player_id] = (payload.answer_is_scam, _seconds_left(session))
        return {"accepted": True, "already_answered": False}


@router.post("/{live_id}/next")
def next_live_step(
    live_id: str, x_host_token: str = Header(default="")
) -> dict[str, Any]:
    with _lock:
        session = _session(live_id)
        if not secrets.compare_digest(x_host_token.encode(), session["host_token"].encode()):
            raise HTTPException(403, "Solo il presentatore può andare avanti")
        _sync(session)
        if session["phase"] == "question":
            _reveal(session)
        elif session["phase"] != "end":
            if session["phase"] == "reveal":
                session["current"] += 1
            if session["current"] < len(session["questions"]):
                session.update(phase="question", started_at=time.monotonic(), answers={})
            else:
                session["phase"] = "end"
        return _state(session)
