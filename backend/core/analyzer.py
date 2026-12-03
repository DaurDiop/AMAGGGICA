"""Motore: estrae gli URL, applica regole e ML, calcola il punteggio. Non apre mai gli URL."""
from __future__ import annotations

import logging
import math
import re
import uuid

from .brands import TLD, closest_brand, find_matches, official_brand, parse_url
from .signals import text_bonus, text_signals, url_signals

log = logging.getLogger(__name__)

try:
    from backend.ml.predict import predict
except ImportError as exc:
    log.info("ML non disponibile: %s", exc)
    predict = None

try:
    from backend.core.explain import generate_explanation
except ImportError as exc:
    log.info("Spiegazioni esterne non disponibili: %s", exc)
    generate_explanation = None

MAX_URLS = 50
# Un sito sosia è sempre rosso; un testo senza link con più segnali è almeno giallo.
LOOKALIKE_TRICKS = frozenset(
    {"homoglyph", "typo", "punycode", "brand_in_subdomain", "brand_with_extra_words"}
)
LOOKALIKE_FLOOR = 65
TEXT_ONLY_FLOOR = 35
_INVISIBLE = re.compile("[­​-‏‪-‮⁠-⁤﻿]")
_TRAILING = ".,;:!?…'\"»”’"
_URL_RE = re.compile(
    r"(?P<full>(?:https?|ftp):[/\\]{2}[^\s<>\"«»“”]+)"
    r"|(?<![\w@./-])(?P<bare>(?:(?:[^\W_][\w-]*\.)+[^\W\d_][\w-]*|(?:\d{1,3}\.){3}\d{1,3})"
    r"(?![\w@-])(?::\d{1,5})?(?:[/?#][^\s<>\"«»“”]*)?)",
    re.I,
)


# ----------------------------------------------------------------- estrazione
def clean_text(text: str) -> str:
    """Toglie caratteri invisibili e riporta alla forma normale i link già disinnescati."""
    text = _INVISIBLE.sub("", text.encode("utf-8", "replace").decode("utf-8"))
    text = re.sub(r"[。．｡]", ".", text)
    text = re.sub(r"\[\.\]|\(\.\)|\[dot\]", ".", text, flags=re.I)
    return re.sub(r"\bhxxp(s?)(?=:[/\\]{2})", r"http\1", text, flags=re.I)


def _trim(url: str) -> str:
    while url:
        last = url[-1]
        if last in _TRAILING:
            url = url[:-1]
        elif last in ")]}" and url.count(last) > url.count({")": "(", "]": "[", "}": "{"}[last]):
            url = url[:-1]
        else:
            break
    return url


def _valid_bare(url: str) -> bool:
    p = parse_url(url)
    if p.is_ip:
        parts = p.host.split(".")
        return len(parts) == 4 and all(x.isdigit() and int(x) <= 255 for x in parts)
    if not p.suffix or not p.domain_label or p.registered_domain == p.suffix:
        return False
    # "cliente.Il pacco": spazio dimenticato dopo il punto, non un indirizzo.
    typed_host = re.split(r"[/?#:]", url)[0]
    head, _, tail = typed_host.rpartition(".")
    return not (tail[:1].isupper() and tail[1:].islower() and head[-1:].islower())


def _find_urls(text: str):
    """Coppie (url, posizione) trovate nel testo già ripulito."""
    for m in _URL_RE.finditer(text):
        url = _trim(m.group(0))
        if m.group("full"):
            if parse_url(url).host:
                yield url, (m.start(), m.start() + len(url))
        elif _valid_bare(url):
            yield url, (m.start(), m.start() + len(url))


def _dedupe(urls) -> list:
    seen, out = set(), []
    for url in urls:
        p = parse_url(url)
        key = (p.scheme or "http", p.userinfo, p.host, p.rest.rstrip("/"))
        if key not in seen:
            seen.add(key)
            out.append(url)
    return out


def extract_urls(text: str) -> list:
    """Tutti gli URL del testo, anche senza http://, senza doppioni."""
    return _dedupe(u for u, _ in _find_urls(clean_text(text or "")))


