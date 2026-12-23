"""The Intelligence Correlation Agent: index, match, suggest. Nothing is linked automatically.

Three kinds of run (the three tabs on the Links page):
  * past: one case, conversation or complaint against everything already stored (or everything against everything),
          plus a search by value;
  * live: `on_new_message` / `on_new_complaint` match just the new identifiers and return the NEW suggestions;
  * web:  websites compared with each other.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import yaml

from contracts.correlation import IndexEntry, LinkSuggestion, RecordRef
from contracts.extraction import ExtractionResult
from correlation import index as idx
from correlation.embedder import Embedder, cosine
from correlation.groups import GroupStore
from correlation.links import LinkStore
from correlation.matching import (add_claim_context, candidate_links, is_common_domain, link_id, match_key,
                                  website_links)
from extraction.validators import validate_identifier
from store.base import SENSITIVE_COMPLAINT_FIELDS, Store

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = "corr_patterns"
SEARCH_TYPES = ("phone", "upi", "email", "website_url", "bank_account", "crypto_wallet", "username")


class NotCalibratedError(RuntimeError):
    """The scam-pattern rule was switched on without a calibrated threshold."""


def load_correlation_config(path: Path | None = None) -> dict:
    raw = yaml.safe_load((path or ROOT / "config" / "correlation.yaml").read_text(encoding="utf-8")) or {}
    sp = raw.get("scam_pattern") or {}
    return {"enabled": bool(sp.get("enabled", False)), "threshold": sp.get("threshold"),
            "require_same_fraud_type": bool(sp.get("require_same_fraud_type", True))}


class CorrelationEngine:
    def __init__(self, store: Store, common_domains: set[str], *, embedder: Embedder | None = None,
                 pattern_config: dict | None = None, allow_self_approval: bool = False,
                 clock: Callable[[], datetime] | None = None):
        self.store = store
        self.common = {d.lower() for d in common_domains}
        self.now = clock or (lambda: datetime.now(timezone.utc))
        self.links = LinkStore(store, allow_self_approval=allow_self_approval, clock=self.now)
        self.groups = GroupStore(store, self.links, allow_self_approval=allow_self_approval, clock=self.now)
        cfg = pattern_config if pattern_config is not None else load_correlation_config()
        self.pattern_enabled = bool(cfg.get("enabled"))
        self.pattern_threshold = cfg.get("threshold")
        self.require_same_fraud_type = bool(cfg.get("require_same_fraud_type", True))
        if self.pattern_enabled and self.pattern_threshold is None:
            raise NotCalibratedError("The scam-pattern rule is on but has no calibrated threshold. "
                                     "Run scripts/calibrate_scam_pattern.py first; a threshold is never guessed.")
        if self.pattern_enabled and embedder is None:
            raise ValueError("The scam-pattern rule needs an embedder.")
        self.embedder = embedder

    # ---- indexing ------------------------------------------------------------------------------------------------------
    def index_conversation(self, result: ExtractionResult, conv: dict) -> list[IndexEntry]:
        """Add one extracted conversation to the index. Returns the entries that were new."""
        new = idx.save_entries(self.store, idx.entries_from_extraction(result, conv))
        if self.pattern_enabled:
            self._save_pattern(result, conv)
        return new

    def index_complaint(self, complaint: dict) -> list[IndexEntry]:
        clean = {k: v for k, v in complaint.items() if k not in SENSITIVE_COMPLAINT_FIELDS}
        return idx.save_entries(self.store, idx.entries_from_complaint(clean))

    def index_snapshot(self, snapshot: dict) -> list[IndexEntry]:
        return idx.save_entries(self.store, idx.entries_from_snapshot(snapshot))

    def index_case_leads(self) -> list[IndexEntry]:
        return idx.save_entries(self.store, idx.entries_from_leads(self.store))

    def index_stored_complaints(self) -> list[IndexEntry]:
        out = []
        for c in self.store.get_complaints(include_sensitive=False):     # sensitive fields are never read
            out += idx.save_entries(self.store, idx.entries_from_complaint(c))
        return out

    # ---- scam-pattern vectors (only when calibrated and switched on) --------------------------------------------------------
    def _suspect_text(self, conv: dict) -> str:
        return "\n".join(m["text"] for m in conv["messages"] if m.get("role") == "suspect")

    def _save_pattern(self, result: ExtractionResult, conv: dict) -> None:
        have = {r["conversation_id"] for r in self.store.read_all(PATTERNS)}
        if result.conversation_id in have:
            return
        text = self._suspect_text(conv)
        if not text.strip():
            return
        vec = self.embedder.embed([text])[0]
        self.store.append(PATTERNS, {
            "conversation_id": result.conversation_id, "platform": result.platform, "case_id": conv.get("case_id"),
            "fraud_type": result.fraud_type.value if result.fraud_type else None, "vector": vec,
            "model": self.embedder.model, "synthetic": bool(result.synthetic)})

    def _pattern_links(self, kind: str, only: set[str] | None) -> list[LinkSuggestion]:
        if not (self.pattern_enabled and self.pattern_threshold is not None):
            return []
        rows = self.store.read_all(PATTERNS)
        out = {}
        for i, a in enumerate(rows):
            for b in rows[i + 1:]:
                if only is not None and a["conversation_id"] not in only and b["conversation_id"] not in only:
                    continue
                if self.require_same_fraud_type and (not a["fraud_type"] or a["fraud_type"] != b["fraud_type"]):
                    continue
                sim = cosine(a["vector"], b["vector"])
                if sim < self.pattern_threshold:
                    continue
                ka, kb = ("conversation", a["conversation_id"]), ("conversation", b["conversation_id"])
                lid = link_id("same_scam_pattern", "scam script", ka, kb)
                out[lid] = LinkSuggestion(
                    link_id=lid, kind=kind, strength="possible", match_type="same_scam_pattern",
                    shared_value=f"similar script (similarity {sim:.2f})",
                    record_a=RecordRef(record_type="conversation", record_id=a["conversation_id"], platform=a["platform"],
                                       case_id=a.get("case_id")),
                    record_b=RecordRef(record_type="conversation", record_id=b["conversation_id"], platform=b["platform"],
                                       case_id=b.get("case_id")),
                    why=("The suspect messages of these two chats follow a similar script and the same type of fraud "
                         f"({a['fraud_type']}). This is a possible match, not proof."),
                    note="No identifier is shared. Scam scripts are copied and sold, so this is weak evidence.",
                    synthetic=bool(a.get("synthetic") and b.get("synthetic")), created_at=self.now())
        return list(out.values())

    # ---- runs --------------------------------------------------------------------------------------------------------------
    def _run(self, anchor: list[IndexEntry], kind: str, only_conversations: set[str] | None = None) -> list[LinkSuggestion]:
        everything = idx.load_entries(self.store)
        found = candidate_links(anchor, everything, kind=kind, now=self.now(), common_domains=self.common)
        found = [ln for ln in found if not _same_case(ln)]
        found = add_claim_context(found, everything)
        found += self._pattern_links(kind, only_conversations)
        new = self.links.add_new(found)
        self.groups.sync()
        return new

    def run_past(self, *, conversation_id: str | None = None, case_id: str | None = None,
                 complaint_id: str | None = None) -> list[LinkSuggestion]:
        """One record (or everything, with no argument) against everything stored. Returns every link that touches it:
        new ones and the ones saved earlier, with their current status."""
        entries = idx.load_entries(self.store)
        if conversation_id:
            anchor = [e for e in entries if e.source_type == "conversation" and e.source_id == conversation_id]
            ids, only = {("conversation", conversation_id)}, {conversation_id}
        elif case_id:
            anchor = [e for e in entries if (e.source_type == "case" and e.source_id == case_id)
                      or (e.source_type == "conversation" and e.case_id == case_id)]
            convs = {e.source_id for e in anchor if e.source_type == "conversation"}
            ids, only = {("case", case_id)} | {("conversation", c) for c in convs}, convs
        elif complaint_id:
            anchor = [e for e in entries if e.source_type == "complaint" and e.source_id == complaint_id]
            ids, only = {("complaint", complaint_id)}, set()
        else:
            anchor, ids, only = entries, None, None
        self._run(anchor, "past", only)
        mine = self.links.all()
        if ids is None:
            return [ln for ln in mine if ln.kind != "web"]
        return [ln for ln in mine if ln.kind != "web" and ((ln.record_a.record_type, ln.record_a.record_id) in ids
                                                          or (ln.record_b.record_type, ln.record_b.record_id) in ids)]

    def search_value(self, query: str) -> dict:
        """Search by a value the officer typed: every stored record that contains it."""
        hits: dict[tuple[str, str, str], IndexEntry] = {}
        ignored = None
        for t in SEARCH_TYPES:
            v = validate_identifier(t, query)
            if v.validation == "invalid" or not v.kind or not v.normalized:
                continue
            probe = IndexEntry(entry_id="q", kind=v.kind, normalized=v.normalized, source_type="case", source_id="query")
            key = match_key(probe)
            if is_common_domain(probe, self.common):
                ignored = "common_domain"
                continue
            for e in idx.load_entries(self.store):
                if e.kind == v.kind and match_key(e) == key:
                    hits.setdefault((e.source_type, e.source_id, e.kind), e)
        records = [{"record_type": e.source_type, "record_id": e.source_id, "kind": e.kind, "value": e.normalized,
                    "platform": e.platform, "district": e.district, "evidence": e.message_id or e.source_id,
                    "synthetic": e.synthetic} for e in hits.values()]
        return {"query": query, "ignored_reason": ignored, "records": sorted(records, key=lambda r: (r["record_type"], r["record_id"]))}

    def list_groups(self, kind: str | None = None, q: str | None = None) -> list:
        """The Links page: one group per shared value. `kind` = past | live | web; `q` = a value or a record ID."""
        groups = self.groups.all()
        if kind:
            groups = [g for g in groups if kind in g.kinds]
        if q and q.strip():
            needles = {q.strip().lower()}
            for t in SEARCH_TYPES:
                v = validate_identifier(t, q)
                if v.validation != "invalid" and v.kind and v.normalized:
                    needles.add((match_key(IndexEntry(entry_id="q", kind=v.kind, normalized=v.normalized,
                                                      source_type="case", source_id="query")) or "").lower())
            needles.discard("")
            groups = [g for g in groups if any(n in g.shared_value.lower() or any(n == m.record.record_id.lower()
                                                                                    for m in g.members) for n in needles)]
        return groups

    def on_new_message(self, conv_meta: dict, message: dict) -> list[LinkSuggestion]:
        """Live: match just the identifiers of one new message. Only suspect messages count. Returns the NEW suggestions."""
        new = idx.save_entries(self.store, idx.entries_from_message(message, conv_meta))
        return self._run(new, "live") if new else []

    def on_new_complaint(self, complaint: dict) -> list[LinkSuggestion]:
        new = self.index_complaint(complaint)
        return self._run(new, "live") if new else []

    def run_web(self) -> list[LinkSuggestion]:
        found = website_links(idx.load_entries(self.store), now=self.now(), common_domains=self.common)
        self.links.add_new(found)
        self.groups.sync()
        return [ln for ln in self.links.all() if ln.kind == "web"]


def _same_case(ln: LinkSuggestion) -> bool:
    """Two records of the same case tell the officer nothing new."""
    a, b = ln.record_a, ln.record_b
    ca = a.record_id if a.record_type == "case" else a.case_id
    cb = b.record_id if b.record_type == "case" else b.case_id
    return bool(ca and cb and ca == cb)
