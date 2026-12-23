"""Extraction + correlation for the officer screens (Chats page "Details found", Links page, Reports page).

Rules-only extraction runs here. The model stage stays switched off (config/llm.yaml); asking for it returns a plain
message. A saved extraction is a NEW version each time; the conversation file is never changed.
"""
from __future__ import annotations

import hmac
import json
import re
from pathlib import Path

from contracts.models import Officer
from correlation.engine import CorrelationEngine
from correlation.links import LinkError
from extraction.pipeline import run_extraction
from store.base import Store

ID_RE = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")
KINDS = ("past", "live", "web")
EXTRACTIONS = "extractions"


class CorrService:
    def __init__(self, store: Store, engine: CorrelationEngine, conversation_dir: Path, audit):
        self.store, self.engine, self.dir, self.audit = store, engine, Path(conversation_dir), audit

    def _refresh_index(self):
        """Complaints and case leads are indexed before a run (idempotent; complainant fields are never read)."""
        self.engine.index_stored_complaints()
        self.engine.index_case_leads()

    # ---- extraction -------------------------------------------------------------------------------------------------
    def _conversation(self, conversation_id: str) -> dict:
        if not ID_RE.match(conversation_id or ""):
            raise LinkError(422, "The conversation ID may only contain letters, digits, '-' and '_'.")
        path = self.dir / f"{conversation_id}.json"
        if not path.is_file():
            raise LinkError(404, "This conversation was not found.")
        return json.loads(path.read_text(encoding="utf-8"))

    def run_extraction(self, officer: Officer, conversation_id: str, mode: str = "rules_only") -> dict:
        if officer.role not in ("investigator", "supervisor", "admin"):
            raise LinkError(403, f"Your role ({officer.role}) cannot run extraction.")
        if mode != "rules_only":
            raise LinkError(503, "The model stage is switched off on this machine, so only the rules-only extraction "
                                 "can run. Ask the system owner to switch the model on first.")
        conv = self._conversation(conversation_id)
        self._refresh_index()
        result = run_extraction(conv, now=self.engine.now())
        prev = self.store.latest(EXTRACTIONS, "conversation_id", conversation_id)
        rec = {**result.model_dump(mode="json"), "version": (prev["version"] + 1) if prev else 1,
               "run_by": officer.officer_id}
        self.store.append(EXTRACTIONS, rec)
        self.engine.index_conversation(result, conv)
        self.engine.run_past(conversation_id=conversation_id)
        groups = [g.group_id for g in self.engine.groups.all()
                  if any(m.record.record_id == conversation_id for m in g.members)]
        self.audit(officer.officer_id, "extraction.run", conv.get("case_id"), conversation_id,
                   {"mode": mode, "identifiers": len(result.identifiers), "version": rec["version"]})
        return {**rec, "link_groups": groups}

    def get_extraction(self, conversation_id: str) -> dict:
        if not ID_RE.match(conversation_id or ""):
            raise LinkError(422, "The conversation ID may only contain letters, digits, '-' and '_'.")
        rec = self.store.latest(EXTRACTIONS, "conversation_id", conversation_id)
        if rec is None:
            raise LinkError(404, "No extraction has been run for this conversation yet.")
        return rec

    # ---- links (groups) ---------------------------------------------------------------------------------------------
    def list_groups(self, kind: str | None, q: str | None) -> list:
        if kind and kind not in KINDS:
            raise LinkError(422, "kind must be past, live or web.")
        return self.engine.list_groups(kind, q)

    def run_links(self, officer: Officer, kind: str, **target) -> list:
        if officer.role not in ("investigator", "supervisor", "admin"):
            raise LinkError(403, f"Your role ({officer.role}) cannot run a link check.")
        self._refresh_index()
        if kind == "web":
            self.engine.run_web()
        elif kind == "past":
            self.engine.run_past(**target)
        else:
            raise LinkError(422, "Only 'past' and 'web' runs can be started here. 'live' runs when a message arrives.")
        self.audit(officer.officer_id, f"links.run.{kind}", None, None, {k: v for k, v in target.items() if v})
        return self.engine.list_groups(kind)

    def group_detail(self, group_id: str) -> dict:
        g = self.engine.groups.get(group_id)
        return {"group": g.model_dump(mode="json"),
                "pair_links": [self.engine.links.get(i).model_dump(mode="json") for i in g.pair_link_ids],
                "history_versions": len(self.engine.groups.history(group_id))}


def check_service_token(configured: str | None, sent: str | None) -> tuple[int, str] | None:
    """None = allowed. Otherwise (status, message). Fails closed: with no token configured nobody gets in."""
    if not configured:
        return 503, "The bot hand-off is switched off: BOT_SERVICE_TOKEN is not set on the server."
    if not sent:
        return 401, "A service token is required (header X-Service-Token)."
    if not hmac.compare_digest(configured.encode("utf-8"), sent.encode("utf-8")):
        return 403, "This service token is not accepted."
    return None
