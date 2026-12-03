import json
import sys
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi import APIRouter, FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import backend.app as app_module  # noqa: E402
from backend.core import analyzer, brands, explain, feeds, homoglyphs, llm, signals  # noqa: E402
from backend.ml import build_dataset  # noqa: E402
from backend.ml import predict as ml  # noqa: E402

REAL_PREDICT, REAL_EXPLAIN = analyzer.predict, analyzer.generate_explanation

client = TestClient(app_module.app)


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    """Niente rete, cache reale, ML o spiegazioni esterne: si prova solo il motore."""
    def blocked(*a, **k):
        raise httpx.ConnectError("rete bloccata nei test")

    monkeypatch.setattr(httpx, "stream", blocked)
    monkeypatch.setattr(feeds, "CACHE_FILE", tmp_path / "feeds.json")
    monkeypatch.setattr(analyzer, "predict", None)
    monkeypatch.setattr(analyzer, "generate_explanation", None)
    monkeypatch.setenv("LLM_MODE", "off")
    monkeypatch.setattr(llm, "CACHE_FILE", tmp_path / "llm.json")


def tricks(url):
    return analyzer.analyze_url(url)["tricks"]


# ------------------------------------------------------------ domini ufficiali
@pytest.mark.parametrize("domain", [d for b in brands.load_brands() for d in b.official_domains])
def test_every_official_domain_is_safe(domain):
    r = analyzer.analyze_url(f"https://www.{domain}/login", bonus=20)
    assert r["score"] <= 10 and r["level"] == "verde"
    assert r["registered_domain"] == domain and r["tricks"] == []


def test_official_cap_beats_feed_and_ml(monkeypatch):
    monkeypatch.setattr(feeds, "is_listed", lambda p: True)
    monkeypatch.setattr(
        analyzer, "predict", lambda u: {"probability": 1.0, "top_features": []}
    )
    assert analyzer.analyze_url("https://poste.it", bonus=20)["score"] == 10


def test_official_subdomain():
    r = analyzer.analyze_url("https://business.poste.it:443/x")
    assert r["score"] == 0 and r["closest_brand"]["similarity"] == 100


@pytest.mark.parametrize("url", [
    "https://poste.it@evil-site.com/", "https://evil-site.com\\@poste.it/",
    "https://evil-site.com#@poste.it", "https://evil-site.com?poste.it",
    "https://poste.it.evil-site.com", "https://xn--poste-.it",
])
def test_fake_official_is_not_capped(url):
    ids = [s["id"] for s in analyzer.analyze_url(url)["signals"]]
    assert "official_domain" not in ids


# ---------------------------------------------------------------------- regole
@pytest.mark.parametrize("rule,url", [
    ("typo", "posteitalaine.it"), ("typo", "psote.it"), ("typo", "netfflix.com"),
    ("typo", "amzon.com"), ("typo", "unicreddit-verifica.it"), ("typo", "insp.it"),
    ("homoglyph", "p0ste.it"), ("homoglyph", "paypa1.com"), ("homoglyph", "arnazon.it"),
    ("homoglyph", "vvhatsapp.com"), ("homoglyph", "pаypal.com"), ("homoglyph", "g00gle-login.com"),
    ("homoglyph", "t1m.it"), ("homoglyph", "bancaesempi0.it"), ("homoglyph", "p0ste.evil-site.com"),
    ("homoglyph", "xn--pypal-4ve.com"), ("homoglyph", "paypaI.com".lower()),
    ("punycode", "https://xn--pypal-4ve.com"), ("punycode", "https://xn--99999999999.com"),
    ("brand_in_subdomain", "poste.it.verifica.com"),
    ("brand_in_subdomain", "https://poste-it.giacenza-pacchi.top/ritiro"),
    ("brand_in_subdomain", "tim.it.evil-site.com"),
    ("brand_in_subdomain", "http://bancaesempio.it.localhost:8000/demo"),
    ("brand_in_subdomain", "https://poste.it@evil-site.com"),
    ("brand_with_extra_words", "inps-rimborsi.com"), ("brand_with_extra_words", "inpsrimborsi.com"),
    ("brand_with_extra_words", "poste-italiane-verifica.com"),
    ("brand_with_extra_words", "agenzia-entrate-rimborsi.it"),
    ("brand_with_extra_words", "tim-ricarica-bonus.com"), ("brand_with_extra_words", "poste.top"),
    ("brand_with_extra_words", "bancaesempio-verifica.it"),
    ("suspicious_tld", "esempio.top"), ("suspicious_tld", "esempio.info"),
    ("many_hyphens", "a-b-c.com"), ("many_hyphens", "a-b.c-d.com"),
    ("ip_address", "http://192.168.1.10/login"), ("ip_address", "http://[2001:db8::1]:80/"),
    ("ip_address", "http://3232235777/"), ("ip_address", "http://0xC0A80101/"),
    ("url_shortener", "https://bit.ly/abc"), ("url_shortener", "shorturl.at/x"),
])
def test_rule_fires(rule, url):
    assert rule in tricks(url)


