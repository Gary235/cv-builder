import pytest

from app import llm


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch):
    """Tests never depend on the developer's .env: no auth, mock provider unless a test installs one."""
    monkeypatch.delenv("CV_BASIC_AUTH_PASSWORD", raising=False)
    monkeypatch.setenv("CV_LLM_PROVIDER", "mock")
    llm.set_provider(None)
    yield
    llm.set_provider(None)
