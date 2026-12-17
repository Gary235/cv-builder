import json
from pathlib import Path

from app import llm
from app.parser import parse_heuristic
from app.schemas import Profile
from app.tailor import tailor

PROFILE = Profile.model_validate_json(Path("eval/sample_profile.json").read_text(encoding="utf-8"))
POSTING = "Senior Backend Developer\nRequisitos:\n- 5+ años de experiencia con Python y FastAPI\n- Experiencia con Kubernetes y Terraform\n"


class Fake(llm.Provider):
    name = "fake"

    def __init__(self, reply=None, boom=False):
        self.reply, self.boom, self.calls = reply, boom, []

    def ready(self):
        return True

    def complete(self, system, user, max_tokens):
        self.calls.append(user)
        if self.boom:
            raise TimeoutError("slow")
        return self.reply(user) if callable(self.reply) else self.reply


def _bullets():
    cv = tailor(PROFILE, parse_heuristic(POSTING))  # needs mock active
    return [b for r in cv.experience for b in r.bullets if b.id]


def test_extract_json_robust():
    assert llm.extract_json('Sure!\n```json\n{"a": {"b": 1}}\n```') == {"a": {"b": 1}}
    assert llm.extract_json('noise {bad} then {"ok": true} tail') == {"ok": True}
    assert llm.extract_json("no json") is None


def test_auto_falls_to_mock(monkeypatch):
    monkeypatch.setenv("CV_LLM_PROVIDER", "auto")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("CV_CLAUDE_BIN", "/nonexistent")
    monkeypatch.setenv("CV_OLLAMA_HOST", "http://127.0.0.1:1")
    llm.OllamaProvider._tags = (0.0, [])
    llm.set_provider(None)
    assert llm.provider().name == "mock" and llm.info()["mode"] == "mock"
    llm.set_provider(None)


def test_explicit_unready_provider_is_mock(monkeypatch):
    monkeypatch.setenv("CV_LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    llm.set_provider(None)
    assert llm.provider().name == "mock"
    llm.set_provider(None)


def test_provider_error_falls_back_deterministic():
    llm.set_provider(Fake(boom=True))
    try:
        cv = tailor(PROFILE, parse_heuristic(POSTING))
        assert cv.mode == "mock" and "llm_unavailable_fallback_mock" in cv.warnings and cv.experience
    finally:
        llm.set_provider(None)


def test_fabrication_rejected_valid_rewrite_kept():
    llm.set_provider(llm.MockProvider())
    base = tailor(PROFILE, parse_heuristic(POSTING))
    bl = [b for r in base.experience for b in r.bullets if b.id]
    good, bad_num, bad_skill = bl[0], bl[1], bl[2]
    reply = {"summary": "Backend engineer with Kubernetes and 40 years of experience.",
             "bullets": {good.id: good.text.rstrip(".") + ".", bad_num.id: bad_num.text + " 999%", bad_skill.id: bad_skill.text + " using Kubernetes and Terraform"}}
    fake = Fake(json.dumps(reply))
    llm.set_provider(fake)
    try:
        cv = tailor(PROFILE, parse_heuristic(POSTING))
        assert cv.mode == "llm"
        texts = " ".join(b.text for r in cv.experience for b in r.bullets)
        assert "999" not in texts and "Terraform" not in texts
        assert "40 years" not in cv.summary and "Kubernetes" not in cv.summary
        assert cv.warnings  # guard reported rejections
        assert fake.calls and "email" not in fake.calls[0].lower()  # only needed text is sent
    finally:
        llm.set_provider(None)


def test_health_reports_provider(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setenv("CV_DATA_DIR", str(tmp_path))
    llm.set_provider(Fake("{}"))
    try:
        from app.main import app
        h = TestClient(app).get("/api/health").json()
        assert h["provider"] == "fake" and h["mode"] == "llm"
    finally:
        llm.set_provider(None)


def test_basic_auth(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setenv("CV_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CV_BASIC_AUTH_PASSWORD", "s3cret")
    from app.main import app
    c = TestClient(app)
    assert c.get("/api/health").status_code == 401 and c.get("/").status_code == 401
    assert c.get("/api/profile", auth=("cv", "wrong")).status_code == 401
    assert c.get("/api/health", auth=("cv", "s3cret")).status_code == 200
    monkeypatch.delenv("CV_BASIC_AUTH_PASSWORD")
    assert c.get("/api/health").status_code == 200