def _urls_from_field(value: str) -> list:
    cleaned = clean_text(value or "").strip()
    if not cleaned:
        return []
    # Un solo indirizzo: va letto intero (es. poste.it@altro.com o localhost:8000).
    if not re.search(r"\s", cleaned):
        has_scheme = re.match(r"(?:https?|ftp):[/\\]{2}", cleaned, re.I)
        p = parse_url(cleaned)
        other_scheme = re.match(r"[a-z][a-z0-9+.-]*:(?!\d)", cleaned, re.I) and not has_scheme
        if p.host and not other_scheme and (has_scheme or "." in p.host or p.host == "localhost"):
            if not re.search(r"https?://", cleaned[8:], re.I):
                return [cleaned]
    return extract_urls(cleaned)


def strip_urls(text: str) -> str:
    cleaned = clean_text(text)
    for _, (start, end) in reversed(list(_find_urls(cleaned))):
        cleaned = cleaned[:start] + " " + cleaned[end:]
    return cleaned


# ---------------------------------------------------------------- disinnesco
def _defang_dots(text: str) -> str:
    """Spezza ogni punto seguito da un finale di dominio valido (poste[.]it)."""
    def repl(m):
        return "[.]" + m.group(1) if TLD.extract_str("x." + m.group(1)).suffix else m.group(0)

    return re.sub(r"(?<=[\w-])\.([\w-]+)", repl, text)


def defang(url: str) -> str:
    """https://a.com -> hxxps://a[.]com"""
    text = re.sub(
        r"https?(?=:|%3a)", lambda m: "hxxps" if len(m.group(0)) == 5 else "hxxp", url, flags=re.I
    )
    text = re.sub(r"ftp(?=:[/\\]{2})", "fxp", text, flags=re.I)
    m = re.match(r"[a-z]+:[/\\]+", text, re.I)
    prefix, body = (m.group(0), text[m.end():]) if m else ("", text)
    cut = re.search(r"[/\\?#]", body)
    authority, rest = (body[: cut.start()], body[cut.start():]) if cut else (body, "")
    if parse_url(url).is_ip:
        authority = authority.replace(".", "[.]")
    else:
        authority = _defang_dots(authority)
        if "." in authority and "[.]" not in authority:
            authority = "[.]".join(authority.rsplit(".", 1))
    return prefix + authority + _defang_dots(rest)


# ----------------------------------------------------------------- punteggio
def level_for(score: int) -> str:
    return "rosso" if score >= 60 else "giallo" if score >= 30 else "verde"


def _run_ml(url: str):
    """Risultato del modello di B, oppure None. Un modello assente o rotto non ferma l'analisi."""
    if predict is None:
        return None
    try:
        out = predict(url)
        if not out:
            return None
        if isinstance(out, dict):
            probability, features = out["probability"], out.get("top_features")
        else:
            probability, features = out
        probability = float(probability)
        if not math.isfinite(probability):
            return None
        top = [
            {"feature": str(f["feature"]), "contribution": float(f["contribution"])}
            for f in features or []
        ]
        top = [f for f in top if math.isfinite(f["contribution"])]
        return {"probability": min(1.0, max(0.0, probability)), "top_features": top}
    except Exception:
        log.warning("Previsione ML non riuscita: uso solo le regole", exc_info=True)
        return None


def analyze_url(url: str, bonus: int = 0) -> dict:
    p = parse_url(url)
    matches = find_matches(p)
    signals = url_signals(p, matches)
    rules_score = min(100, sum(s["weight"] for s in signals))
    ml = _run_ml(url)
    if ml is None:
        score = min(100, rules_score + bonus)
    else:
        score = min(100, round(0.6 * rules_score + 0.4 * (ml["probability"] * 100) + bonus))
    if official_brand(p.registered_domain):
        score = min(score, 10)
    elif any(s["id"] in LOOKALIKE_TRICKS for s in signals):
        score = max(score, LOOKALIKE_FLOOR)
    return {
        "url": url,
        "url_safe": defang(url),
        "registered_domain": p.registered_domain,
        "score": score,
        "level": level_for(score),
        "rules_score": rules_score,
        "ml": ml,
        "tricks": [s["id"] for s in signals if s["id"] != "official_domain"],
        "signals": signals,
        "closest_brand": closest_brand(p, matches),
    }


