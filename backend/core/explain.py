"""Spiegazioni da template: una per trucco e per profilo."""
from __future__ import annotations

import logging

from . import llm

log = logging.getLogger(__name__)

PROFILES = ("senior", "giovane", "esperto")

OPENINGS = {
    "rosso": {
        "senior": "Attenzione: con ogni probabilità è una truffa. Non cliccare.",
        "giovane": "Fake quasi sicuro.",
        "esperto": "Rischio alto ({score}/100).",
    },
    "giallo": {
        "senior": "Attenzione: questo messaggio è sospetto. Meglio non fidarsi.",
        "giovane": "Qualcosa non torna.",
        "esperto": "Rischio medio ({score}/100).",
    },
    "verde": {
        "senior": "Non ho trovato pericoli gravi, ma resta prudente.",
        "giovane": "Niente di grave, ma occhi aperti.",
        "esperto": "Rischio basso ({score}/100).",
    },
}

TEMPLATES = {
    "typo": {
        "senior": "L'indirizzo {dominio} sembra quello di {marchio}, ma ha qualche lettera sbagliata.",
        "giovane": "Guarda bene: {dominio} non è {marchio}, ci sono lettere cambiate.",
        "esperto": "Typosquatting su {marchio} (similarità {sim}%). Dominio registrato: {dominio}.",
    },
    "homoglyph": {
        "senior": "Nell'indirizzo ci sono caratteri scelti per ingannare l'occhio, come uno zero al posto di una o.",
        "giovane": "Trucco ottico: in {dominio} ci sono caratteri che sembrano altri.",
        "esperto": "Omoglifi nell'indirizzo (elemento: {dettaglio}). Dominio registrato: {dominio}.",
    },
    "punycode": {
        "senior": "L'indirizzo usa caratteri speciali nascosti, che possono imitare lettere normali.",
        "giovane": "Quel xn-- nasconde caratteri speciali: può sembrare un altro sito.",
        "esperto": "Dominio internazionalizzato in punycode ({dettaglio}): possibile attacco IDN.",
    },
    "brand_in_subdomain": {
        "senior": "Compare il nome di {marchio}, ma il vero proprietario del sito è {dominio}.",
        "giovane": "C'è scritto {marchio}, ma il sito vero è {dominio}: conta solo la parte finale.",
        "esperto": "Marchio nel sottodominio ({dettaglio}); il dominio registrato è {dominio}.",
    },
    "brand_with_extra_words": {
        "senior": "Il nome di {marchio} è usato dentro un indirizzo che non è quello ufficiale: {dominio}.",
        "giovane": "{dominio} usa il nome di {marchio}, ma non è il suo sito.",
        "esperto": "Combosquatting su {marchio}. Dominio registrato: {dominio}.",
    },
    "suspicious_tld": {
        "senior": "La parte finale dell'indirizzo ({dettaglio}) è spesso usata nelle truffe.",
        "giovane": "Quel {dettaglio} alla fine è un classico delle truffe.",
        "esperto": "TLD ad alto tasso di abuso: {dettaglio}.",
    },
    "unusual_tld": {
        "senior": "La parte finale dell'indirizzo ({dettaglio}) è poco comune: controlla con attenzione.",
        "giovane": "Quel {dettaglio} alla fine è insolito: controlla bene.",
        "esperto": "TLD fuori dagli elenchi dei più comuni: {dettaglio}.",
    },
    "many_hyphens": {
        "senior": "L'indirizzo ha molti trattini: i siti falsi li usano per sembrare veri.",
        "giovane": "Troppi trattini nel link: puzza di fake.",
        "esperto": "Numero di trattini anomalo nell'host: {dettaglio}.",
    },
    "ip_address": {
        "senior": "Al posto del nome del sito ci sono solo numeri: non si capisce di chi sia.",
        "giovane": "Solo numeri al posto del nome: un sito serio non fa così.",
        "esperto": "Host espresso come indirizzo IP ({dettaglio}), nessun dominio verificabile.",
    },
    "url_shortener": {
        "senior": "È un link accorciato: non si vede dove porta davvero.",
        "giovane": "Link accorciato: non sai dove finisci.",
        "esperto": "URL shortener ({dettaglio}): destinazione non verificabile dalla stringa.",
    },
    "public_feed_match": {
        "senior": "Questo indirizzo è già stato segnalato come pericoloso.",
        "giovane": "È già in una lista di siti pericolosi.",
        "esperto": "Presente in un feed pubblico (URLhaus/OpenPhish): {dettaglio}.",
    },
    "official_domain": {
        "senior": "L'indirizzo è quello ufficiale di {marchio}. Non dare comunque mai codici o password a chi te li chiede.",
        "giovane": "È il sito ufficiale di {marchio}. Occhio comunque a chi ti chiede codici.",
        "esperto": "Dominio ufficiale di {marchio}: {dominio}. Il controllo riguarda il dominio, non il contenuto.",
    },
    "ml_only": {
        "senior": "L'indirizzo {dominio} somiglia a quelli usati nelle truffe.",
        "giovane": "{dominio} ha l'aria dei link truffa.",
        "esperto": "Nessuna regola decisiva attivata; probabilità ML {prob}% su {dominio}.",
    },
    "nothing": {
        "senior": "Nell'indirizzo {dominio} non ho riconosciuto trucchi noti.",
        "giovane": "In {dominio} non vedo trucchi noti.",
        "esperto": "Nessuna regola attivata su {dominio}.",
    },
    "text_only": {
        "senior": "Non c'è un link, ma il messaggio usa {segnali}, come fanno spesso i truffatori.",
        "giovane": "Niente link, però il messaggio usa {segnali}: tattica da truffa.",
        "esperto": "Nessun URL. Segnali di ingegneria sociale: {segnali}.",
    },
    "text_clean": {
        "senior": "Non c'è un link e non ho trovato frasi tipiche delle truffe.",
        "giovane": "Niente link e niente frasi da truffa.",
        "esperto": "Nessun URL e nessun segnale testuale.",
    },
}

