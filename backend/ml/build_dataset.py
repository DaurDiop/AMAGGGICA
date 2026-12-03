"""Costruisce il dataset (url, etichetta, gruppo) senza rete: 1 = truffa, 0 = legittimo.

Il gruppo (marchio o parola di base) serve a misurare la bravura su nomi mai visti.
"""
from __future__ import annotations

import itertools
import logging
import random

from backend.core.brands import SUSPICIOUS_TLDS, TRUSTED_TLDS, load_brands, official_brand, parse_url

log = logging.getLogger(__name__)
SEED = 42
BAD_TLDS = sorted(SUSPICIOUS_TLDS)
TLDS = ["it", "com", "net", "org", "eu"]
LURES = ("verifica rimborsi assistenza sicurezza login conferma pagamento aggiorna clienti sblocco "
         "consegna pacchi bonus avviso account supporto").split()
GLYPHS = [("o", "0"), ("l", "1"), ("i", "1"), ("e", "3"), ("m", "rn"), ("w", "vv"), ("i", "l")]
CYRILLIC = {"a": "а", "e": "е", "o": "о", "p": "р", "c": "с"}

LEGIT = """wikipedia.org repubblica.it corriere.it ansa.it governo.it trenitalia.com italotreno.it
facebook.com instagram.com booking.com spotify.com subito.it ebay.it mediaworld.it unieuro.it
esselunga.it ikea.com openai.com github.com tiscali.it libero.it virgilio.it sky.it rai.it dazn.com
python.org mozilla.org linux.org ubuntu.com debian.org apache.org bbc.co.uk theguardian.com
nytimes.com lemonde.fr elpais.com spiegel.de zalando.it decathlon.it coop.it conad.it lidl.it
carrefour.it autostrade.it comune.roma.it comune.milano.it uniroma1.it unibo.it polimi.it unimi.it
cnr.it inail.it istat.it aci.it gazzetta.it ilsole24ore.com lastampa.it ilfattoquotidiano.it
tripadvisor.it airbnb.it skyscanner.it ryanair.com easyjet.com ita-airways.com linkedin.com
reddit.com twitch.tv tiktok.com pinterest.it wordpress.org mozilla.com cloudflare.com adobe.com
samsung.com sony.it nintendo.com asus.com dell.com lenovo.com canon.it nikon.it bosch.it fiat.it
ferrari.com ducati.com barilla.com lavazza.it treccani.it giallozafferano.it paginegialle.it
immobiliare.it idealista.it infojobs.it mondadori.it feltrinelli.it ibs.it bnl.it mps.it
credit-agricole.it banca-d-alba.it hellobank.it n26.com revolut.com satispay.com nexi.it""".split()
WORDS_A = """casa hotel ristorante pizzeria farmacia libreria studio centro scuola museo teatro
giardino officina palestra agriturismo bar cantina negozio ottica fioraio panificio clinica
associazione parco festival radio rivista blog servizi banca assicurazioni viaggi musica sport
cucina moda auto moto bici arte legno vetro ceramica luce energia acqua verde""".split()
WORDS_B = """roma milano torino napoli firenze bologna verona palermo genova bari rossi bianchi
moderno italia sole luna mare monti centro nuovo antico stella fiume valle nord sud europa
italiano azzurro digitale""".split()
SUBS = "www shop blog mail login clienti portale servizi docs news account my area support".split()


def _typos(word: str, rng) -> list:
    out = []
    for _ in range(6):
        i = rng.randrange(1, len(word))
        out += [word[:i] + word[i + 1:], word[:i] + word[i] + word[i:]]
        out.append(word[:i - 1] + word[i] + word[i - 1] + word[i + 1:])
    return [w for w in out if w != word]


