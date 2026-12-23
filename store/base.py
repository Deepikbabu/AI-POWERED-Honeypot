"""Store interface. JSONL today (store/jsonl.py); a database implementation can replace it
without touching callers. Records are plain dicts (use model.model_dump(mode="json")).
Append-only: there is no update or delete. A change is a new record with a higher `version`.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

SENSITIVE_COMPLAINT_FIELDS = ("victim_name", "victim_phone", "background")


class Store(ABC):
    @abstractmethod
    def append(self, collection: str, record: dict) -> None: ...

    @abstractmethod
    def read_all(self, collection: str) -> list[dict]: ...

    @abstractmethod
    def next_sequence(self, name: str) -> int:
        """Return 1, 2, 3, ... for the named counter (used for generated IDs)."""

    @abstractmethod
    def get_officers(self) -> list[dict]:
        """Local officer accounts (officers.json). Real SSO replaces this later."""

    # ---- derived reads (same for every backend) -------------------------------------
    def list_latest(self, collection: str, key_field: str) -> list[dict]:
        """Latest version of each record, in first-seen order."""
        latest: dict[str, dict] = {}
        order: list[str] = []
        for rec in self.read_all(collection):
            k = rec[key_field]
            if k not in latest:
                order.append(k)
            if k not in latest or rec.get("version", 0) >= latest[k].get("version", 0):
                latest[k] = rec
        return [latest[k] for k in order]

    def latest(self, collection: str, key_field: str, key: str) -> dict | None:
        best = None
        for rec in self.read_all(collection):
            if rec.get(key_field) == key and (best is None or rec.get("version", 0) >= best.get("version", 0)):
                best = rec
        return best

    def versions(self, collection: str, key_field: str, key: str) -> list[dict]:
        return [r for r in self.read_all(collection) if r.get(key_field) == key]

    def get_complaints(self, include_sensitive: bool = False) -> list[dict]:
        out = []
        for rec in self.read_all("complaints"):
            if not include_sensitive:
                rec = {k: v for k, v in rec.items() if k not in SENSITIVE_COMPLAINT_FIELDS}
            out.append(rec)
        return out

    def get_chats(self) -> list[dict]:
        return self.read_all("chats")
