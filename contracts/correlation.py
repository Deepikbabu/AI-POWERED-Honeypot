"""Data contracts for the correlation step: index entries and link suggestions.

A link suggestion is a LEAD, never proof. Wording rule (CLAUDE.md rule 3): say "shares identifier" or "possible
match", never anything that claims two accounts belong to one individual.
Complainant data (victim name, phone, background) has no field here, so it cannot end up in a link.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

LinkKind = Literal["past", "live", "web"]
Strength = Literal["strong", "possible", "weak"]
MatchType = Literal["same_detail", "same_website", "same_payment_on_two_sites", "same_file", "same_scam_pattern"]
LinkStatus = Literal["suggested", "officer_correct", "officer_not_correct", "sent_for_approval", "approved", "sent_back"]
RecordType = Literal["conversation", "complaint", "case", "website", "snapshot"]


class IndexEntry(BaseModel):
    """One (kind, normalized value) seen in one record. Only suspect-side values are indexed."""
    entry_id: str
    kind: str                                   # phone upi email bank_account crypto_wallet handle domain file claim_*
    normalized: str
    ifsc: str | None = None                     # bank accounts only, when the record also gave one
    host: str | None = None                     # domain entries: the full host name as written
    display: str | None = None                  # claims: the value as the suspect wrote it (the match uses `normalized`)
    source_type: Literal["conversation", "complaint", "case", "snapshot"]
    source_id: str
    platform: str | None = None
    case_id: str | None = None
    district: str | None = None
    complaint_date: str | None = None
    fraud_category: str | None = None
    amount_inr: int | None = None
    message_id: str | None = None               # evidence: the message (or complaint / lead / attachment) it came from
    sha256: str | None = None                   # SHA-256 of that message text, or of the file for kind "file"
    synthetic: bool = False


class RecordRef(BaseModel):
    record_type: RecordType
    record_id: str
    platform: str | None = None
    district: str | None = None
    case_id: str | None = None
    amount_inr: int | None = None               # complaints: the amount reported lost (not complainant data)
    evidence_ids: list[str] = []                # message IDs / complaint ID / lead ID / file name


class EvidenceItem(BaseModel):
    item: str                                   # message ID, complaint ID, lead ID or attachment name
    sha256: str | None = None


class LinkSuggestion(BaseModel):
    link_id: str
    version: int = 1
    kind: LinkKind
    strength: Strength
    match_type: MatchType
    shared_value: str
    value_kind: str | None = None               # phone, upi, domain ... (for the search and the group sentence)
    record_a: RecordRef
    record_b: RecordRef
    why: str                                    # one plain sentence
    evidence: list[EvidenceItem] = []
    context: list[str] = []                     # weak items (same claimed name / office): context only, never a link alone
    status: LinkStatus = "suggested"
    decided_by: str | None = None
    decided_at: datetime | None = None
    reason: str = ""
    sent_by: str | None = None
    sent_at: datetime | None = None
    approved_by: str | None = None
    approved_at: datetime | None = None
    approval_remarks: str = ""
    synthetic: bool = False
    created_at: datetime
    note: str = ""


class GroupMember(BaseModel):
    """One record in a group. The officer can mark a single member "not related" (with a reason)."""
    record: RecordRef
    evidence: list[EvidenceItem] = []
    related: bool = True
    not_related_reason: str = ""
    marked_by: str | None = None
    marked_at: datetime | None = None
    approved: bool = False                      # True for the members that were in the group when it was approved


class LinkGroup(BaseModel):
    """All records that share one value (e.g. UPI synvijay758@ybl: 1 chat + 4 complaints). The officer decides on the
    group; the pairwise LinkSuggestion records behind it stay in the store as the audit trail."""
    group_id: str
    version: int = 1
    kinds: list[LinkKind]                       # which runs found it (past / live / web)
    strength: Strength                          # the weakest pairwise link in the group
    match_type: MatchType
    shared_value: str
    value_kind: str | None = None
    members: list[GroupMember] = []
    pair_link_ids: list[str] = []
    why: str                                    # one plain sentence about the whole group
    context: list[str] = []
    note: str = ""
    status: LinkStatus = "suggested"
    decided_by: str | None = None
    decided_at: datetime | None = None
    reason: str = ""
    sent_by: str | None = None
    sent_at: datetime | None = None
    approved_by: str | None = None
    approved_at: datetime | None = None
    approval_remarks: str = ""
    needs_review: bool = False                  # a record joined the group after the officer decided
    synthetic: bool = False
    created_at: datetime
    updated_at: datetime


class ReportGroup(BaseModel):
    group: LinkGroup
    evidence: list[EvidenceItem]                # evidence of the approved, related members only


class ReportEvidence(BaseModel):
    case_id: str
    generated_at: datetime
    groups: list[ReportGroup] = []
    note: str = "Only groups an Inspector approved. A link is a lead, not proof."