def _internal_lookalikes(brand, rng) -> list:
    """Domini sosia di un marchio, usati finché manca il generatore di C."""
    out = []
    for key in brand.keywords:
        tld = lambda: rng.choice(TLDS + BAD_TLDS)  # noqa: E731
        if len(key) >= 4:
            out += [f"{t}.{tld()}" for t in _typos(key, rng)]
        for a, b in GLYPHS:
            if a in key:
                out += [f"{key.replace(a, b, 1)}.{tld()}" for _ in range(2)]
        for a, b in CYRILLIC.items():
            if a in key:
                label = key.replace(a, b, 1).encode("punycode").decode()
                out.append(f"xn--{label}.{tld()}")
        for lure in LURES:
            out += [f"{key}-{lure}.{tld()}", f"{key}{lure}.{tld()}",
                    f"{lure}-{key}-{rng.choice(LURES)}.{tld()}"]
            out.append(f"{key}.{lure}-{rng.choice(LURES)}.{tld()}")
            out.append(f"{brand.official_domain}.{lure}{rng.randrange(100)}.{tld()}")
        out += [f"{key}.{t}" for t in BAD_TLDS]
    return out


def _lookalikes(brand, rng) -> list:
    """Generatore di C se presente: generate_lookalikes(nome) -> [{"domain": ...}] o [str]."""
    try:
        from backend.training.generator import generate_lookalikes

        items = [x if isinstance(x, str) else x["domain"] for x in generate_lookalikes(brand.name)]
        if items and all(isinstance(x, str) and "." in x for x in items):
            return items
    except ImportError:
        pass
    except Exception as exc:
        log.warning("Generatore di C non utilizzabile (%s): uso quello interno", exc)
    return _internal_lookalikes(brand, rng)


def _generic_scams(rng) -> list:
    out = []
    for a, b in itertools.permutations(LURES, 2):
        out.append((f"{a}-{b}{rng.choice(['', str(rng.randrange(1000))])}.{rng.choice(BAD_TLDS)}", a))
    for _ in range(150):
        name = "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(12))
        out.append((f"{name}.{rng.choice(BAD_TLDS + ['com'])}", name))
    for _ in range(120):
        out.append((".".join(str(rng.randrange(1, 255)) for _ in range(4)), "ip"))
    return out


def _legit(rng) -> list:
    out = [(d, d) for d in LEGIT]
    out += [(f"{rng.choice(SUBS)}.{d}", d) for d in LEGIT]
    for b in load_brands():
        for d in b.official_domains:
            out += [(d, b.name)] + [(f"{s}.{d}", b.name) for s in rng.sample(SUBS, 4)]
        if b.international:
            name = parse_url(b.official_domain).domain_label
            out += [(f"{name}.{t}", b.name) for t in sorted(TRUSTED_TLDS)]
    for a in WORDS_A:
        for b in WORDS_B:
            sep = rng.choice(["", "", "-"])
            tld = rng.choice(["it"] * 6 + TLDS + (["info", "online", "shop"] if rng.random() < .2 else []))
            domain = f"{a}{sep}{b}.{tld}"
            if rng.random() < .2:
                domain = f"{rng.choice(SUBS)}.{domain}"
            if rng.random() < .05:
                domain = domain.replace(a, f"{a}{rng.randrange(1, 100)}", 1)
            out.append((domain, f"{a}{b}"))
        for x in ("à", "ü", "é"):
            label = f"{a}{x}".encode("punycode").decode()
            out.append((f"xn--{label}.it", a))
    return out


def build(seed: int = SEED) -> list:
    """Righe (url, etichetta, gruppo), senza doppioni e in ordine ripetibile."""
    rng = random.Random(seed)
    good = {}
    for url, group in _legit(rng):
        good.setdefault(url, group)
    bad = {}
    for brand in load_brands():
        for url in _lookalikes(brand, rng):
            p = parse_url(url)
            if url not in good and p.host and not official_brand(p.registered_domain):
                bad.setdefault(url, brand.name)
    for url, group in _generic_scams(rng):
        if url not in good:
            bad.setdefault(url, group)
    rows = [(u, 1, g) for u, g in bad.items()] + [(u, 0, g) for u, g in good.items()]
    rng.shuffle(rows)
    return rows


if __name__ == "__main__":
    data = build()
    print(f"{len(data)} righe: {sum(y for _, y, _ in data)} truffe, "
          f"{sum(1 - y for _, y, _ in data)} legittimi")
