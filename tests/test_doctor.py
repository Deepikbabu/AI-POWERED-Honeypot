from __future__ import annotations

import urllib.error
import urllib.request

import pytest

from extraction.llm import LLMSettings
from scripts import doctor


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network used")))


S = LLMSettings()


def status(rows, name):
    return next(r[0] for r in rows if r[1] == name)


def test_skip_ollama_makes_no_connection(capsys):
    assert doctor.main(["--skip-ollama"]) == 0
    out = capsys.readouterr().out
    assert "skipped (--skip-ollama); no connection was made" in out and "PASS] Python" in out


def test_models_installed():
    rows = doctor.check_ollama(S, get=lambda url: {"models": [{"name": "qwen3:8b"}, {"name": "bge-m3:latest"}]},
                               ps=lambda: "NAME ID SIZE PROCESSOR\nqwen3:8b  abc  6 GB  100% GPU")
    assert status(rows, "extraction model") == "PASS" and status(rows, "embedding model") == "PASS"
    assert "100% GPU" in rows[-1][2]


def test_fallback_is_reported_not_hidden():
    rows = doctor.check_ollama(S, get=lambda url: {"models": [{"name": "qwen2.5:3b"}, {"name": "bge-m3"}]}, ps=lambda: "")
    assert status(rows, "extraction model") == "info" and "fallback qwen2.5:3b" in dict((r[1], r[2]) for r in rows)["extraction model"]


def test_missing_models_tell_the_user_what_to_run_and_never_pull():
    calls = []
    rows = doctor.check_ollama(S, get=lambda url: calls.append(url) or {"models": []}, ps=lambda: "")
    d = {r[1]: r for r in rows}
    assert d["extraction model"][0] == "FAIL" and "ollama pull qwen3:8b" in d["extraction model"][2]
    assert d["embedding model"][0] == "FAIL" and "never pulls" in d["embedding model"][2]
    assert all(u.endswith(("/api/tags", "/api/ps")) for u in calls)             # read-only endpoints only


def test_unreachable_server():
    def down(url):
        raise urllib.error.URLError("refused")
    rows = doctor.check_ollama(S, get=down)
    assert rows[0][0] == "FAIL" and "ollama serve" in rows[0][2]
