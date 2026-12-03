"""Applicazione FastAPI: API sotto /api e frontend statico su /."""
from __future__ import annotations

import importlib
import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from backend.core import feeds
from backend.core.analyzer import analyze_text
from backend.core.brands import load_raw_brands

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
MODEL_INFO_FILE = ROOT / "data" / "model_info.json"

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass


class AnalyzeRequest(BaseModel):
    text: Optional[str] = Field(default=None, max_length=50_000)
    url: Optional[str] = Field(default=None, max_length=4_096)
    profile: Literal["senior", "giovane", "esperto"] = "senior"

    @model_validator(mode="after")
    def need_text_or_url(self):
        if not (self.text or "").strip() and not (self.url or "").strip():
            raise ValueError("Serve almeno uno tra 'text' e 'url'")
        return self


api = APIRouter(prefix="/api")


@api.get("/health")
def health():
    return {"ok": True}


@api.get("/brands")
def brands():
    return load_raw_brands()


@api.get("/model/info")
def model_info():
    info = {"trained_on": 0, "accuracy": None, "features": 0, "trained_at": None}
    try:
        data = json.loads(MODEL_INFO_FILE.read_text(encoding="utf-8"))
        return {k: data[k] for k in info}
    except (OSError, ValueError, KeyError, TypeError):
        return info  # modello non ancora addestrato


@api.post("/analyze")
def analyze(body: AnalyzeRequest):
    return analyze_text(body.text, body.url, body.profile)


def mount_optional_routers(app: FastAPI) -> list:
    """Monta i router di C già presenti; quelli mancanti non bloccano l'avvio."""
    mounted = []
    for name in ("quiz", "live", "dashboard"):
        try:
            router = importlib.import_module(f"backend.training.{name}").router
        except (ImportError, AttributeError) as exc:
            log.warning("Router %s non disponibile: %s", name, exc)
            continue
        app.include_router(router, prefix="" if router.prefix.startswith("/api") else "/api")
        mounted.append(name)
    return mounted


async def validation_error(_, exc: RequestValidationError):
    # Non si rimanda indietro il testo dell'utente (può contenere caratteri non codificabili).
    detail = [{k: e[k] for k in ("type", "loc", "msg")} for e in exc.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if os.getenv("FEEDS_REFRESH", "on").lower() not in ("off", "0", "false"):
        feeds.refresh_in_background()
    yield


def create_app(frontend_dir: Path = ROOT / "frontend") -> FastAPI:
    app = FastAPI(title="Non Abbocco", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )
    app.add_exception_handler(RequestValidationError, validation_error)
    app.include_router(api)
    mount_optional_routers(app)
    # Per ultimo: le rotte /api hanno la precedenza.
    if frontend_dir.is_dir():
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
    return app


app = create_app()
