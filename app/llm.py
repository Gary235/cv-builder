"""Pluggable LLM provider layer. CV_LLM_PROVIDER = auto | claude-cli | ollama | anthropic | mock.

Every provider only turns (system, user) text into a JSON object. Callers (tailor.py, parser.py) treat
the result as UNTRUSTED: rewrites still pass app/guard.py, and any failure returns None so the caller
falls back to the deterministic path.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
from typing import Optional

from . import config

log = logging.getLogger("cvgen.llm")

PROVIDERS = ("auto", "claude-cli", "ollama", "anthropic", "mock")


def extract_json(text: str) -> Optional[dict]:
    """Pull the first balanced top-level JSON object out of free text (handles ```json fences, prose)."""
    if not text:
        return None
    dec = json.JSONDecoder()
    i = text.find("{")
    while i != -1:
        try:
            obj, _ = dec.raw_decode(text, i)
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
        i = text.find("{", i + 1)
    return None


class Provider:
    name = "mock"

    def model(self) -> str:
        return ""

    def ready(self) -> bool:
        return False

    def complete(self, system: str, user: str, max_tokens: int) -> str:  # returns raw text
        raise NotImplementedError


class MockProvider(Provider):
    name = "mock"


class AnthropicProvider(Provider):
    name = "anthropic"

    def model(self) -> str:
        return config.model()

    def ready(self) -> bool:
        return bool(config.api_key())

    def complete(self, system: str, user: str, max_tokens: int) -> str:
        import anthropic

        client = anthropic.Anthropic(api_key=config.api_key())
        msg = client.messages.create(model=config.model(), max_tokens=max_tokens, system=system,
                                     messages=[{"role": "user", "content": user}])
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


class ClaudeCliProvider(Provider):
    """Runs the local `claude -p` binary using the owner's own login. No tools, no session, no settings,
    neutral cwd. Personal/local use only (see README: not for serving other users)."""
    name = "claude-cli"

    def __init__(self) -> None:
        self._ok: Optional[bool] = None

    def _bin(self) -> Optional[str]:
        return os.environ.get("CV_CLAUDE_BIN") or shutil.which("claude")

    def model(self) -> str:
        return os.environ.get("CV_CLI_MODEL", "") or "default"

    def ready(self) -> bool:
        if self._ok is None:
            b = self._bin()
            try:
                self._ok = bool(b) and subprocess.run([b, "--version"], capture_output=True, timeout=15).returncode == 0
            except Exception:
                self._ok = False
        return self._ok

    def complete(self, system: str, user: str, max_tokens: int) -> str:
        timeout = float(os.environ.get("CV_LLM_TIMEOUT", "120"))
        cmd = [self._bin(), "-p", "--tools", "", "--system-prompt", system + "\nOutput ONLY one JSON object, no prose, no code fences.",
               "--no-session-persistence", "--disable-slash-commands", "--setting-sources", "", "--output-format", "json"]
        if os.environ.get("CV_CLI_MODEL"):
            cmd += ["--model", os.environ["CV_CLI_MODEL"]]
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        with tempfile.TemporaryDirectory() as cwd:  # neutral dir: no CLAUDE.md / project files in reach
            p = subprocess.run(cmd, input=user, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env)
        if p.returncode != 0:
            raise RuntimeError(f"claude exited {p.returncode}: {p.stderr[:200]}")
        out = json.loads(p.stdout)
        events = out if isinstance(out, list) else [out]
        for e in reversed(events):
            if isinstance(e, dict) and e.get("type") == "result":
                if e.get("is_error"):
                    raise RuntimeError(f"claude error: {str(e.get('result'))[:200]}")
                return e.get("result") or ""
        raise RuntimeError("no result event from claude")


class OllamaProvider(Provider):
    name = "ollama"
    _tags: tuple[float, list[str]] = (0.0, [])

    def _host(self) -> str:
        return os.environ.get("CV_OLLAMA_HOST", "http://localhost:11434").rstrip("/")

    def _models(self) -> list[str]:
        ts, cached = OllamaProvider._tags
        if time.time() - ts < 30:
            return cached
        try:
            with urllib.request.urlopen(self._host() + "/api/tags", timeout=2) as r:
                names = [m["name"] for m in json.load(r).get("models", [])]
        except Exception:
            names = []
        OllamaProvider._tags = (time.time(), names)
        return names

    def model(self) -> str:
        want = os.environ.get("CV_OLLAMA_MODEL", "")
        if want:
            return want
        names = self._models()
        for pref in ("gemma3:1b", "qwen2:1.5b"):
            if pref in names:
                return pref
        return names[0] if names else "gemma3:1b"

    def ready(self) -> bool:
        return bool(self._models())

    def complete(self, system: str, user: str, max_tokens: int) -> str:
        body = json.dumps({"model": self.model(), "stream": False, "format": "json",
                           "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                           "options": {"temperature": 0.2, "num_predict": max_tokens}}).encode()
        req = urllib.request.Request(self._host() + "/api/chat", body, {"content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=float(os.environ.get("CV_LLM_TIMEOUT", "120"))) as r:
            return json.load(r).get("message", {}).get("content", "")


_REGISTRY = {"anthropic": AnthropicProvider, "claude-cli": ClaudeCliProvider, "ollama": OllamaProvider, "mock": MockProvider}
_active: Optional[Provider] = None


def requested() -> str:
    v = os.environ.get("CV_LLM_PROVIDER", "auto").strip().lower() or "auto"
    return v if v in PROVIDERS else "auto"


def _resolve() -> Provider:
    want = requested()
    if want != "auto":
        p = _REGISTRY[want]()
        if want != "mock" and not p.ready():
            log.warning("provider %s not ready; using mock", want)
            return MockProvider()
        return p
    for name in ("anthropic", "claude-cli", "ollama"):
        p = _REGISTRY[name]()
        if p.ready():
            return p
    return MockProvider()


def provider() -> Provider:
    global _active
    if _active is None:
        _active = _resolve()
    return _active


def set_provider(p: Optional[Provider]) -> None:
    """Install a provider (tests) or None to re-resolve from env on next use."""
    global _active
    _active = p


def available() -> bool:
    return provider().name != "mock"


def info() -> dict:
    p = provider()
    return {"provider": p.name, "requested": requested(), "model": p.model(), "mode": "llm" if p.name != "mock" else "mock"}


def complete_json(system: str, user: str, max_tokens: int = 4000) -> Optional[dict]:
    """Ask the active provider for a JSON object. None on ANY failure so callers use the deterministic path."""
    p = provider()
    if p.name == "mock":
        return None
    try:
        return extract_json(p.complete(system, user, max_tokens))
    except Exception as e:  # timeout, network, auth, bad output: never break the user flow
        log.warning("LLM provider %s failed, falling back to deterministic mode: %s", p.name, e)
        return None
