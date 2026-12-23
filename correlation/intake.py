"""Intake correlation: when leads are saved (or the officer clicks "Check leads"), look each
valid lead up in saved complaints, chats and the leads of other cases.

Rules (CLAUDE.md hard rules 3, 4, 5, 6):
  * exact matches on (kind, normalized value), plus one near rule: the same registrable
    website name on a different host ("near");
  * no name-based matching; common domains and URL shorteners are never matched;
  * nothing is linked automatically: results are SUGGESTIONS the officer accepts or dismisses;
  * complainant data (victim name/phone, background) is never read (include_sensitive=False)
    and never appears in a result. Wording: "shares identifier", never anything stronger.
"""
from __future__ import annotations

import hashlib
from collections import defaultdict

from contracts.models import IntakeMatch, LeadCheckResult
from extraction.validators import (EXTRACTION_TO_LEAD_TYPE, hostname_of, registrable_domain,
                                   validate_identifier)
from store.base import Store

PLATFORM_LABEL = {"telegram": "Telegram", "whatsapp": "WhatsApp", "instagram": "Instagram",
                  "messenger": "Messenger", "x": "X", "ecommerce": "website"}


def _indian_grouping(n: int) -> str:
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


def format_inr(amount: int) -> str:
    if amount >= 100000:
        lakh = amount / 100000
        txt = f"{lakh:.1f}".rstrip("0").rstrip(".")
        return f"\u20b9{txt} lakh"
    return f"\u20b9{_indian_grouping(amount)}"


def _bank_digits(norm: str) -> tuple[str, str | None]:
    if "/" in norm:
        d, i = norm.split("/", 1)
        return d, i
    return norm, None


class _Entry:
    __slots__ = ("kind", "norm", "source_type", "source_id", "evidence", "synthetic", "info")

    def __init__(self, kind, norm, source_type, source_id, evidence, synthetic, info):
        self.kind, self.norm, self.source_type, self.source_id = kind, norm, source_type, source_id
        self.evidence, self.synthetic, self.info = evidence, synthetic, info


def _index(store: Store, current_case_id: str) -> list[_Entry]:
    entries: list[_Entry] = []

    def add(type_name, value, st, sid, evid, synthetic, info):
        lead_type = EXTRACTION_TO_LEAD_TYPE.get(type_name)
        if not lead_type:
            return
        v = validate_identifier(lead_type, value)
        if v.validation == "invalid" or not v.kind or not v.normalized:
            return
        entries.append(_Entry(v.kind, v.normalized, st, sid, evid, synthetic, info))

    for c in store.get_complaints(include_sensitive=False):          # never reads victim data
        info = {"district": c.get("district"), "complaint_date": c.get("complaint_date"),
                "fraud_category": c.get("fraud_category"), "amount_inr": c.get("amount_inr")}
        for ind in c.get("reported_identifiers", []):
            add(ind["type"], ind["value"], "complaint", c["complaint_id"], [c["complaint_id"]],
                bool(c.get("synthetic", False)), info)
    for ch in store.get_chats():
        if ch.get("case_id") == current_case_id:
            continue                                                  # this case's own chat tells nothing new
        info = {"platform": ch.get("platform"), "conversation_id": ch["conversation_id"], "case_id": ch.get("case_id")}
        acct_type = "phone" if str(ch["suspect_account"]).lstrip("+").replace(" ", "").isdigit() else "username"
        add(acct_type, ch["suspect_account"], "chat", ch["conversation_id"],
            [ch["conversation_id"]], bool(ch.get("synthetic", False)), info)
        for ind in ch.get("indicators", []):
            add(ind["type"], ind["value"], "chat", ch["conversation_id"],
                [ind.get("message_id") or ch["conversation_id"]], bool(ch.get("synthetic", False)), info)
    for ld in store.list_latest("leads", "lead_id"):
        if ld["case_id"] == current_case_id or ld.get("removed") or ld.get("validation") != "valid":
            continue
        v = validate_identifier(ld["identifier_type"], ld["value"])
        if v.kind and v.normalized:
            entries.append(_Entry(v.kind, v.normalized, "case", ld["case_id"], [ld["lead_id"]],
                                  bool(ld.get("synthetic", False)), {"case_id": ld["case_id"], "platform": ld.get("platform")}))
    return entries


