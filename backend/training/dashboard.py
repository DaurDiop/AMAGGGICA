"""Dashboard aziende: statistiche aggregate e anonime del quiz (solo contatori, nessun identificativo).

GET /api/dashboard/stats          → dati reali raccolti dal quiz (in memoria)
GET /api/dashboard/stats?demo=1   → numeri sintetici per la demo (segnalati con "demo": true)
"""
from __future__ import annotations

import random
from typing import Any

from fastapi import APIRouter, Query

from backend.training.generator import TRICKS
from backend.training.quiz import GLOBAL_STATS

router = APIRouter(prefix="/api", tags=["dashboard"])

TRICK_LABELS: dict[str, str] = {
    "typo": "Lettere sbagliate",
    "homoglyph": "Caratteri sosia",
    "brand_in_subdomain": "Marchio davanti a un altro sito",
    "brand_with_extra_words": "Marchio con parole in più",
    "suspicious_tld": "Finale del dominio strano",
    "many_hyphens": "Troppi trattini",
}
PROFILE_LABELS: dict[str, str] = {"senior": "Senior", "giovane": "Giovane", "esperto": "Esperto"}


def _rate(part: int, total: int) -> float:
    return round(part / total, 3) if total else 0.0


def _demo_stats() -> dict[str, Any]:
    rng = random.Random(7)  # sempre gli stessi numeri: la demo è ripetibile
    difficulty = {"typo": .38, "homoglyph": .46, "brand_in_subdomain": .41,
                  "brand_with_extra_words": .27, "suspicious_tld": .18, "many_hyphens": .12}
    by_trick = {}
    for t in TRICKS:
        answered = rng.randint(60, 140)
        by_trick[t] = {"answered": answered, "errors": round(answered * difficulty.get(t, .2))}
    by_profile = {"senior": {"answered": 310, "correct": 205},
                  "giovane": {"answered": 260, "correct": 198},
                  "esperto": {"answered": 120, "correct": 104}}
    return {"by_trick": by_trick, "by_profile": by_profile}


def build_stats(raw: dict[str, Any]) -> dict[str, Any]:
    by_trick = []
    for trick, c in raw["by_trick"].items():
        by_trick.append({
            "trick": trick, "label": TRICK_LABELS.get(trick, trick),
            "answered": c["answered"], "errors": c["errors"], "error_rate": _rate(c["errors"], c["answered"]),
        })
    by_trick.sort(key=lambda x: (x["error_rate"], x["answered"]), reverse=True)

    by_profile = []
    for prof, c in raw["by_profile"].items():
        by_profile.append({
            "profile": prof, "label": PROFILE_LABELS.get(prof, prof),
            "answered": c["answered"], "correct": c["correct"],
            "error_rate": _rate(c["answered"] - c["correct"], c["answered"]),
        })

    total = sum(p["answered"] for p in by_profile)
    errors = sum(p["answered"] - p["correct"] for p in by_profile)
    worst = next((t for t in by_trick if t["errors"] > 0), None)
    return {
        "total_answers": total,
        "error_rate": _rate(errors, total),
        "by_trick": by_trick,
        "by_profile": by_profile,
        "most_dangerous_trick": worst and {k: worst[k] for k in ("trick", "label", "error_rate")},
    }


@router.get("/dashboard/stats")
def dashboard_stats(demo: bool = Query(default=False)) -> dict[str, Any]:
    stats = build_stats(_demo_stats() if demo else GLOBAL_STATS)
    stats["demo"] = demo
    return stats
