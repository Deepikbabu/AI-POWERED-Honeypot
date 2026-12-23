"""The correlation index: (kind, normalized value) -> the records that contain it.

What goes in (and what never does):
  * conversations: identifiers written in SUSPECT messages (label `written_by_them`) that passed validation, claims
    (names, organisations, places: weak context) and attachment hashes. Values written by the AI persona, the officer
    or the victim are never indexed, so a decoy the persona mentioned can never create a link;
  * complaints: `reported_identifiers` only, read with include_sensitive=False (victim name, phone and background are
    never read);
  * cases: valid, not-removed suspect leads.
Entries are append-only in the "corr_index" collection (the Store interface). Nothing here is ever changed or deleted.
"""
from __future__ import annotations

import hashlib

from contracts.correlation import IndexEntry
from contracts.extraction import ExtractionResult
from extraction.validators import EXTRACTION_TO_LEAD_TYPE, validate_identifier
from store.base import Store

COLLECTION = "corr_index"
STRONG_KINDS = ("phone", "upi", "email", "bank_account", "crypto_wallet", "handle", "domain", "file")
CLAIM_KINDS = {"name": "claim_name", "organisation": "claim_organisation", "organization": "claim_organisation",
               "location": "claim_location", "office": "claim_location"}


def entry_id(*parts) -> str:
    return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:16]


def _norm_claim(value: str) -> str:
    return " ".join(value.lower().split())


def _kind_and_norm(type_name: str, value: str):
    lead_type = EXTRACTION_TO_LEAD_TYPE.get(type_name)
    if not lead_type:
        return None
    v = validate_identifier(lead_type, value)
    if v.validation == "invalid" or not v.kind or not v.normalized or v.kind not in STRONG_KINDS:
        return None
    return v.kind, v.normalized, v.synthetic


def entries_from_extraction(result: ExtractionResult, conv: dict) -> list[IndexEntry]:
    """Index entries for one conversation. `conv` supplies the suspect account, case ID and attachment hashes."""
    cid = result.conversation_id
    base = dict(source_type="conversation", source_id=cid, platform=result.platform or conv.get("platform"),
                case_id=conv.get("case_id"), synthetic=bool(result.synthetic))
    out: list[IndexEntry] = []
    ifscs = [i.normalized for i in result.identifiers
             if i.type == "ifsc" and i.label == "written_by_them" and i.normalized]
    ifsc = ifscs[0] if len(set(ifscs)) == 1 else None          # attach only when the conversation names one IFSC
    for i in result.identifiers:
        if i.label != "written_by_them" or i.validation not in ("valid", "unchecked") or not i.normalized:
            continue
        kn = _kind_and_norm(i.type, i.raw if i.type != "bank_account" else i.normalized)
        if not kn:
            continue
        kind, norm, synth = kn
        out.append(IndexEntry(entry_id=entry_id(cid, kind, norm, i.message_id), kind=kind, normalized=norm,
                              ifsc=ifsc if kind == "bank_account" else None, host=norm if kind == "domain" else None,
                              message_id=i.message_id, sha256=i.sha256, **{**base, "synthetic": base["synthetic"] or synth}))
    acct = conv.get("suspect_account")
    if acct:                                                       # the account itself is a suspect-side identifier
        for t in ("phone", "username"):
            kn = _kind_and_norm(t, str(acct))
            if kn:
                out.append(IndexEntry(entry_id=entry_id(cid, kn[0], kn[1], "account"), kind=kn[0], normalized=kn[1],
                                      message_id=None, sha256=None, **base))
                break
    for c in result.claims:
        kind = CLAIM_KINDS.get(c.kind)
        if kind and _norm_claim(c.value):
            out.append(IndexEntry(entry_id=entry_id(cid, kind, _norm_claim(c.value), c.message_id), kind=kind,
                                  normalized=_norm_claim(c.value), display=c.value.strip(),
                                  message_id=c.message_id, **base))
    for m in conv.get("messages", []):
        if m.get("role") != "suspect":
            continue
        for a in m.get("attachments", []) or []:
            if a.get("sha256"):
                out.append(IndexEntry(entry_id=entry_id(cid, "file", a["sha256"]), kind="file", normalized=a["sha256"].lower(),
                                      message_id=a.get("name") or m["message_id"], sha256=a["sha256"].lower(), **base))
    return _dedupe(out)