# Dal trucco più importante al meno importante.
PRIORITY = (
    "public_feed_match", "homoglyph", "typo", "brand_in_subdomain", "brand_with_extra_words",
    "punycode", "ip_address", "url_shortener", "suspicious_tld", "unusual_tld", "many_hyphens",
)
NEEDS_BRAND = {"typo", "brand_in_subdomain", "brand_with_extra_words"}

TEXT_LABELS = {
    "bait_keywords": "parole esca", "urgency": "fretta", "money_request": "richieste di denaro",
    "authority": "il nome di un'autorità",
}

LAST_STEP = {
    "senior": "Chiama il numero ufficiale o chiedi a una persona di fiducia",
    "giovane": "Blocca il mittente e avvisa chi potrebbe cascarci",
    "esperto": "Segnala il dominio e conserva il messaggio come prova",
}


def _safe(text) -> str:
    return str(text).replace("[.]", ".").replace(".", "[.]")


def _what_to_do(level: str, brand, has_url: bool, profile: str) -> list:
    if level == "verde":
        return ["In caso di dubbio scrivi a mano l'indirizzo del sito ufficiale",
                "Non dare mai password o codici via messaggio"]
    name = f" di {brand['name']}" if brand else ""
    last = LAST_STEP[profile]
    if not has_url and profile == "esperto":
        last = "Verifica il mittente e conserva il messaggio come prova"
    return ["Non cliccare" if has_url else "Non rispondere e non inviare denaro o dati",
            f"Apri l'app ufficiale{name} o scrivi a mano l'indirizzo del sito", last]


def generate_explanation(results: list, text_signals: list, profile: str) -> dict:
    profile = profile if profile in PROFILES else "senior"
    worst = max(results, key=lambda r: r["score"], default=None)
    brand = None
    if worst is None:
        level = "giallo" if len(text_signals) >= 2 else "verde"
        score = 35 if level == "giallo" else 5 * len(text_signals)
        tricks = ["text_only" if text_signals else "text_clean"]
        details, values = {}, {}
    else:
        level, score, brand = worst["level"], worst["score"], worst.get("closest_brand")
        details = {s["id"]: s["detail"] for s in worst["signals"]}
        if "official_domain" in details:
            tricks = ["official_domain"]
        else:
            tricks = [t for t in PRIORITY if t in details and (brand or t not in NEEDS_BRAND)]
            tricks = tricks or ["nothing" if level == "verde" else "ml_only"]
        values = {"dominio": _safe(worst["registered_domain"])}
        if worst.get("ml"):
            values["prob"] = round(worst["ml"]["probability"] * 100)
    values = {
        "dominio": "", "prob": "n.d.", "score": score,
        "marchio": brand["name"] if brand else "un sito noto",
        "sim": brand["similarity"] if brand else 0,
        "segnali": ", ".join(TEXT_LABELS.get(s["id"], s["id"]) for s in text_signals),
        **values,
    }
    parts = []
    if tricks[0] != "official_domain" or profile == "esperto":
        parts.append(OPENINGS[level][profile].format(**values))
    for trick in tricks if profile == "esperto" else tricks[:2]:
        parts.append(TEMPLATES[trick][profile].format(
            **{**values, "dettaglio": _safe(details.get(trick, "")).replace("[.]", ".", 1)
               if trick in ("suspicious_tld", "unusual_tld") else _safe(details.get(trick, ""))}))
    if worst and brand and level != "verde":
        parts.append(f"Il sito ufficiale di {brand['name']} è {brand['official_domain']}.")
    if worst and text_signals and level != "verde":
        parts.append(f"Il messaggio usa anche: {values['segnali']}.")

    text, source = " ".join(parts), "template"
    try:
        facts = {"profilo": profile, "livello": level, "trucchi": tricks,
                 "marchio": brand["name"] if brand else None,
                 "segnali_testo": [s["id"] for s in text_signals]}
        written = llm.cached_text(facts)
        if written:
            text, source = written, "llm"
    except Exception:
        log.warning("LLM non riuscito: resta il template", exc_info=True)
    return {"text": text, "source": source,
            "what_to_do": _what_to_do(level, brand, worst is not None, profile)}
