"""The model interface for Stage B.

`LLMClient` is the only thing the pipeline talks to. Two implementations:
  * `OllamaClient`  - real calls to a LOCAL Ollama server. Refuses to run unless config/llm.yaml has
                      `enabled: true`. Nothing in the test suite or the rules-only evaluation uses it.
  * `FakeLLMClient` - reads saved answers from tests/fixtures/llm/<conversation_id>.json.

Standard library only (urllib), no cloud endpoints. The URL must point at this machine unless the
operator explicitly overrides it with OLLAMA_HOST.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config" / "llm.yaml"
DEFAULT_FIXTURES = ROOT / "tests" / "fixtures" / "llm"


class LLMDisabledError(RuntimeError):
    """Raised when something tries to call the model while config/llm.yaml has `enabled: false`."""


class LLMError(RuntimeError):
    """The model could not be reached, or its answer could not be read."""


@dataclass(frozen=True)
class LLMSettings:
    enabled: bool = False
    model: str = "qwen3:8b"
    fallback_model: str | None = "qwen2.5:3b"
    embedding_model: str = "bge-m3"
    url: str = "http://localhost:11434"
    timeout_seconds: int = 900
    num_ctx: int = 8192
    think: bool = False
    format: str = "json"
    temperature: float = 0


def load_llm_settings(path: Path | None = None, *, model: str | None = None) -> LLMSettings:
    """Read config/llm.yaml. `model` (the --model flag) and OLLAMA_HOST override the file."""
    raw = yaml.safe_load((path or DEFAULT_CONFIG).read_text(encoding="utf-8")) or {}
    known = {k: raw[k] for k in LLMSettings.__dataclass_fields__ if k in raw}
    s = LLMSettings(**known)
    host = os.environ.get("OLLAMA_HOST")
    if host:
        s = _replace(s, url=host if "://" in host else f"http://{host}")
    if model:
        s = _replace(s, model=model)
    return s


def _replace(s: LLMSettings, **kw) -> LLMSettings:
    d = {**s.__dict__, **kw}
    return LLMSettings(**d)


class LLMClient(Protocol):
    model: str
    note: str | None          # e.g. "fallback model used: ..." (shown in the result)

    def generate_json(self, system: str, prompt: str, *, conversation_id: str) -> dict:
        """Return the model's answer as a dict. Raise LLMError if it cannot."""


class FakeLLMClient:
    """Returns saved answers. Used by tests and for checking the pipeline without any model."""

    def __init__(self, fixtures_dir: Path | None = None, model: str = "fake-fixture"):
        self.fixtures_dir = fixtures_dir or DEFAULT_FIXTURES
        self.model = model
        self.note: str | None = "Answers read from saved fixtures; no model was run."
        self.calls: list[str] = []

    def has(self, conversation_id: str) -> bool:
        return (self.fixtures_dir / f"{conversation_id}.json").exists()

    def generate_json(self, system: str, prompt: str, *, conversation_id: str) -> dict:
        self.calls.append(conversation_id)
        path = self.fixtures_dir / f"{conversation_id}.json"
        if not path.exists():
            raise LLMError(f"No saved answer for {conversation_id} in {self.fixtures_dir}")
        return json.loads(path.read_text(encoding="utf-8"))


class OllamaClient:
    """Calls a local Ollama server. Never constructed by tests or by --rules-only."""

    def __init__(self, settings: LLMSettings | None = None):
        self.settings = settings or load_llm_settings()
        self.model = self.settings.model
        self.note: str | None = None
        self._checked = False

    # -- guard ----------------------------------------------------------------------
    def _require_enabled(self) -> None:
        if not self.settings.enabled:
            raise LLMDisabledError(
                "The model stage is switched off (enabled: false in config/llm.yaml). "
                "See README 'Running the models later' before turning it on.")

    def _get(self, path: str) -> dict:
        req = urllib.request.Request(self.settings.url.rstrip("/") + path)
        with urllib.request.urlopen(req, timeout=15) as r:           # noqa: S310 - local server
            return json.loads(r.read().decode("utf-8"))

    # -- model choice -----------------------------------------------------------------
    def installed_models(self) -> list[str]:
        self._require_enabled()
        try:
            return [m["name"] for m in self._get("/api/tags").get("models", [])]
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise LLMError(f"Could not reach Ollama at {self.settings.url}: {e}") from e

    def resolve_model(self) -> str:
        """Use the configured model; fall back (and say so) only if it is not installed. Never pulls."""
        have = self.installed_models()
        want = self.settings.model
        if _has_model(have, want):
            return want
        fb = self.settings.fallback_model
        if fb and _has_model(have, fb):
            self.model = fb
            self.note = f"Fallback model used: {want} is not installed, so {fb} ran instead."
            return fb
        raise LLMError(f"Model {want} is not installed (and no installed fallback). "
                       f"Install it yourself with `ollama pull {want}`; this code never pulls models.")

    # -- the call ------------------------------------------------------------------------
    def generate_json(self, system: str, prompt: str, *, conversation_id: str) -> dict:
        self._require_enabled()
        if not self._checked:
            self.resolve_model()
            self._checked = True
        body = {
            "model": self.model, "stream": False, "think": self.settings.think, "format": self.settings.format,
            "options": {"temperature": self.settings.temperature, "num_ctx": self.settings.num_ctx},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        }
        req = urllib.request.Request(self.settings.url.rstrip("/") + "/api/chat",
                                     data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.settings.timeout_seconds) as r:   # noqa: S310
                payload = json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise LLMError(f"Model call failed for {conversation_id}: {e}") from e
        content = (payload.get("message") or {}).get("content", "")
        try:
            out = json.loads(content)
        except ValueError as e:
            raise LLMError(f"The model's answer for {conversation_id} was not valid JSON.") from e
        if not isinstance(out, dict):
            raise LLMError(f"The model's answer for {conversation_id} was not a JSON object.")
        return out


def _has_model(installed: list[str], wanted: str) -> bool:
    w = wanted if ":" in wanted else wanted + ":latest"
    return any(n == wanted or n == w or n.split(":")[0] == wanted for n in installed)