# --------------------------------------------------------------- spiegazione
_TEMPLATES = {
    "senior": {
        "rosso": "Attenzione: con ogni probabilità è una truffa. Non toccare il link.",
        "giallo": "Attenzione: questo messaggio è sospetto. Meglio non fidarsi.",
        "verde": "Non ho trovato segnali gravi. Resta comunque prudente.",
    },
    "giovane": {
        "rosso": "Quasi sicuramente è fake: lascia perdere.",
        "giallo": "Qualcosa non torna: controlla prima di cliccare.",
        "verde": "Niente di grave trovato, ma occhi aperti.",
    },
    "esperto": {
        "rosso": "Rischio alto.", "giallo": "Rischio medio.", "verde": "Rischio basso.",
    },
}


def fallback_explanation(results: list, signals: list, profile: str, level: str) -> dict:
    """Spiegazione interna, usata finché explain.py di B non è disponibile."""
    worst = max(results, key=lambda r: r["score"], default=None)
    parts = [_TEMPLATES[profile][level]]
    if worst:
        domain = defang(worst["registered_domain"])
        if profile == "esperto":
            ids = ", ".join(worst["tricks"]) or "nessuna"
            parts.append(
                f"Dominio: {domain}. Punteggio {worst['score']}/100. Regole attivate: {ids}."
            )
        else:
            parts += [s["label"] + "." for s in worst["signals"][:2]]
        brand = worst["closest_brand"]
        if brand and level != "verde":
            parts.append(f"Il sito ufficiale di {brand['name']} è {brand['official_domain']}.")
    elif signals:
        parts.append("Il testo contiene parole usate spesso nelle truffe.")

    if level == "verde":
        todo = ["Se hai un dubbio, scrivi a mano l'indirizzo del sito ufficiale",
                "Non dare mai password o codici via messaggio"]
    else:
        todo = ["Non cliccare", "Apri l'app ufficiale o scrivi a mano l'indirizzo del sito"]
        todo.append({
            "senior": "Chiama il numero ufficiale o chiedi a una persona di fiducia",
            "giovane": "Blocca il mittente e avvisa chi potrebbe cascarci",
            "esperto": "Segnala il dominio e conserva il messaggio come prova",
        }[profile])
    return {"text": " ".join(parts), "source": "template", "what_to_do": todo}


def _explain(results: list, signals: list, profile: str, level: str) -> dict:
    if generate_explanation is not None:
        try:
            out = generate_explanation(results, signals, profile)
            if isinstance(out["text"], str) and isinstance(out["what_to_do"], list):
                source = "llm" if out.get("source") == "llm" else "template"
                return {
                    "text": out["text"], "source": source,
                    "what_to_do": [str(x) for x in out["what_to_do"]],
                }
            log.warning("Formato inatteso da generate_explanation: uso il testo interno")
        except Exception:
            log.warning("generate_explanation non riuscita: uso il testo interno", exc_info=True)
    return fallback_explanation(results, signals, profile, level)


def analyze_text(text=None, url=None, profile: str = "senior") -> dict:
    """Analisi completa di un messaggio e/o di un indirizzo: la risposta di /api/analyze."""
    urls = _dedupe(_urls_from_field(url or "") + extract_urls(text or ""))[:MAX_URLS]
    t_signals = text_signals(strip_urls(text)) if text else []
    bonus = text_bonus(t_signals)
    results = [analyze_url(u, bonus) for u in urls]
    score = max((r["score"] for r in results), default=bonus)
    if not results and len(t_signals) >= 2:
        score = max(score, TEXT_ONLY_FLOOR)
    return {
        "request_id": uuid.uuid4().hex[:6],
        "overall": {"score": score, "level": level_for(score)},
        "results": results,
        "text_signals": t_signals,
        "explanation": _explain(results, t_signals, profile, level_for(score)),
    }
