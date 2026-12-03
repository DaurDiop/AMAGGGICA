"""Dashboard aziende: statistiche anonime aggregate (Ruolo C).

Espone il router FastAPI per:
- GET /api/dashboard/stats

Solo contatori anonimi aggregati (nessun identificativo personale).
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from backend.training.generator import TRICKS
from backend.training.quiz import GLOBAL_STATS

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

# Dati sintetici dimostrativi usati solo se non ci sono ancora risposte live,
# così la dashboard aziendale è subito leggibile durante la demo.
_DEMO_SEED_BY_TRICK: dict[str, dict[str, int]] = {
    "homoglyph": {"answered": 42, "errors": 24},
    "brand_in_subdomain": {"answered": 38, "errors": 19},
    "brand_with_extra_words": {"answered": 45, "errors": 16},
    "typo": {"answered": 40, "errors": 13},
    "suspicious_tld": {"answered": 36, "errors": 10},
    "many_hyphens": {"answered": 34, "errors": 7},
    "official_domain": {"answered": 90, "errors": 21},
}

_DEMO_SEED_BY_PROFILE: dict[str, dict[str, int]] = {
    "senior": {"answered": 120, "correct": 70},
    "giovane": {"answered": 110, "correct": 75},
    "esperto": {"answered": 95, "correct": 70},
}

_TRICK_LABELS: dict[str, str] = {
    "typo": "Lettere scambiate o mancanti (typosquatting)",
    "homoglyph": "Caratteri sosia (es. 0 al posto di o)",
    "brand_in_subdomain": "Marchio nel sottodominio",
    "brand_with_extra_words": "Marchio con parole esca (-verifica, -rimborsi)",
    "suspicious_tld": "Estensione dominio sospetta (.top, .xyz, ...)",
    "many_hyphens": "Troppi trattini nel dominio",
    "official_domain": "Messaggi veri scambiati per truffe",
}


def _rate(errors: int, answered: int) -> float:
    return round(errors / answered, 3) if answered > 0 else 0.0


@router.get("/stats")
def get_dashboard_stats(
    include_demo_seed: bool = Query(default=True),
) -> dict[str, Any]:
    """Restituisce statistiche anonime aggregate per trucco e profilo."""
    live_total = sum(v["answered"] for v in GLOBAL_STATS["by_profile"].values())
    use_seed = include_demo_seed and live_total == 0

    by_trick_list: list[dict[str, Any]] = []
    for trick in (*TRICKS, "official_domain"):
        src = _DEMO_SEED_BY_TRICK[trick] if use_seed else GLOBAL_STATS["by_trick"][trick]
        answered = src["answered"]
        errors = src["errors"]
        by_trick_list.append(
            {
                "trick": trick,
                "label": _TRICK_LABELS.get(trick, trick),
                "answered": answered,
                "errors": errors,
                "error_rate": _rate(errors, answered),
            }
        )

    by_trick_list.sort(key=lambda x: (-x["error_rate"], -x["errors"]))

    by_profile_out: dict[str, dict[str, Any]] = {}
    total_answered = 0
    total_correct = 0
    for profile in ("senior", "giovane", "esperto"):
        src = _DEMO_SEED_BY_PROFILE[profile] if use_seed else GLOBAL_STATS["by_profile"][profile]
        answered = src["answered"]
        correct = src["correct"]
        errors = max(0, answered - correct)
        total_answered += answered
        total_correct += correct
        by_profile_out[profile] = {
            "answered": answered,
            "correct": correct,
            "errors": errors,
            "error_rate": _rate(errors, answered),
        }

    total_errors = max(0, total_answered - total_correct)
    most_dangerous = next(
        (x for x in by_trick_list if x["errors"] > 0 and x["trick"] != "official_domain"), None
    )

    recommended = (
        f"Allenamento prioritario consigliato su: {most_dangerous['label']} "
        f"(tasso di errore {round(most_dangerous['error_rate'] * 100)}%)."
        if most_dangerous
        else "Nessun dato sufficiente: avvia una sessione di allenamento."
    )

    return {
        "source": "demo_seed" if use_seed else "live",
        "total_answers": total_answered,
        "total_errors": total_errors,
        "error_rate": _rate(total_errors, total_answered),
        "most_dangerous_trick": most_dangerous,
        "by_trick": by_trick_list,
        "by_profile": by_profile_out,
        "recommended_training": recommended,
    }
