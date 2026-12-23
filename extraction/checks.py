"""Stage C: check the model's answer in code. Anything that fails is dropped or fixed, and counted.

The model is never the last word on a fact. The rules enforced here:
  * evidence must be an exact quote from the message at `index` (index in range);
  * an identifier's value must be inside its quote;
  * identifiers the model adds must be written in a SUSPECT message and pass the shared validator
    (so a value an ai_persona or officer typed can never become a suspect identifier);
  * categories, claim kinds and tactics must come from the allowed lists;
  * secret values (OTP, PIN, ...) are never kept: they become a redacted type only;
  * if a victim message states a completed loss with an amount, money_lost is true whatever the model said.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from contracts.extraction import (CLAIM_KINDS, FRAUD_CATEGORIES, LLM_ADDABLE_TYPES, SECRET_TYPES, TACTICS,
                                  Claim, FraudType, Outcome, Summary, Tactic)
from extraction.rules import Hit, SecretSpan, loss_statement, message_sha256, redact_text
from extraction.validators import EXTRACTION_TO_LEAD_TYPE, validate_identifier

# Built from pieces so this source file never contains the banned wording itself.
_BANNED_WORDING = re.compile(r"same\s+(?:per" + r"son|susp" + r"ect|indiv" + r"idual)", re.I)
_IFSC = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")


@dataclass
class CheckedAnswer:
    roles: dict[tuple[str, str], str] = field(default_factory=dict)     # (type, normalized) -> role text
    new_identifiers: list[Hit] = field(default_factory=list)
    claims: list[Claim] = field(default_factory=list)
    tactics: list[Tactic] = field(default_factory=list)
    fraud_type: FraudType | None = None
    outcome: Outcome = field(default_factory=Outcome)
    summary: Summary | None = None
    extra_secrets: list[tuple[str, int, str]] = field(default_factory=list)   # (type, index, message_id)
    secret_values: set[str] = field(default_factory=set)
    dropped: Counter = field(default_factory=Counter)
    corrections: list[str] = field(default_factory=list)


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().casefold()


class _Ctx:
    def __init__(self, conv: dict, hits: list[Hit], secrets: list[SecretSpan]):
        self.conv = conv
        self.hits = hits
        self.msgs = {m["index"]: m for m in conv["messages"]}
        self.spans: dict[int, list[tuple[int, int]]] = {}
        self.secret_values: set[str] = set()
        for s in secrets:
            self.spans.setdefault(s.index, []).append((s.start, s.end))
            self.secret_values.add(self.msgs[s.index]["text"][s.start:s.end])
        self.out = CheckedAnswer()
        self.out.secret_values = self.secret_values

    def drop(self, reason: str, note: str) -> None:
        self.out.dropped[reason] += 1
        self.out.corrections.append(note)

    def scrub(self, text: str) -> str:
        """Remove any known secret value from text that is going into the result."""
        for v in self.secret_values:
            if len(v) >= 3:
                text = text.replace(v, "[REDACTED]")
        return text

    def message(self, item: dict, what: str):
        """The message an item points at, or None (and a count) if the index is bad."""
        idx = item.get("index")
        if isinstance(idx, bool) or not isinstance(idx, int) or idx not in self.msgs:
            self.drop("index_out_of_range", f"Dropped a {what}: it points at message {idx!r}, which does not exist.")
            return None
        return self.msgs[idx]

    def safe_quote(self, msg: dict, quote, what: str) -> str | None:
        """The quote with secrets hidden, if it is an exact piece of that message; otherwise None."""
        if not isinstance(quote, str) or not quote.strip():
            self.drop("evidence_not_in_message", f"Dropped a {what} in message {msg['index']}: no quote was given.")
            return None
        text = msg["text"]
        red = redact_text(text, self.spans.get(msg["index"], []))
        if quote in red:
            return quote
        pos = text.find(quote)
        if pos >= 0:
            return redact_text(quote, self.spans.get(msg["index"], []), offset=pos)
        self.drop("evidence_not_in_message", f"Dropped a {what}: its quote is not in message {msg['index']}.")
        return None


# ---------------------------------------------------------------------------------------------

def check_answer(conv: dict, hits: list[Hit], secrets: list[SecretSpan], answer: dict) -> CheckedAnswer:
    c = _Ctx(conv, hits, secrets)
    if not isinstance(answer, dict):
        c.drop("malformed_item", "The model's answer was not a JSON object, so all of it was ignored.")
        return c.out
    _roles(c, answer.get("identifier_roles"))
    _new_identifiers(c, answer.get("identifiers"))
    _claims(c, answer.get("claims"))
    _tactics(c, answer.get("tactics"))
    _fraud_type(c, answer.get("fraud_type"))
    _outcome(c, answer.get("outcome"))
    _summary(c, answer.get("summary"))
    return c.out


def _items(c: _Ctx, raw, what: str) -> list[dict]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        c.drop("malformed_item", f"Ignored `{what}`: expected a list.")
        return []
    ok = []
    for it in raw:
        if isinstance(it, dict):
            ok.append(it)
        else:
            c.drop("malformed_item", f"Dropped a malformed entry in `{what}`.")
    return ok


def _norm_value(kind: str, value: str) -> tuple[str | None, bool]:
    """(normalized, ok) for an identifier the model gave, using the shared validators."""
    if kind == "ifsc":
        v = value.strip().upper()
        return (v, True) if _IFSC.match(v) else (None, False)
    lead = EXTRACTION_TO_LEAD_TYPE.get(kind)
    if not lead:
        return None, False
    v = validate_identifier(lead, value)
    if v.validation == "invalid" or v.normalized is None:
        return None, False
    if kind == "url":
        return value.strip().rstrip(".,;:!?").lower(), True
    return v.normalized, True


def _roles(c: _Ctx, raw) -> None:
    by_key = {}
    for h in c.hits:
        by_key.setdefault((h.type, h.normalized), h)
        by_key.setdefault((h.type, h.raw), h)
    for it in _items(c, raw, "identifier_roles"):
        t, val, role = it.get("type"), it.get("value"), it.get("role")
        if not (isinstance(t, str) and isinstance(val, str) and isinstance(role, str) and role.strip()):
            c.drop("malformed_item", "Dropped a malformed identifier role.")
            continue
        norm, _ = _norm_value(t, val)
        hit = by_key.get((t, norm)) or by_key.get((t, val))
        if hit is None:
            c.drop("role_for_unknown_identifier", f"Dropped a role for a {t} that the rules did not find.")
            continue
        if hit.source_role != "suspect":
            c.drop("role_for_non_suspect_identifier",
                   f"Dropped a role for a {t} in message {hit.index}: it was written by {hit.source_role}, not the suspect.")
            continue
        c.out.roles[(hit.type, hit.normalized)] = c.scrub(role.strip()[:80])


def _new_identifiers(c: _Ctx, raw) -> None:
    for it in _items(c, raw, "identifiers"):
        kind, val = it.get("type"), it.get("value")
        if not (isinstance(kind, str) and isinstance(val, str) and val.strip()):
            c.drop("malformed_item", "Dropped a malformed identifier.")
            continue
        if kind in SECRET_TYPES or kind in ("otp_code", "password_value"):
            _note_model_secret(c, it, kind, val)
            continue
        if kind not in LLM_ADDABLE_TYPES:
            c.drop("category_not_allowed", f"Dropped an identifier of type {kind!r}: not an allowed type.")
            continue
        msg = c.message(it, f"{kind} identifier")
        if msg is None:
            continue
        quote = it.get("evidence")
        safe = c.safe_quote(msg, quote, f"{kind} identifier")
        if safe is None:
            continue
        if val not in quote:
            c.drop("value_not_in_evidence", f"Dropped a {kind} in message {msg['index']}: the value is not inside its quote.")
            continue
        if msg["role"] != "suspect":
            c.drop("identifier_not_from_suspect",
                   f"Dropped a {kind} in message {msg['index']}: it was written by {msg['role']}, not the suspect.")
            continue
        norm, ok = _norm_value(kind, val)
        if not ok:
            c.drop("identifier_invalid", f"Dropped a {kind} in message {msg['index']}: it does not pass the format check.")
            continue
        if any(h.type == kind and h.normalized == norm for h in c.hits) or \
           any(h.type == kind and h.normalized == norm for h in c.out.new_identifiers):
            c.drop("duplicate_of_rules", f"Ignored a {kind} in message {msg['index']}: the rules already found it.")
            continue
        pos = msg["text"].find(val)
        v = validate_identifier(EXTRACTION_TO_LEAD_TYPE[kind], val) if kind in EXTRACTION_TO_LEAD_TYPE else None
        c.out.new_identifiers.append(Hit(
            type=kind, raw=val, normalized=norm, message_id=msg["message_id"], index=msg["index"],
            source_role=msg["role"], start=pos, end=pos + len(val), sha256=message_sha256(msg["text"]),
            validation=v.validation if v else "valid", validation_note=v.note if v else "",
            synthetic=bool(v and v.synthetic), label="written_by_them", found_by="llm"))


def _note_model_secret(c: _Ctx, it: dict, kind: str, val: str) -> None:
    """The model reported a secret value. Keep only the fact that one exists; never the value."""
    idx = it.get("index")
    mid = c.msgs[idx]["message_id"] if isinstance(idx, int) and idx in c.msgs else ""
    c.out.secret_values.add(val)
    c.out.extra_secrets.append((kind if kind in SECRET_TYPES else "otp", idx if isinstance(idx, int) else 0, mid))
    c.drop("secret_value", f"Dropped a {kind} value reported by the model; only a redacted note is kept.")


def _claims(c: _Ctx, raw) -> None:
    seen = set()
    for it in _items(c, raw, "claims"):
        kind, val = it.get("kind"), it.get("value")
        if not (isinstance(kind, str) and isinstance(val, str) and val.strip()):
            c.drop("malformed_item", "Dropped a malformed claim.")
            continue
        if kind not in CLAIM_KINDS:
            c.drop("category_not_allowed", f"Dropped a claim of kind {kind!r}: not an allowed kind.")
            continue
        msg = c.message(it, f"{kind} claim")
        if msg is None:
            continue
        quote = it.get("evidence")
        safe = c.safe_quote(msg, quote, f"{kind} claim")
        if safe is None:
            continue
        if _norm_ws(val) not in _norm_ws(quote):             # claims: ignore capitals and spacing only
            c.drop("value_not_in_evidence", f"Dropped a {kind} claim in message {msg['index']}: the value is not inside its quote.")
            continue
        if msg["role"] != "suspect":
            c.drop("claim_not_from_suspect", f"Dropped a {kind} claim in message {msg['index']}: not written by the suspect.")
            continue
        key = (kind, _norm_ws(val))
        if key in seen:
            continue
        seen.add(key)
        c.out.claims.append(Claim(kind=kind, value=c.scrub(val.strip()), message_id=msg["message_id"],
                                  index=msg["index"], evidence=c.scrub(safe)))


def _tactics(c: _Ctx, raw) -> None:
    seen = set()
    for it in _items(c, raw, "tactics"):
        t = it.get("tactic")
        if not isinstance(t, str):
            c.drop("malformed_item", "Dropped a malformed tactic.")
            continue
        if t not in TACTICS:
            c.drop("category_not_allowed", f"Dropped a tactic {t!r}: not in the allowed list.")
            continue
        msg = c.message(it, "tactic")
        if msg is None:
            continue
        safe = c.safe_quote(msg, it.get("evidence"), "tactic")
        if safe is None:
            continue
        if msg["role"] != "suspect":
            c.drop("claim_not_from_suspect", f"Dropped a tactic in message {msg['index']}: not written by the suspect.")
            continue
        if (t, msg["index"]) in seen:
            continue
        seen.add((t, msg["index"]))
        c.out.tactics.append(Tactic(tactic=t, message_id=msg["message_id"], index=msg["index"], evidence=c.scrub(safe)))


def _fraud_type(c: _Ctx, raw) -> None:
    if raw is None:
        return
    if not isinstance(raw, dict):
        c.drop("malformed_item", "Ignored a malformed fraud type.")
        return
    val, conf = raw.get("value"), raw.get("confidence", 0.0)
    try:
        conf = float(conf)
    except (TypeError, ValueError):
        conf = 0.0
    conf = min(max(conf, 0.0), 1.0)
    if val not in FRAUD_CATEGORIES:
        c.drop("category_not_allowed", f"Dropped fraud type {val!r}: not one of our categories, so it is left empty.")
        c.out.fraud_type = FraudType(value=None, confidence=0.0)
        return
    c.out.fraud_type = FraudType(value=val, confidence=conf)


def _bool_or_none(v):
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, str):
        return {"true": True, "false": False}.get(v.strip().lower())
    return None


def rule_outcome(conv: dict, hits: list[Hit], secrets: list[SecretSpan]) -> Outcome | None:
    """Outcome from the rule alone (a victim message states a completed loss with an amount)."""
    loss = loss_statement(conv, hits, secrets)
    if loss is None:
        return None
    msg = next(m for m in conv["messages"] if m["index"] == loss["index"])
    spans = [(s.start, s.end) for s in secrets if s.index == msg["index"]]
    lo, hi = max(0, loss["start"] - 20), min(len(msg["text"]), loss["end"] + 60)
    out = Outcome(money_lost=True, amount_inr=loss["amount_inr"], message_id=msg["message_id"], index=msg["index"],
                  evidence=redact_text(msg["text"][lo:hi].strip(), spans, offset=lo), decided_by="rule")
    if loss.get("amount_index") is not None:            # the amount was named in the previous victim message
        amsg = next(m for m in conv["messages"] if m["index"] == loss["amount_index"])
        aspans = [(s.start, s.end) for s in secrets if s.index == amsg["index"]]
        alo, ahi = max(0, loss["amount_start"] - 20), min(len(amsg["text"]), loss["amount_end"] + 20)
        out.amount_message_id, out.amount_index = amsg["message_id"], amsg["index"]
        out.amount_evidence = redact_text(amsg["text"][alo:ahi].strip(), aspans, offset=alo)
    return out


def _outcome(c: _Ctx, raw) -> None:
    secrets = [SecretSpan("x", c.msgs[i]["message_id"], i, s, e) for i, sp in c.spans.items() for s, e in sp]
    rule = rule_outcome(c.conv, c.hits, secrets)
    llm = raw if isinstance(raw, dict) else {}
    if raw is not None and not isinstance(raw, dict):
        c.drop("malformed_item", "Ignored a malformed outcome.")
    llm_ml = _bool_or_none(llm.get("money_lost"))

    if rule is not None:
        out = rule
        if llm_ml is False:
            out.conflict = (f"The model said no money was lost, but message {rule.index} says a transfer already "
                            f"happened. The rule result was kept.")
            c.out.corrections.append(out.conflict)
        elif llm_ml is True and isinstance(llm.get("amount_inr"), int) and llm["amount_inr"] != rule.amount_inr:
            out.conflict = f"The model gave an amount of {llm['amount_inr']}, the rule found {rule.amount_inr}. The rule result was kept."
            c.out.corrections.append(out.conflict)
        c.out.outcome = out
        return

    if llm_ml is True:
        # accepted only if a victim message at `index` really contains the quote AND an amount
        msg = c.msgs.get(llm.get("index")) if isinstance(llm.get("index"), int) else None
        safe = c.safe_quote(msg, llm.get("evidence"), "outcome") if msg else None
        has_amount = bool(msg) and any(h.type == "amount" and h.index == msg["index"] for h in c.hits)
        if msg is None or safe is None or msg["role"] != "victim" or not has_amount:
            c.drop("outcome_unsupported", "The model said money was lost, but no victim message states a completed "
                   "transfer with an amount. The outcome is left undecided.")
            c.out.outcome = Outcome(money_lost=None, decided_by="none",
                                    conflict="The model claimed a loss without supporting evidence; left undecided.")
            return
        amt = llm.get("amount_inr") if isinstance(llm.get("amount_inr"), int) else None
        c.out.outcome = Outcome(money_lost=True, amount_inr=amt, message_id=msg["message_id"], index=msg["index"],
                                evidence=c.scrub(safe), decided_by="llm")
        return
    c.out.outcome = Outcome(money_lost=llm_ml, decided_by="llm" if llm_ml is not None else "none")


def _summary(c: _Ctx, raw) -> None:
    if raw is None:
        return
    text = raw.get("text") if isinstance(raw, dict) else raw
    if not isinstance(text, str) or not text.strip():
        c.drop("malformed_item", "Ignored an empty or malformed summary.")
        return
    text = c.scrub(text).strip()[:700]
    if _BANNED_WORDING.search(text):
        c.drop("summary_forbidden_wording", "Dropped the summary: it concluded two accounts are one individual, which a shared detail cannot show.")
        return
    c.out.summary = Summary(text=text)


# ---- independent check of a finished result -----------------------------------------------------

def evidence_in_message(evidence: str, text: str) -> bool:
    """True if `evidence` is an exact piece of `text`. `[REDACTED]` in the evidence stands for a hidden secret."""
    if "[REDACTED]" not in evidence:
        return evidence in text
    parts = evidence.split("[REDACTED]")
    pattern = ".{1,40}?".join(re.escape(p) for p in parts)
    return re.search(pattern, text, re.S) is not None


def verify_result(conv: dict, result) -> list[str]:
    """Re-check a finished ExtractionResult against the original conversation. Empty list = all good."""
    msgs = {m["index"]: m for m in conv["messages"]}
    problems: list[str] = []

    def check(kind: str, idx: int, mid: str, evidence: str | None) -> None:
        m = msgs.get(idx)
        if m is None or m["message_id"] != mid:
            problems.append(f"{kind}: message {idx}/{mid} does not exist")
        elif evidence and not evidence_in_message(evidence, m["text"]):
            problems.append(f"{kind}: evidence is not in message {idx}")

    for i in result.identifiers:
        check("identifier", i.index, i.message_id, i.evidence)
        m = msgs.get(i.index)
        for p in i.parts:                                  # a value split across messages: every part must check out
            pm = msgs.get(p.index)
            if pm is None or pm["message_id"] != p.message_id:
                problems.append(f"identifier part: message {p.index}/{p.message_id} does not exist")
            elif pm["text"][p.start:p.end] != p.text or p.sha256 != message_sha256(pm["text"]):
                problems.append(f"identifier part: offsets or SHA-256 wrong in message {p.index}")
        if i.parts and " ".join(p.text for p in i.parts) != i.raw:
            problems.append(f"identifier: raw value is not its parts joined, in message {i.index}")
        if m is not None:
            if i.parts:
                if (i.start, i.end) != (i.parts[0].start, i.parts[0].end):
                    problems.append(f"identifier: first part does not match offsets in message {i.index}")
            elif m["text"][i.start:i.end] != i.raw:
                problems.append(f"identifier: offsets {i.start}-{i.end} in message {i.index} do not give the raw value")
            if i.sha256 != message_sha256(m["text"]):
                problems.append(f"identifier: wrong SHA-256 for message {i.index}")
            if (i.label == "written_by_them") != (m["role"] == "suspect"):
                problems.append(f"identifier: label does not match the writer of message {i.index}")
    for cl in result.claims:
        check("claim", cl.index, cl.message_id, cl.evidence)
    for t in result.tactics:
        check("tactic", t.index, t.message_id, t.evidence)
    o = result.outcome
    if o.index is not None:
        check("outcome", o.index, o.message_id or "", o.evidence)
    if o.amount_index is not None:
        check("outcome amount", o.amount_index, o.amount_message_id or "", o.amount_evidence)
    return problems
