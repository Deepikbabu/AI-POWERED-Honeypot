"""Business rules for cases, leads, engagement plans, the bot hand-off and intake checks.

Every rule lives here (not only in the UI). Routes in api/main.py are thin wrappers.
Logging never includes case background or complainant data.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable

from contracts.models import (AuditEntry, CaseRecord, EngagementPlan, IntakeCheck, IntakeDecision,
                              Officer, RelatedRef, SuspectLead)
from correlation.engine import CorrelationEngine
from correlation.intake import run_intake
from extraction.validators import validate_identifier
from store.base import Store

from .config import ConfigData, Settings
from .corr_service import CorrService

log = logging.getLogger("honeypot.service")

WRITE_ROLES = ("investigator", "admin")


class ServiceError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


IST = timezone(timedelta(hours=5, minutes=30))


def _aware(dt: datetime) -> datetime:
    """Times typed without a zone are read as Indian Standard Time."""
    return dt if dt.tzinfo else dt.replace(tzinfo=IST)


def _dump(model) -> dict:
    return model.model_dump(mode="json")


class Service:
    def __init__(self, store: Store, settings: Settings, config: ConfigData,
                 clock: Callable[[], datetime] | None = None):
        self.store, self.settings, self.config = store, settings, config
        self.now = clock or (lambda: datetime.now(timezone.utc))
        self.engine = CorrelationEngine(store, config.common_domains, clock=self.now,
                                        allow_self_approval=settings.allow_self_approval)
        self.corr = CorrService(store, self.engine, settings.conversation_dir, self.audit)

    # ------------------------------------------------------------------ officers / audit
    def officer(self, officer_id: str | None) -> Officer:
        if not officer_id:
            raise ServiceError(401, "Please sign in. No officer was identified for this request.")
        for o in self.store.get_officers():
            if o["officer_id"] == officer_id:
                return Officer(**o)
        raise ServiceError(401, "This officer account is not known.")

    def _require_role(self, officer: Officer, roles: tuple[str, ...], what: str):
        if officer.role not in roles:
            raise ServiceError(403, f"Your role ({officer.role}) cannot {what}.")

    def audit(self, officer_id: str, action: str, case_id: str | None = None, target_id: str | None = None,
              detail: dict | None = None, flagged: str | None = None) -> None:
        entry = AuditEntry(audit_id="AUD-" + uuid.uuid4().hex[:12], at=self.now(), officer_id=officer_id,
                           action=action, case_id=case_id, target_id=target_id,
                           detail=detail or {}, flagged=flagged)
        self.store.append("audit", _dump(entry))

    def list_audit(self, case_id: str | None = None) -> list[dict]:
        rows = self.store.read_all("audit")
        return [r for r in rows if case_id is None or r.get("case_id") == case_id]

    # ------------------------------------------------------------------ cases
    def _check_case_fields(self, data: dict):
        if not (data.get("case_ref") or data.get("isr_no") or data.get("ncrp_ack_no")):
            raise ServiceError(422, "Enter at least one of: complaint reference, ISR No. or NCRP acknowledgement number.")
        if data.get("district") not in self.config.districts:
            raise ServiceError(422, "Choose a Tamil Nadu district from the list.")

    def create_case(self, officer: Officer, data: dict) -> CaseRecord:
        self._require_role(officer, WRITE_ROLES, "create a case")
        self._check_case_fields(data)
        now = self.now()
        case_id = f"CASE-{now.year}-{self.store.next_sequence('case'):06d}"
        rec = CaseRecord(
            case_id=case_id, version=1, isr_no=data.get("isr_no"), case_ref=data.get("case_ref"),
            ncrp_ack_no=data.get("ncrp_ack_no"), fir_no=data.get("fir_no"),
            complaint_date=data.get("complaint_date"), district=data["district"],
            police_station=data["police_station"], fraud_category=data["fraud_category"],
            background=data.get("background", ""), related_refs=[], status="draft",
            created_by=officer.officer_id, created_at=now, updated_by=officer.officer_id, updated_at=now)
        self.store.append("cases", _dump(rec))
        self.audit(officer.officer_id, "case.create", case_id, case_id, {"fraud_category": rec.fraud_category})
        log.info("case created %s", case_id)           # background is never logged
        return rec

    def get_case(self, case_id: str) -> CaseRecord:
        rec = self.store.latest("cases", "case_id", case_id)
        if not rec:
            raise ServiceError(404, f"Case {case_id} was not found.")
        return CaseRecord(**rec)

    def list_cases(self) -> list[dict]:
        """Case list: background is left out (it is shown only on the case detail page)."""
        out = []
        for r in self.store.list_latest("cases", "case_id"):
            r = dict(r)
            r.pop("background", None)
            out.append(r)
        return out

    def _save_case_version(self, officer_id: str, case: CaseRecord, **changes) -> CaseRecord:
        new = case.model_copy(update={**changes, "version": case.version + 1,
                                      "updated_by": officer_id, "updated_at": self.now()})
        new = CaseRecord(**_dump(new))
        self.store.append("cases", _dump(new))
        return new

    def update_case(self, officer: Officer, case_id: str, changes: dict) -> CaseRecord:
        self._require_role(officer, WRITE_ROLES, "change a case")
        case = self.get_case(case_id)
        allowed = {"isr_no", "case_ref", "ncrp_ack_no", "fir_no", "complaint_date", "district",
                   "police_station", "fraud_category", "background"}
        upd = {k: v for k, v in changes.items() if k in allowed}
        merged = {**_dump(case), **upd}
        self._check_case_fields(merged)
        new = self._save_case_version(officer.officer_id, case, **upd)
        self.audit(officer.officer_id, "case.update", case_id, case_id, {"fields": sorted(upd)})
        return new

    def add_related_ref(self, officer: Officer, case_id: str, ref_type: str, ref_id: str, note: str = "") -> CaseRecord:
        self._require_role(officer, WRITE_ROLES, "add a reference")
        case = self.get_case(case_id)
        ref = RelatedRef(ref_type=ref_type, ref_id=ref_id, note=note, added_by=officer.officer_id,
                         added_at=self.now(), source="officer")
        new = self._save_case_version(officer.officer_id, case, related_refs=[*case.related_refs, ref])
        self.audit(officer.officer_id, "case.related_ref.add", case_id, ref_id, {"ref_type": ref_type})
        return new

    def _set_status(self, officer_id: str, case_id: str, status: str):
        case = self.get_case(case_id)
        if case.status != status:
            self._save_case_version(officer_id, case, status=status)

    # ------------------------------------------------------------------ leads
    def leads_for_case(self, case_id: str, include_removed: bool = False) -> list[dict]:
        rows = [r for r in self.store.list_latest("leads", "lead_id") if r["case_id"] == case_id]
        return rows if include_removed else [r for r in rows if not r.get("removed")]

    def add_lead(self, officer: Officer, case_id: str, data: dict) -> tuple[SuspectLead, IntakeCheck]:
        self._require_role(officer, WRITE_ROLES, "add a suspect lead")
        case = self.get_case(case_id)
        if case.status == "closed":
            raise ServiceError(409, "This case is closed.")
        v = validate_identifier(data["identifier_type"], data["value"])
        lead = SuspectLead(
            lead_id="LEAD-" + uuid.uuid4().hex[:10].upper(), case_id=case_id, version=1,
            platform=data["platform"], identifier_type=data["identifier_type"], value=data["value"],
            normalized_value=v.normalized, validation=v.validation, validation_note=v.note,
            synthetic=v.synthetic, notes=data.get("notes", ""), source=data.get("source", "officer"),
            created_by=officer.officer_id, created_at=self.now())
        self.store.append("leads", _dump(lead))
        self.audit(officer.officer_id, "lead.add", case_id, lead.lead_id,
                   {"platform": lead.platform, "identifier_type": lead.identifier_type, "validation": lead.validation})
        if case.status == "draft":
            self._set_status(officer.officer_id, case_id, "leads_entered")
        check = self.run_intake_check(officer, case_id, "lead_saved")
        return lead, check

    def remove_lead(self, officer: Officer, case_id: str, lead_id: str) -> SuspectLead:
        self._require_role(officer, WRITE_ROLES, "remove a lead")
        rec = self.store.latest("leads", "lead_id", lead_id)
        if not rec or rec["case_id"] != case_id:
            raise ServiceError(404, "Lead not found in this case.")
        for p in self._latest_plans(case_id):
            if lead_id in p.lead_ids and p.status in ("draft", "pending_approval", "approved"):
                raise ServiceError(409, "This lead is in an engagement plan. Change the plan first (an approved plan then needs fresh approval).")
        new = SuspectLead(**{**rec, "version": rec["version"] + 1, "removed": True})
        self.store.append("leads", _dump(new))
        self.audit(officer.officer_id, "lead.remove", case_id, lead_id)
        return new

    # ------------------------------------------------------------------ engagement plans
    def _latest_plans(self, case_id: str | None = None) -> list[EngagementPlan]:
        rows = self.store.list_latest("engagement_plans", "plan_id")
        return [EngagementPlan(**r) for r in rows if case_id is None or r["case_id"] == case_id]

    def get_plan(self, plan_id: str) -> EngagementPlan:
        rec = self.store.latest("engagement_plans", "plan_id", plan_id)
        if not rec:
            raise ServiceError(404, f"Plan {plan_id} was not found.")
        return EngagementPlan(**rec)

    def effective_status(self, plan: EngagementPlan) -> str:
        if plan.status == "approved" and plan.valid_until <= self.now():
            return "expired"
        return plan.status

    def _capability(self, platform: str) -> str:
        v = self.config.capabilities.get(platform, {}).get("outbound_allowed", False)
        return "conditional" if v == "conditional" else ("true" if v is True else "false")

    def _validate_plan_input(self, case_id: str, data: dict) -> dict:
        lead_ids = list(dict.fromkeys(data.get("lead_ids", [])))
        if not lead_ids:
            raise ServiceError(422, "Select at least one account to engage.")
        if not data.get("objectives"):
            raise ServiceError(422, "Choose at least one objective.")
        leads = {l["lead_id"]: l for l in self.leads_for_case(case_id)}
        for lid in lead_ids:
            l = leads.get(lid)
            if not l:
                raise ServiceError(422, f"Lead {lid} is not an active lead of this case.")
            if l["validation"] != "valid":
                raise ServiceError(422, f"Lead {lid} has an identifier that is not valid, so it cannot be engaged.")
        modes = dict(data.get("mode_per_lead", {}))
        for lid in lead_ids:
            mode = modes.setdefault(lid, "incoming_only")
            if mode == "outbound_permitted" and self._capability(leads[lid]["platform"]) == "false":
                cond = self.config.capabilities[leads[lid]["platform"]]["condition"]
                raise ServiceError(422, f"Outbound contact is not possible on {leads[lid]['platform']}. {cond}")
        if set(modes) - set(lead_ids):
            raise ServiceError(422, "A mode was given for an account that is not in the plan.")
        mx = int(data.get("max_messages_per_day", 0))
        if not 1 <= mx <= 500:
            raise ServiceError(422, "Messages per day must be between 1 and 500.")
        vu = _aware(data["valid_until"])
        if vu <= self.now():
            raise ServiceError(422, "The plan must be valid until a time in the future.")
        return {"lead_ids": lead_ids, "modes": modes, "max": mx, "valid_until": vu}

    def create_plan(self, officer: Officer, case_id: str, data: dict) -> EngagementPlan:
        self._require_role(officer, WRITE_ROLES, "create an engagement plan")
        self.get_case(case_id)
        v = self._validate_plan_input(case_id, data)
        plan = EngagementPlan(
            plan_id="PLAN-" + uuid.uuid4().hex[:10].upper(), case_id=case_id, version=1,
            lead_ids=v["lead_ids"], objectives=data["objectives"], objective_note=data.get("objective_note", ""),
            mode_per_lead=v["modes"], max_messages_per_day=v["max"], valid_until=v["valid_until"],
            prohibited=list(self.config.prohibited), status="draft")          # prohibited list is fixed config
        self.store.append("engagement_plans", _dump(plan))
        self.audit(officer.officer_id, "plan.create", case_id, plan.plan_id, {"leads": len(plan.lead_ids)})
        return plan

    def update_plan(self, officer: Officer, plan_id: str, data: dict) -> EngagementPlan:
        self._require_role(officer, WRITE_ROLES, "change an engagement plan")
        cur = self.get_plan(plan_id)
        if cur.status in ("revoked", "superseded"):
            raise ServiceError(409, "This plan can no longer be changed. Create a new plan.")
        merged = {"lead_ids": cur.lead_ids, "objectives": cur.objectives, "objective_note": cur.objective_note,
                  "mode_per_lead": cur.mode_per_lead, "max_messages_per_day": cur.max_messages_per_day,
                  "valid_until": cur.valid_until}
        merged.update({k: v for k, v in data.items() if k in merged})
        if "lead_ids" in data and "mode_per_lead" not in data:
            merged["mode_per_lead"] = {k: v for k, v in cur.mode_per_lead.items() if k in merged["lead_ids"]}
        v = self._validate_plan_input(cur.case_id, merged)
        if cur.status == "approved":
            # an approved plan is locked: the old version is marked superseded, the change needs fresh approval
            self.store.append("engagement_plans", _dump(cur.model_copy(update={"status": "superseded"})))
            new_status, sub_by, sub_at = "pending_approval", officer.officer_id, self.now()
        elif cur.status == "pending_approval":
            new_status, sub_by, sub_at = "pending_approval", officer.officer_id, self.now()
        else:
            new_status, sub_by, sub_at = "draft", None, None
        new = EngagementPlan(
            plan_id=plan_id, case_id=cur.case_id, version=cur.version + 1, lead_ids=v["lead_ids"],
            objectives=merged["objectives"], objective_note=merged["objective_note"], mode_per_lead=v["modes"],
            max_messages_per_day=v["max"], valid_until=v["valid_until"], prohibited=list(self.config.prohibited),
            status=new_status, submitted_by=sub_by, submitted_at=sub_at)
        self.store.append("engagement_plans", _dump(new))
        self.audit(officer.officer_id, "plan.update", cur.case_id, plan_id,
                   {"from_status": cur.status, "to_status": new.status, "version": new.version})
        if cur.status == "approved":
            self._set_status(officer.officer_id, cur.case_id, "pending_approval")
        return new

    def submit_plan(self, officer: Officer, plan_id: str) -> EngagementPlan:
        self._require_role(officer, WRITE_ROLES, "submit a plan for approval")
        cur = self.get_plan(plan_id)
        if cur.status != "draft":
            raise ServiceError(409, f"Only a draft plan can be submitted (this one is {cur.status}).")
        new = cur.model_copy(update={"version": cur.version + 1, "status": "pending_approval",
                                     "submitted_by": officer.officer_id, "submitted_at": self.now()})
        self.store.append("engagement_plans", _dump(new))
        self.audit(officer.officer_id, "plan.submit", cur.case_id, plan_id, {"version": new.version})
        self._set_status(officer.officer_id, cur.case_id, "pending_approval")
        return new

    def decide_plan(self, officer: Officer, plan_id: str, decision: str, version: int,
                    remarks: str = "", confirmed_conditions: list[str] | None = None) -> EngagementPlan:
        cur = self.get_plan(plan_id)
        if cur.status != "pending_approval":
            raise ServiceError(409, f"This plan is not waiting for approval (it is {cur.status}).")
        if version != cur.version:
            raise ServiceError(409, f"The plan was changed (now version {cur.version}). Review it again before deciding.")
        own = officer.officer_id == cur.submitted_by
        flagged = None
        if officer.role == "supervisor":
            if own:
                if not self.settings.allow_self_approval:
                    raise ServiceError(403, "You submitted this plan. Another supervisor must decide it.")
                flagged = "self_approval"
        elif officer.role == "investigator" and own and self.settings.allow_self_approval:
            flagged = "self_approval"
        else:
            raise ServiceError(403, "Only a supervisor can approve or reject an engagement plan.")
        if decision == "reject":
            if not remarks.strip():
                raise ServiceError(422, "Please give a reason when sending a plan back.")
            new = cur.model_copy(update={"version": cur.version + 1, "status": "rejected", "decided_by": officer.officer_id,
                                         "decided_at": self.now(), "decision_remarks": remarks, "self_approved": bool(flagged)})
            self.store.append("engagement_plans", _dump(new))
            self.audit(officer.officer_id, "plan.reject", cur.case_id, plan_id, {"version": new.version}, flagged)
            self._set_status(officer.officer_id, cur.case_id, "leads_entered")
            return new
        if decision != "approve":
            raise ServiceError(422, "Decision must be approve or reject.")
        if cur.valid_until <= self.now():
            raise ServiceError(422, "This plan has already expired. Ask the officer to set a new end time.")
        confirmed = set(confirmed_conditions or [])
        leads = {l["lead_id"]: l for l in self.leads_for_case(cur.case_id)}
        for lid in cur.lead_ids:
            if lid not in leads:
                raise ServiceError(409, f"Lead {lid} is no longer active. Ask the officer to update the plan.")
            if cur.mode_per_lead.get(lid) == "outbound_permitted":
                cap = self._capability(leads[lid]["platform"])
                if cap == "false":
                    raise ServiceError(422, f"Outbound contact is not possible on {leads[lid]['platform']}.")
                if cap == "conditional" and lid not in confirmed:
                    cond = self.config.capabilities[leads[lid]["platform"]]["condition"]
                    raise ServiceError(422, f"Tick the platform condition for {leads[lid]['value']} before approving: {cond}")
        new = cur.model_copy(update={"version": cur.version + 1, "status": "approved", "decided_by": officer.officer_id,
                                     "decided_at": self.now(), "decision_remarks": remarks,
                                     "confirmed_conditions": sorted(confirmed & set(cur.lead_ids)),
                                     "self_approved": bool(flagged)})
        self.store.append("engagement_plans", _dump(new))
        self.audit(officer.officer_id, "plan.approve", cur.case_id, plan_id,
                   {"version": new.version, "confirmed_conditions": new.confirmed_conditions}, flagged)
        self._set_status(officer.officer_id, cur.case_id, "approved")
        return new

    def revoke_plan(self, officer: Officer, plan_id: str, remarks: str) -> EngagementPlan:
        self._require_role(officer, ("supervisor",), "revoke an engagement plan")
        cur = self.get_plan(plan_id)
        if cur.status != "approved":
            raise ServiceError(409, "Only an approved plan can be revoked.")
        if not remarks.strip():
            raise ServiceError(422, "Please give a reason for revoking.")
        new = cur.model_copy(update={"version": cur.version + 1, "status": "revoked", "decided_by": officer.officer_id,
                                     "decided_at": self.now(), "decision_remarks": remarks})
        self.store.append("engagement_plans", _dump(new))
        self.audit(officer.officer_id, "plan.revoke", cur.case_id, plan_id, {"version": new.version})
        self._set_status(officer.officer_id, cur.case_id, "leads_entered")
        return new

    # ------------------------------------------------------------------ hand-off to the conversation bot
    def _plan_payload(self, plan: EngagementPlan) -> dict:
        leads = {l["lead_id"]: l for l in self.leads_for_case(plan.case_id, include_removed=True)}
        return {
            "plan_id": plan.plan_id, "case_id": plan.case_id, "version": plan.version,
            "valid_until": plan.valid_until.isoformat(), "max_messages_per_day": plan.max_messages_per_day,
            "objectives": plan.objectives, "prohibited": plan.prohibited,
            "leads": [{"lead_id": lid, "platform": leads[lid]["platform"],
                       "identifier_type": leads[lid]["identifier_type"], "account": leads[lid]["value"],
                       "normalized_account": leads[lid]["normalized_value"],
                       "mode": plan.mode_per_lead.get(lid, "incoming_only")} for lid in plan.lead_ids if lid in leads],
        }    # no background, no complainant data, no free-text notes

    def active_engagements(self) -> list[dict]:
        return [self._plan_payload(p) for p in self._latest_plans() if self.effective_status(p) == "approved"]

    def check_engagement(self, plan_id: str, platform: str, account: str, direction: str = "incoming") -> dict:
        def deny(reason: str, lead_id: str | None = None) -> dict:
            self.audit("system:bot", "engagement.check.denied", None, plan_id,
                       {"platform": platform, "direction": direction, "reason": reason}, "denied")
            return {"allowed": False, "reason": reason, "plan_id": plan_id, "lead_id": lead_id, "mode": None}

        rec = self.store.latest("engagement_plans", "plan_id", plan_id)
        if not rec:
            return deny("No such engagement plan.")
        plan = EngagementPlan(**rec)
        status = self.effective_status(plan)
        if status != "approved":
            return deny(f"The plan is {status}, not approved. Do not contact anyone.")
        leads = {l["lead_id"]: l for l in self.leads_for_case(plan.case_id)}
        for lid in plan.lead_ids:
            l = leads.get(lid)
            if not l or l["platform"] != platform:
                continue
            norm = validate_identifier(l["identifier_type"], account).normalized
            if (norm and norm == l["normalized_value"]) or account.strip().lower() == l["value"].strip().lower():
                mode = plan.mode_per_lead.get(lid, "incoming_only")
                if direction == "outbound" and mode != "outbound_permitted":
                    return deny("This account is incoming-only in the approved plan. Wait for them to write first.", lid)
                return {"allowed": True, "reason": "Account is in the approved plan.", "plan_id": plan_id,
                        "lead_id": lid, "mode": mode}
        return deny("This account is not in the approved plan. Any other account needs fresh approval.")

    # ------------------------------------------------------------------ intake check
    def _decisions(self, case_id: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for r in self.store.read_all("intake_decisions"):
            if r["case_id"] == case_id:
                out[r["match_id"]] = r["decision"]
        return out

    def run_intake_check(self, officer: Officer, case_id: str, trigger: str = "manual") -> IntakeCheck:
        self.get_case(case_id)
        leads = self.leads_for_case(case_id)
        results = run_intake(self.store, case_id, leads, self.config.common_domains, self._decisions(case_id))
        check = IntakeCheck(check_id="CHK-" + uuid.uuid4().hex[:10].upper(), case_id=case_id, run_at=self.now(),
                            run_by=officer.officer_id, trigger=trigger, results=results)
        self.store.append("intake_checks", _dump(check))
        self.audit(officer.officer_id, "intake.check", case_id, check.check_id,
                   {"trigger": trigger, "matches": sum(len(r.matches) for r in results)})
        return check

    def latest_intake_check(self, case_id: str) -> dict | None:
        rows = [r for r in self.store.read_all("intake_checks") if r["case_id"] == case_id]
        if not rows:
            return None
        row = rows[-1]
        dec = self._decisions(case_id)
        for res in row["results"]:                      # show current accept/dismiss state
            for m in res["matches"]:
                m["status"] = dec.get(m["match_id"], "suggested")
        return row

    def _find_match(self, case_id: str, match_id: str) -> dict:
        row = self.latest_intake_check(case_id)
        if row:
            for res in row["results"]:
                for m in res["matches"]:
                    if m["match_id"] == match_id:
                        return m
        raise ServiceError(404, "That match is not in the latest check. Run \"Check leads\" again.")

    def accept_match(self, officer: Officer, case_id: str, match_id: str) -> CaseRecord:
        self._require_role(officer, WRITE_ROLES, "accept a match")
        m = self._find_match(case_id, match_id)
        if m["status"] != "suggested":
            raise ServiceError(409, f"This match was already {m['status']}.")
        case = self.get_case(case_id)
        ref_type = {"complaint": "complaint", "case": "case"}.get(m["source_type"], "intelligence")
        ref = RelatedRef(ref_type=ref_type, ref_id=m["source_id"],
                         note=f"Shares identifier ({m['tier']} match): {m['shared_value']}",
                         added_by=officer.officer_id, added_at=self.now(), source="intake_match")
        new = self._save_case_version(officer.officer_id, case, related_refs=[*case.related_refs, ref])
        dec = IntakeDecision(decision_id="DEC-" + uuid.uuid4().hex[:10], case_id=case_id, match_id=match_id,
                             decision="accepted", reason="", decided_by=officer.officer_id, decided_at=self.now())
        self.store.append("intake_decisions", _dump(dec))
        self.audit(officer.officer_id, "intake.match.accept", case_id, match_id, {"source_id": m["source_id"], "tier": m["tier"]})
        return new

    def dismiss_match(self, officer: Officer, case_id: str, match_id: str, reason: str) -> IntakeDecision:
        self._require_role(officer, WRITE_ROLES, "dismiss a match")
        if not reason.strip():
            raise ServiceError(422, "Please give a reason for dismissing this match.")
        m = self._find_match(case_id, match_id)
        if m["status"] != "suggested":
            raise ServiceError(409, f"This match was already {m['status']}.")
        dec = IntakeDecision(decision_id="DEC-" + uuid.uuid4().hex[:10], case_id=case_id, match_id=match_id,
                             decision="dismissed", reason=reason, decided_by=officer.officer_id, decided_at=self.now())
        self.store.append("intake_decisions", _dump(dec))
        self.audit(officer.officer_id, "intake.match.dismiss", case_id, match_id, {"source_id": m["source_id"]})
        return dec