@pytest.mark.parametrize("url", [
    "example.com", "posterlounge.it", "pineapple.com", "tim-burton.com", "apple-pie.com",
    "posta.it", "paste.com", "costume.it", "amazonaws.com", "wikipedia.org", "repubblica.it",
    "steniamo.it", "upstairs.com", "corriere.it", "gov.it", "münchen.de", "gruppo.tiscali.it",
])
def test_no_false_positive(url):
    assert tricks(url) == []


@pytest.mark.parametrize("tld", sorted(brands.SUSPICIOUS_TLDS))
def test_all_suspicious_tlds(tld):
    assert "suspicious_tld" in tricks(f"esempio.{tld}")


def test_new_suspicious_tlds():
    for tld in ("dad zip mov tk ml ga cf gq vip site space fun work cam rest quest cc ws mom").split():
        assert tld in brands.SUSPICIOUS_TLDS
        r = analyzer.analyze_url(f"esempio.{tld}")
        assert r["tricks"] == ["suspicious_tld"] and r["rules_score"] == 15


@pytest.mark.parametrize("url", ["esempio.museum", "esempio.pizza", "esempio.so", "esempio.com.br"])
def test_unusual_tld(url):
    r = analyzer.analyze_url(url)
    assert r["tricks"] == ["unusual_tld"] and r["rules_score"] == 15 and r["level"] == "verde"
    assert r["signals"][0]["label"] == "Finale del dominio insolita: verifica con attenzione"


@pytest.mark.parametrize("url", [
    *(f"esempio.{t}" for t in sorted(brands.TRUSTED_TLDS)), "salute.gov.it", "esempio.top",
    "bit.ly/x", "wa.me", "amazon.jobs", "http://1.2.3.4", "localhost:8000"])
def test_unusual_tld_not_fired(url):
    assert "unusual_tld" not in tricks(url)


@pytest.mark.parametrize("host", sorted(signals.SHORTENERS))
def test_all_shorteners(host):
    r = analyzer.analyze_url(f"https://{host}/x")
    assert "url_shortener" in r["tricks"] and r["rules_score"] == 15


def test_weights():
    assert signals.WEIGHTS == {
        "typo": 30, "homoglyph": 35, "punycode": 35, "brand_in_subdomain": 35,
        "brand_with_extra_words": 30, "suspicious_tld": 15, "unusual_tld": 15, "many_hyphens": 10, "ip_address": 30,
        "url_shortener": 15, "public_feed_match": 50, "official_domain": 0,
    }


def test_homoglyph_helpers():
    assert homoglyphs.is_homoglyph_of("arnaz0n", "amazon")
    assert not homoglyphs.is_homoglyph_of("amazon", "amazon")
    assert homoglyphs.has_mixed_scripts("pаypal")
    assert not homoglyphs.has_mixed_scripts("paypal")


# ------------------------------------------------------------------------ diff
def test_diff_substitution():
    b = analyzer.analyze_url("p0ste.it")["closest_brand"]
    assert b["name"] == "Poste Italiane" and b["official_domain"] == "poste.it"
    assert b["diff"][:2] == [
        {"char": "p", "status": "same"}, {"char": "0", "status": "changed", "expected": "o"},
    ]


