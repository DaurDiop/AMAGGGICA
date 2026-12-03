"""Addestra la regressione logistica: python -m backend.ml.train"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import joblib
import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.preprocessing import StandardScaler

from backend.core.brands import DATA_DIR
from backend.ml.build_dataset import SEED, build
from backend.ml.features import NUMERIC, extract

MODEL_FILE = DATA_DIR / "model.joblib"
INFO_FILE = DATA_DIR / "model_info.json"
EXTENSION_MODEL_FILE = DATA_DIR.parent / "extension" / "model.json"


def fit(texts, nums, y):
    vec = TfidfVectorizer(
        analyzer="char", ngram_range=(3, 5), min_df=3, max_features=4000, lowercase=False
    )
    scaler = StandardScaler()
    x = hstack([vec.fit_transform(texts), csr_matrix(scaler.fit_transform(nums))]).tocsr()
    clf = LogisticRegression(max_iter=2000, class_weight="balanced").fit(x, y)
    return vec, scaler, clf


def probabilities(model, texts, nums):
    vec, scaler, clf = model
    x = hstack([vec.transform(texts), csr_matrix(scaler.transform(nums))]).tocsr()
    return clf.predict_proba(x)[:, 1]


def export(model) -> dict:
    """Solo liste e numeri: il file si legge con qualsiasi versione di scikit-learn."""
    vec, scaler, clf = model
    weights = clf.coef_[0].tolist()
    grams = vec.get_feature_names_out().tolist()
    n = len(grams)
    return {
        "ngrams": {g: [float(i), w] for g, i, w in zip(grams, vec.idf_, weights[:n])},
        "numeric": [
            {"name": name, "mean": float(m), "scale": float(s), "weight": w}
            for name, m, s, w in zip(NUMERIC, scaler.mean_, scaler.scale_, weights[n:])
        ],
        "intercept": float(clf.intercept_[0]),
    }


def write_extension_model(data: dict) -> None:
    EXTENSION_MODEL_FILE.parent.mkdir(parents=True, exist_ok=True)
    EXTENSION_MODEL_FILE.write_text(
        json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8"
    )


def main() -> dict:
    rows = build()
    texts, nums = zip(*(extract(u) for u, _, _ in rows))
    texts, nums = np.array(texts, dtype=object), np.array(nums)
    y = np.array([label for _, label, _ in rows])
    groups = np.array([g for _, _, g in rows], dtype=object)

    train, test = train_test_split(np.arange(len(y)), test_size=0.2, random_state=SEED, stratify=y)
    model = fit(texts[train], nums[train], y[train])
    predicted = (probabilities(model, texts[test], nums[test]) >= 0.5).astype(int)
    accuracy = accuracy_score(y[test], predicted)
    print(f"Esempi: {len(y)} ({y.sum()} truffe, {(1 - y).sum()} legittimi)")
    print(f"Accuratezza (test 20%): {accuracy:.4f}")
    print("Matrice di confusione [righe: vero 0/1, colonne: previsto 0/1]:")
    print(confusion_matrix(y[test], predicted))

    # Prova più severa: marchi e parole mai visti in addestramento.
    a, b = next(GroupShuffleSplit(1, test_size=0.2, random_state=SEED).split(texts, y, groups))
    unseen = (probabilities(fit(texts[a], nums[a], y[a]), texts[b], nums[b]) >= 0.5).astype(int)
    print(f"Accuratezza su nomi mai visti: {accuracy_score(y[b], unseen):.4f}")

    data = export(model)
    joblib.dump(data, MODEL_FILE, compress=3)
    write_extension_model(data)
    info = {
        "trained_on": int(len(train)),
        "accuracy": round(float(accuracy), 4),
        "features": len(data["ngrams"]) + len(data["numeric"]),
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    INFO_FILE.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(info)
    return info


if __name__ == "__main__":
    main()
