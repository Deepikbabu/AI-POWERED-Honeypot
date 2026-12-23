"""FastAPI app. All routes are under /api and are thin wrappers around api/service.py.

Officer identity (dev only, real SSO later): send the header  X-Officer-Id: <officer_id>.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Callable, Literal

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from contracts.models import FraudCategory, IdentifierType, Objective, Platform
from correlation.links import LinkError
from store.jsonl import JsonlStore

from .config import Settings, load_config
from .corr_service import check_service_token
from .service import Service, ServiceError


class CaseIn(BaseModel):
    isr_no: str | None = None
    case_ref: str | None = None
    ncrp_ack_no: str | None = None
    fir_no: str | None = None
    complaint_date: date | None = None
    district: str
    police_station: str
    fraud_category: FraudCategory
    background: str = ""


class CaseUpdateIn(BaseModel):
    isr_no: str | None = None
    case_ref: str | None = None
    ncrp_ack_no: str | None = None
    fir_no: str | None = None
    complaint_date: date | None = None
    district: str | None = None
    police_station: str | None = None
    fraud_category: FraudCategory | None = None
    background: str | None = None


class RefIn(BaseModel):
    ref_type: Literal["complaint", "case", "intelligence", "other"]
    ref_id: str
    note: str = ""


class LeadIn(BaseModel):
    platform: Platform
    identifier_type: IdentifierType
    value: str
    notes: str = ""
    source: Literal["complaint", "officer", "intelligence"] = "officer"


class PlanIn(BaseModel):
    lead_ids: list[str]
    objectives: list[Objective]
    objective_note: str = ""
    mode_per_lead: dict[str, Literal["incoming_only", "outbound_permitted"]] = Field(default_factory=dict)
    max_messages_per_day: int
    valid_until: datetime


class PlanUpdateIn(BaseModel):
    lead_ids: list[str] | None = None
    objectives: list[Objective] | None = None
    objective_note: str | None = None
    mode_per_lead: dict[str, Literal["incoming_only", "outbound_permitted"]] | None = None
    max_messages_per_day: int | None = None
    valid_until: datetime | None = None


class DecisionIn(BaseModel):
    decision: Literal["approve", "reject"]
    version: int                                   # the version the approver reviewed
    remarks: str = ""
    confirmed_conditions: list[str] = Field(default_factory=list)


class RevokeIn(BaseModel):
    remarks: str


class DismissIn(BaseModel):
    reason: str


class ExtractionRunIn(BaseModel):
    conversation_id: str
    mode: Literal["rules_only", "full"] = "rules_only"


class NotRelatedIn(BaseModel):
    record_id: str
    reason: str


class GroupDecisionIn(BaseModel):
    decision: Literal["correct", "not_correct"]
    reason: str = ""
    not_related: list[NotRelatedIn] = Field(default_factory=list)


class MemberIn(BaseModel):
    reason: str


class SendIn(BaseModel):
    group_ids: list[str] = Field(default_factory=list)
    link_ids: list[str] = Field(default_factory=list)       # accepted as another name for group_ids


class GroupApprovalIn(BaseModel):
    decision: Literal["approve", "send_back"]
    remarks: str = ""


class RunLinksIn(BaseModel):
    kind: Literal["past", "web"] = "past"
    conversation_id: str | None = None
    case_id: str | None = None
    complaint_id: str | None = None


class CheckIn(BaseModel):
    plan_id: str
    platform: str
    account: str
    direction: Literal["incoming", "outbound"] = "incoming"


def create_app(settings: Settings | None = None, clock: Callable[[], datetime] | None = None) -> FastAPI:
    settings = settings or Settings()
    svc = Service(JsonlStore(settings.store_dir), settings, load_config(settings.config_dir), clock)
    app = FastAPI(title="AI-Powered Honeypot API", version="0.1.0")
    app.state.service = svc

    @app.exception_handler(LinkError)
    async def _link_error(_: Request, exc: LinkError):
        return JSONResponse(status_code=exc.status, content={"detail": exc.message})

    @app.exception_handler(ServiceError)
    async def _service_error(_: Request, exc: ServiceError):
        return JSONResponse(status_code=exc.status, content={"detail": exc.message})

    def me(x_officer_id: str | None):
        return svc.officer(x_officer_id)

    def dump(m):
        return m.model_dump(mode="json")

    # ---------------------------------------------------------------- reference data
    @app.get("/api/config")
    def get_config():
        c = svc.config
        return {"districts": c.districts, "prohibited": c.prohibited,
                "platform_capabilities": c.capabilities, "allow_self_approval": svc.settings.allow_self_approval}

    @app.get("/api/me")
    def get_me(x_officer_id: str | None = Header(None)):
        return dump(me(x_officer_id))

    # ---------------------------------------------------------------- cases
    @app.post("/api/cases", status_code=201)
    def create_case(body: CaseIn, x_officer_id: str | None = Header(None)):
        return dump(svc.create_case(me(x_officer_id), body.model_dump()))

    @app.get("/api/cases")
    def list_cases(x_officer_id: str | None = Header(None)):
        me(x_officer_id)
        return svc.list_cases()

    @app.get("/api/cases/{case_id}")
    def get_case(case_id: str, x_officer_id: str | None = Header(None)):
        me(x_officer_id)
        return dump(svc.get_case(case_id))          # the only place the background is returned

    @app.put("/api/cases/{case_id}")
    def update_case(case_id: str, body: CaseUpdateIn, x_officer_id: str | None = Header(None)):
        return dump(svc.update_case(me(x_officer_id), case_id, body.model_dump(exclude_unset=True)))

    @app.post("/api/cases/{case_id}/related-refs", status_code=201)
    def add_ref(case_id: str, body: RefIn, x_officer_id: str | None = Header(None)):
        return dump(svc.add_related_ref(me(x_officer_id), case_id, body.ref_type, body.ref_id, body.note))

    # ---------------------------------------------------------------- leads + intake check
    @app.post("/api/cases/{case_id}/leads", status_code=201)
    def add_lead(case_id: str, body: LeadIn, x_officer_id: str | None = Header(None)):
        lead, check = svc.add_lead(me(x_officer_id), case_id, body.model_dump())
        return {"lead": dump(lead), "intake_check": dump(check)}

    @app.get("/api/cases/{case_id}/leads")
    def list_leads(case_id: str, x_officer_id: str | None = Header(None)):
        me(x_officer_id)
        svc.get_case(case_id)
        return svc.leads_for_case(case_id)

    @app.delete("/api/cases/{case_id}/leads/{lead_id}")
    def remove_lead(case_id: str, lead_id: str, x_officer_id: str | None = Header(None)):
        return dump(svc.remove_lead(me(x_officer_id), case_id, lead_id))

    @app.post("/api/cases/{case_id}/check-leads")
    def check_leads(case_id: str, x_officer_id: str | None = Header(None)):
        return dump(svc.run_intake_check(me(x_officer_id), case_id, "manual"))

    @app.get("/api/cases/{case_id}/intake-check")
    def last_check(case_id: str, x_officer_id: str | None = Header(None)):
        me(x_officer_id)
        return svc.latest_intake_check(case_id) or {"detail": "No check has been run yet."}

    @app.post("/api/cases/{case_id}/matches/{match_id}/accept")
    def accept(case_id: str, match_id: str, x_officer_id: str | None = Header(None)):
        return dump(svc.accept_match(me(x_officer_id), case_id, match_id))

    @app.post("/api/cases/{case_id}/matches/{match_id}/dismiss")
    def dismiss(case_id: str, match_id: str, body: DismissIn, x_officer_id: str | None = Header(None)):
        return dump(svc.dismiss_match(me(x_officer_id), case_id, match_id, body.reason))

    # ---------------------------------------------------------------- engagement plans
    def plan_view(p):
        d = dump(p)
        d["effective_status"] = svc.effective_status(p)
        return d

    @app.post("/api/cases/{case_id}/plans", status_code=201)
    def create_plan(case_id: str, body: PlanIn, x_officer_id: str | None = Header(None)):
        return plan_view(svc.create_plan(me(x_officer_id), case_id, body.model_dump()))

    @app.get("/api/cases/{case_id}/plans")
    def list_plans(case_id: str, x_officer_id: str | None = Header(None)):
        me(x_officer_id)
        return [plan_view(p) for p in svc._latest_plans(case_id)]

    @app.put("/api/plans/{plan_id}")
    def update_plan(plan_id: str, body: PlanUpdateIn, x_officer_id: str | None = Header(None)):
        return plan_view(svc.update_plan(me(x_officer_id), plan_id, body.model_dump(exclude_unset=True)))

    @app.post("/api/plans/{plan_id}/submit")
    def submit_plan(plan_id: str, x_officer_id: str | None = Header(None)):
        return plan_view(svc.submit_plan(me(x_officer_id), plan_id))

    @app.post("/api/plans/{plan_id}/decision")
    def decide(plan_id: str, body: DecisionIn, x_officer_id: str | None = Header(None)):
        return plan_view(svc.decide_plan(me(x_officer_id), plan_id, body.decision, body.version,
                                         body.remarks, body.confirmed_conditions))

    @app.post("/api/plans/{plan_id}/revoke")
    def revoke(plan_id: str, body: RevokeIn, x_officer_id: str | None = Header(None)):
        return plan_view(svc.revoke_plan(me(x_officer_id), plan_id, body.remarks))

    # ---------------------------------------------------------------- hand-off to the conversation bot
    def bot_only(token: str | None):
        denied = check_service_token(svc.settings.bot_service_token, token)
        if denied:
            raise ServiceError(*denied)

    @app.get("/api/engagements/active")
    def active(x_service_token: str | None = Header(None)):
        bot_only(x_service_token)
        return svc.active_engagements()

    @app.post("/api/engagements/check")
    def check(body: CheckIn, x_service_token: str | None = Header(None)):
        bot_only(x_service_token)
        return svc.check_engagement(body.plan_id, body.platform, body.account, body.direction)

    # ---------------------------------------------------------------- extraction ("Details found")
    @app.post("/api/extraction/run")
    def run_extraction_route(body: ExtractionRunIn, x_officer_id: str | None = Header(None)):
        return svc.corr.run_extraction(me(x_officer_id), body.conversation_id, body.mode)

    @app.get("/api/extraction/{conversation_id}")
    def get_extraction(conversation_id: str, x_officer_id: str | None = Header(None)):
        me(x_officer_id)
        return svc.corr.get_extraction(conversation_id)

    # ---------------------------------------------------------------- links: one GROUP per shared value
    @app.get("/api/links")
    def list_links(kind: Literal["past", "live", "web"] | None = None, q: str | None = None,
                   x_officer_id: str | None = Header(None)):
        me(x_officer_id)
        return [dump(g) for g in svc.corr.list_groups(kind, q)]

    @app.post("/api/links/run")
    def run_links(body: RunLinksIn, x_officer_id: str | None = Header(None)):
        target = {k: v for k, v in body.model_dump().items() if k != "kind"}
        return [dump(g) for g in svc.corr.run_links(me(x_officer_id), body.kind, **target)]

    @app.post("/api/links/send-for-approval")
    def send_for_approval(body: SendIn, x_officer_id: str | None = Header(None)):
        ids = list(dict.fromkeys(body.group_ids + body.link_ids))
        if not ids:
            raise ServiceError(422, "Please choose at least one group to send.")
        return [dump(g) for g in svc.engine.groups.send_for_approval(ids, me(x_officer_id))]

    @app.get("/api/links/{group_id}")
    def link_detail(group_id: str, x_officer_id: str | None = Header(None)):
        me(x_officer_id)
        return svc.corr.group_detail(group_id)

    @app.post("/api/links/{group_id}/decision")
    def group_decision(group_id: str, body: GroupDecisionIn, x_officer_id: str | None = Header(None)):
        return dump(svc.engine.groups.decide(group_id, me(x_officer_id), body.decision, body.reason,
                                             [n.model_dump() for n in body.not_related]))

    @app.post("/api/links/{group_id}/members/{record_id}/not-related")
    def member_not_related(group_id: str, record_id: str, body: MemberIn, x_officer_id: str | None = Header(None)):
        return dump(svc.engine.groups.mark_not_related(group_id, me(x_officer_id), record_id, body.reason))

    @app.post("/api/links/{group_id}/approval")
    def group_approval(group_id: str, body: GroupApprovalIn, x_officer_id: str | None = Header(None)):
        return dump(svc.engine.groups.approval(group_id, me(x_officer_id), body.decision, body.remarks))

    # ---------------------------------------------------------------- reports
    @app.get("/api/reports/{case_id}/evidence")
    def report_evidence(case_id: str, x_officer_id: str | None = Header(None)):
        me(x_officer_id)
        return dump(svc.engine.groups.build_report_evidence(case_id))

    # ---------------------------------------------------------------- audit
    @app.get("/api/audit")
    def audit(case_id: str | None = None, x_officer_id: str | None = Header(None)):
        me(x_officer_id)
        return svc.list_audit(case_id)

    return app


app = create_app()
