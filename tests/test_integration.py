import base64
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

import backend.app as app_module  # noqa: E402
from backend.core import analyzer, feeds, llm  # noqa: E402
from backend.training import live, quiz  # noqa: E402

client = TestClient(app_module.app)


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    monkeypatch.setattr(feeds, "CACHE_FILE", tmp_path / "feeds.json")
    monkeypatch.setattr(llm, "CACHE_FILE", tmp_path / "llm.json")
    monkeypatch.setenv("LLM_MODE", "off")
    monkeypatch.delenv("LIVE_HOST", raising=False)
    live._LIVE_SESSIONS.clear()
    quiz._SESSIONS.clear()
    for group in quiz.GLOBAL_STATS.values():
        for counters in group.values():
            for key in counters:
                counters[key] = 0


# ------------------------------------------------------------------------ quiz
def test_quiz_does_not_leak_answer():
    data = client.get("/api/quiz?profile=senior&n=30").json()
    truth = {k: v["is_scam"] for k, v in quiz._SESSIONS[data["session_id"]]["items"].items()}
    assert set(truth.values()) == {True, False}
    for item in data["items"]:
        assert set(item) == {"id", "sms_text", "url_safe", "brand"}
        assert "." not in item["url_safe"].replace("[.]", "")
        assert not item["url_safe"].lower().startswith("http")
    assert "is_scam" not in json.dumps(data)


def test_quiz_focus_brand_in_subdomain_fully_defanged():
    data = client.get("/api/quiz?focus=brand_in_subdomain&n=15").json()
    for item in data["items"]:
        assert "." not in item["url_safe"].replace("[.]", "")


@pytest.mark.parametrize("say_scam", [True, False])
def test_quiz_answer(say_scam):
    data = client.get("/api/quiz?n=20").json()
    for item in data["items"]:
        r = client.post("/api/quiz/answer", json={
            "session_id": data["session_id"], "item_id": item["id"], "answer_is_scam": say_scam}).json()
        assert r["correct"] == (r["is_scam"] == say_scam)
        assert (r["trick"] == "official_domain") == (not r["is_scam"])
        assert r["stats"]["level_name"] and r["explanation"]
    assert r["stats"]["answered"] == 20


def test_quiz_answer_unknown():
    body = {"session_id": "x", "item_id": "y", "answer_is_scam": True}
    assert client.post("/api/quiz/answer", json=body).status_code == 404


def test_every_trick_has_italian_label():
    text = (ROOT / "frontend/js/quiz-local.js").read_text(encoding="utf-8")
    for trick in (*quiz.TRICKS, "punycode", "ip_address", "url_shortener", "official_domain"):
        assert f"{trick}: \"" in text


# ------------------------------------------------------------------------ live
def start(**cfg):
    s = client.post("/api/live/session", json=cfg).json()
    head = {"X-Host-Token": s["host_token"]}
    base = f"/api/live/{s['live_id']}"

    def join(name):
        return client.post(f"{base}/join", json={"nickname": name}).json()["player_id"]

    def state(pid=None):
        return client.get(f"{base}/state", params={"player_id": pid} if pid else {}).json()

    def answer(pid, scam):
        return client.post(f"{base}/answer", json={"player_id": pid, "answer_is_scam": scam})

    def step():
        return client.post(f"{base}/next", headers=head).json()

    return s, join, state, answer, step


def test_live_session(monkeypatch):
    monkeypatch.setattr(live, "_get_local_ip", lambda: "192.168.1.20")
    s = client.post("/api/live/session").json()
    assert len(s["live_id"]) == 4 and s["live_id"].isalpha() and s["live_id"].isupper()
    assert s["join_url"] == f"http://192.168.1.20:8000/live.html?id={s['live_id']}"
    assert base64.b64decode(s["qr_png_base64"]).startswith(b"\x89PNG")
    monkeypatch.setenv("LIVE_HOST", "10.0.0.5")
    assert "10.0.0.5" in client.post("/api/live/session").json()["join_url"]


def test_local_ip_fallback(monkeypatch):
    def no_network(*a, **k):
        raise OSError

    monkeypatch.setattr(live.socket, "socket", no_network)
    assert live._get_local_ip() == "localhost"


def test_live_full_game():
    s, join, state, answer, step = start(n=3)
    a, b, c = join("Ada"), join("Bea"), join("Ada")
    assert state()["phase"] == "lobby" and state()["question"] is None
    assert state()["players_count"] == 3
    assert answer(a, True).status_code == 409  # non ancora partito

    for i in range(3):
        st = step()
        truth = live._LIVE_SESSIONS[s["live_id"]]["questions"][i]["is_scam"]
        before = st["leaderboard"]
        assert st["phase"] == "question" and 0 < st["seconds_left"] <= 20
        assert set(st["question"]) == {"id", "index", "total", "sms_text", "url_safe", "brand"}
        assert answer(a, truth).json() == {"accepted": True, "already_answered": False}
        assert answer(a, not truth).json()["already_answered"] is True
        answer(b, not truth)
        during = state(a)
        assert during["answers_count"] == 2 and during["leaderboard"] == before  # punti nascosti
        assert "correct" not in during["you"] and during["you"]["answered"] is True
        st = step()
        assert st["phase"] == "reveal" and st["question"]["is_scam"] is truth
        assert state(a)["you"]["correct"] is True and state(b)["you"]["correct"] is False
        assert state(c)["you"]["correct"] is None and state(a)["you"]["rank"] == 1
        assert answer(c, truth).status_code == 409
    final = step()
    assert final["phase"] == "end" and step()["phase"] == "end"
    board = final["leaderboard"]
    assert [p["nickname"] for p in board][0] == "Ada" and board[0]["correct"] == 3
    assert {p["nickname"] for p in board} == {"Ada", "Bea", "Ada 2"}
    for pid in (a, b, c):
        assert pid not in json.dumps(state())
    assert client.post(f"/api/live/{s['live_id']}/join", json={"nickname": "x"}).status_code == 409


