"""Marchi noti: lettura dell'URL (solo stringa), somiglianza con i marchi e diff delle lettere."""
from __future__ import annotations

import ipaddress
import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote

import idna
import tldextract
from rapidfuzz import fuzz
from rapidfuzz.distance import OSA, Levenshtein

from .homoglyphs import skeleton

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
# Solo lo snapshot incluso nel pacchetto: nessun accesso alla rete.
TLD = tldextract.TLDExtract(suffix_list_urls=())

SUSPICIOUS_TLDS = frozenset(
    """top xyz click shop online live icu buzz cfd sbs info dad zip mov tk ml ga cf gq vip site
    space fun work cam rest quest cc ws mom""".split()
)

# Finali comuni: un nome identico a quello del marchio può essere una sua variante nazionale
# (solo per i marchi internazionali).
TRUSTED_TLDS = frozenset({"it", "com", "eu", "es", "fr", "de", "co.uk", "uk", "org", "net", "ch", "nl"})

# Parole che i truffatori attaccano al nome di un marchio.
LURES = frozenset(
    """www it italia italy app login accesso accedi area clienti cliente utente conto conti carta
    verifica verifiche conferma aggiorna aggiornamento sicurezza sicuro secure security sblocca
    sblocco blocco rimborso rimborsi bonus premio premi pagamento pagamenti fattura bolletta multa
    avviso avvisi assistenza supporto support help servizio servizi online web portale home banking
    pacco pacchi spedizione spedizioni consegna consegne giacenza ritiro tracking track dogana
    account update pay shop promo offerta id pin otp password info digitale""".split()
)
# Parole comuni a una lettera da un marchio: non sono errori di battitura.
COMMON_WORDS = frozenset(
    "posta posto poster porte paste piste apply apples ample ilia goggle iliade spin".split()
)


@dataclass(frozen=True)
class Brand:
    name: str
    official_domain: str
    official_domains: tuple
    keywords: tuple
    ambiguous: frozenset
    international: bool


@dataclass(frozen=True)
class Match:
    kind: str  # homoglyph | typo | subdomain | extra
    brand: Brand
    keyword: str
    candidate: str  # pezzo dell'indirizzo che somiglia al marchio
    label: str  # etichetta (parte fra due punti) che lo contiene


@dataclass
class ParsedUrl:
    raw: str
    scheme: str
    userinfo: str
    host: str  # minuscolo, senza www.
    decoded_host: str  # come host, con punycode decodificato
    rest: str  # percorso, query, frammento
    is_ip: bool
    registered_domain: str
    domain_label: str  # decodificata, senza finale
    sub_labels: list = field(default_factory=list)
    suffix: str = ""

    @property
    def tld(self) -> str:
        return self.suffix.rsplit(".", 1)[-1]