@pytest.mark.parametrize("a,b", [("arnazon", "amazon"), ("amzon", "amazon"), ("", "ab"), ("ab", "")])
def test_diff_rebuilds_both_strings(a, b):
    d = brands.char_diff(a, b)
    assert "".join(x["char"] for x in d) == a
    assert "".join(x.get("expected", x["char"]) for x in d) == b
    assert {x["status"] for x in d} <= {"same", "changed"}


def test_no_closest_brand():
    assert analyzer.analyze_url("wikipedia.org")["closest_brand"] is None


# ------------------------------------------------------- estrazione e disinnesco
@pytest.mark.parametrize("text,expected", [
    ("vai su poste-verifica.com/x ora", ["poste-verifica.com/x"]),
    ("Link: https://a.com/b).", ["https://a.com/b"]),
    ("(vedi https://a.com/b_(c))", ["https://a.com/b_(c)"]),
    ("due: a.com, b.it!", ["a.com", "b.it"]),
    ("doppio a.com e A.com/", ["a.com"]),
    ("scrivi a info@poste.it", []),
    ("Gentile cliente.Il pacco arriva alle 10.30", []),
    ("documento.pdf e S.p.A.", []),
    ("HTTPS://EVIL.COM/X", ["HTTPS://EVIL.COM/X"]),
    ("hxxps://evil[.]com/x", ["https://evil.com/x"]),
    ("ev​il.com", ["evil.com"]),
    ("192.168.1.10/login", ["192.168.1.10/login"]),
    ("versione 999.1.1.1", []),
    ("pаypal.com", ["pаypal.com"]),
    ("", []),
])
def test_extract(text, expected):
    assert analyzer.extract_urls(text) == expected


@pytest.mark.parametrize("url,expected", [
    ("https://a.com", "hxxps://a[.]com"), ("http://a.com", "hxxp://a[.]com"),
    ("a.com/x", "a[.]com/x"),
    ("https://poste-it.giacenza-pacchi.top/ritiro", "hxxps://poste-it.giacenza-pacchi[.]top/ritiro"),
    ("https://poste.it.verifica.com", "hxxps://poste[.]it.verifica[.]com"),
    ("http://1.2.3.4/a", "hxxp://1[.]2[.]3[.]4/a"),
    ("https://a.com/?u=http://b.it", "hxxps://a[.]com/?u=hxxp://b[.]it"),
    ("HTTPS://A.COM", "hxxps://A[.]COM"),
])
def test_defang(url, expected):
    assert analyzer.defang(url) == expected


# ------------------------------------------------------------ testo e punteggio
def test_text_only():
    r = analyzer.analyze_text("URGENTE: fai un bonifico, conto bloccato. Carabinieri")
    assert r["results"] == [] and r["overall"] == {"score": 35, "level": "giallo"}
    assert "sospetto" in r["explanation"]["text"] and "Non cliccare" in r["explanation"]["what_to_do"]
    assert [s["id"] for s in r["text_signals"]] == [
        "bait_keywords", "urgency", "money_request", "authority"]


@pytest.mark.parametrize("text,score", [
    ("ciao, ci vediamo domani", 0), ("il pacco è arrivato", 5),
    ("urgente: conferma il codice", 35), ("urgente: bonifico, codice, polizia", 35)])
def test_text_only_floor(text, score):
    assert analyzer.analyze_text(text)["overall"]["score"] == score


def test_text_floor_not_applied_with_url():
    r = analyzer.analyze_text("urgente: conferma il codice su example.com")
    assert r["overall"] == {"score": 10, "level": "verde"}


@pytest.mark.parametrize("url,trick", [
    ("bancaesempi0.it", "homoglyph"), ("posteitalaine.it", "typo"),
    ("xn--mnchen-3ya.de", "punycode"), ("poste.it.verifica.com", "brand_in_subdomain"),
    ("inps-rimborsi.com", "brand_with_extra_words")])
