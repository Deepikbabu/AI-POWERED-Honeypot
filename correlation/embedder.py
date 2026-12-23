"""Embeddings for the "same scam pattern" rule.

`Embedder` is the only thing correlation talks to. Two implementations:
  * `OllamaEmbedder` - real calls to a LOCAL Ollama server (bge-m3). Refuses to run unless config/llm.yaml has
                       `enabled: true`. Nothing in the tests or the default configuration uses it.
  * `FakeEmbedder`   - deterministic hashed character n-grams. No model, no network. For tests only: its similarity
                       numbers say nothing about how bge-m3 behaves, so a threshold is never taken from it.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import urllib.error
import urllib.request
from typing import Protocol

from extraction.llm import LLMDisabledError, LLMError, LLMSettings, load_llm_settings


class Embedder(Protocol):
    model: str

    def embed(self, texts: list[str]) -> list[list[float]]:
        """One L2-normalised vector per text."""


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))        # vectors are already L2-normalised


def _normalise(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


class FakeEmbedder:
    """Hashed character 3-grams of the lower-cased text, 256 dimensions."""
    model = "fake-ngram-256"
    DIM = 256

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            s = re.sub(r"\s+", " ", t.lower())
            v = [0.0] * self.DIM
            for i in range(max(len(s) - 2, 1)):
                h = int(hashlib.md5(s[i:i + 3].encode("utf-8")).hexdigest()[:8], 16)
                v[h % self.DIM] += 1.0
            out.append(_normalise(v))
        return out


class OllamaEmbedder:
    def __init__(self, settings: LLMSettings | None = None):
        self.settings = settings or load_llm_settings()
        self.model = self.settings.embedding_model

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not self.settings.enabled:
            raise LLMDisabledError("Embeddings are switched off (config/llm.yaml has enabled: false). "
                                   "Nothing was sent to Ollama.")
        body = json.dumps({"model": self.model, "input": texts}).encode("utf-8")
        req = urllib.request.Request(self.settings.url.rstrip("/") + "/api/embed", data=body,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.settings.timeout_seconds) as r:
                data = json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            raise LLMError(f"Could not get embeddings from Ollama: {e}") from e
        vectors = data.get("embeddings")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise LLMError("Ollama returned an unexpected embeddings answer.")
        return [_normalise([float(x) for x in v]) for v in vectors]
