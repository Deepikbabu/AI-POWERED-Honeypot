"""JSONL implementation of the Store interface (one file per collection)."""
from __future__ import annotations

import json
import threading
from pathlib import Path

from .base import Store


class JsonlStore(Store):
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _path(self, collection: str) -> Path:
        if not collection.replace("_", "").isalnum():
            raise ValueError("bad collection name")
        return self.root / f"{collection}.jsonl"

    def append(self, collection: str, record: dict) -> None:
        line = json.dumps(record, ensure_ascii=False, default=str)
        with self._lock, self._path(collection).open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    def read_all(self, collection: str) -> list[dict]:
        p = self._path(collection)
        if not p.exists():
            return []
        with self._lock, p.open(encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def next_sequence(self, name: str) -> int:
        counters = self.root / "counters.json"
        with self._lock:
            data = json.loads(counters.read_text(encoding="utf-8")) if counters.exists() else {}
            data[name] = int(data.get(name, 0)) + 1
            counters.write_text(json.dumps(data), encoding="utf-8")
            return data[name]

    def get_officers(self) -> list[dict]:
        p = self.root / "officers.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