def entries_from_message(message: dict, conv_meta: dict) -> list[IndexEntry]:
    """Live: index entries for ONE new message. Only suspect messages count."""
    if message.get("role") != "suspect":
        return []
    from extraction.rules import extract_message
    hits, _ = extract_message(message)
    cid = conv_meta["conversation_id"]
    base = dict(source_type="conversation", source_id=cid, platform=conv_meta.get("platform"),
                case_id=conv_meta.get("case_id"), synthetic=bool(conv_meta.get("synthetic", True)))
    out = []
    for h in hits:
        if h.validation not in ("valid", "unchecked") or not h.normalized:
            continue
        kn = _kind_and_norm(h.type, h.raw if h.type != "bank_account" else h.normalized)
        if not kn:
            continue
        kind, norm, synth = kn
        out.append(IndexEntry(entry_id=entry_id(cid, kind, norm, message["message_id"]), kind=kind, normalized=norm,
                              host=norm if kind == "domain" else None, message_id=message["message_id"],
                              sha256=h.sha256, **{**base, "synthetic": base["synthetic"] or synth}))
    for a in message.get("attachments", []) or []:
        if a.get("sha256"):
            out.append(IndexEntry(entry_id=entry_id(cid, "file", a["sha256"]), kind="file", normalized=a["sha256"].lower(),
                                  message_id=a.get("name") or message["message_id"], sha256=a["sha256"].lower(), **base))
    return _dedupe(out)


def entries_from_complaint(c: dict) -> list[IndexEntry]:
    """`c` must already be read with include_sensitive=False; only reported_identifiers and attachments are used."""
    base = dict(source_type="complaint", source_id=c["complaint_id"], district=c.get("district"),
                complaint_date=str(c.get("complaint_date")) if c.get("complaint_date") else None,
                fraud_category=c.get("fraud_category"), amount_inr=c.get("amount_inr"),
                synthetic=bool(c.get("synthetic", False)))
    out = []
    for ind in c.get("reported_identifiers", []):
        kn = _kind_and_norm(ind["type"], ind["value"])
        if kn:
            out.append(IndexEntry(entry_id=entry_id(c["complaint_id"], kn[0], kn[1]), kind=kn[0], normalized=kn[1],
                                  host=kn[1] if kn[0] == "domain" else None, message_id=c["complaint_id"],
                                  **{**base, "synthetic": base["synthetic"] or kn[2]}))
    for a in c.get("attachments", []) or []:
        if a.get("sha256"):
            out.append(IndexEntry(entry_id=entry_id(c["complaint_id"], "file", a["sha256"]), kind="file",
                                  normalized=a["sha256"].lower(), message_id=a.get("name") or c["complaint_id"],
                                  sha256=a["sha256"].lower(), **base))
    return _dedupe(out)


def entries_from_snapshot(snap: dict) -> list[IndexEntry]:
    """A saved page snapshot of a suspect website: {snapshot_id, url, sha256, case_id?, identifiers: [{type, value}],
    synthetic}. The page address and the payment details found on it are indexed as ONE record, so a website and the
    UPI ID / bank account shown on it are associated."""
    sid = snap["snapshot_id"]
    base = dict(source_type="snapshot", source_id=sid, case_id=snap.get("case_id"), platform="website",
                message_id=sid, sha256=(snap.get("sha256") or "").lower() or None, synthetic=bool(snap.get("synthetic", True)))
    out = []
    items = [{"type": "url", "value": snap["url"]}] + list(snap.get("identifiers", []))
    for ind in items:
        kn = _kind_and_norm(ind["type"], ind["value"])
        if kn:
            out.append(IndexEntry(entry_id=entry_id(sid, kn[0], kn[1]), kind=kn[0], normalized=kn[1],
                                  host=kn[1] if kn[0] == "domain" else None, **{**base, "synthetic": base["synthetic"] or kn[2]}))
    return _dedupe(out)


def entries_from_leads(store: Store) -> list[IndexEntry]:
    out = []
    for ld in store.list_latest("leads", "lead_id"):
        if ld.get("removed") or ld.get("validation") != "valid":
            continue
        v = validate_identifier(ld["identifier_type"], ld["value"])
        if v.validation == "invalid" or not v.kind or not v.normalized or v.kind not in STRONG_KINDS:
            continue
        out.append(IndexEntry(entry_id=entry_id(ld["case_id"], "lead", v.kind, v.normalized), kind=v.kind,
                              normalized=v.normalized, host=v.normalized if v.kind == "domain" else None,
                              source_type="case", source_id=ld["case_id"], case_id=ld["case_id"],
                              platform=ld.get("platform"), message_id=ld["lead_id"], synthetic=bool(ld.get("synthetic", v.synthetic))))
    return out


def _dedupe(entries: list[IndexEntry]) -> list[IndexEntry]:
    seen, out = set(), []
    for e in entries:
        if e.entry_id not in seen:
            seen.add(e.entry_id)
            out.append(e)
    return out


def save_entries(store: Store, entries: list[IndexEntry]) -> list[IndexEntry]:
    """Append entries that are not stored yet; return the ones that were new."""
    have = {r["entry_id"] for r in store.read_all(COLLECTION)}
    new = []
    for e in entries:
        if e.entry_id not in have:
            have.add(e.entry_id)
            store.append(COLLECTION, e.model_dump(mode="json"))
            new.append(e)
    return new


def load_entries(store: Store) -> list[IndexEntry]:
    return [IndexEntry(**r) for r in store.read_all(COLLECTION)]
