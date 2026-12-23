"""Output contract of the Information Extraction Agent: one ExtractionResult per conversation.

Labels shown to officers: written_by_them -> "Written by them", they_claim -> "They claim",
ai_guess -> "AI's guess". The input chat format is documented in scripts/chatfmt.py.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal, get_args

from pydantic import BaseModel, Field

from contracts.models import FraudCategory

FRAUD_CATEGORIES: tuple[str, ...] = get_args(FraudCategory)

# Identifier types Stage A can produce (and the only ones the model stage may add).
IDENTIFIER_TYPES = ("phone", "upi", "email", "url", "domain", "ifsc", "bank_account", "crypto_wallet",
                    "handle", "amount", "reference", "app_name")
# The model stage may add only these: values that must exist verbatim in a suspect message.
LLM_ADDABLE_TYPES = ("phone", "upi", "email", "url", "ifsc", "bank_account", "crypto_wallet", "handle")
CLAIM_KINDS = ("name", "organisation", "location", "offer")
TACTICS = ("urgency", "threat", "impersonation", "remote_access_app", "fee_before_payout",
           "secrecy_isolation", "fake_proof", "guaranteed_returns", "request_for_secret",
           "move_to_other_platform", "fake_website", "payment_to_personal_account", "other")
SECRET_TYPES = ("otp", "pin", "cvv", "password", "card_number", "aadhaar", "pan", "recovery_code")

Label = Literal["written_by_them", "they_claim", "ai_guess"]


class IdentifierPart(BaseModel):
    """One piece of an identifier that was typed across several messages ('9000 0' then '53183')."""
    message_id: str
    index: int
    start: int
    end: int
    text: str                                  # exactly as written in that message
    sha256: str                                # SHA-256 of that whole message


class ExtractedIdentifier(BaseModel):
    type: str
    raw: str                                   # exactly as written; for a split value, the parts joined by one space
    normalized: str | None
    label: Literal["written_by_them"] | None   # only for values written in a suspect message
    source_role: str                           # suspect | victim | ai_persona | officer
    role: str | None = None                    # what it is used for, e.g. "payment to suspect" (model stage)
    message_id: str
    index: int
    start: int
    end: int
    evidence: str                              # a snippet of the message; secrets shown as [REDACTED]
    sha256: str                                # SHA-256 of the whole message text
    found_by: Literal["rules", "llm"] = "rules"
    validation: str = "valid"                  # valid | invalid | unchecked | partial
    validation_note: str = ""
    synthetic: bool = False
    partial: bool = False
    parts: list[IdentifierPart] = []           # only for a value split across messages; message_id/index/start/end = first part


class Claim(BaseModel):
    kind: str
    value: str
    label: Literal["they_claim"] = "they_claim"
    message_id: str
    index: int
    evidence: str


class Tactic(BaseModel):
    tactic: str
    label: Literal["ai_guess"] = "ai_guess"
    message_id: str
    index: int
    evidence: str


class FraudType(BaseModel):
    value: str | None
    label: Literal["ai_guess"] = "ai_guess"
    confidence: float = Field(0.0, ge=0.0, le=1.0)


class Outcome(BaseModel):
    money_lost: bool | None = None             # None = not stated / not decided
    amount_inr: int | None = None
    evidence: str | None = None
    message_id: str | None = None
    index: int | None = None
    decided_by: Literal["rule", "llm", "none"] = "none"
    conflict: str | None = None                # set when the model disagreed with the rule
    # set only when the loss phrase has no amount of its own and the amount comes from the previous victim message
    amount_message_id: str | None = None
    amount_index: int | None = None
    amount_evidence: str | None = None


class Summary(BaseModel):
    text: str
    label: Literal["ai_guess"] = "ai_guess"


class SecretSeen(BaseModel):
    type: str
    value: str = "[REDACTED]"
    message_id: str
    index: int


class ExtractionResult(BaseModel):
    conversation_id: str
    platform: str | None = None
    mode: Literal["rules_only", "full"]
    model: str | None = None                   # None in rules-only mode
    model_note: str | None = None              # e.g. "fallback model used: qwen3:8b not installed"
    pipeline_version: str = "1.0"
    processed_at: datetime
    synthetic: bool = True
    identifiers: list[ExtractedIdentifier] = []
    claims: list[Claim] = []
    tactics: list[Tactic] = []
    fraud_type: FraudType | None = None
    outcome: Outcome = Outcome()
    summary: Summary | None = None
    secrets_seen: list[SecretSeen] = []
    dropped: dict[str, int] = {}               # why model output was thrown away -> how many
    corrections: list[str] = []                # plain-language notes on what Stage C changed
