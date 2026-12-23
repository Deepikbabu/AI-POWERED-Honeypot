import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_synthetic_data as chk  # noqa: E402

from extraction.validators import registrable_domain, validate_identifier  # noqa: E402

CONV = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "data/synthetic/conversations").glob("HCONV-*.json"))}
GOLD = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "data/eval/gold").glob("HCONV-*.json"))}


def test_counts_and_one_gold_per_conversation():
    assert len(CONV) == 29 and set(CONV) == set(GOLD)
    kinds = [c["kind"] for c in CONV.values()]
    assert kinds.count("honeypot") == 3 and sum(1 for c in CONV.values() if c["language"] in ("ta", "tanglish")) == 6


def test_everything_is_in_the_reserved_synthetic_range():
    assert chk.check_rules() == 0
    assert chk.gold_crosscheck() == 0
    assert all(c["synthetic"] is True for c in CONV.values())


def test_harsh_original_values_are_gone_and_mapped():
    text = json.dumps(CONV, ensure_ascii=False)
    m = json.loads((ROOT / "data/synthetic/harsh_value_map.json").read_text(encoding="utf-8"))
    for section in ("phone", "ifsc", "bank_account", "upi"):
        for old, new in m[section].items():
            assert new in text, new
            # the old UPI is a substring of its syn-prefixed replacement, so remove the new value before looking
            assert old not in text.replace(new, ""), old


def test_message_hashes_ids_and_roles():
    for c in CONV.values():
        for i, msg in enumerate(c["messages"], 1):
            assert msg["index"] == i and msg["message_id"] == f"{c['conversation_id']}-M{i:03d}"
            assert msg["sha256"] == hashlib.sha256(msg["text"].encode("utf-8")).hexdigest()
            assert msg["role"] in ("suspect", "victim", "ai_persona", "officer")
        roles = {m["role"] for m in c["messages"]}
        assert ("ai_persona" in roles) == (c["kind"] == "honeypot")


def test_every_gold_value_is_in_its_message_with_the_right_label():
    for cid, g in GOLD.items():
        msgs = {m["index"]: m for m in CONV[cid]["messages"]}
        for e in g["identifiers"] + g["decoys_not_suspect"]:
            m = msgs[e["message_index"]]
            assert e["raw"] in m["text"], (cid, e)
            assert e["source_role"] == m["role"]
        for e in g["identifiers"]:
            assert e["expected_label"] == ("written_by_them" if e["source_role"] == "suspect" else None)


def test_gold_normalization_agrees_with_the_validators():
    types = {"phone": "phone", "upi": "upi", "email": "email", "url": "website_url"}
    skipped = []
    for cid, g in GOLD.items():
        for e in g["identifiers"] + g["decoys_not_suspect"]:
            t = types.get(e["type"])
            if not t:
                continue
            if "Letter O" in e.get("note", "") or "Tamil digits" in e.get("note", ""):
                skipped.append((cid, e["raw"]))          # obfuscation: handled by the Stage A rules in the next step
                continue
            v = validate_identifier(t, e["raw"])
            expect = registrable_domain(v.normalized) if False else e["normalized"]
            if e["type"] == "url":
                assert v.normalized == e["normalized"].split("//")[1].split("/")[0].removeprefix("www."), (cid, e)
            else:
                assert v.normalized == expect, (cid, e, v)
    assert len(skipped) == 2                                  # the letter-O phone and the Tamil-digit phone


def test_gold_bank_accounts_and_ifsc_validate():
    for g in GOLD.values():
        for e in g["identifiers"] + g["decoys_not_suspect"]:
            if e["type"] == "bank_account" and not e.get("partial"):
                assert validate_identifier("bank_account", e["raw"]).normalized.split("/")[0] == e["normalized"]
            if e["type"] == "ifsc":
                assert e["normalized"].startswith("SYNR")
                assert validate_identifier("bank_account", "000000000001 " + e["raw"]).validation == "valid"


def ids(cid, types):
    return {(e["type"], e["normalized"]) for e in GOLD[cid]["identifiers"] if e["type"] in types}


