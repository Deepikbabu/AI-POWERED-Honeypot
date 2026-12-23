"""Link GROUPS: one group per shared value (e.g. UPI synvijay758@ybl: 1 chat + 4 complaints), as on the Links page.

The pairwise LinkSuggestion records (correlation/links.py) stay in the store as the audit trail. The officer decides on
the GROUP and may mark a single member "not related" with a reason. The status flow and the Inspector's approval work
on the group; each change is copied onto the pairwise records so the trail stays complete.

    suggested -> officer_correct | officer_not_correct -> sent_for_approval -> approved | sent_back

A record that joins a group AFTER the officer decided sets `needs_review`: the group keeps its status, but it cannot be
approved until an officer looks at it again. A report contains only the members that were present at approval.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Callable

from contracts.correlation import (EvidenceItem, GroupMember, LinkGroup, LinkSuggestion, RecordRef, ReportEvidence,
                                   ReportGroup)
from contracts.models import AuditEntry, Officer
from correlation.links import LinkError, LinkStore
from correlation.matching import KIND_LABEL, STRENGTH_RANK, group_sentence
from store.base import Store

COLLECTION = "link_groups"


def group_id(match_type: str, shared_value: str) -> str:
    return "GRP-" + hashlib.sha1(f"{match_type}|{shared_value}".encode("utf-8")).hexdigest()[:12]


def _dump(m) -> dict:
    return m.model_dump(mode="json")


def _rkey(r: RecordRef) -> tuple[str, str]:
    return (r.record_type, r.record_id)


class GroupStore:
    def __init__(self, store: Store, links: LinkStore, *, allow_self_approval: bool = False,
                 clock: Callable[[], datetime] | None = None):
        self.store, self.links = store, links
        self.allow_self_approval = allow_self_approval
        self.now = clock or (lambda: datetime.now(timezone.utc))

    # ---- reads -------------------------------------------------------------------------------------------------------
    def all(self) -> list[LinkGroup]:
        return [LinkGroup(**r) for r in self.store.list_latest(COLLECTION, "group_id")]

    def get(self, gid: str) -> LinkGroup:
        r = self.store.latest(COLLECTION, "group_id", gid)
        if r is None:
            raise LinkError(404, "This link group does not exist.")
        return LinkGroup(**r)

    def history(self, gid: str) -> list[dict]:
        return self.store.versions(COLLECTION, "group_id", gid)

    # ---- building groups from the pairwise links ------------------------------------------------------------------------
    def sync(self, officer_id: str = "system:correlation") -> list[LinkGroup]:
        """Create or update one group per (match type, shared value) from all pairwise links. Idempotent."""
        buckets: dict[tuple[str, str], list[LinkSuggestion]] = {}
        for ln in self.links.all():
            buckets.setdefault((ln.match_type, ln.shared_value), []).append(ln)
        have = {g.group_id: g for g in self.all()}
        changed = []
        for (mt, shared), lns in sorted(buckets.items()):
            gid = group_id(mt, shared)
            old = have.get(gid)
            members: dict[tuple[str, str], GroupMember] = {_rkey(m.record): m for m in (old.members if old else [])}
            added = False
            for ln in lns:
                for ref in (ln.record_a, ln.record_b):
                    ev = [e for e in ln.evidence if e.item in ref.evidence_ids]
                    m = members.get(_rkey(ref))
                    if m is None:
                        members[_rkey(ref)] = GroupMember(record=ref, evidence=ev)
                        added = True
                        continue
                    ids = list(dict.fromkeys(m.record.evidence_ids + ref.evidence_ids))
                    seen = {(e.item, e.sha256) for e in m.evidence}
                    m.evidence = m.evidence + [e for e in ev if (e.item, e.sha256) not in seen]
                    m.record = m.record.model_copy(update={"evidence_ids": ids})
            ml = list(members.values())
            related = [m.record for m in ml if m.related]
            first = lns[0]
            if mt in ("same_scam_pattern", "same_payment_on_two_sites"):
                why = first.why
            else:
                why = group_sentence(KIND_LABEL.get(first.value_kind or "", "detail"), shared, related)
            fields = dict(
                kinds=sorted({ln.kind for ln in lns}, key=("past", "live", "web").index),
                strength=min((ln.strength for ln in lns), key=STRENGTH_RANK.get), value_kind=first.value_kind,
                members=[_dump(m) for m in ml], pair_link_ids=sorted({ln.link_id for ln in lns}), why=why,
                context=list(dict.fromkeys(c for ln in lns for c in ln.context)),
                note=next((ln.note for ln in lns if ln.note), ""), synthetic=all(ln.synthetic for ln in lns))
            if old is None:
                g = LinkGroup(group_id=gid, match_type=mt, shared_value=shared, created_at=self.now(), updated_at=self.now(),
                              **fields)
                self.store.append(COLLECTION, _dump(g))
                self._audit(officer_id, "group.create", g, {"members": len(ml), "strength": g.strength})
                changed.append(g)
                continue
            before = old.model_dump(mode="json")
            if all(before[k] == v for k, v in fields.items()):
                continue
            g = self._save(old, **fields, needs_review=old.needs_review or (added and old.status != "suggested"))
            self._audit(officer_id, "group.update", g, {"members": len(ml), "needs_review": g.needs_review})
            changed.append(g)
        return changed

    # ---- helpers ------------------------------------------------------------------------------------------------------
    def _save(self, g: LinkGroup, **changes) -> LinkGroup:
        new = LinkGroup(**{**g.model_dump(), **changes, "version": g.version + 1, "updated_at": self.now()})
        self.store.append(COLLECTION, _dump(new))
        return new

    def _audit(self, officer_id: str, action: str, g: LinkGroup, detail: dict | None = None, flagged: str | None = None):
        case_id = next((m.record.case_id for m in g.members if m.record.case_id), None)
        self.store.append("audit", _dump(AuditEntry(
            audit_id="AUD-" + uuid.uuid4().hex[:12], at=self.now(), officer_id=officer_id, action=action, case_id=case_id,
            target_id=g.group_id, detail=detail or {}, flagged=flagged)))

    @staticmethod
    def _need_role(officer: Officer, roles: tuple[str, ...], what: str):
        if officer.role not in roles:
            raise LinkError(403, f"Your role ({officer.role}) cannot {what}.")

    def _propagate(self, g: LinkGroup, officer_id: str):
        """Copy the group's status onto the pairwise records (audit trail). A pair that touches a member marked
        'not related' is recorded as not correct."""
        if g.status == "suggested":
            return
        bad = {_rkey(m.record) for m in g.members if not m.related}
        for lid in g.pair_link_ids:
            ln = self.links.get(lid)
            touches = _rkey(ln.record_a) in bad or _rkey(ln.record_b) in bad
            target = "officer_not_correct" if touches else g.status
            if ln.status == target:
                continue
            new = self.links._save(
                ln, status=target, decided_by=g.decided_by, decided_at=g.decided_at, reason=g.reason,
                sent_by=g.sent_by, sent_at=g.sent_at, approved_by=g.approved_by, approved_at=g.approved_at,
                approval_remarks=g.approval_remarks)
            self.links._audit(officer_id, f"link.{target}", new, {"via_group": g.group_id})

    @staticmethod
    def _related(g: LinkGroup) -> list[GroupMember]:
        return [m for m in g.members if m.related]

    # ---- the officer ------------------------------------------------------------------------------------------------
    def _mark(self, g: LinkGroup, officer: Officer, record_id: str, reason: str) -> LinkGroup:
        if not reason.strip():
            raise LinkError(422, "Please give a reason when a record is marked not related.")
        hit = [m for m in g.members if m.record.record_id == record_id]
        if not hit:
            raise LinkError(404, f"Record {record_id} is not in this group.")
        members = [m.model_copy(update={"related": False, "not_related_reason": reason.strip(),
                                        "marked_by": officer.officer_id, "marked_at": self.now()})
                   if m.record.record_id == record_id else m for m in g.members]
        new = self._save(g, members=[_dump(m) for m in members])
        self._audit(officer.officer_id, "group.member_not_related", new, {"record_id": record_id, "reason_given": True})
        return new

    def mark_not_related(self, gid: str, officer: Officer, record_id: str, reason: str) -> LinkGroup:
        self._need_role(officer, ("investigator", "supervisor"), "change a link group")
        g = self.get(gid)
        if g.status in ("sent_for_approval", "approved"):
            raise LinkError(409, "This group has already been sent for approval. It cannot be changed here.")
        g = self._mark(g, officer, record_id, reason)
        if len(self._related(g)) < 2 and g.status != "officer_not_correct":
            g = self._save(g, status="officer_not_correct", decided_by=officer.officer_id, decided_at=self.now(),
                           reason="Fewer than two related records remain.", needs_review=False)
            self._audit(officer.officer_id, "group.officer_not_correct", g, {"auto": True})
        self._propagate(g, officer.officer_id)
        return self.get(gid)

    def decide(self, gid: str, officer: Officer, decision: str, reason: str = "",
               not_related: list[dict] | None = None) -> LinkGroup:
        """The officer says whether the group is correct. Reasons are required for 'not_correct' and for every member
        marked not related. A correct group needs at least two related records."""
        self._need_role(officer, ("investigator", "supervisor"), "decide on a link group")
        if decision not in ("correct", "not_correct"):
            raise LinkError(422, "The decision must be 'correct' or 'not_correct'.")
        g = self.get(gid)
        if g.status in ("sent_for_approval", "approved"):
            raise LinkError(409, "This group has already been sent for approval. It cannot be changed here.")
        if decision == "not_correct" and not reason.strip():
            raise LinkError(422, "Please give a reason when a group is marked not correct.")
        for nr in not_related or []:
            g = self._mark(g, officer, nr.get("record_id", ""), nr.get("reason", ""))
        if decision == "correct" and len(self._related(g)) < 2:
            raise LinkError(422, "A group needs at least two related records. Mark it not correct instead.")
        status = "officer_correct" if decision == "correct" else "officer_not_correct"
        g = self._save(g, status=status, decided_by=officer.officer_id, decided_at=self.now(), reason=reason.strip(),
                       needs_review=False, why=g.why)
        self._audit(officer.officer_id, f"group.{status}", g, {"reason_given": bool(reason.strip()),
                                                             "not_related": len(not_related or [])})
        self._propagate(g, officer.officer_id)
        return g

    def send_for_approval(self, group_ids: list[str], officer: Officer) -> list[LinkGroup]:
        self._need_role(officer, ("investigator", "supervisor"), "send a link group for approval")
        groups = [self.get(i) for i in group_ids]
        for g in groups:
            if g.status != "officer_correct":
                raise LinkError(409, f"Group {g.group_id} must be marked correct by an officer before it can be sent for approval.")
            if g.needs_review:
                raise LinkError(409, f"Group {g.group_id} has new records since it was marked correct. Please check it again.")
        out = []
        for g in groups:
            new = self._save(g, status="sent_for_approval", sent_by=officer.officer_id, sent_at=self.now())
            self._audit(officer.officer_id, "group.send_for_approval", new)
            self._propagate(new, officer.officer_id)
            out.append(new)
        return out

    # ---- the Inspector ----------------------------------------------------------------------------------------------
    def approval(self, gid: str, officer: Officer, decision: str, remarks: str = "") -> LinkGroup:
        self._need_role(officer, ("supervisor",), "approve a link group")
        if decision not in ("approve", "send_back"):
            raise LinkError(422, "The decision must be 'approve' or 'send_back'.")
        g = self.get(gid)
        if g.status != "sent_for_approval":
            raise LinkError(409, "Only a group that was sent for approval can be approved or sent back.")
        flagged = None
        if decision == "approve":
            if g.needs_review:
                raise LinkError(409, "New records joined this group after it was marked correct. Send it back for another check.")
            if officer.officer_id in (g.decided_by, g.sent_by):
                if not self.allow_self_approval:
                    raise LinkError(403, "You marked or sent this group yourself, so another supervisor must approve it.")
                flagged = "self_approval"
        if decision == "send_back" and not remarks.strip():
            raise LinkError(422, "Please say why the group is sent back.")
        status = "approved" if decision == "approve" else "sent_back"
        members = [m.model_copy(update={"approved": decision == "approve" and m.related}) for m in g.members]
        new = self._save(g, status=status, approved_by=officer.officer_id, approved_at=self.now(),
                         approval_remarks=remarks.strip(), members=[_dump(m) for m in members])
        self._audit(officer.officer_id, f"group.{status}", new, {"remarks_given": bool(remarks.strip())}, flagged)
        self._propagate(new, officer.officer_id)
        return new

    # ---- report bundle ----------------------------------------------------------------------------------------------
    def build_report_evidence(self, case_id: str) -> ReportEvidence:
        """Approved groups that touch this case, with the evidence of the members that were approved (and still related).
        Nothing that is not approved is included."""
        rows = []
        for g in self.all():
            if g.status != "approved":
                continue
            if not any(case_id in (m.record.case_id, m.record.record_id) for m in g.members if m.approved):
                continue
            ev, seen = [], set()
            for m in g.members:
                if m.approved:
                    for e in m.evidence:
                        if (e.item, e.sha256) not in seen:
                            seen.add((e.item, e.sha256))
                            ev.append(EvidenceItem(item=e.item, sha256=e.sha256))
            rows.append(ReportGroup(group=g, evidence=ev))
        return ReportEvidence(case_id=case_id, generated_at=self.now(), groups=rows)