@pytest.mark.parametrize("ml", [None, lambda u: {"probability": 0.0, "top_features": []}])
def test_lookalike_floor(monkeypatch, url, trick, ml):
    monkeypatch.setattr(analyzer, "predict", ml)
    r = analyzer.analyze_url(url)
    assert trick in r["tricks"] and (r["score"], r["level"]) == (65, "rosso")
    assert r["rules_score"] < 60  # il minimo non altera il punteggio delle regole


def test_lookalike_floor_keeps_higher_score():
    r = analyzer.analyze_url("https://poste-it.giacenza-pacchi.top", bonus=20)
    assert r["score"] == 80


@pytest.mark.parametrize("url", ["esempio.top", "a-b-c.com", "http://1.2.3.4", "bit.ly/x"])
def test_floor_needs_lookalike(url):
    r = analyzer.analyze_url(url)
    assert r["score"] == r["rules_score"] < 60


@pytest.mark.parametrize("url", ["fedex.es", "ups.co.uk"])
def test_unconfirmed_variant_is_not_official(url):
    assert brands.official_brand(brands.parse_url(url).registered_domain) is None


@pytest.mark.parametrize("url", ["netflix.es", "fedex.es", "ups.fr", "ups.co.uk", "https://www.netflix.es/it"])
def test_same_name_on_trusted_tld_is_not_red(url):
    r = analyzer.analyze_url(url, bonus=20)
    assert r["level"] != "rosso" and r["tricks"] == []
    assert "official_domain" not in [s["id"] for s in r["signals"]]


def test_same_name_on_trusted_tld_leaves_decision_to_ml(monkeypatch):
    monkeypatch.setattr(analyzer, "predict", lambda u: {"probability": 0.9, "top_features": []})
    assert analyzer.analyze_url("netflix.es")["score"] == 36


@pytest.mark.parametrize("url", [
    "netflix.top", "bancaesempi0.it", "fedex.xyz", "ups.top", "netflix-login.es", "netfl1x.es",
    "netfflix.es", "poste.it.netflix.es", "netflix.es.verifica.com", "xn--netflix-.es", "netflix.ru"])
def test_lookalikes_stay_red(url):
    assert analyzer.analyze_url(url)["level"] == "rosso"


def test_same_name_on_trusted_tld_keeps_feed(monkeypatch):
    monkeypatch.setattr(feeds, "is_listed", lambda p: True)
    assert analyzer.analyze_url("netflix.es")["score"] == 50


@pytest.mark.parametrize("url,level", [
    ("netflix.es", "verde"), ("inps.org", "rosso"), ("bancaesempio.com", "rosso"),
    ("poste.com", "rosso"), ("intesasanpaolo.net", "rosso"), ("unicredit.com", "rosso")])
def test_trusted_tlds_only_for_international_brands(url, level):
    assert analyzer.analyze_url(url)["level"] == level


def test_international_brands():
    assert {b.name for b in brands.load_brands() if b.international} == {
        "Amazon", "PayPal", "DHL", "UPS", "FedEx", "Vodafone", "Netflix", "Apple", "Microsoft",
        "Google", "WhatsApp"}


def test_contract_text():
    r = analyzer.analyze_text(
        "Gentile cliente, il suo pacco è in giacenza, entro 24 ore: "
        "https://poste-it.giacenza-pacchi.top/ritiro")
    assert r["text_signals"] == [
        {"id": "bait_keywords", "detail": ["giacenza", "pacco"]},
        {"id": "urgency", "detail": ["entro 24 ore"]}]
    assert r["results"][0]["rules_score"] == 60
    assert r["overall"] == {"score": 70, "level": "rosso"}


def test_url_words_do_not_count_as_text():
    assert analyzer.analyze_text("ecco verifica-codice.com/password")["text_signals"] == []


def test_overall_is_worst():
    r = analyzer.analyze_text("poste.it e poste.it.verifica.top")
    assert r["overall"]["score"] == max(x["score"] for x in r["results"]) == 65


@pytest.mark.parametrize("score,level", [
    (0, "verde"), (29, "verde"), (30, "giallo"), (59, "giallo"), (60, "rosso"), (100, "rosso")])
