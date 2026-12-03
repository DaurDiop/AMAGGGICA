"""Una funzione per regola: ricevono l'indirizzo già scomposto, restituiscono un segnale o None."""
from __future__ import annotations

import re

from . import feeds
from .brands import SUSPICIOUS_TLDS, TRUSTED_TLDS, find_matches, official_brand
from .homoglyphs import has_mixed_scripts

WEIGHTS = {
    "typo": 30, "homoglyph": 35, "punycode": 35, "brand_in_subdomain": 35,
    "brand_with_extra_words": 30, "suspicious_tld": 15, "unusual_tld": 15, "many_hyphens": 10, "ip_address": 30,
    "url_shortener": 15, "public_feed_match": 50, "official_domain": 0,
}
SHORTENERS = frozenset("bit.ly tinyurl.com cutt.ly t.co ow.ly rb.gy is.gd shorturl.at".split())


def _signal(rule: str, label: str, detail: str) -> dict:
    return {"id": rule, "label": label, "weight": WEIGHTS[rule], "detail": detail}


def _first(matches, kind):
    return next((m for m in matches if m.kind == kind), None)


def rule_typo(p, matches):
    m = _first(matches, "typo")
    if m:
        return _signal("typo", f"Somiglia a '{m.keyword}', ma ha lettere sbagliate", m.candidate)


def rule_homoglyph(p, matches):
    m = _first(matches, "homoglyph")
    if m:
        return _signal(
            "homoglyph", f"Usa caratteri simili per sembrare '{m.keyword}'", m.candidate
        )
    for label in [p.domain_label] + p.sub_labels:
        if has_mixed_scripts(label):
            return _signal("homoglyph", "Mescola lettere di alfabeti diversi", label)


def rule_punycode(p, matches):
    label = next((x for x in p.host.split(".") if x.startswith("xn--")), None)
    if label:
        return _signal("punycode", "Nasconde caratteri speciali nell'indirizzo", label)


def rule_brand_in_subdomain(p, matches):
    m = _first(matches, "subdomain")
    if m:
        return _signal(
            "brand_in_subdomain",
            f"Il nome '{m.keyword}' compare, ma il sito appartiene a un altro dominio", m.label,
        )


def rule_brand_with_extra_words(p, matches):
    m = _first(matches, "extra")
    if m:
        return _signal(
            "brand_with_extra_words",
            f"Usa il nome '{m.keyword}' in un dominio che non è quello ufficiale", m.label,
        )


def rule_suspicious_tld(p, matches):
    if p.tld in SUSPICIOUS_TLDS:
        return _signal(
            "suspicious_tld", "Finale del dominio spesso usata nelle truffe", f".{p.tld}"
        )


def rule_unusual_tld(p, matches):
    # Gli accorciatori (bit.ly) hanno già il loro segnale; un dominio ufficiale non è insolito.
    if not p.suffix or p.registered_domain in SHORTENERS or official_brand(p.registered_domain):
        return None
    # Conta l'ultima parte: gov.it resta un .it.
    if p.tld not in TRUSTED_TLDS and p.tld not in SUSPICIOUS_TLDS:
        return _signal(
            "unusual_tld", "Finale del dominio insolita: verifica con attenzione", f".{p.tld}"
        )


def rule_many_hyphens(p, matches):
    # Si contano in tutto il nome del sito; i trattini tecnici di xn-- spariscono con la decodifica.
    n = 0 if p.is_ip else p.decoded_host.count("-")
    if n >= 2:
        return _signal("many_hyphens", "Troppi trattini nell'indirizzo", str(n))


def rule_ip_address(p, matches):
    if p.is_ip:
        return _signal(
            "ip_address", "Al posto del nome c'è un indirizzo numerico", p.host.replace(".", "[.]")
        )


def rule_url_shortener(p, matches):
    if p.registered_domain in SHORTENERS:
        return _signal(
            "url_shortener", "Link accorciato: la destinazione è nascosta",
            p.registered_domain.replace(".", "[.]"),
        )


def rule_public_feed_match(p, matches):
    if feeds.is_listed(p):
        return _signal(
            "public_feed_match", "Presente nelle liste pubbliche di siti pericolosi",
            p.host.replace(".", "[.]"),
        )


def rule_official_domain(p, matches):
    brand = official_brand(p.registered_domain)
    if brand:
        return _signal("official_domain", f"Dominio ufficiale di {brand.name}", p.registered_domain)


RULES = (
    rule_typo, rule_homoglyph, rule_punycode, rule_brand_in_subdomain, rule_brand_with_extra_words,
    rule_suspicious_tld, rule_unusual_tld, rule_many_hyphens, rule_ip_address, rule_url_shortener,
    rule_public_feed_match, rule_official_domain,
)


def url_signals(p, matches=None) -> list:
    matches = find_matches(p) if matches is None else matches
    return [s for s in (rule(p, matches) for rule in RULES) if s]


# ------------------------------------------------------------ segnali del testo
def _words(spec: str) -> list:
    """Ogni voce è `parola:variante1,variante2`; nel risultato compare la parola base."""
    out = []
    for item in spec.split():
        base, _, variants = item.partition(":")
        forms = "|".join([base] + [v for v in variants.split(",") if v])
        out.append((base, re.compile(rf"\b(?:{forms})\b")))
    return out


TEXT_RULES = {
    "bait_keywords": _words(
        """sblocca:sbloccare,sblocco verifica:verificare,verifichi conferma:confermare,confermi
        aggiorna:aggiornare,aggiorni sospeso:sospesa,sospesi,sospese
        bloccato:bloccata,bloccati,bloccate giacenza pacco:pacchi rimborso:rimborsi multa:multe
        sanzione:sanzioni scadenza premio:premi vincita:vincite accredito:accrediti codice:codici
        password clicca:cliccare,clicchi"""
    ),
    "urgency": [
        ("urgente", re.compile(r"\burgent[ei]\b")),
        (None, re.compile(r"\bentro (?:le )?\d+ ore\b")),
        ("immediatamente", re.compile(r"\bimmediatamente\b")),
        ("ultimo avviso", re.compile(r"\bultimo avviso\b")),
        ("oggi stesso", re.compile(r"\boggi stesso\b")),
    ],
    "money_request": _words("bonifico:bonifici ricarica:ricariche pagamento:pagamenti iban carta:carte"),
    "authority": [
        ("carabinieri", re.compile(r"\bcarabinieri\b")),
        ("polizia", re.compile(r"\bpolizia\b")),
        ("agenzia delle entrate", re.compile(r"\bagenzia delle entrate\b")),
        ("tribunale", re.compile(r"\btribunale\b")),
    ],
}


def text_signals(text: str) -> list:
    """Segnali nel testo del messaggio (da passare senza gli URL)."""
    clean = re.sub(r"\s+", " ", text.lower())
    out = []
    for rule, patterns in TEXT_RULES.items():
        found = []
        for name, rx in patterns:
            m = rx.search(clean)
            if m:
                found.append(name or m.group(0))
        if found:
            out.append({"id": rule, "detail": found})
    return out


def text_bonus(signals: list) -> int:
    return min(20, 5 * len(signals))
