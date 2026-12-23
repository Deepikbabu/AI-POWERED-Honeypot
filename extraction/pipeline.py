"""The extraction pipeline: Stage A (rules) -> Stage B (model, optional) -> Stage C (checks) -> result.

`run_extraction(conv)` with no client is the rules-only mode: it never touches a model.
Original conversations are read, never changed; the result is a new object that points back to them
by message_id and SHA-256.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from contracts.extraction import ExtractedIdentifier, ExtractionResult, IdentifierPart, Outcome, SecretSeen
from extraction.checks import CheckedAnswer, check_answer, rule_outcome
from extraction.guard import guard_secrets
from extraction.llm import LLMClient, LLMDisabledError, LLMError
from extraction.rules import Hit, SecretSpan, extract_conversation, message_sha256, redact_text
from extraction.stage_b import run_stage_b

PIPELINE_VERSION = "1.0"
ROOT = Path(__file__).resolve().parent.parent
CONVERSATIONS = ROOT / "data" / "synthetic" / "conversations"


class IntegrityError(ValueError):
    """A stored message no longer matches its SHA-256. The original record must not have changed."""


def load_conversation(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def verify_hashes(conv: dict) -> None:
    for m in conv["messages"]:
        if "sha256" in m and m["sha256"] != message_sha256(m["text"]):
            raise IntegrityError(f"Message {m['message_id']} does not match its SHA-256; the record was changed.")


def _evidence(msg: dict, hit: Hit, spans: list[tuple[int, int]], pad: int = 40) -> str:
    lo, hi = max(0, hit.start - pad), min(len(msg["text"]), hit.end + pad)
    return redact_text(msg["text"][lo:hi].strip(), spans, offset=lo) if spans else msg["text"][lo:hi].strip()


def _to_identifier(conv_msgs: dict[int, dict], spans: dict[int, list[tuple[int, int]]], h: Hit,
                   role: str | None) -> ExtractedIdentifier:
    msg = conv_msgs[h.index]
    # a value that is itself a secret never reaches the output (it is dropped before this point)
    return ExtractedIdentifier(
        type=h.type, raw=h.raw, normalized=h.normalized, label=h.label, source_role=h.source_role, role=role,
        message_id=h.message_id, index=h.index, start=h.start, end=h.end,
        evidence=_evidence(msg, h, spans.get(h.index, [])), sha256=h.sha256, found_by=h.found_by,
        validation=h.validation, validation_note=h.validation_note, synthetic=h.synthetic, partial=h.partial,
        parts=[IdentifierPart(**p) for p in h.extra.get("parts", [])])


def run_extraction(conv: dict, llm: LLMClient | None = None, *, now: datetime | None = None) -> ExtractionResult:
    verify_hashes(conv)
    hits, secrets = extract_conversation(conv)
    msgs = {m["index"]: m for m in conv["messages"]}
    spans: dict[int, list[tuple[int, int]]] = {}
    for s in secrets:
        spans.setdefault(s.index, []).append((s.start, s.end))

    checked = CheckedAnswer()
    model_name, note, mode = None, None, "rules_only"
    corrections: list[str] = []
    if llm is not None:
        mode, model_name = "full", llm.model
        try:
            answer = run_stage_b(llm, conv, hits, secrets)
            checked = check_answer(conv, hits, secrets, answer)
        except LLMDisabledError:
            raise                                          # a switched-off model is a setup problem, not a per-file one
        except LLMError as e:                              # per-file error handling: keep the rules result
            checked.dropped["model_error"] += 1
            corrections.append(f"The model stage failed for this conversation ({e}). Only rule results are shown.")
        model_name, note = llm.model, getattr(llm, "note", None)

    all_hits = sorted(hits + checked.new_identifiers, key=lambda h: (h.index, h.start, h.type))
    identifiers = [_to_identifier(msgs, spans, h, checked.roles.get((h.type, h.normalized))) for h in all_hits]

    outcome = checked.outcome
    if llm is None or checked.outcome == Outcome():
        rule = rule_outcome(conv, hits, secrets)
        if rule is not None:
            outcome = rule

    pairs = {(s.type, s.message_id, s.index) for s in secrets} | {(t, mid, i) for t, i, mid in checked.extra_secrets}
    seen = [SecretSeen(type=t, message_id=mid, index=i) for t, mid, i in sorted(pairs, key=lambda p: (p[2], p[0]))]

    result = ExtractionResult(
        conversation_id=conv["conversation_id"], platform=conv.get("platform"), mode=mode, model=model_name,
        model_note=note, pipeline_version=PIPELINE_VERSION, processed_at=now or datetime.now(timezone.utc),
        synthetic=bool(conv.get("synthetic", True)), identifiers=identifiers, claims=checked.claims,
        tactics=checked.tactics, fraud_type=checked.fraud_type, outcome=outcome, summary=checked.summary,
        secrets_seen=seen, dropped=dict(checked.dropped), corrections=corrections + checked.corrections)
    return guard_secrets(result, conv, secrets)
