"""Previsione: probabilità di truffa e motivi, in millisecondi e senza scikit-learn."""
from __future__ import annotations

import logging
import math
from collections import Counter
from functools import lru_cache

import joblib

from backend.core.brands import DATA_DIR
from backend.ml.features import extract, ngram_label, numeric_label

log = logging.getLogger(__name__)
MODEL_FILE = DATA_DIR / "model.joblib"
TOP = 5


@lru_cache(maxsize=1)
def load_model():
    if not MODEL_FILE.is_file():
        log.warning("Modello assente: esegui python -m backend.ml.train")
        return None
    return joblib.load(MODEL_FILE)


def _ngram_contributions(text: str, table: dict) -> dict:
    counts = Counter(text[i:i + n] for n in (3, 4, 5) for i in range(len(text) - n + 1))
    tfidf = {g: c * table[g][0] for g, c in counts.items() if g in table}
    norm = math.sqrt(sum(v * v for v in tfidf.values())) or 1.0
    return {g: v / norm * table[g][1] for g, v in tfidf.items()}


def predict(url: str):
    """{"probability", "top_features"} oppure None se il modello manca."""
    model = load_model()
    if model is None:
        return None
    text, values = extract(url)
    grams = _ngram_contributions(text, model["ngrams"])
    numbers = [
        (f["name"], v, (v - f["mean"]) / f["scale"] * f["weight"])
        for f, v in zip(model["numeric"], values)
    ]
    z = model["intercept"] + sum(grams.values()) + sum(c for _, _, c in numbers)
    probability = 1 / (1 + math.exp(-max(-60.0, min(60.0, z))))

    ranked = [(numeric_label(n, v), c, None) for n, v, c in numbers]
    ranked += [(ngram_label(g), c, g) for g, c in grams.items() if g.strip("^$.")]
    ranked.sort(key=lambda item: -abs(item[1]))
    top, used = [], []
    for label, contribution, gram in ranked:
        if gram and any(gram in u or u in gram for u in used):
            continue  # pezzi sovrapposti della stessa parola
        if gram:
            used.append(gram)
        top.append({"feature": label, "contribution": round(contribution, 3)})
        if len(top) == TOP:
            break
    return {"probability": round(probability, 4), "top_features": top}
