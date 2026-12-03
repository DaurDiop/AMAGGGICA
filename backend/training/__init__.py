"""Modulo Allenamento (Ruolo C): generatore di domini sosia, quiz, quiz dal vivo e dashboard."""
from backend.training.dashboard import router as dashboard_router
from backend.training.live import router as live_router
from backend.training.quiz import router as quiz_router

TRAINING_ROUTERS = (quiz_router, live_router, dashboard_router)

__all__ = [
    "quiz_router",
    "live_router",
    "dashboard_router",
    "TRAINING_ROUTERS",
]