def test_levels(score, level):
    assert analyzer.level_for(score) == level


# ------------------------------------------------------------------ moduli di B
@pytest.mark.parametrize("out", [
    {"probability": 0.9, "top_features": [{"feature": "tld", "contribution": 0.8}]},
    (0.9, [{"feature": "tld", "contribution": 0.8}]),
])
def test_ml_formula(monkeypatch, out):
    monkeypatch.setattr(analyzer, "predict", lambda u: out)
    r = analyzer.analyze_url("http://1.2.3.4/x", bonus=5)
    assert r["score"] == round(0.6 * 30 + 0.4 * 90 + 5) == 59
    assert r["ml"] == {
        "probability": 0.9, "top_features": [{"feature": "tld", "contribution": 0.8}]}


def broken(*a):
    raise FileNotFoundError("model.joblib")


@pytest.mark.parametrize("fn", [broken, lambda u: None, lambda u: {"probability": float("nan")},
                                lambda u: {}, lambda u: "x"])
def test_ml_failure_uses_rules(monkeypatch, fn):
    monkeypatch.setattr(analyzer, "predict", fn)
    r = analyzer.analyze_url("http://1.2.3.4/x", bonus=5)
    assert r["ml"] is None and r["score"] == 35


def test_external_explanation(monkeypatch):
    out = {"text": "ciao", "source": "llm", "what_to_do": ["x"]}
    monkeypatch.setattr(analyzer, "generate_explanation", lambda results, signals, profile: out)
    assert analyzer.analyze_text("ciao")["explanation"] == out


@pytest.mark.parametrize("fn", [broken, lambda *a: {}, lambda *a: None, lambda *a: {"text": 1, "what_to_do": []}])
def test_external_explanation_failure(monkeypatch, fn):
    monkeypatch.setattr(analyzer, "generate_explanation", fn)
    assert analyzer.analyze_text("ciao")["explanation"]["source"] == "template"


def test_explanation_by_profile():
    texts = set()
    for profile in ("senior", "giovane", "esperto"):
        e = analyzer.analyze_text(url="https://inps-rimborsi.com", profile=profile)["explanation"]
        assert set(e) == {"text", "source", "what_to_do"} and e["what_to_do"]
        assert "inps-rimborsi.com" not in e["text"]
        texts.add(e["text"])
    assert len(texts) == 3


# ------------------------------------------------------------------------ feed
def write_feed(items):
    feeds.CACHE_FILE.write_text(
        json.dumps({"updated_at": time.time(), "feeds": {"t": items}}), encoding="utf-8")


def test_feed_match():
    write_feed(["http://sito-cattivo.com/a", "https://github.com/x/y", 3])
    r = analyzer.analyze_url("https://sito-cattivo.com/altro")
    assert "public_feed_match" in r["tricks"] and r["rules_score"] == 50
    assert "public_feed_match" in tricks("https://github.com/x/y")
    assert "public_feed_match" not in tricks("https://github.com/altro")


@pytest.mark.parametrize("content", ["", "{rotto", "[]", '{"feeds": 3}', '{"feeds": {"a": 1}}'])
def test_feed_corrupt_cache(content):
    feeds.CACHE_FILE.write_text(content, encoding="utf-8")
    assert tricks("example.com") == []


def test_feed_offline():
    assert feeds.refresh() is False and tricks("example.com") == []


def test_feed_refresh_keeps_old_on_partial_failure(monkeypatch):
    feeds.CACHE_FILE.write_text(
        json.dumps({"updated_at": 0, "feeds": {"urlhaus": ["http://vecchio.com/"]}}))

    def fake(url):
        if "urlhaus" in url:
            raise httpx.ReadTimeout("t")
        return ["http://nuovo-cattivo.com/"]

    monkeypatch.setattr(feeds, "_download", fake)
    assert feeds.refresh() is True
    assert "public_feed_match" in tricks("vecchio.com")
    assert "public_feed_match" in tricks("nuovo-cattivo.com")
    assert feeds.refresh() is False  # cache ancora fresca


