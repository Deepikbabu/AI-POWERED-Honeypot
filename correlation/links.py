"""Link records: storage, the officer / Inspector status flow, the audit trail and the report bundle.

Status flow (CLAUDE.md rule 4: nothing is linked automatically):

    suggested -> officer_correct | officer_not_correct          (an investigator or supervisor decides, with a reason)
    officer_correct -> sent_for_approval                         (the officer sends it up)
    sent_for_approval -> approved | sent_back                    (a SUPERVISOR decides; ALLOW_SELF_APPROVAL for demos)
    sent_back / officer_not_correct -> officer_correct | officer_not_correct   (the officer may change their mind)

Every change writes a new version of the record (the Store is append-only) and one audit entry with the officer ID.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Callable

from contracts.correlation import LinkSuggestion, ReportEvidence, ReportLink
from contracts.models import AuditEntry, Officer
from store.base import Store

COLLECTION = "links"


class LinkError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def _dump(m) -> dict:
    return m.model_dump(mode="json")


class LinkStore:
    def __init__(self, store: Store, *, allow_self_approval: bool = False,
                 clock: Callable[[], datetime] | None = None):
        self.store = store
        self.allow_self_approval = allow_self_approval
        self.now = clock or (lambda: datetime.now(timezone.utc))

    # ---- reads -------------------------------------------------------------------------------------------------------
    def all(self) -> list[LinkSuggestion]:
        return [LinkSuggestion(**r) for r in self.store.list_latest(COLLECTION, "link_id")]

    def get(self, link_id: str) -> LinkSuggestion:
        r = self.store.latest(COLLECTION, "link_id", link_id)
        if r is None:
            raise LinkError(404, "This link suggestion does not exist.")
        return LinkSuggestion(**r)

    def history(self, link_id: str) -> list[dict]:
        return self.store.versions(COLLECTION, "link_id", link_id)

    # ---- writes ------------------------------------------------------------------------------------------------------
    def add_new(self, links: list[LinkSuggestion], officer_id: str = "system:correlation") -> list[LinkSuggestion]:
        """Save links that are not stored yet; an existing link (any status) is left exactly as it is."""
        have = {r["link_id"] for r in self.store.list_latest(COLLECTION, "link_id")}
        new = []
        for ln in links:
            if ln.link_id in have:
                continue
            have.add(ln.link_id)
            self.store.append(COLLECTION, _dump(ln))
            self._audit(officer_id, "link.suggest", ln, {"match_type": ln.match_type, "strength": ln.strength, "kind": ln.kind})
            new.append(ln)
        return new

    def _save(self, ln: LinkSuggestion, **changes) -> LinkSuggestion:
        data = {**ln.model_dump(), **changes, "version": ln.version + 1}
        new = LinkSuggestion(**data)
        self.store.append(COLLECTION, _dump(new))
        return new

    def _audit(self, officer_id: str, action: str, ln: LinkSuggestion, detail: dict | None = None, flagged: str | None = None):
        case_id = ln.record_a.case_id or ln.record_b.case_id
        entry = AuditEntry(audit_id="AUD-" + uuid.uuid4().hex[:12], at=self.now(), officer_id=officer_id, action=action,
                           case_id=case_id, target_id=ln.link_id, detail=detail or {}, flagged=flagged)
        self.store.append("audit", _dump(entry))

    @staticmethod
    def _need_role(officer: Officer, roles: tuple[str, ...], what: str):
        if officer.role not in roles:
            raise LinkError(403, f"Your role ({officer.role}) cannot {what}.")

    def decide(self, link_id: str, officer: Officer, decision: str, reason: str = "") -> LinkSuggestion:
        """The officer says whether the suggestion is correct. A reason is required for 'not_correct'."""
        self._need_role(officer, ("investigator", "supervisor"), "decide on a link")
        if decision not in ("correct", "not_correct"):
            raise LinkError(422, "The decision must be 'correct' or 'not_correct'.")
        ln = self.get(link_id)
        if ln.status in ("sent_for_approval", "approved"):
            raise LinkError(409, "This link has already been sent for approval. It cannot be changed here.")
        if decision == "not_correct" and not reason.strip():
            raise LinkError(422, "Please give a reason when a link is marked not correct.")
        status = "officer_correct" if decision == "correct" else "officer_not_correct"
        new = self._save(ln, status=status, decided_by=officer.officer_id, decided_at=self.now(), reason=reason.strip())
        self._audit(officer.officer_id, f"link.{status}", new, {"reason_given": bool(reason.strip())})
        return new

    def send_for_approval(self, link_ids: list[str], officer: Officer) -> list[LinkSuggestion]:
        self._need_role(officer, ("investigator", "supervisor"), "send a link for approval")
        links = [self.get(i) for i in link_ids]
        for ln in links:
            if ln.status != "officer_correct":
                raise LinkError(409, f"Link {ln.link_id} must be marked correct by an officer before it can be sent for approval.")
        out = []
        for ln in links:
            new = self._save(ln, status="sent_for_approval", sent_by=officer.officer_id, sent_at=self.now())
            self._audit(officer.officer_id, "link.send_for_approval", new)
            out.append(new)
        return out

    def approval(self, link_id: str, officer: Officer, decision: str, remarks: str = "") -> LinkSuggestion:
        """The Inspector (supervisor) approves or sends the link back."""
        self._need_role(officer, ("supervisor",), "approve a link")
        if decision not in ("approve", "send_back"):
            raise LinkError(422, "The decision must be 'approve' or 'send_back'.")
        ln = self.get(link_id)
        if ln.status != "sent_for_approval":
            raise LinkError(409, "Only a link that was sent for approval can be approved or sent back.")
        flagged = None
        if decision == "approve" and officer.officer_id in (ln.decided_by, ln.sent_by):
            if not self.allow_self_approval:
                raise LinkError(403, "You marked or sent this link yourself, so another supervisor must approve it.")
            flagged = "self_approval"
        if decision == "send_back" and not remarks.strip():
            raise LinkError(422, "Please say why the link is sent back.")
        status = "approved" if decision == "approve" else "sent_back"
        new = self._save(ln, status=status, approved_by=officer.officer_id, approved_at=self.now(),
                         approval_remarks=remarks.strip())
        self._audit(officer.officer_id, f"link.{status}", new, {"remarks_given": bool(remarks.strip())}, flagged)
        return new

    # ---- report bundle -----------------------------------------------------------------------------------------------
    def build_report_evidence(self, case_id: str) -> ReportEvidence:
        """Approved links that touch this case (directly, or through one of its conversations), with all evidence items and
        their SHA-256. Anything not approved is left out."""
        rows = []
        for ln in self.all():
            if ln.status != "approved":
                continue
            if case_id in (ln.record_a.case_id, ln.record_b.case_id) or case_id in (ln.record_a.record_id, ln.record_b.record_id):
                rows.append(ReportLink(link=ln, evidence=list(ln.evidence)))
        return ReportEvidence(case_id=case_id, generated_at=self.now(), links=rows)
