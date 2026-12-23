"""Match rules. The same rules the officer console shows under "How are records matched?".

| Match            | Rule                                                                              | Strength        |
|------------------|-----------------------------------------------------------------------------------|-----------------|
| same_detail      | equal normalized phone, UPI, e-mail, bank account (+IFSC when both give one), wallet | strong       |
|                  | equal handle: strong on the same platform, possible across platforms              |                 |
| same_website     | same registrable domain (the host may differ: pay.x.example / x.example)          | strong          |
| same_payment_... | two different websites that show the same UPI ID next to their address            | possible        |
| same_file        | equal SHA-256 of an attachment                                                    | strong          |
| same_scam_pattern| embedding similarity of suspect messages >= calibrated threshold + same fraud type | possible, never strong |
| (claims)         | equal claimed name / organisation / place                                         | weak: context only, never a link on its own |

Common websites and link shorteners (config/common_domains.txt) are never matched. Equality is exact on the
NORMALIZED value, so a look-alike that differs by one character does not match.
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import datetime

from contracts.correlation import EvidenceItem, IndexEntry, LinkKind, LinkSuggestion, RecordRef
from extraction.validators import registrable_domain

KIND_LABEL = {"phone": "phone number", "upi": "UPI ID", "email": "e-mail address", "bank_account": "bank account",
              "crypto_wallet": "crypto wallet", "handle": "account handle", "domain": "website name", "file": "file"}
RECORD_LABEL = {"conversation": ("chat", "chats"), "complaint": ("complaint", "complaints"), "case": ("other case", "other cases")}
STRENGTH_RANK = {"weak": 0, "possible": 1, "strong": 2}
PLATFORM_LABEL = {"telegram": "Telegram", "whatsapp": "WhatsApp", "instagram": "Instagram", "messenger": "Messenger",
                  "x": "X", "ecommerce": "website", "sms": "SMS", "website": "website", "call_transcript": "call"}


def source_key(e: IndexEntry) -> tuple[str, str]:
    return (e.source_type, e.source_id)


def match_key(e: IndexEntry) -> str | None:
    """The value two entries must share. None = this kind is not matched on its own."""
    if e.kind == "domain":
        return registrable_domain(e.normalized)
    if e.kind == "bank_account":
        return e.normalized.split("/")[0]
    if e.kind in ("phone", "upi", "email", "crypto_wallet", "handle", "file"):
        return e.normalized
    return None


def is_common_domain(e: IndexEntry, common: set[str]) -> bool:
    return e.kind == "domain" and registrable_domain(e.normalized) in common


def _ifsc_conflict(a: IndexEntry, b: IndexEntry) -> bool:
    return a.kind == "bank_account" and bool(a.ifsc and b.ifsc and a.ifsc != b.ifsc)


def format_inr(amount: int) -> str:
    from correlation.intake import format_inr as f
    return f(amount)


def link_id(match_type: str, shared: str, a: tuple[str, str], b: tuple[str, str]) -> str:
    lo, hi = sorted([a, b])
    return "LNK-" + hashlib.sha1(f"{match_type}|{shared}|{lo}|{hi}".encode("utf-8")).hexdigest()[:12]


def _ref(entries: list[IndexEntry]) -> RecordRef:
    e = entries[0]
    ev = []
    for x in entries:
        item = x.message_id or x.source_id
        if item not in ev:
            ev.append(item)
    amount = next((x.amount_inr for x in entries if x.amount_inr), None)
    return RecordRef(record_type=e.source_type, record_id=e.source_id, platform=e.platform, district=e.district,
                     case_id=e.case_id, amount_inr=amount, evidence_ids=ev)


def _evidence(entries: list[IndexEntry]) -> list[EvidenceItem]:
    out, seen = [], set()
    for x in entries:
        item = x.message_id or x.source_id
        if (item, x.sha256) not in seen:
            seen.add((item, x.sha256))
            out.append(EvidenceItem(item=item, sha256=x.sha256))
    return out


def group_sentence(label: str, value: str, refs: list[RecordRef]) -> str:
    """One plain sentence about everybody who shares the value (no victim data: districts and amounts only)."""
    comps = [r for r in refs if r.record_type == "complaint"]
    parts = []
    if comps:
        districts = sorted({c.district for c in comps if c.district})
        total = sum(c.amount_inr or 0 for c in comps)
        where = f" from {len(districts)} district{'s' if len(districts) != 1 else ''}" if districts else ""
        lost = f", {format_inr(total)} reported lost" if total else ""
        parts.append(f"{len(comps)} complaint{'s' if len(comps) != 1 else ''}{where}{lost}")
    chats = defaultdict(int)
    for r in refs:
        if r.record_type == "conversation":
            chats[PLATFORM_LABEL.get(r.platform or "", "other")] += 1
    for plat, n in sorted(chats.items()):
        parts.append(f"{n} {plat} chat{'s' if n != 1 else ''}")
    for rtype, (one, many) in (("case", ("other case", "other cases")), ("snapshot", ("page snapshot", "page snapshots")),
                               ("website", ("website address", "website addresses"))):
        n = sum(1 for r in refs if r.record_type == rtype)
        if n:
            parts.append(f"{n} {one if n == 1 else many}")
    return f"The same {label} ({value}) is in " + " and ".join(parts) + "."


def _group_sentence(label: str, value: str, group: list[IndexEntry]) -> str:
    by_src: dict[tuple[str, str], list[IndexEntry]] = {}
    for e in group:
        by_src.setdefault(source_key(e), []).append(e)
    return group_sentence(label, value, [_ref(v) for v in by_src.values()])


def candidate_links(new: list[IndexEntry], everything: list[IndexEntry], *, kind: LinkKind, now: datetime,
                    common_domains: set[str]) -> list[LinkSuggestion]:
    """Links between the records of `new` entries and every other record that shares a value.
    Nothing is decided here: every link starts as `suggested`."""
    by_key: dict[tuple[str, str], list[IndexEntry]] = defaultdict(list)
    for e in everything:
        k = match_key(e)
        if k is not None and not is_common_domain(e, common_domains):
            by_key[(e.kind, k)].append(e)
    links: dict[str, LinkSuggestion] = {}
    for n in new:
        k = match_key(n)
        if k is None or is_common_domain(n, common_domains):
            continue
        group = by_key[(n.kind, k)]
        for o in group:
            if source_key(o) == source_key(n) or _ifsc_conflict(n, o):
                continue
            a_entries = [x for x in group if source_key(x) == source_key(n) and not _ifsc_conflict(x, o)]
            b_entries = [x for x in group if source_key(x) == source_key(o) and not _ifsc_conflict(n, x)]
            if n.kind == "domain":
                mt, strength = "same_website", "strong"
                hosts = sorted({x.host or x.normalized for x in a_entries + b_entries})
                shared = k
                note = "Different address on the same website name." if len(hosts) > 1 else ""
            elif n.kind == "file":
                mt, strength, shared, note = "same_file", "strong", k, ""
            elif n.kind == "handle":
                same_platform = bool(n.platform and n.platform == o.platform)
                mt, strength, shared = "same_detail", "strong" if same_platform else "possible", k
                note = "" if same_platform else "Handles can be reused on different platforms; check the platform."
            else:
                mt, strength, shared, note = "same_detail", "strong", (n.normalized if n.kind != "bank_account" else k), ""
            lid = link_id(mt, shared, source_key(n), source_key(o))
            if lid in links:
                continue
            label = KIND_LABEL[n.kind]
            why = _group_sentence(label, shared, group)
            links[lid] = LinkSuggestion(
                link_id=lid, kind=kind, strength=strength, match_type=mt, shared_value=shared, value_kind=n.kind,
                record_a=_ref(a_entries), record_b=_ref(b_entries), why=why,
                evidence=_evidence(a_entries + b_entries), synthetic=all(x.synthetic for x in a_entries + b_entries),
                created_at=now, note=note)
    return list(links.values())


def add_claim_context(links: list[LinkSuggestion], everything: list[IndexEntry]) -> list[LinkSuggestion]:
    """Weak: equal claimed name / organisation / place. Added to a link that already exists, never a link by itself."""
    claims: dict[tuple[str, str], dict[str, dict[str, str]]] = defaultdict(lambda: defaultdict(dict))
    for e in everything:
        if e.kind.startswith("claim_"):
            claims[source_key(e)][e.kind][e.normalized] = e.display or e.normalized
    for ln in links:
        ka, kb = (ln.record_a.record_type, ln.record_a.record_id), (ln.record_b.record_type, ln.record_b.record_id)
        for kind, vals in claims.get(ka, {}).items():
            for v in sorted(set(vals) & set(claims.get(kb, {}).get(kind, {}))):
                ln.context.append(f"Both state the {kind[6:]} '{vals[v]}' (they claim; not checked).")
    return links


# ---- websites compared with each other (the "web" run) ---------------------------------------------------------------

def website_links(entries: list[IndexEntry], *, now: datetime, common_domains: set[str]) -> list[LinkSuggestion]:
    """Records are website HOSTS. Strong: same registrable domain, different host. Possible: two different websites that
    are linked to the same UPI ID or bank account in ANY record (a chat or complaint message, a case lead or a page
    snapshot): the website name and the payment detail appear in the same record."""
    hosts: dict[str, list[IndexEntry]] = defaultdict(list)
    for e in entries:
        if e.kind == "domain" and not is_common_domain(e, common_domains):
            hosts[e.host or e.normalized].append(e)
    pay_by_record: dict[tuple[str, str], list[IndexEntry]] = defaultdict(list)
    for e in entries:
        if e.kind in ("upi", "bank_account") and match_key(e):
            pay_by_record[source_key(e)].append(e)
    pay_of: dict[str, dict[tuple[str, str], list[IndexEntry]]] = defaultdict(lambda: defaultdict(list))
    for h, es in hosts.items():
        for rec in {source_key(x) for x in es}:
            for p in pay_by_record.get(rec, []):
                pay_of[h][(p.kind, match_key(p))].append(p)
    links: dict[str, LinkSuggestion] = {}
    names = sorted(hosts)
    for i, ha in enumerate(names):
        for hb in names[i + 1:]:
            ra, rb = registrable_domain(ha), registrable_domain(hb)
            ea, eb = hosts[ha], hosts[hb]
            vk = "domain"
            if ra == rb:
                mt, strength, shared = "same_website", "strong", ra
                why = f"{ha} and {hb} share the website name {ra}."
                note = "Different address on the same website name."
            else:
                common_pay = sorted(set(pay_of[ha]) & set(pay_of[hb]))
                if not common_pay:
                    continue
                vk, shared = common_pay[0]
                mt, strength = "same_payment_on_two_sites", "possible"
                label = KIND_LABEL[vk]
                why = f"{ha} and {hb} are both linked to the same {label} ({shared})."
                note = "Two websites asking for payment to one account is a possible match, not proof."
                ea = ea + pay_of[ha][(vk, shared)]
                eb = eb + pay_of[hb][(vk, shared)]
            lid = link_id(mt, shared, ("website", ha), ("website", hb))
            def ref(h, es):
                return RecordRef(record_type="website", record_id=h,
                                 evidence_ids=sorted({x.message_id or x.source_id for x in es}))
            links[lid] = LinkSuggestion(
                link_id=lid, kind="web", strength=strength, match_type=mt, shared_value=shared, value_kind=vk,
                record_a=ref(ha, ea), record_b=ref(hb, eb), why=why, evidence=_evidence(ea + eb),
                synthetic=all(x.synthetic for x in ea + eb), created_at=now, note=note)
    return list(links.values())