def test_analysis_never_opens_connections(monkeypatch):
    import socket

    def forbidden(*a, **k):
        raise AssertionError("connessione durante l'analisi")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    analyzer.analyze_text("https://poste.it.verifica.top e http://1.2.3.4")


# ------------------------------------------------------------------------- API
def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json() == {"ok": True}


def test_brands_endpoint():
    r = client.get("/api/brands").json()
    assert len(r) >= 25
    assert any(b["name"] == "Banca Esempio" and b["official_domain"] == "bancaesempio.it" for b in r)


def test_analyze_matches_mock_shape():
    mock = json.loads((ROOT / "data/mock_analyze_response.json").read_text(encoding="utf-8"))
    r = client.post("/api/analyze", json={"url": "https://p0ste.it.verifica.top"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == set(mock)
    assert set(body["results"][0]) == set(mock["results"][0])
    for key in ("overall", "explanation"):
        assert set(body[key]) == set(mock[key])
    assert set(body["results"][0]["signals"][0]) == set(mock["results"][0]["signals"][0])
    assert set(body["results"][0]["closest_brand"]) == set(mock["results"][0]["closest_brand"])


def test_analyze_text_and_url():
    r = client.post("/api/analyze", json={
        "text": "vedi poste-verifica.com/x", "url": "https://poste.it", "profile": "esperto"})
    assert [x["registered_domain"] for x in r.json()["results"]] == ["poste.it", "poste-verifica.com"]


@pytest.mark.parametrize("body", [
    {}, {"text": None, "url": None}, {"text": "  ", "url": ""}, {"text": "a", "profile": "boh"}])
def test_analyze_422(body):
    assert client.post("/api/analyze", json=body).status_code == 422


@pytest.mark.parametrize("url", [
    "http://", "http://[", "http://[abc", "http://a..com", "https://xn--", "http://%", "::::",
    "javascript:alert(1)", "chrome://extensions", "localhost:8000", "@", "http://@", ".", "💥.com",
    "http://" + "a." * 500 + "com", "http://a.com:99999999", "http://" + "a-" * 300 + ".com",
])
def test_weird_input_never_crashes(url):
    for field in ("url", "text"):
        assert client.post("/api/analyze", json={field: url}).status_code == 200


def test_lone_surrogate():
    r = client.post("/api/analyze", content=b'{"text": "ciao \\ud800 a.com"}',
                    headers={"content-type": "application/json"})
    assert r.status_code == 422


def test_cors():
    r = client.get("/api/health", headers={"Origin": "chrome-extension://abc"})
    assert r.headers["access-control-allow-origin"] == "*"


@pytest.mark.parametrize("prefix", ["", "/api"])
def test_optional_routers(monkeypatch, prefix):
    import types

    router = APIRouter(prefix=prefix)
    router.add_api_route("/quiz", lambda: {"quiz": 1})

    def fake(name):
        if name.endswith("quiz"):
            return types.SimpleNamespace(router=router)
        raise ImportError(name)

    monkeypatch.setattr(app_module.importlib, "import_module", fake)
    app = FastAPI()
    assert app_module.mount_optional_routers(app) == ["quiz"]
    assert TestClient(app).get("/api/quiz").json() == {"quiz": 1}


def test_static_frontend(tmp_path):
    (tmp_path / "index.html").write_text("<h1>ciao</h1>")
    c = TestClient(app_module.create_app(tmp_path))
    assert "ciao" in c.get("/").text and c.get("/api/health").json() == {"ok": True}
    missing = TestClient(app_module.create_app(tmp_path / "manca"))
    assert missing.get("/").status_code == 404


# ------------------------------------------------------------- ML di B, vero modello
@pytest.fixture
def real_b(monkeypatch):
    monkeypatch.setattr(analyzer, "predict", REAL_PREDICT)
    monkeypatch.setattr(analyzer, "generate_explanation", REAL_EXPLAIN)


def test_analyzer_is_wired_to_b():
    assert REAL_PREDICT is ml.predict and REAL_EXPLAIN is explain.generate_explanation


@pytest.mark.parametrize("url", [
    "https://poste.it", "bancaesempi0.it", "http://1.2.3.4/x", "http://xn--99999999999.com",
    "localhost", "x", "", "http://" + "a." * 300 + "com"])
def test_predict_shape(url):
    r = ml.predict(url)
    assert 0 <= r["probability"] <= 1 and 3 <= len(r["top_features"]) <= 5
    for f in r["top_features"]:
        assert isinstance(f["feature"], str) and isinstance(f["contribution"], float)


@pytest.mark.parametrize("url", ["bancaesempi0.it", "inps-rimborsi.com", "poste.it.verifica.top"])
def test_predict_scam(url):
    assert ml.predict(url)["probability"] > 0.8


@pytest.mark.parametrize("url", ["poste.it", "wikipedia.org", "stackoverflow.com", "netflix.es"])
def test_predict_legit(url):
    assert ml.predict(url)["probability"] < 0.2


def test_predict_without_model(monkeypatch, tmp_path):
    monkeypatch.setattr(ml, "MODEL_FILE", tmp_path / "manca")
    ml.load_model.cache_clear()
    try:
        assert ml.predict("a.com") is None
    finally:
        ml.load_model.cache_clear()


def test_exported_model_matches_sklearn():
    import numpy as np

    from backend.ml import train
    from backend.ml.features import extract

    rows = build_dataset.build()[:1500]
    texts, nums = zip(*(extract(u) for u, _, _ in rows))
    model = train.fit(texts, np.array(nums), [y for _, y, _ in rows])
    expected = train.probabilities(model, texts[:40], np.array(nums[:40]))
    exported = train.export(model)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(ml, "load_model", lambda: exported)
        got = [ml.predict(u)["probability"] for u, _, _ in rows[:40]]
    assert got == pytest.approx(list(expected), abs=1e-3)


def test_training_writes_extension_model_json(tmp_path, monkeypatch):
    from backend.ml import train

    model_data = {"ngrams": {"abc": [1.2, -0.5]}, "numeric": [], "intercept": 0.1}
    path = tmp_path / "extension" / "model.json"
    monkeypatch.setattr(train, "EXTENSION_MODEL_FILE", path)

    train.write_extension_model(model_data)

    assert json.loads(path.read_text(encoding="utf-8")) == model_data


def test_dataset_offline_and_repeatable():
    rows = build_dataset.build()
    assert rows == build_dataset.build()
    assert len({u for u, _, _ in rows}) == len(rows)
    for url, label, _ in rows:
        if label:
            assert not brands.official_brand(brands.parse_url(url).registered_domain)


def test_dataset_generator_of_c(monkeypatch):
    import types

    brand = brands.load_brands()[0]
    for fn, expected in [(lambda n: [{"domain": "sosia.top", "trick": "typo"}], ["sosia.top"]),
                         (lambda n: 1 / 0, None), (lambda n: [], None)]:
        monkeypatch.setitem(sys.modules, "backend.training", types.ModuleType("backend.training"))
        monkeypatch.setitem(sys.modules, "backend.training.generator",
                            types.SimpleNamespace(generate_lookalikes=fn))
        got = build_dataset._lookalikes(brand, build_dataset.random.Random(1))
        assert got == expected if expected else len(got) > 20


def test_model_info():
    r = client.get("/api/model/info")
    assert r.status_code == 200
    assert set(r.json()) == {"trained_on", "accuracy", "features", "trained_at"}
    assert r.json()["accuracy"] > 0.9 and r.json()["trained_on"] > 1000


@pytest.mark.parametrize("content", [None, "", "{rotto", "[]", "{}"])
def test_model_info_fallback(monkeypatch, tmp_path, content):
    f = tmp_path / "info.json"
    if content is not None:
        f.write_text(content)
    monkeypatch.setattr(app_module, "MODEL_INFO_FILE", f)
    r = client.get("/api/model/info")
    assert r.status_code == 200 and r.json()["trained_on"] == 0


@pytest.mark.parametrize("url,level", [
    ("bancaesempi0.it", "rosso"), ("inps-rimborsi.com", "rosso"), ("poste.it", "verde"),
    ("netflix.es", "verde"), ("https://poste-it.giacenza-pacchi.top/ritiro", "rosso")])
def test_api_with_ml(real_b, url, level):
    r = client.post("/api/analyze", json={"url": url}).json()
    assert r["results"][0]["ml"] is not None and r["overall"]["level"] == level
    assert r["explanation"]["text"] and r["explanation"]["source"] == "template"


# ---------------------------------------------------------------- spiegazioni di B
@pytest.mark.parametrize("profile", explain.PROFILES)
@pytest.mark.parametrize("url", [
    "posteitalaine.it", "p0ste.it", "xn--mnchen-3ya.de", "poste.it.verifica.com",
    "inps-rimborsi.com", "esempio.top", "a-b-c.com", "http://1.2.3.4", "bit.ly/x", "poste.it",
    "example.com", None])
def test_explanations(real_b, url, profile):
    text = None if url else "urgente: bonifico"
    r = analyzer.analyze_text(text=text, url=url, profile=profile)
    e = r["explanation"]
    assert set(e) == {"text", "source", "what_to_do"} and len(e["what_to_do"]) >= 2
    assert "{" not in e["text"] and "None" not in e["text"]
    if url and r["overall"]["level"] != "verde":
        assert r["results"][0]["registered_domain"] not in e["text"]


def test_every_template_has_three_profiles():
    for rule in signals.WEIGHTS:
        assert set(explain.TEMPLATES[rule]) == set(explain.PROFILES)
    for texts in explain.TEMPLATES.values():
        assert len(set(texts.values())) == 3


def test_feed_explanation(real_b, monkeypatch):
    monkeypatch.setattr(feeds, "is_listed", lambda p: True)
    text = analyzer.analyze_text(url="example.com")["explanation"]["text"]
    assert "segnalato" in text


# --------------------------------------------------------------------------- LLM
FACTS = {"profilo": "senior", "livello": "rosso"}


@pytest.mark.parametrize("env", [
    {}, {"LLM_MODE": "off", "LLM_API_KEY": "x"}, {"LLM_MODE": "live", "LLM_API_KEY": ""},
    {"LLM_MODE": "live", "LLM_API_KEY": "x", "LLM_PROVIDER": "altro"}])
def test_llm_off(monkeypatch, env):
    for k in ("LLM_MODE", "LLM_API_KEY", "LLM_PROVIDER"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(llm, "_call", broken)
    assert llm.enabled() is False and llm.cached_text(FACTS) is None


def live(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.setenv("LLM_API_KEY", "prova")
    monkeypatch.delenv("LLM_PROVIDER", raising=False)


def test_llm_never_blocks_and_hides_user_data(monkeypatch, real_b):
    import threading

    live(monkeypatch)
    release, done, seen = threading.Event(), threading.Event(), []
    original = llm._generate

    def slow(facts):
        seen.append(facts)
        release.wait(10)
        return "Testo scritto dal modello."

    def tracked(facts, key):
        original(facts, key)
        done.set()

    monkeypatch.setattr(llm, "_call", slow)
    monkeypatch.setattr(llm, "_generate", tracked)
    first = analyzer.analyze_text(text="segreto inps-rimborsi.com/privato")
    assert first["explanation"]["source"] == "template"
    release.set()
    assert done.wait(10)
    second = analyzer.analyze_text(text="segreto inps-rimborsi.com/privato")
    assert second["explanation"]["source"] == "llm"
    sent = json.dumps(seen)
    assert "segreto" not in sent and "rimborsi" not in sent and "privato" not in sent


@pytest.mark.parametrize("call", [broken, lambda f: "", lambda f: "vai su https://a.com", lambda f: "vai su a.com"])
def test_llm_bad_answer_is_discarded(monkeypatch, call):
    live(monkeypatch)
    monkeypatch.setattr(llm, "_call", call)
    llm._generate(FACTS, llm._key(FACTS))
    assert not llm.CACHE_FILE.exists()
