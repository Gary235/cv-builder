import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import guard
from app.parser import parse_heuristic
from app.schemas import Profile
from app.scoring import match, total_years
from app.tailor import tailor

PROFILE = Profile.model_validate_json(Path("eval/sample_profile.json").read_text(encoding="utf-8"))
POSTING_ES = """Senior Backend Developer
Requisitos:
- 5+ años de experiencia con Python y FastAPI
- Experiencia con Kubernetes y Terraform
Deseable:
- GCP
"""
POSTING_EN = "Data Engineer\nRequirements:\n- 3 years of experience with Python, SQL and Airflow\n- Power BI dashboards\nNice to have:\n- Spark\n"


def test_parser_es():
    p = parse_heuristic(POSTING_ES)
    assert p.language == "es" and p.seniority.level == "senior" and p.seniority.years == 5
    assert p.requirements[0].keywords == ["Python", "FastAPI"] and p.requirements[2].kind == "nice"


def test_parser_en():
    p = parse_heuristic(POSTING_EN)
    assert p.language == "en" and "Airflow" in p.keywords and p.requirements[0].years == 3


def test_match_gaps_cite_related_and_never_invent():
    m = match(PROFILE, parse_heuristic(POSTING_ES), "es")
    kt = [r for r in m.requirements if "Kubernetes" in r.missing_keywords][0]
    assert kt.status in ("missing", "partial") and kt.related and kt.how_to_close
    assert "Kubernetes" in m.missing_keywords and 0 < m.score < 100


def test_total_years():
    assert total_years(PROFILE, (2026, 12)) > 8


def test_guard_rejects_invented():
    assert not guard.check_rewrite("Reduje costos 30% con Docker", "Reduje costos 50% con Docker")[0]
    assert not guard.check_rewrite("Reduje costos 30% con Docker", "Reduje costos 30% con Docker y Kubernetes")[0]
    assert guard.check_rewrite("Reduje costos 30% con Docker", "Reduje costos en 30% usando Docker")[0]


def test_tailor_only_real_content(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("CV_LLM_PROVIDER", "mock")
    from app import llm as _l; _l.set_provider(None)
    cv = tailor(PROFILE, parse_heuristic(POSTING_ES))
    src = {a.text for e in PROFILE.experience for a in e.achievements}
    assert all(any(b.text.startswith(s) for s in src) for r in cv.experience for b in r.bullets)
    assert set(cv.skills) == {s.name for s in PROFILE.skills}
    assert cv.mode == "mock" and "Kubernetes" not in cv.summary


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CV_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("CV_LLM_PROVIDER", "mock")
    from app import llm as _l; _l.set_provider(None)
    monkeypatch.setenv("CV_PAID_TIER", "0")
    from app.main import app
    return TestClient(app)


def test_api_flow_and_exports(client):
    assert client.get("/api/health").json()["mode"] == "mock"
    assert client.get("/api/i18n/es").json()["cv.experience"] == "Experiencia"
    assert client.get("/api/onboarding").json()["total_minutes"] <= 15
    assert client.put("/api/profile", json=json.loads(PROFILE.model_dump_json())).status_code == 200
    r = client.post("/api/analyze", json={"posting_text": POSTING_ES}).json()
    assert r["match"]["score"] > 0 and r["cv"]["lang"] == "es"
    pdf = client.post("/api/export/pdf", json={"cv": r["cv"]})
    assert pdf.content[:4] == b"%PDF"
    docx = client.post("/api/export/docx", json={"cv": r["cv"]})
    assert docx.content[:2] == b"PK"
    en = client.post("/api/analyze", json={"posting_text": POSTING_ES, "lang": "en"}).json()
    assert en["cv"]["lang"] == "en"


def test_premium_gated(client, monkeypatch):
    assert client.post("/api/premium/cover-letter", json={"posting_text": POSTING_ES}).status_code == 402
    monkeypatch.setenv("CV_PAID_TIER", "1")
    client.put("/api/profile", json=json.loads(PROFILE.model_dump_json()))
    assert "text" in client.post("/api/premium/cover-letter", json={"posting_text": POSTING_ES}).json()
    assert client.post("/api/premium/interview-prep", json={"posting_text": POSTING_ES}).json()["questions"]