def test_planted_overlap_upi_phone_bank_with_complaints():
    complaints = [json.loads(l) for l in (ROOT / "data/synthetic/complaints.jsonl").read_text(encoding="utf-8").splitlines()]
    def complaint_values(type_):
        return {validate_identifier("upi" if type_ == "upi" else type_, i["value"]).normalized
                for c in complaints for i in c["reported_identifiers"] if i["type"] == type_}
    assert ("upi", "synvijay758@ybl") in ids("HCONV-0016", {"upi"}) and "synvijay758@ybl" in complaint_values("upi")
    assert ("phone", "+919000053183") in ids("HCONV-0017", {"phone"}) and "+919000053183" in complaint_values("phone")
    acct = ("bank_account", "900000551234")
    assert acct in ids("HCONV-0017", {"bank_account"}) and acct in ids("HCONV-0018", {"bank_account"})
    assert "900000551234/SYNR0000214" in {validate_identifier("bank_account", i["value"]).normalized
                                          for c in complaints for i in c["reported_identifiers"] if i["type"] == "bank_account"}


def test_planted_same_site_different_subdomains():
    h = lambda cid: {e["raw"].split("//")[1].split("/")[0] for e in GOLD[cid]["identifiers"] if e["type"] == "url"}
    a, b = h("HCONV-0021"), h("HCONV-0025")
    assert a == {"app.syn-trademax.example"} and b == {"pay.syn-trademax.example"} and a != b
    assert {registrable_domain(x) for x in a} == {registrable_domain(x) for x in b} == {"syn-trademax.example"}


def test_planted_same_script_two_platforms_no_shared_identifier():
    a, b = CONV["HCONV-0026"], CONV["HCONV-0027"]
    assert a["platform"] != b["platform"]

    def masked(cid):
        out = []
        for m in CONV[cid]["messages"]:
            t = m["text"]
            for e in GOLD[cid]["identifiers"]:
                if e["message_index"] == m["index"] and e["type"] != "amount":
                    t = t.replace(e["raw"], "<ID>")
            out.append((m["role"], t))
        return out

    ma, mb = masked("HCONV-0026"), masked("HCONV-0027")
    diff = [i + 1 for i, (x, y) in enumerate(zip(ma, mb)) if x != y]
    assert len(ma) == len(mb) and diff == [3]                     # identical script once identifiers are masked,
    assert "Telegram" in ma[2][1] and "WhatsApp" in mb[2][1]      # except the line that names the platform
    types = {"phone", "upi", "handle", "email", "url", "bank_account"}
    assert ids("HCONV-0026", types) & ids("HCONV-0027", types) == set()


def test_decoys_look_similar_but_differ():
    assert ("upi", "synvijay785@ybl") in ids("HCONV-0028", {"upi"}) and ("upi", "synvijay758@ybl") not in ids("HCONV-0028", {"upi"})
    assert ("phone", "+919000053138") in ids("HCONV-0029", {"phone"})
    assert ("phone", "+919000053183") not in ids("HCONV-0029", {"phone"})


def test_honeypot_decoy_values_are_persona_written_and_not_suspect_identifiers():
    for cid in ("HCONV-0022", "HCONV-0023", "HCONV-0024"):
        g = GOLD[cid]
        assert g["decoys_not_suspect"], cid
        assert all(d["source_role"] == "ai_persona" for d in g["decoys_not_suspect"])
        suspect_vals = {(e["type"], e["normalized"]) for e in g["identifiers"]}
        assert not suspect_vals & {(d["type"], d["normalized"]) for d in g["decoys_not_suspect"]}


def test_a_secret_value_exists_to_test_redaction():
    g = GOLD["HCONV-0018"]
    assert g["secrets_seen"] == [{"type": "otp", "message_index": 4, "expected_value": "[REDACTED]"}]
    assert "482913" in CONV["HCONV-0018"]["messages"][3]["text"]
    for cid, gg in GOLD.items():                                  # and the gold itself never stores the secret value
        assert "482913" not in json.dumps(gg)


def test_outcome_gold_is_consistent():
    for cid, g in GOLD.items():
        o = g["outcome"]
        assert o["money_lost"] in (True, False, "unknown")
        if o["money_lost"] is True:
            assert o["amount_inr"] and o["evidence_message_index"]