def _match_id(case_id: str, lead_id: str, st: str, sid: str, tier: str) -> str:
    return hashlib.sha1(f"{case_id}|{lead_id}|{st}|{sid}|{tier}".encode()).hexdigest()[:12]


def _summarise(matches: list[IntakeMatch], ignored: str | None) -> str:
    if ignored == "common_domain":
        return "Common website or link shortener. Not matched, because it says nothing on its own."
    live = [m for m in matches if m.status != "dismissed"]
    if not live:
        return "No shared identifier found in saved complaints, chats or other cases."
    exact = [m for m in live if m.tier == "exact"]
    near = [m for m in live if m.tier == "near"]
    parts = []
    comps = [m for m in exact if m.source_type == "complaint"]
    if comps:
        districts = sorted({m.district for m in comps if m.district})
        total = sum(m.amount_inr or 0 for m in comps)
        extra = f"; {format_inr(total)} reported lost" if total else ""
        parts.append(f"{len(comps)} complaint{'s' if len(comps) != 1 else ''} ({', '.join(districts)}{extra})")
    by_platform: dict[str, int] = defaultdict(int)
    for m in exact:
        if m.source_type == "chat":
            by_platform[PLATFORM_LABEL.get(m.platform or "", "other")] += 1
    for label, n in sorted(by_platform.items()):
        parts.append(f"{n} {label} {'chats' if n != 1 else 'chat'}")
    cases = [m for m in exact if m.source_type == "case"]
    if cases:
        parts.append(f"{len(cases)} other case{'s' if len(cases) != 1 else ''}")
    text = ("Shares identifier with " + " and ".join(parts) + ".") if parts else ""
    if near:
        text = (text + " " if text else "") + (
            f"{len(near)} possible match{'es' if len(near) != 1 else ''} on the same website name with a different address.")
    return text


def run_intake(store: Store, case_id: str, leads: list[dict], common_domains: set[str],
               decisions: dict[str, str]) -> list[LeadCheckResult]:
    entries = _index(store, case_id)
    results: list[LeadCheckResult] = []
    for ld in leads:
        if ld.get("removed"):
            continue
        res = LeadCheckResult(lead_id=ld["lead_id"], value=ld["value"],
                              normalized_value=ld.get("normalized_value"), kind=None)
        v = validate_identifier(ld["identifier_type"], ld["value"])
        if ld.get("validation") != "valid" or v.validation != "valid" or not v.kind or not v.normalized:
            res.ignored_reason = "invalid_or_unchecked"
            res.summary = "Not checked: the identifier is not valid."
            results.append(res)
            continue
        res.kind = v.kind
        host = v.normalized if v.kind == "domain" else None
        if host and registrable_domain(host) in common_domains:
            res.ignored_reason = "common_domain"
            res.summary = _summarise([], "common_domain")
            results.append(res)
            continue
        grouped: dict[tuple[str, str, str], IntakeMatch] = {}
        for e in entries:
            if e.kind != v.kind:
                continue
            tier = None
            if v.kind == "bank_account":
                d1, i1 = _bank_digits(v.normalized)
                d2, i2 = _bank_digits(e.norm)
                if d1 == d2 and not (i1 and i2 and i1 != i2):
                    tier = "exact"
            elif e.norm == v.normalized:
                tier = "exact"
            elif v.kind == "domain" and hostname_of(e.norm) and registrable_domain(e.norm) == registrable_domain(v.normalized):
                tier = "near"
            if not tier:
                continue
            key = (e.source_type, e.source_id, tier)
            m = grouped.get(key)
            if m is None:
                mid = _match_id(case_id, ld["lead_id"], *key)
                m = IntakeMatch(match_id=mid, tier=tier, source_type=e.source_type, source_id=e.source_id,
                                shared_value=e.norm, evidence=[], synthetic=e.synthetic,
                                status=decisions.get(mid, "suggested"),
                                note=("Same website name, different address." if tier == "near"
                                      else "Handles can be reused on different platforms; check the platform." if v.kind == "handle" else ""),
                                **e.info)
                grouped[key] = m
            for ev in e.evidence:
                if ev not in m.evidence:
                    m.evidence.append(ev)
        res.matches = sorted(grouped.values(), key=lambda m: (m.tier != "exact", m.source_type, m.source_id))
        res.summary = _summarise(res.matches, None)
        results.append(res)
    return results
