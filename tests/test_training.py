"""Test del ruolo C (quiz, generatore, dashboard): solo dati sintetici, niente rete."""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

import backend.app as app_module  # noqa: E402
from backend.core import analyzer  # noqa: E402
from backend.training import generator, quiz, sms_templates  # noqa: E402

client = TestClient(app_module.app)


def test_routers_montati():
    assert {"quiz", "dashboard"} <= set(app_module.mount_optional_routers(app_module.FastAPI()))


def test_quiz_non_rivela_la_risposta():
    r = client.get("/api/quiz", params={"profile": "senior", "n": 20}).json()
    assert r["session_id"] and len(r["items"]) == 20
    for it in r["items"]:
        assert set(it) == {"id", "sms_text", "url_safe", "brand"}  # niente is_scam né trick
        assert "[.]" in it["url_safe"] and not it["url_safe"].startswith("http")


def test_quiz_circa_40_percento_veri():
    r = client.get("/api/quiz", params={"n": 10}).json()
    items = quiz._SESSIONS[r["session_id"]]["items"].values()
    assert sum(not i["is_scam"] for i in items) == 4


def test_risposta_statistiche_e_focus():
    r = client.get("/api/quiz", params={"n": 10}).json()
    sid = r["session_id"]
    hidden = quiz._SESSIONS[sid]["items"]
    for it in r["items"]:
        wrong = not hidden[it["id"]]["is_scam"]  # sbaglia apposta
        a = client.post("/api/quiz/answer", json={"session_id": sid, "item_id": it["id"], "answer_is_scam": wrong}).json()
        assert a["correct"] is False and a["explanation"]
    assert a["stats"]["answered"] == 10 and a["stats"]["correct"] == 0
    assert a["stats"]["level_name"] == "Pesce rosso"
    assert a["suggested_focus"] in generator.TRICKS
    # la stessa risposta due volte non conta doppio
    again = client.post("/api/quiz/answer", json={"session_id": sid, "item_id": r["items"][0]["id"], "answer_is_scam": True}).json()
    assert again["stats"]["answered"] == 10


def test_focus_forza_il_trucco():
    r = client.get("/api/quiz", params={"n": 10, "focus": "homoglyph"}).json()
    items = quiz._SESSIONS[r["session_id"]]["items"].values()
    assert all(i["trick"] == "homoglyph" for i in items if i["is_scam"])


def test_sessione_inesistente_404():
    assert client.post("/api/quiz/answer", json={"session_id": "x", "item_id": "y", "answer_is_scam": True}).status_code == 404


def test_scenario_e_marchio_coerenti():
    rng = random.Random(1)
    brands = generator.load_brands()
    for _ in range(50):
        b = sms_templates.brand_for_scenario("finto_familiare", brands, rng)
        assert b["name"] in sms_templates.SCENARIO_BRANDS["finto_familiare"]


def test_generate_lookalikes_per_il_modello():
    out = generator.generate_lookalikes("Poste Italiane")
    assert len(out) >= 30 and all("." in x["domain"] and x["domain"] != "poste.it" for x in out)
    assert generator.generate_lookalikes("Marchio inesistente") == []


def test_i_sosia_del_quiz_sono_riconosciuti_dal_motore(monkeypatch):
    """Coerenza col motore di Daour: nessun sosia del quiz deve uscire verde in Controlla."""
    monkeypatch.setattr(analyzer, "predict", None)  # solo regole, deterministico
    for trick in generator.TRICKS:
        r = client.get("/api/quiz", params={"n": 20, "focus": trick}).json()
        for it in quiz._SESSIONS[r["session_id"]]["items"].values():
            if it["is_scam"]:
                assert analyzer.analyze_url(it["domain"])["level"] != "verde", it["domain"]


def test_dashboard_reale_e_demo():
    real = client.get("/api/dashboard/stats").json()
    assert real["demo"] is False and {"total_answers", "error_rate", "by_trick", "by_profile", "most_dangerous_trick"} <= set(real)
    demo = client.get("/api/dashboard/stats", params={"demo": 1}).json()
    assert demo["demo"] is True and demo["total_answers"] == 690
    assert demo["most_dangerous_trick"]["trick"] == demo["by_trick"][0]["trick"]
