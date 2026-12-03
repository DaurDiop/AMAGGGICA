"""Generatore deterministico di domini sosia per allenamento e addestramento ML.

Solo dati sintetici. Gli URL generati non vengono mai visitati e sono sempre
disponibili anche in forma disinnescata (url_safe).
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

TRICKS: tuple[str, ...] = (
    "typo",
    "homoglyph",
    "brand_in_subdomain",
    "brand_with_extra_words",
    "suspicious_tld",
    "many_hyphens",
)

SUSPICIOUS_TLDS: tuple[str, ...] = (
    "top",
    "xyz",
    "click",
    "shop",
    "online",
    "live",
    "icu",
    "buzz",
    "cfd",
    "sbs",
    "info",
)

COMMON_TLDS: tuple[str, ...] = ("com", "net", "org", "it", "eu")

EXTRA_WORDS: tuple[str, ...] = (
    "verifica",
    "rimborsi",
    "assistenza",
    "sicurezza",
    "accesso",
    "servizi",
    "conferma",
    "sblocco",
    "clienti",
    "pacchi",
    "supporto",
    "account",
)

SUBDOMAIN_HOSTS: tuple[str, ...] = (
    "giacenza-pacchi",
    "verifica-conto",
    "servizi-online",
    "area-clienti",
    "portale-sicuro",
    "conferma-dati",
    "controllo-accesso",
    "notifica-urgente",
)

PATHS: tuple[str, ...] = (
    "/login",
    "/verifica",
    "/conferma",
    "/ritiro",
    "/accesso",
    "/sblocco",
    "/rimborso",
    "/area-clienti",
)

HOMOGLYPH_MAP: dict[str, tuple[str, ...]] = {
    "o": ("0",),
    "l": ("1", "i"),
    "i": ("1", "l"),
    "e": ("3",),
    "a": ("4",),
    "s": ("5",),
    "m": ("rn",),
    "w": ("vv",),
}

# Fallback locale nel caso data/brands.json non sia ancora presente nella repo.
DEFAULT_BRANDS: list[dict[str, str]] = [
    {"name": "Poste Italiane", "official_domain": "poste.it"},
    {"name": "INPS", "official_domain": "inps.it"},
    {"name": "Intesa Sanpaolo", "official_domain": "intesasanpaolo.com"},
    {"name": "UniCredit", "official_domain": "unicredit.it"},
    {"name": "Agenzia delle Entrate", "official_domain": "agenziaentrate.gov.it"},
    {"name": "PagoPA", "official_domain": "pagopa.it"},
    {"name": "BRT", "official_domain": "brt.it"},
    {"name": "DHL", "official_domain": "dhl.com"},
    {"name": "GLS", "official_domain": "gls-italy.com"},
    {"name": "Amazon", "official_domain": "amazon.it"},
    {"name": "PayPal", "official_domain": "paypal.com"},
    {"name": "Netflix", "official_domain": "netflix.com"},
    {"name": "Enel", "official_domain": "enel.it"},
    {"name": "TIM", "official_domain": "tim.it"},
    {"name": "Aruba", "official_domain": "aruba.it"},
    {"name": "Banca Esempio", "official_domain": "bancaesempio.it"},
]

_DEFAULT_BRANDS_PATH = Path(__file__).resolve().parents[2] / "data" / "brands.json"


def load_brands(path: Path | str | None = None) -> list[dict[str, str]]:
    """Carica i marchi da data/brands.json; usa DEFAULT_BRANDS come fallback."""
    target = Path(path) if path is not None else _DEFAULT_BRANDS_PATH
    if not target.exists():
        return [dict(b) for b in DEFAULT_BRANDS]

    try:
        raw: Any = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return [dict(b) for b in DEFAULT_BRANDS]

    items = raw.get("brands", []) if isinstance(raw, dict) else raw
    brands: list[dict[str, str]] = []
    if isinstance(items, list):
        for entry in items:
            if not isinstance(entry, dict):
                continue
            name = entry.get("name")
            domain = entry.get("official_domain") or entry.get("domain")
            if name and domain:
                brands.append({"name": str(name), "official_domain": str(domain).lower().strip()})
    return brands or [dict(b) for b in DEFAULT_BRANDS]


def defang_url(url: str) -> str:
    """Disinnesca un URL per renderlo non cliccabile (es. hxxps://esempio[.]com/x)."""
    safe = url.strip()
    if safe.lower().startswith("https://"):
        prefix, rest = "hxxps://", safe[8:]
    elif safe.lower().startswith("http://"):
        prefix, rest = "hxxp://", safe[7:]
    else:
        prefix, rest = "", safe

    if "/" in rest:
        host, path = rest.split("/", 1)
        path = "/" + path
    else:
        host, path = rest, ""

    if "." in host:
        head, tld = host.rsplit(".", 1)
        host = f"{head}[.]{tld}"

    return f"{prefix}{host}{path}"


def _split_domain(official_domain: str) -> tuple[str, str]:
    """Separa etichetta principale e suffisso (es. 'poste.it' -> ('poste', 'it'))."""
    clean = official_domain.lower().strip()
    if clean.startswith("www."):
        clean = clean[4:]
    parts = clean.split(".", 1)
    if len(parts) == 1:
        return parts[0], "it"
    return parts[0], parts[1]


def _make_typo(label: str, rng: random.Random) -> str:
    """Introduce un errore di battitura: scambio, omissione o raddoppio."""
    if len(label) < 3:
        return label + label[-1]

    ops = ["double"]
    if len(label) >= 4:
        ops.extend(["swap", "omit"])
    op = rng.choice(ops)

    if op == "swap":
        idx = rng.randint(0, len(label) - 2)
        if label[idx] == label[idx + 1]:
            return label[:idx] + label[idx] + label[idx:]
        return label[:idx] + label[idx + 1] + label[idx] + label[idx + 2 :]
    if op == "omit":
        idx = rng.randint(1, len(label) - 2)
        return label[:idx] + label[idx + 1 :]
    # double
    idx = rng.randint(0, len(label) - 1)
    return label[:idx] + label[idx] + label[idx:]


def _make_homoglyph(label: str, rng: random.Random) -> str:
    """Sostituisce uno o due caratteri con omoglifi visivamente simili."""
    candidates = [i for i, ch in enumerate(label) if ch in HOMOGLYPH_MAP]
    if not candidates:
        return f"{label}1"

    chars = list(label)
    count = 1 if len(candidates) == 1 else rng.choice((1, 2))
    for idx in rng.sample(candidates, k=count):
        chars[idx] = rng.choice(HOMOGLYPH_MAP[chars[idx]])
    return "".join(chars)


def _generate_domain_for_trick(official_domain: str, trick: str, rng: random.Random) -> str:
    label, suffix = _split_domain(official_domain)

    if trick == "typo":
        mutated = _make_typo(label, rng)
        if mutated == label:
            mutated = label + label[-1]
        return f"{mutated}.{suffix}"

    if trick == "homoglyph":
        mutated = _make_homoglyph(label, rng)
        if mutated == label:
            mutated = f"{label}0"
        return f"{mutated}.{suffix}"

    if trick == "brand_in_subdomain":
        host = rng.choice(SUBDOMAIN_HOSTS)
        tld = rng.choice(SUSPICIOUS_TLDS + ("com", "net"))
        sub = rng.choice((label, f"{label}-it", official_domain))
        return f"{sub}.{host}.{tld}"

    if trick == "brand_with_extra_words":
        word = rng.choice(EXTRA_WORDS)
        tld = rng.choice(COMMON_TLDS)
        pattern = rng.choice((f"{label}-{word}", f"{word}-{label}"))
        return f"{pattern}.{tld}"

    if trick == "suspicious_tld":
        tld = rng.choice(SUSPICIOUS_TLDS)
        return f"{label}.{tld}"

    if trick == "many_hyphens":
        w1, w2 = rng.sample(EXTRA_WORDS, k=2)
        tld = rng.choice(COMMON_TLDS + SUSPICIOUS_TLDS[:4])
        return f"{label}-{w1}-{w2}.{tld}"

    raise ValueError(f"Trucco non supportato: {trick}")


def generate_lookalike(
    brand: dict[str, str],
    trick: str | None = None,
    rng: random.Random | None = None,
    with_path: bool = True,
) -> dict[str, Any]:
    """Genera un singolo dominio sosia etichettato per un marchio."""
    r = rng or random.Random()
    chosen_trick = trick or r.choice(TRICKS)
    official_domain = brand["official_domain"].lower().strip()
    domain = _generate_domain_for_trick(official_domain, chosen_trick, r)
    path = r.choice(PATHS) if with_path else ""
    url = f"https://{domain}{path}"
    return {
        "domain": domain,
        "url": url,
        "url_safe": defang_url(url),
        "trick": chosen_trick,
        "brand": brand["name"],
        "official_domain": official_domain,
        "is_scam": True,
    }


def generate_legitimate(
    brand: dict[str, str],
    rng: random.Random | None = None,
    with_path: bool = True,
) -> dict[str, Any]:
    """Genera un URL legittimo basato sul dominio ufficiale del marchio."""
    r = rng or random.Random()
    official_domain = brand["official_domain"].lower().strip()
    path = r.choice(("/area-clienti", "/servizi", "/contatti", "")) if with_path else ""
    url = f"https://{official_domain}{path}"
    return {
        "domain": official_domain,
        "url": url,
        "url_safe": defang_url(url),
        "trick": "official_domain",
        "brand": brand["name"],
        "official_domain": official_domain,
        "is_scam": False,
    }


def generate_for_brand(
    brand: dict[str, str],
    per_trick: int = 3,
    seed: int | None = None,
    with_path: bool = True,
) -> list[dict[str, Any]]:
    """Genera domini sosia su tutti i trucchi per un singolo marchio."""
    rng = random.Random(seed)
    seen: set[str] = set()
    results: list[dict[str, Any]] = []
    for trick in TRICKS:
        attempts = 0
        created = 0
        while created < per_trick and attempts < per_trick * 6:
            attempts += 1
            item = generate_lookalike(brand, trick=trick, rng=rng, with_path=with_path)
            if item["domain"] in seen or item["domain"] == brand["official_domain"]:
                continue
            seen.add(item["domain"])
            results.append(item)
            created += 1
    return results


def generate_lookalikes(name: str, per_trick: int = 8, seed: int = 42) -> list[dict[str, Any]]:
    """Sosia di un marchio dato il nome (usato da backend/ml/build_dataset.py)."""
    wanted = name.strip().lower()
    for brand in load_brands():
        if brand["name"].lower() == wanted:
            return generate_for_brand(brand, per_trick=per_trick, seed=seed, with_path=False)
    return []


def generate_dataset(
    n_per_brand_per_trick: int = 10,
    seed: int = 42,
    brands: list[dict[str, str]] | None = None,
    with_path: bool = False,
) -> list[dict[str, Any]]:
    """Genera un dataset di domini sosia etichettati (pronto per backend/ml/build_dataset.py)."""
    rng = random.Random(seed)
    brand_list = brands if brands is not None else load_brands()
    seen: set[str] = set()
    dataset: list[dict[str, Any]] = []
    for brand in brand_list:
        for trick in TRICKS:
            attempts = 0
            created = 0
            while created < n_per_brand_per_trick and attempts < n_per_brand_per_trick * 8:
                attempts += 1
                item = generate_lookalike(brand, trick=trick, rng=rng, with_path=with_path)
                if item["domain"] in seen or item["domain"] == brand["official_domain"]:
                    continue
                seen.add(item["domain"])
                dataset.append(item)
                created += 1
    return dataset


if __name__ == "__main__":
    sample_brands = load_brands()[:2]
    for b in sample_brands:
        print(f"=== {b['name']} ({b['official_domain']}) ===")
        for ex in generate_for_brand(b, per_trick=1, seed=42):
            print(f"  [{ex['trick']:22s}] {ex['url_safe']}")
    ds = generate_dataset(n_per_brand_per_trick=5, seed=42)
    print(f"\nDataset generato: {len(ds)} domini sosia unici su {len(load_brands())} marchi.")