@lru_cache(maxsize=1)
def load_raw_brands() -> list:
    return json.loads((DATA_DIR / "brands.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_brands() -> tuple:
    return tuple(
        Brand(
            b["name"], b["official_domain"], tuple(b["official_domains"]), tuple(b["keywords"]),
            frozenset(b["ambiguous_keywords"]), b.get("international", False),
        )
        for b in load_raw_brands()
    )


@lru_cache(maxsize=1)
def _official_index() -> dict:
    return {d: b for b in load_brands() for d in b.official_domains}


def official_brand(registered_domain: str):
    """Il marchio proprietario del dominio, oppure None."""
    return _official_index().get(registered_domain)


@lru_cache(maxsize=1)
def _sld_index() -> dict:
    """Nome senza finale -> marchio (netflix.com -> netflix)."""
    return {TLD.extract_str(d).domain: b for b in load_brands() for d in b.official_domains}


def same_name_brand(p):
    """Il marchio il cui nome di dominio è identico, qualunque sia il finale; oppure None."""
    # Confronto sulla forma originale: un punycode che si decodifica in "poste" non vale.
    if not p.suffix or p.registered_domain != f"{p.domain_label}.{p.suffix}":
        return None
    return _sld_index().get(p.domain_label)


# ---------------------------------------------------------------- lettura URL
def decode_label(label: str) -> str:
    if not label.startswith("xn--"):
        return label
    try:
        return idna.decode(label)
    except (idna.IDNAError, UnicodeError):
        try:
            return label[4:].encode("ascii").decode("punycode") or label
        except (UnicodeError, ValueError, OverflowError):
            return label


def _is_ip(host: str) -> bool:
    candidate = host.strip("[]")
    try:
        ipaddress.ip_address(candidate)
        return True
    except ValueError:
        pass
    # Forme insolite accettate dai browser: decimale, esadecimale, ottale, abbreviata.
    parts = candidate.split(".")
    return len(parts) <= 4 and all(re.fullmatch(r"0x[0-9a-f]*|[0-9]+", p) for p in parts)


def parse_url(url: str) -> ParsedUrl:
    """Scompone un indirizzo come farebbe un browser, senza mai aprirlo."""
    raw = url.strip()
    m = re.match(r"([a-z][a-z0-9+.-]*)://", raw, re.I)
    scheme, body = (m.group(1).lower(), raw[m.end():]) if m else ("", raw)
    body = body.lstrip("/\\")
    cut = re.search(r"[/\\?#]", body)
    authority, rest = (body[: cut.start()], body[cut.start():]) if cut else (body, "")
    userinfo, _, hostport = authority.rpartition("@")
    hostport = re.sub(r"[。．｡]", ".", unquote(hostport)).lower()
    if hostport.startswith("["):
        host = hostport.split("]")[0] + "]"
    else:
        host = hostport.split(":")[0]
    host = host.strip(".")
    if host.startswith("www.") and host.count(".") >= 2:
        host = host[4:]

    if _is_ip(host):
        return ParsedUrl(raw, scheme, userinfo, host, host, rest, True, host, "")

    ext = TLD.extract_str(host)
    if ext.domain:
        registered = f"{ext.domain}.{ext.suffix}" if ext.suffix else ext.domain
        label, sub, suffix = ext.domain, ext.subdomain, ext.suffix
    else:  # il nome coincide con un suffisso pubblico (es. gov.it)
        registered, label, sub, suffix = host, host, "", ext.suffix
    return ParsedUrl(
        raw, scheme, userinfo, host, ".".join(decode_label(x) for x in host.split(".")), rest,
        False, registered, decode_label(label),
        [decode_label(x) for x in sub.split(".") if x], suffix,
    )


# ------------------------------------------------------- ricerca dei marchi
def _joins(tokens: list):
    """Gruppi di parole consecutive: ['poste','italiane'] -> poste, posteitaliane, italiane."""
    tokens = tokens[:10]
    for i in range(len(tokens)):
        for j in range(i + 1, len(tokens) + 1):
            yield "".join(tokens[i:j]), tokens[:i] + tokens[j:]


def _is_lure(word: str, fold) -> bool:
    return (
        word == ""
        or word.isdigit()
        or any(word == fold(w) or (len(w) >= 4 and word.startswith(fold(w))) for w in LURES)
    )


def _find_keyword(label: str, brand: Brand, risky_tld: bool, fold=lambda s: s):
    """Cerca un marchio dentro un'etichetta. Restituisce (keyword, pezzo trovato) o None."""
    tokens = [t for t in label.split("-") if t]
    for keyword in brand.keywords:
        key = fold(keyword)
        weak = len(keyword) <= 3 or keyword in brand.ambiguous
        for joined, others in _joins(tokens):
            if fold(joined) == key:
                context = risky_tld or any(_is_lure(fold(o), fold) for o in others)
                if not weak or context:
                    return keyword, joined
        for token in tokens:  # marchio attaccato ad altre parole: inpsrimborsi
            before, found, after = fold(token).partition(key)
            if found and (before or after):
                if len(key) >= 7 or (_is_lure(before, fold) and _is_lure(after, fold)):
                    return keyword, token
    return None


def _is_typo(candidate: str, keyword: str) -> bool:
    n = len(keyword)
    if n < 4 or candidate == keyword or candidate in COMMON_WORDS:
        return False
    if abs(len(candidate) - n) > 2:
        return False
    distance = OSA.distance(candidate, keyword)
    if n == 4:  # sigle: solo lettere invertite o raddoppiate
        swapped = len(candidate) == 4 and sorted(candidate) == sorted(keyword)
        doubled = len(candidate) == 5 and re.sub(r"(.)\1", r"\1", candidate) == keyword
        return distance == 1 and (swapped or doubled)
    if n <= 7:
        return distance == 1 and (candidate[:1] == keyword[0] or sorted(candidate) == sorted(keyword))
    return distance <= 2


def find_matches(p: ParsedUrl) -> list:
    """Tutti i modi in cui l'indirizzo imita un marchio."""
    if p.is_ip or official_brand(p.registered_domain):
        return []
    risky = p.tld in SUSPICIOUS_TLDS
    same_name = same_name_brand(p)
    # netflix.es: né errore di battitura né parole aggiunte. Sottodomini e altri segnali restano.
    trusted = (
        same_name is not None and same_name.international and p.suffix in TRUSTED_TLDS
    )
    # Anche `https://poste.it@altro.com` usa il marchio fuori dal dominio vero.
    outside = p.sub_labels + [x for x in re.split(r"[.:]", unquote(p.userinfo).lower()) if x]
    out = []
    for brand in load_brands():
        outside_text = "." + ".".join(outside) + "."
        seen = next((d for d in brand.official_domains if f".{d}." in outside_text), None)
        sub_hit = None
        if seen:
            sub_hit = Match("subdomain", brand, seen.split(".")[0], seen.split(".")[0], seen)
        for label in outside:
            hit = None if sub_hit else _find_keyword(label, brand, risky)
            if hit:
                sub_hit = Match("subdomain", brand, hit[0], hit[1], label)
        if sub_hit:
            out.append(sub_hit)

        main_hit = None if trusted else _find_keyword(p.domain_label, brand, risky)
        if not main_hit and risky and brand is same_name:
            main_hit = (p.domain_label, p.domain_label)
        if main_hit:
            out.append(Match("extra", brand, *main_hit, p.domain_label))

        lookalike = False
        for label in [p.domain_label] + outside:
            if _find_keyword(label, brand, True):
                continue  # il marchio è scritto correttamente
            # Cifre o alfabeti diversi (t1m) bastano da soli; per sigle di sole lettere serve contesto.
            hit = _find_keyword(label, brand, True, skeleton)
            if hit and re.fullmatch(r"[a-z]+", hit[1]):
                hit = _find_keyword(label, brand, risky, skeleton) if len(hit[0]) > 3 else None
            if hit:
                out.append(Match("homoglyph", brand, *hit, label))
                lookalike = True
                break

        if not (trusted or main_hit or lookalike):
            tokens = [t for t in p.domain_label.split("-") if t]
            typo = next(
                ((k, c) for c, _ in _joins(tokens) for k in brand.keywords if _is_typo(c, k)), None
            )
            if typo:
                out.append(Match("typo", brand, *typo, p.domain_label))
    # Un marchio scritto per intero vince su un altro che gli somiglia appena.
    if any(m.kind != "typo" for m in out):
        exact = {m.candidate for m in out if m.kind != "typo"}
        out = [m for m in out if m.kind != "typo" or m.candidate not in exact]
    # La corrispondenza più lunga è la più specifica.
    return sorted(out, key=lambda m: -len(m.keyword))


# ---------------------------------------------------------- marchio più vicino
def char_diff(candidate: str, expected: str) -> list:
    """Confronto lettera per lettera. Lettere in più: expected "". Lettere mancanti: char ""."""
    out = []
    for op in Levenshtein.opcodes(candidate, expected):
        a = candidate[op.src_start:op.src_end]
        b = expected[op.dest_start:op.dest_end]
        if op.tag == "equal":
            out += [{"char": c, "status": "same"} for c in a]
            continue
        for i in range(max(len(a), len(b))):
            out.append({"char": a[i:i + 1], "status": "changed", "expected": b[i:i + 1]})
    return out


def _brand_result(brand: Brand, label: str, candidate: str, keyword: str, domain=None) -> dict:
    return {
        "name": brand.name,
        "official_domain": domain or brand.official_domain,
        "similarity": round(fuzz.ratio(label, keyword)),
        "diff": char_diff(candidate, keyword),
    }


def closest_brand(p: ParsedUrl, matches=None):
    """Il marchio imitato (o ufficiale); None se nessuno somiglia abbastanza."""
    brand = official_brand(p.registered_domain)
    if brand:
        return _brand_result(
            brand, p.registered_domain, p.registered_domain, p.registered_domain,
            p.registered_domain,
        )
    matches = find_matches(p) if matches is None else matches
    if matches:
        order = {"homoglyph": 0, "subdomain": 1, "extra": 2, "typo": 3}
        m = min(matches, key=lambda x: order[x.kind])
        return _brand_result(m.brand, m.label, m.candidate, m.keyword)
    if p.is_ip or not p.domain_label:
        return None
    score, brand, keyword = max(
        ((fuzz.ratio(p.domain_label, k), b, k) for b in load_brands() for k in b.keywords
         if len(k) >= 5),
        key=lambda t: t[0],
    )
    if score < 75:
        return None
    return _brand_result(brand, p.domain_label, p.domain_label, keyword)
