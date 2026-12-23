"""Data contracts for cases, suspect leads, engagement plans, audit and intake checks.

All records are append-only and versioned in the Store; the latest version wins.
Exported as JSON schemas to contracts/schemas/ by scripts/export_schemas.py.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

FraudCategory = Literal["task_part_time_job", "trading_investment", "fake_job",
                        "customer_care_kyc", "loan_app", "fake_ecommerce",
                        "sextortion", "digital_arrest", "other"]
Platform = Literal["whatsapp", "telegram", "instagram", "messenger", "x", "ecommerce",
                   "phone_call", "sms", "email", "other"]
IdentifierType = Literal["phone", "username", "profile_url", "messaging_id", "website_url",
                         "upi", "email", "bank_account", "crypto_wallet", "other"]
Objective = Literal["identify_payment_identifiers", "identify_associated_accounts",
                    "identify_websites_infrastructure", "confirm_claimed_identity",
                    "confirm_claimed_location", "document_modus_operandi"]


class Officer(BaseModel):                       # local users for now; real SSO later
    officer_id: str
    name: str
    rank: str
    police_station: str
    district: str
    role: Literal["investigator", "supervisor", "admin"]


class RelatedRef(BaseModel):
    ref_type: Literal["complaint", "case", "intelligence", "other"]
    ref_id: str
    note: str = ""
    added_by: str
    added_at: datetime
    source: Literal["officer", "intake_match"]   # typed in, or accepted from a match


class CaseRecord(BaseModel):
    case_id: str                                 # internal, generated, e.g. "CASE-2026-000123"
    version: int
    isr_no: str | None = None                    # station register number (label "ISR No.")
    case_ref: str | None = None                  # complaint reference used across the system
    ncrp_ack_no: str | None = None
    fir_no: str | None = None
    complaint_date: date | None = None
    district: str
    police_station: str
    fraud_category: FraudCategory
    background: str = ""                         # free text, English or Tamil; SENSITIVE
    related_refs: list[RelatedRef] = Field(default_factory=list)
    status: Literal["draft", "leads_entered", "pending_approval", "approved",
                    "active", "paused", "closed"]
    created_by: str
    created_at: datetime
    updated_by: str
    updated_at: datetime


class SuspectLead(BaseModel):
    lead_id: str
    case_id: str
    version: int = 1
    platform: Platform
    identifier_type: IdentifierType
    value: str                                   # exactly as entered
    normalized_value: str | None = None          # via extraction/validators.py
    validation: Literal["valid", "invalid", "unchecked"] = "unchecked"
    validation_note: str = ""
    synthetic: bool = False
    notes: str = ""
    source: Literal["complaint", "officer", "intelligence"]
    created_by: str
    created_at: datetime
    removed: bool = False                        # leads are never deleted; removal is a new version


class EngagementPlan(BaseModel):
    plan_id: str
    case_id: str
    version: int
    lead_ids: list[str]                          # ONLY these accounts may be engaged (allow-list)
    objectives: list[Objective]
    objective_note: str = ""
    mode_per_lead: dict[str, Literal["incoming_only", "outbound_permitted"]]
    max_messages_per_day: int
    valid_until: datetime
    prohibited: list[str]                        # fixed list from config, shown to approver, not editable
    status: Literal["draft", "pending_approval", "approved", "rejected", "superseded", "revoked"]
    submitted_by: str | None = None
    submitted_at: datetime | None = None
    decided_by: str | None = None
    decided_at: datetime | None = None
    decision_remarks: str = ""
    confirmed_conditions: list[str] = Field(default_factory=list)   # lead_ids whose platform condition the approver ticked
    self_approved: bool = False


class AuditEntry(BaseModel):
    audit_id: str
    at: datetime
    officer_id: str
    action: str                                  # e.g. case.create, plan.approve
    case_id: str | None = None
    target_id: str | None = None
    detail: dict = Field(default_factory=dict)   # never holds background or complainant data
    flagged: str | None = None                   # e.g. "self_approval"


# ---- records the intake check reads (synthetic now, real stores later) -------------

class Indicator(BaseModel):
    type: str                                    # phone, upi, email, url, domain, bank_account, ...
    value: str                                   # as written
    message_id: str | None = None                # evidence for chat indicators


class ComplaintRecord(BaseModel):
    complaint_id: str
    district: str
    complaint_date: date
    fraud_category: FraudCategory
    amount_inr: int | None = None
    reported_identifiers: list[Indicator] = Field(default_factory=list)   # suspect-side details
    # --- complainant data: SENSITIVE, excluded unless include_sensitive=True ---
    victim_name: str | None = None
    victim_phone: str | None = None
    background: str = ""
    synthetic: bool = True


class ChatRecord(BaseModel):
    conversation_id: str
    platform: Platform
    case_id: str | None = None
    suspect_account: str
    indicators: list[Indicator] = Field(default_factory=list)
    synthetic: bool = True


# ---- intake correlation ------------------------------------------------------------

class IntakeMatch(BaseModel):
    match_id: str
    tier: Literal["exact", "near"]
    source_type: Literal["complaint", "chat", "case"]
    source_id: str
    shared_value: str
    evidence: list[str] = Field(default_factory=list)       # complaint / message / lead IDs
    synthetic: bool
    status: Literal["suggested", "accepted", "dismissed"] = "suggested"
    # extra context, filled only for the source kind that has it
    district: str | None = None
    complaint_date: date | None = None
    fraud_category: str | None = None
    amount_inr: int | None = None
    platform: str | None = None
    conversation_id: str | None = None
    case_id: str | None = None
    note: str = ""


class LeadCheckResult(BaseModel):
    lead_id: str
    value: str
    normalized_value: str | None
    kind: str | None
    ignored_reason: str | None = None
    matches: list[IntakeMatch] = Field(default_factory=list)
    summary: str = ""


class IntakeCheck(BaseModel):
    check_id: str
    case_id: str
    run_at: datetime
    run_by: str
    trigger: Literal["lead_saved", "manual"]
    results: list[LeadCheckResult]


class IntakeDecision(BaseModel):
    decision_id: str
    case_id: str
    match_id: str
    decision: Literal["accepted", "dismissed"]
    reason: str = ""
    decided_by: str
    decided_at: datetime