def test_live_next_is_only_for_presenter():
    s, *_ = start()
    for headers in ({}, {"X-Host-Token": "sbagliato"}):
        assert client.post(f"/api/live/{s['live_id']}/next", headers=headers).status_code == 403


def test_live_timeout_reveals_and_scores_once():
    s, join, state, answer, step = start(n=1)
    pid = join("Ada")
    step()
    session = live._LIVE_SESSIONS[s["live_id"]]
    answer(pid, session["questions"][0]["is_scam"])
    session["started_at"] -= 100
    assert state()["phase"] == "reveal"
    score = state(pid)["you"]["score"]
    assert score >= 100 and state(pid)["you"]["score"] == score
    assert step()["phase"] == "end"


def test_live_unknown_and_bad_input():
    assert client.get("/api/live/ZZZZ/state").status_code == 404
    s, join, state, answer, step = start()
    step()
    assert answer("p-inventato", True).status_code == 404
    assert client.get(f"/api/live/{s['live_id'].lower()}/state").status_code == 200
    join("   ")
    join("x" * 50)
    assert all(0 < len(p["nickname"]) <= 20 for p in state()["leaderboard"])
    assert client.post("/api/live/session", json={"n": 0}).status_code == 422


def test_live_questions_agree_with_engine():
    for q in live._generate_questions(20):
        level = analyzer.analyze_url(q["domain"])["level"]
        assert level == ("rosso" if q["is_scam"] else "verde")
        assert "://" not in q["url_safe"].replace("hxxps://", "") and "[.]" in q["url_safe"]


# ------------------------------------------------------------------- dashboard
def check_totals(d):
    assert sum(x["answered"] for x in d["by_trick"]) == d["total_answers"]
    assert sum(x["errors"] for x in d["by_trick"]) == d["total_errors"]
    assert sum(x["answered"] for x in d["by_profile"].values()) == d["total_answers"]
    assert set(d["by_profile"]) == {"senior", "giovane", "esperto"}


def test_dashboard_bootstrap():
    d = client.get("/api/dashboard/stats").json()
    assert d["source"] == "demo_seed" and d["total_answers"] > 0
    assert 0 < d["error_rate"] < 1
    assert d["most_dangerous_trick"]["trick"] == "homoglyph"
    check_totals(d)


def test_dashboard_real_answers():
    data = client.get("/api/quiz?profile=giovane&n=20").json()
    for item in data["items"]:
        client.post("/api/quiz/answer", json={
            "session_id": data["session_id"], "item_id": item["id"], "answer_is_scam": True})
    d = client.get("/api/dashboard/stats").json()
    assert d["source"] == "live" and d["total_answers"] == 20 and d["total_errors"] == 8
    assert d["by_profile"]["giovane"]["answered"] == 20
    assert d["most_dangerous_trick"] is None  # sbagliati solo messaggi veri
    check_totals(d)


# --------------------------------------------------------------------- pagine
PAGES = ["index.html", "quiz.html", "dashboard.html"]


@pytest.mark.parametrize("page", ["", *PAGES, "demo-sosia.html"])
def test_pages(page):
    r = client.get(f"/{page}")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]


@pytest.mark.parametrize("page", PAGES)
def test_navigation_and_local_files(page):
    import re

    html = client.get(f"/{page}").text
    for target in PAGES:
        assert f'href="{target}"' in html
    for path in re.findall(r'(?:src|href)="((?:js|css)/[^"]+)"', html):
        assert client.get(f"/{path}").status_code == 200
    assert not re.search(r'(?:src|href)="https?://', html)


def test_styles_do_not_block_offline():
    assert "@import" not in (ROOT / "frontend/css/style.css").read_text(encoding="utf-8")


def test_extension_files():
    manifest = json.loads((ROOT / "extension/manifest.json").read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == 3 and "action" in manifest
    code = (ROOT / "extension/background.js").read_text(encoding="utf-8")
    for color in ("#16a34a", "#eab308", "#dc2626"):
        assert color in code


def test_demo_page_is_red_for_the_extension():
    r = client.post("/api/analyze", json={
        "url": "http://bancaesempio.it.localhost:8000/demo-sosia.html"}).json()
    assert r["overall"]["level"] == "rosso"
    assert r["results"][0]["closest_brand"]["official_domain"] == "bancaesempio.it"
