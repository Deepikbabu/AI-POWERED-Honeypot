"""The model interface. Nothing here talks to a real Ollama: network calls are blocked or faked."""
from __future__ import annotations

import json
import urllib.request

import pytest

from extraction import llm as llm_mod
from extraction.llm import (FakeLLMClient, LLMDisabledError, LLMError, LLMSettings, OllamaClient, load_llm_settings)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a network request was attempted")
    monkeypatch.setattr(urllib.request, "urlopen", boom)


def test_settings_file_values():
    s = load_llm_settings()
    assert s.enabled is False                                  # switched off until the operator turns it on
    assert (s.model, s.embedding_model, s.fallback_model) == ("qwen3:8b", "bge-m3", "qwen2.5:3b")
    assert (s.timeout_seconds, s.num_ctx, s.think, s.format, s.temperature) == (900, 8192, False, "json", 0)
    assert s.url == "http://localhost:11434"


def test_environment_and_flag_overrides(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "10.0.0.5:11434")
    s = load_llm_settings(model="llama3.1:8b")
    assert s.url == "http://10.0.0.5:11434" and s.model == "llama3.1:8b"


def test_disabled_client_refuses_before_any_request():
    c = OllamaClient(LLMSettings(enabled=False))
    with pytest.raises(LLMDisabledError):
        c.generate_json("s", "p", conversation_id="X")
    with pytest.raises(LLMDisabledError):
        c.installed_models()                                   # no_network fixture would fail the test if it tried


def test_default_settings_cannot_call_the_model():
    with pytest.raises(LLMDisabledError):
        OllamaClient().generate_json("s", "p", conversation_id="X")


class _Server(OllamaClient):
    """An enabled client whose HTTP layer is replaced by canned answers (still no network)."""
    def __init__(self, installed, **kw):
        super().__init__(LLMSettings(enabled=True, **kw))
        self.installed, self.requests = installed, []

    def _get(self, path):
        self.requests.append(("GET", path))
        return {"models": [{"name": n} for n in self.installed]}


def test_model_choice_uses_the_configured_model_when_present():
    c = _Server(["qwen3:8b", "llama3.1:8b"])
    assert c.resolve_model() == "qwen3:8b" and c.note is None


def test_model_choice_falls_back_and_says_so():
    c = _Server(["qwen2.5:3b"])
    assert c.resolve_model() == "qwen2.5:3b"
    assert "qwen3:8b is not installed" in c.note and "qwen2.5:3b" in c.note


def test_missing_model_is_an_error_and_never_pulled():
    c = _Server(["llama3.1:8b"])
    with pytest.raises(LLMError, match="never pulls"):
        c.resolve_model()
    assert all(m == "GET" for m, _ in c.requests)              # only a list request, never a pull/POST


def test_request_body_uses_the_configured_options(monkeypatch):
    sent = {}

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return json.dumps({"message": {"content": json.dumps({"ok": True})}}).encode()

    def fake_urlopen(req, timeout=None):
        sent.update(url=req.full_url, body=json.loads(req.data), timeout=timeout)
        return R()

    c = _Server(["qwen3:8b"])
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    assert c.generate_json("SYS", "PROMPT", conversation_id="X") == {"ok": True}
    b = sent["body"]
    assert sent["url"].endswith("/api/chat") and sent["timeout"] == 900
    assert (b["model"], b["think"], b["format"], b["stream"]) == ("qwen3:8b", False, "json", False)
    assert b["options"] == {"temperature": 0, "num_ctx": 8192}
    assert [m["role"] for m in b["messages"]] == ["system", "user"]


def test_bad_model_answer_is_an_error(monkeypatch):
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return json.dumps({"message": {"content": "not json"}}).encode()
    c = _Server(["qwen3:8b"])
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: R())
    with pytest.raises(LLMError, match="not valid JSON"):
        c.generate_json("s", "p", conversation_id="X")


def test_fake_client_reads_fixtures_and_reports_missing_ones():
    f = FakeLLMClient()
    assert f.has("HCONV-0011") and not f.has("HCONV-0001")
    assert "fraud_type" in f.generate_json("s", "p", conversation_id="HCONV-0011")
    with pytest.raises(LLMError, match="No saved answer"):
        f.generate_json("s", "p", conversation_id="HCONV-0001")


def test_no_source_file_points_at_a_cloud_endpoint():
    import pathlib
    for p in pathlib.Path("extraction").glob("*.py"):
        t = p.read_text(encoding="utf-8")
        for bad in ("api.openai.com", "api.anthropic.com", "generativelanguage", "huggingface.co/api"):
            assert bad not in t, (p, bad)
