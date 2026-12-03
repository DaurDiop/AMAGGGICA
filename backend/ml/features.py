"""Caratteristiche di un URL, calcolate solo dalla stringa."""
from __future__ import annotations

import math
from collections import Counter

from backend.core.brands import SUSPICIOUS_TLDS, find_matches, parse_url

NUMERIC = (
    "lunghezza", "trattini", "cifre", "sottodomini", "tld_sospetto", "marchio_fuori",
    "entropia", "punycode", "ip",
)


def domain_text(p) -> str:
    """Testo per gli n-grammi: ^ e $ segnano inizio e fine del dominio."""
    return f"^{p.decoded_host}$"


def entropy(text: str) -> float:
    n = len(text) or 1
    return -sum(c / n * math.log2(c / n) for c in Counter(text).values())


def numeric(p) -> list:
    host = p.decoded_host
    return [float(x) for x in (
        len(host), host.count("-"), sum(c.isdigit() for c in host), len(p.sub_labels),
        p.tld in SUSPICIOUS_TLDS, bool(find_matches(p)), entropy(p.domain_label or host),
        any(x.startswith("xn--") for x in p.host.split(".")), p.is_ip,
    )]


def extract(url: str):
    p = parse_url(url)
    return domain_text(p), numeric(p)


def numeric_label(name: str, value: float) -> str:
    """Frase leggibile per una caratteristica numerica."""
    n = int(value)
    return {
        "lunghezza": f"lunghezza dell'indirizzo: {n} caratteri",
        "trattini": f"trattini nell'indirizzo: {n}",
        "cifre": f"cifre nell'indirizzo: {n}",
        "sottodomini": f"sottodomini: {n}",
        "tld_sospetto": "finale del dominio sospetto" if n else "finale del dominio non sospetto",
        "marchio_fuori": "imita un marchio fuori dal suo dominio ufficiale" if n
        else "non imita marchi noti",
        "entropia": f"varietà dei caratteri: {value:.1f}",
        "punycode": "caratteri speciali nascosti (xn--)" if n else "nessun carattere nascosto",
        "ip": "numeri al posto del nome del sito" if n else "ha un nome e non solo numeri",
    }[name]


def ngram_label(gram: str) -> str:
    core = gram.strip("^$")
    if gram.startswith("^"):
        return f"inizia con '{core}'"
    if gram.endswith("$"):
        return f"finisce con '{core}'"
    return f"contiene '{core}'"
