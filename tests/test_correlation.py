"""Correlation (Step 3): planted overlaps, decoys, common domains, strengths, the status flow, wording and privacy."""
from __future__ import annotations

import glob
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from chatfmt import make_conversation  # noqa: E402
from contracts.extraction import FraudType  # noqa: E402
from contracts.models import Officer  # noqa: E402
from correlation.embedder import FakeEmbedder  # noqa: E402
from correlation.engine import CorrelationEngine, NotCalibratedError  # noqa: E402
from correlation.links import LinkError  # noqa: E402
from extraction.pipeline import load_conversation, run_extraction  # noqa: E402
from store.jsonl import JsonlStore  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime(2026, 12, 23, 10, 0, tzinfo=IST)
COMMON = {ln.strip() for ln in (ROOT / "config" / "common_domains.txt").read_text(encoding="utf-8").splitlines()
          if ln.strip() and not ln.startswith("#")}
OFF = {r: Officer(officer_id=f"OFF-{r}", name=r, rank="SI", police_station="Test", district="Chennai", role=r)
       for r in ("investigator", "supervisor")}
OFF["investigator2"] = Officer(officer_id="OFF-inv2", name="i2", rank="SI", police_station="Test", district="Chennai", role="investigator")
OFF["supervisor2"] = Officer(officer_id="OFF-sup2", name="s2", rank="Inspector", police_station="Test", district="Chennai", role="supervisor")

# words that must never appear in output text (built by joining so this file does not contain them either)
BANNED = ["same " + "person", "same " + "suspect", "same " + "individual"]


def make_engine(tmp_path, *, convs=True, complaints=True, **kw) -> CorrelationEngine:
    store = JsonlStore(tmp_path / "store")
    eng = CorrelationEngine(store, COMMON, clock=lambda: NOW, pattern_config={"enabled": False, "threshold": None}, **kw)
    if complaints:
        for ln in (ROOT / "data" / "synthetic" / "complaints.jsonl").read_text(encoding="utf-8").splitlines():
            store.append("complaints", json.loads(ln))
        eng.index_stored_complaints()
    if convs:
        for f in sorted(glob.glob(str(ROOT / "data" / "synthetic" / "conversations" / "*.json"))):
            conv = load_conversation(Path(f))
            eng.index_conversation(run_extraction(conv), conv)
    return eng


@pytest.fixture(scope="module")
def eng(tmp_path_factory):
    e = make_engine(tmp_path_factory.mktemp("corr"))
    e.run_past()                                        # everything against everything
    e.run_web()
    return e


def links_for(eng, record_id=None, match_type=None):
    out = eng.links.all()
    if record_id:
        out = [ln for ln in out if record_id in (ln.record_a.record_id, ln.record_b.record_id)]
    if match_type:
        out = [ln for ln in out if ln.match_type == match_type]
    return out


def partners(eng, record_id, shared):
    res = set()
    for ln in links_for(eng, record_id):
        if ln.shared_value == shared:
            other = ln.record_b if ln.record_a.record_id == record_id else ln.record_a
            res.add(other.record_id)
    return res


# ---- the planted overlaps ---------------------------------------------------------------------------------------------------
def test_s1_upi_is_in_four_complaints_and_one_telegram_chat(eng):
    p = partners(eng, "HCONV-0016", "synvijay758@ybl")
    assert p == {"CMP-2026-S1-001", "CMP-2026-S1-002", "CMP-2026-S1-003", "CMP-2026-S1-004"}
    ln = [x for x in links_for(eng, "HCONV-0016") if x.shared_value == "synvijay758@ybl"][0]
    assert ln.strength == "strong" and ln.match_type == "same_detail" and ln.status == "suggested"
    # one sentence for the group: 4 complaints from 4 districts, Rs 3.2 lakh, and 1 Telegram chat
    assert "4 complaints from 4 districts" in ln.why and "3.2 lakh" in ln.why and "1 Telegram chat" in ln.why


def test_phone_across_a_complaint_and_a_chat(eng):
    assert partners(eng, "HCONV-0017", "+919000053183") == {"CMP-2026-S1-004"}


def test_bank_account_with_ifsc_across_three_records(eng):
    p = partners(eng, "HCONV-0017", "900000551234")
    assert {"HCONV-0018", "CMP-2026-X1-001"} <= p
    assert all(x.strength == "strong" for x in links_for(eng, "HCONV-0017", "same_detail") if x.shared_value == "900000551234")


def test_same_website_with_different_sub_addresses_is_strong(eng):
    ln = [x for x in links_for(eng, "HCONV-0021", "same_website") if "HCONV-0025" in (x.record_a.record_id, x.record_b.record_id)]
    assert len(ln) == 1 and ln[0].strength == "strong" and ln[0].shared_value == "syn-trademax.example"
    assert "different address" in ln[0].note.lower()


def test_web_run_compares_websites_with_each_other(eng):
    web = [x for x in eng.links.all() if x.kind == "web"]
    pair = [x for x in web if {x.record_a.record_id, x.record_b.record_id} == {"app.syn-trademax.example", "pay.syn-trademax.example"}]
    assert len(pair) == 1 and pair[0].strength == "strong" and pair[0].record_a.record_type == "website"


# ---- decoys and common domains ------------------------------------------------------------------------------------------------
def test_one_character_decoys_never_match_s1(eng):
    for rid in ("HCONV-0028", "CMP-2026-S9-001"):
        assert not (partners(eng, rid, "synvijay758@ybl")), rid
    assert partners(eng, "HCONV-0028", "synvijay785@ybl") == {"CMP-2026-S9-001"}        # they match each other only
    assert not [x for x in links_for(eng, "HCONV-0029") if "S1" in x.record_a.record_id + x.record_b.record_id]


def test_hyphen_vs_no_hyphen_websites_stay_apart(eng):
    for x in eng.links.all():
        assert {x.record_a.record_id, x.record_b.record_id} != {"CMP-2026-S9-002", "CMP-2026-S9-003"}


def test_common_domain_returns_nothing(eng):
    assert not links_for(eng, "CMP-2026-S7-001")
    r = eng.search_value("amazon.in")
    assert r["records"] == [] and r["ignored_reason"] == "common_domain"
    assert eng.search_value("https://www.amazon.in/dp/X")["ignored_reason"] == "common_domain"
    assert eng.search_value("bit.ly/abc")["records"] == []


# ---- an AI persona's decoy value never creates a link --------------------------------------------------------------------------
def test_persona_value_never_links(tmp_path):
    e = make_engine(tmp_path)
    persona = make_conversation("HX-0001", "telegram", "@syn_probe_one", "en", [
        ("suspect", "hello, pay the fee"), ("ai_persona", "ok my upi is synvijay758@ybl and my number is +91 90000 53183, ok?"),
        ("suspect", "send now")], "honeypot", "test")
    e.index_conversation(run_extraction(persona), persona)
    assert not [x for x in e.run_past(conversation_id="HX-0001")]
    # and a later suspect message with the same value links to the suspect side only
    other = make_conversation("HX-0002", "telegram", "@syn_probe_two", "en", [("suspect", "use synvijay758@ybl")], "honeypot", "test")
    e.index_conversation(run_extraction(other), other)
    got = e.run_past(conversation_id="HX-0002")
    assert got and all("HX-0001" not in (x.record_a.record_id, x.record_b.record_id) for x in got)


def test_victim_and_officer_values_are_not_indexed(tmp_path):
    e = make_engine(tmp_path, convs=False, complaints=False)
    c = make_conversation("HX-0003", "whatsapp", "+91 90000 99991", "en", [
        ("suspect", "pay now"), ("victim", "my phone is +91 90000 12121 and upi synvictim@ybl"),
        ("officer", "note: ref synofficer@ybl")], "honeypot", "test")
    e.index_conversation(run_extraction(c), c)
    kinds = {(x.kind, x.normalized) for x in __import__("correlation.index", fromlist=["x"]).load_entries(e.store)}
    assert ("upi", "synvictim@ybl") not in kinds and ("upi", "synofficer@ybl") not in kinds
    assert ("phone", "+919000012121") not in kinds


# ---- strengths ------------------------------------------------------------------------------------------------------------------
def test_handles_are_strong_only_on_the_same_platform(tmp_path):
    e = make_engine(tmp_path, convs=False, complaints=False)
    for cid, plat, acct, text in [("HY-1", "telegram", "@syn_a1", "write to @syn_shared_h"), ("HY-2", "telegram", "@syn_a2", "ping @syn_shared_h"),
                                  ("HY-3", "instagram", "@syn_a3", "dm @syn_shared_h")]:
        c = make_conversation(cid, plat, acct, "en", [("suspect", text)], "t", "t")
        e.index_conversation(run_extraction(c), c)
    got = {frozenset([x.record_a.record_id, x.record_b.record_id]): x.strength for x in e.run_past() if x.shared_value == "@syn_shared_h"}
    assert got[frozenset(["HY-1", "HY-2"])] == "strong"
    assert got[frozenset(["HY-1", "HY-3"])] == "possible" and got[frozenset(["HY-2", "HY-3"])] == "possible"


def test_bank_accounts_with_different_ifsc_do_not_match(tmp_path):
    e = make_engine(tmp_path, convs=False, complaints=False)
    for cid, ifsc in [("HZ-1", "SYNR0000111"), ("HZ-2", "SYNR0000222")]:
        c = make_conversation(cid, "whatsapp", f"+91 90000 5{cid[-1]}0000", "en",
                              [("suspect", f"pay to account 9000 1111 2222 IFSC {ifsc}")], "t", "t")
        e.index_conversation(run_extraction(c), c)
    assert not [x for x in e.run_past() if x.match_type == "same_detail" and x.shared_value.startswith("9000")]


def test_same_file_hash_is_strong(tmp_path):
    e = make_engine(tmp_path, convs=False, complaints=False)
    h = "a" * 64
    for cid in ("HF-1", "HF-2"):
        c = make_conversation(cid, "telegram", f"@syn_f_{cid[-1]}", "en", [("suspect", "see qr")], "t", "t")
        c["messages"][0]["attachments"] = [{"name": f"qr_{cid}.png", "sha256": h}]
        e.index_conversation(run_extraction(c), c)
    got = [x for x in e.run_past() if x.match_type == "same_file"]
    assert len(got) == 1 and got[0].strength == "strong" and {i.sha256 for i in got[0].evidence} == {h}


def test_same_payment_on_two_websites_is_possible(tmp_path):
    e = make_engine(tmp_path, convs=False, complaints=False)
    for cid, host in [("HW-1", "syn-shopa.example"), ("HW-2", "syn-shopb.example")]:
        c = make_conversation(cid, "telegram", f"@syn_w_{cid[-1]}", "en",
                              [("suspect", f"order at https://{host}/buy and pay to synpay.shared@ybl")], "t", "t")
        e.index_conversation(run_extraction(c), c)
    web = e.run_web()
    got = [x for x in web if x.match_type == "same_payment_on_two_sites"]
    assert len(got) == 1 and got[0].strength == "possible" and "not proof" in got[0].note


def test_claims_are_context_on_a_link_and_never_a_link_alone(tmp_path):
    e = make_engine(tmp_path, convs=False, complaints=False)
    from contracts.extraction import Claim
    for cid, upi in [("HC-1", "synclaim.one@ybl"), ("HC-2", "synclaim.one@ybl"), ("HC-3", "synclaim.three@ybl")]:
        c = make_conversation(cid, "telegram", f"@syn_c_{cid[-1]}", "en", [("suspect", f"pay {upi}")], "t", "t")
        r = run_extraction(c)
        r = r.model_copy(update={"claims": [Claim(kind="name", value="Rahul Verma", message_id=f"{cid}-M001", index=1, evidence="pay")]})
        e.index_conversation(r, c)
    got = e.run_past()
    assert len(got) == 1                                         # HC-3 shares only the claimed name: no link
    assert got[0].strength == "strong" and any("Rahul Verma" in c and "they claim" in c for c in got[0].context)


# ---- scam pattern: off until calibrated, then possible and never strong -------------------------------------------------------------
def _pattern_engine(tmp_path, threshold):
    store = JsonlStore(tmp_path / "pstore")
    e = CorrelationEngine(store, COMMON, embedder=FakeEmbedder(), clock=lambda: NOW,
                          pattern_config={"enabled": True, "threshold": threshold, "require_same_fraud_type": True})
    return e


def _index_pair(e, ids, fraud):
    for cid, ft in zip(ids, fraud):
        conv = load_conversation(ROOT / "data" / "synthetic" / "conversations" / f"{cid}.json")
        r = run_extraction(conv).model_copy(update={"fraud_type": FraudType(value=ft, confidence=0.9)})
        e.index_conversation(r, conv)


def test_pattern_rule_is_off_by_default(tmp_path):
    e = make_engine(tmp_path, convs=False, complaints=False)
    assert e.pattern_enabled is False
    for cid in ("HCONV-0026", "HCONV-0027"):
        conv = load_conversation(ROOT / "data" / "synthetic" / "conversations" / f"{cid}.json")
        e.index_conversation(run_extraction(conv), conv)
    assert e.store.read_all("corr_patterns") == []                 # no vector was ever computed
    assert not [x for x in e.run_past() if x.match_type == "same_scam_pattern"]


def test_enabling_the_pattern_rule_without_a_threshold_is_an_error(tmp_path):
    with pytest.raises(NotCalibratedError):
        CorrelationEngine(JsonlStore(tmp_path / "s"), COMMON, embedder=FakeEmbedder(), pattern_config={"enabled": True, "threshold": None})


def test_same_script_on_two_platforms_is_possible_never_strong(tmp_path):
    from correlation.embedder import cosine
    emb = FakeEmbedder()
    texts = {}
    for cid in ("HCONV-0026", "HCONV-0027", "HCONV-0029"):
        conv = load_conversation(ROOT / "data" / "synthetic" / "conversations" / f"{cid}.json")
        texts[cid] = "\n".join(m["text"] for m in conv["messages"] if m["role"] == "suspect")
    v = {k: emb.embed([t])[0] for k, t in texts.items()}
    same, other = cosine(v["HCONV-0026"], v["HCONV-0027"]), cosine(v["HCONV-0026"], v["HCONV-0029"])
    assert same > other + 0.2                                      # the fake embedder separates them (test setup only)
    e = _pattern_engine(tmp_path, threshold=(same + other) / 2)    # a TEST threshold; never a calibrated one
    _index_pair(e, ["HCONV-0026", "HCONV-0027", "HCONV-0029"], ["fake_job"] * 3)
    pat = [x for x in e.run_past() if x.match_type == "same_scam_pattern"]
    assert len(pat) == 1 and {pat[0].record_a.record_id, pat[0].record_b.record_id} == {"HCONV-0026", "HCONV-0027"}
    assert pat[0].strength == "possible" and "not proof" in pat[0].why
    assert not any(x.strength == "strong" for x in e.links.all() if x.match_type == "same_scam_pattern")


def test_pattern_needs_the_same_fraud_type(tmp_path):
    e = _pattern_engine(tmp_path, threshold=0.0)
    _index_pair(e, ["HCONV-0026", "HCONV-0027"], ["fake_job", "trading_investment"])
    assert not [x for x in e.run_past() if x.match_type == "same_scam_pattern"]
    e2 = _pattern_engine(tmp_path / "x", threshold=0.0)
    _index_pair(e2, ["HCONV-0026", "HCONV-0027"], [None, None])
    assert not [x for x in e2.run_past() if x.match_type == "same_scam_pattern"]


# ---- live runs ----------------------------------------------------------------------------------------------------------------------
def test_live_message_matches_just_the_new_identifier(tmp_path):
    e = make_engine(tmp_path, convs=False)
    meta = {"conversation_id": "LIVE-1", "platform": "telegram", "case_id": "CASE-2026-000777", "synthetic": True}
    msg = {"message_id": "LIVE-1-M001", "index": 1, "role": "suspect", "text": "pay fee to SynVijay758 @ ybl today"}
    got = e.on_new_message(meta, msg)
    assert len(got) == 4 and {x.kind for x in got} == {"live"}
    assert all(x.status == "suggested" for x in got)
    assert e.on_new_message(meta, msg) == []                       # the same message again adds nothing new
    persona_meta = {**meta, "conversation_id": "LIVE-2"}
    assert e.on_new_message(persona_meta, {**msg, "message_id": "LIVE-2-M001", "role": "ai_persona"}) == []
    assert e.on_new_message(persona_meta, {**msg, "message_id": "LIVE-2-M002", "role": "victim"}) == []
    assert e.on_new_message(meta, {**msg, "message_id": "LIVE-1-M003", "text": "hello there"}) == []


def test_live_complaint_matches_chats(tmp_path):
    e = make_engine(tmp_path, complaints=False)
    c = {"complaint_id": "CMP-LIVE-1", "district": "Madurai", "complaint_date": "2026-12-22", "fraud_category": "task_part_time_job",
         "amount_inr": 5000, "reported_identifiers": [{"type": "upi", "value": "synvijay758@ybl"}],
         "victim_name": "Synthetic Victim Zed", "victim_phone": "+91 90000 99777", "background": "SYNTHETIC story", "synthetic": True}
    got = e.on_new_complaint(c)
    assert len(got) == 1 and got[0].record_a.record_id in ("CMP-LIVE-1", "HCONV-0016")
    blob = got[0].model_dump_json()
    for secret in ("Synthetic Victim Zed", "99777", "SYNTHETIC story"):
        assert secret not in blob
    assert "district" not in json.dumps({}) and got[0].kind == "live"


def test_past_run_for_one_conversation_and_search_by_value(eng):
    got = eng.run_past(conversation_id="HCONV-0016")
    assert len(got) == 4 and all("HCONV-0016" in (x.record_a.record_id, x.record_b.record_id) for x in got)
    r = eng.search_value("SynVijay758 @ ybl")
    ids = {x["record_id"] for x in r["records"]}
    assert ids == {"HCONV-0016", "CMP-2026-S1-001", "CMP-2026-S1-002", "CMP-2026-S1-003", "CMP-2026-S1-004"}
    assert eng.search_value("synvijay999@ybl")["records"] == []


def test_a_case_run_skips_pairs_inside_the_same_case(tmp_path):
    e = make_engine(tmp_path, convs=False)
    for cid, case in [("HK-1", "CASE-2026-000900"), ("HK-2", "CASE-2026-000900"), ("HK-3", "CASE-2026-000901")]:
        c = make_conversation(cid, "telegram", f"@syn_k_{cid[-1]}", "en", [("suspect", "pay synkase.pay@ybl")], "t", "t")
        c["case_id"] = case
        e.index_conversation(run_extraction(c), c)
    got = e.run_past(case_id="CASE-2026-000900")
    assert all(not ({x.record_a.record_id, x.record_b.record_id} == {"HK-1", "HK-2"}) for x in got)
    assert {x.record_a.record_id for x in got} | {x.record_b.record_id for x in got} >= {"HK-3"}


# ---- status flow, approval and the audit trail -----------------------------------------------------------------------------------------
def _one_link(tmp_path, **kw):
    e = make_engine(tmp_path, **kw)
    e.run_past(conversation_id="HCONV-0016")
    return e, e.links.all()[0]


def test_status_flow_end_to_end(tmp_path):
    e, ln = _one_link(tmp_path)
    L = e.links
    with pytest.raises(LinkError):                                       # cannot skip the officer
        L.send_for_approval([ln.link_id], OFF["investigator"])
    with pytest.raises(LinkError):
        L.decide(ln.link_id, OFF["investigator"], "not_correct", "")      # a reason is required
    c = L.decide(ln.link_id, OFF["investigator"], "correct", "Checked the chat and the complaint.")
    assert c.status == "officer_correct" and c.decided_by == "OFF-investigator" and c.version == 2
    s = L.send_for_approval([ln.link_id], OFF["investigator"])[0]
    assert s.status == "sent_for_approval"
    with pytest.raises(LinkError) as ex:
        L.approval(ln.link_id, OFF["investigator2"], "approve")            # only a supervisor
    assert ex.value.status == 403
    a = L.approval(ln.link_id, OFF["supervisor"], "approve", "ok")
    assert a.status == "approved" and a.approved_by == "OFF-supervisor"
    assert [r["version"] for r in L.history(ln.link_id)] == [1, 2, 3, 4]    # nothing was overwritten
    acts = [r["action"] for r in e.store.read_all("audit") if r["target_id"] == ln.link_id]
    assert acts == ["link.suggest", "link.officer_correct", "link.send_for_approval", "link.approved"]


def test_send_back_needs_a_reason_and_not_correct_is_recorded(tmp_path):
    e, ln = _one_link(tmp_path)
    nc = e.links.decide(ln.link_id, OFF["investigator"], "not_correct", "Different people use this payment app.")
    assert nc.status == "officer_not_correct" and nc.reason
    e.links.decide(ln.link_id, OFF["investigator"], "correct")
    e.links.send_for_approval([ln.link_id], OFF["investigator"])
    with pytest.raises(LinkError):
        e.links.approval(ln.link_id, OFF["supervisor"], "send_back", "")
    sb = e.links.approval(ln.link_id, OFF["supervisor"], "send_back", "Need the bank statement.")
    assert sb.status == "sent_back" and sb.approval_remarks


def test_self_approval_is_blocked_by_default_and_flagged_when_allowed(tmp_path):
    e, ln = _one_link(tmp_path)
    sup = OFF["supervisor"]
    e.links.decide(ln.link_id, sup, "correct")
    e.links.send_for_approval([ln.link_id], sup)
    with pytest.raises(LinkError) as ex:
        e.links.approval(ln.link_id, sup, "approve")
    assert ex.value.status == 403
    e2, ln2 = _one_link(tmp_path / "two", allow_self_approval=True)
    e2.links.decide(ln2.link_id, sup, "correct")
    e2.links.send_for_approval([ln2.link_id], sup)
    assert e2.links.approval(ln2.link_id, sup, "approve").status == "approved"
    flags = [r["flagged"] for r in e2.store.read_all("audit") if r["action"] == "link.approved"]
    assert flags == ["self_approval"]


def test_an_existing_link_keeps_its_status_when_the_run_is_repeated(tmp_path):
    e, ln = _one_link(tmp_path)
    e.links.decide(ln.link_id, OFF["investigator"], "correct")
    again = e.run_past(conversation_id="HCONV-0016")
    assert {x.link_id: x.status for x in again}[ln.link_id] == "officer_correct"
    assert len(e.links.history(ln.link_id)) == 2


def test_report_bundle_has_only_approved_links_with_hashes(tmp_path):
    e = make_engine(tmp_path)
    for cid in ("HCONV-0016", "HCONV-0017"):
        conv = load_conversation(ROOT / "data" / "synthetic" / "conversations" / f"{cid}.json")
        conv["case_id"] = "CASE-2026-000142"
    e.run_past(conversation_id="HCONV-0016")
    e.run_past(conversation_id="HCONV-0017")
    links = e.links.all()
    approved = links[0]
    e.links.decide(approved.link_id, OFF["investigator"], "correct")
    e.links.send_for_approval([approved.link_id], OFF["investigator"])
    e.links.approval(approved.link_id, OFF["supervisor"], "approve", "ok")
    rid = approved.record_a.record_id if approved.record_a.record_id.startswith("HCONV") else approved.record_b.record_id
    bundle = e.links.build_report_evidence(rid)
    assert [r.link.link_id for r in bundle.links] == [approved.link_id]
    assert all(ev.item for r in bundle.links for ev in r.evidence)
    assert any(ev.sha256 and re.fullmatch(r"[0-9a-f]{64}", ev.sha256) for ev in bundle.links[0].evidence)
    assert bundle.links[0].link.status == "approved"
    assert e.links.build_report_evidence("CASE-NONE").links == []


# ---- wording and privacy --------------------------------------------------------------------------------------------------------------------
def test_wording_never_claims_one_individual(eng):
    for ln in eng.links.all():
        text = (ln.why + " " + ln.note + " " + " ".join(ln.context)).lower()
        for phrase in BANNED:
            assert phrase not in text
    for src in ("matching.py", "engine.py", "links.py", "index.py", "embedder.py"):
        body = (ROOT / "correlation" / src).read_text(encoding="utf-8").lower()
        for phrase in BANNED:
            assert phrase not in body, (src, phrase)
    assert not any(p in (ROOT / "contracts" / "correlation.py").read_text(encoding="utf-8").lower() for p in BANNED)


def test_complainant_data_never_appears_in_links_or_the_index(eng):
    secrets = []
    for ln in (ROOT / "data" / "synthetic" / "complaints.jsonl").read_text(encoding="utf-8").splitlines():
        c = json.loads(ln)
        secrets += [c["victim_name"], c["victim_phone"], c["background"]]
    blob = " ".join(json.dumps(r, ensure_ascii=False) for r in eng.store.read_all("links") + eng.store.read_all("corr_index")
                    + eng.store.read_all("audit"))
    for s in secrets:
        assert s not in blob, s
    # a victim's phone typed as a search returns nothing, and no link carries it
    assert eng.search_value("+91 90000 99004")["records"] == []


def test_every_link_is_a_suggestion_with_an_evidence_trail(eng):
    links = eng.links.all()
    assert links
    for ln in links:
        assert ln.status == "suggested" and ln.decided_by is None
        assert ln.evidence and ln.why.endswith(".")
        assert ln.record_a.record_id != ln.record_b.record_id
    # strengths are only what the rules allow
    assert all(x.strength in ("strong", "possible") for x in links)
    assert {x.match_type for x in links} <= {"same_detail", "same_website", "same_file", "same_payment_on_two_sites"}


# ---- more guards (found by mutation checks) ----------------------------------------------------------------------------------------------
def test_two_websites_showing_different_upi_ids_are_not_linked(tmp_path):
    e = make_engine(tmp_path, convs=False, complaints=False)
    for cid, host, upi in [("HW-1", "syn-shopa.example", "synpay.one@ybl"), ("HW-2", "syn-shopb.example", "synpay.two@ybl")]:
        c = make_conversation(cid, "telegram", f"@syn_w_{cid[-1]}", "en", [("suspect", f"order at https://{host}/buy and pay to {upi}")], "t", "t")
        e.index_conversation(run_extraction(c), c)
    assert e.run_web() == []


def test_different_claimed_names_add_no_context(tmp_path):
    from contracts.extraction import Claim
    e = make_engine(tmp_path, convs=False, complaints=False)
    for cid, name in [("HC-1", "Rahul Verma"), ("HC-2", "Amit Shah")]:
        c = make_conversation(cid, "telegram", f"@syn_c_{cid[-1]}", "en", [("suspect", "pay synclaim.one@ybl")], "t", "t")
        r = run_extraction(c).model_copy(update={"claims": [Claim(kind="name", value=name, message_id=f"{cid}-M001", index=1, evidence="pay")]})
        e.index_conversation(r, c)
    got = e.run_past()
    assert len(got) == 1 and got[0].context == []


def test_files_sent_by_the_victim_are_not_indexed(tmp_path):
    e = make_engine(tmp_path, convs=False, complaints=False)
    h = "b" * 64
    s = make_conversation("HF-1", "telegram", "@syn_f_1", "en", [("suspect", "see qr")], "t", "t")
    s["messages"][0]["attachments"] = [{"name": "qr.png", "sha256": h}]
    v = make_conversation("HF-2", "telegram", "@syn_f_2", "en", [("suspect", "hello"), ("victim", "my screenshot")], "t", "t")
    v["messages"][1]["attachments"] = [{"name": "shot.png", "sha256": h}]
    for c in (s, v):
        e.index_conversation(run_extraction(c), c)
    assert not [x for x in e.run_past() if x.match_type == "same_file"]


def test_pattern_vectors_are_not_computed_while_the_rule_is_off(tmp_path):
    store = JsonlStore(tmp_path / "s")
    calls = []

    class Spy(FakeEmbedder):
        def embed(self, texts):
            calls.append(texts)
            return super().embed(texts)

    e = CorrelationEngine(store, COMMON, embedder=Spy(), clock=lambda: NOW, pattern_config={"enabled": False, "threshold": 0.5})
    conv = load_conversation(ROOT / "data" / "synthetic" / "conversations" / "HCONV-0026.json")
    e.index_conversation(run_extraction(conv), conv)
    assert calls == [] and store.read_all("corr_patterns") == []


def test_complaint_sensitive_fields_are_stripped_before_indexing(tmp_path, monkeypatch):
    from correlation import index as idx
    seen = {}
    real = idx.entries_from_complaint
    monkeypatch.setattr(idx, "entries_from_complaint", lambda c: seen.update(c) or real(c))
    e = make_engine(tmp_path, convs=False, complaints=False)
    e.index_complaint({"complaint_id": "CMP-Z", "district": "Salem", "reported_identifiers": [], "victim_name": "V", "victim_phone": "+91 90000 99000",
                       "background": "story", "synthetic": True})
    assert seen and not ({"victim_name", "victim_phone", "background"} & set(seen))


def test_case_leads_are_indexed_and_removed_or_invalid_ones_are_not(tmp_path):
    e = make_engine(tmp_path, convs=False, complaints=False)
    base = {"case_id": "CASE-2026-000500", "platform": "telegram", "version": 1, "removed": False, "validation": "valid",
            "synthetic": True, "identifier_type": "upi"}
    e.store.append("leads", {**base, "lead_id": "LD-1", "value": "synlead.live@ybl"})
    e.store.append("leads", {**base, "lead_id": "LD-2", "value": "synlead.gone@ybl"})
    e.store.append("leads", {**base, "lead_id": "LD-2", "value": "synlead.gone@ybl", "version": 2, "removed": True})
    e.store.append("leads", {**base, "lead_id": "LD-3", "value": "not a upi", "validation": "invalid"})
    e.index_case_leads()
    for cid, upi in [("HL-1", "synlead.live@ybl"), ("HL-2", "synlead.gone@ybl"), ("HL-3", "not a upi")]:
        c = make_conversation(cid, "telegram", f"@syn_l_{cid[-1]}", "en", [("suspect", f"pay {upi}")], "t", "t")
        e.index_conversation(run_extraction(c), c)
    got = e.run_past()
    assert [(x.record_a.record_type, x.record_b.record_type) for x in got if x.shared_value == "synlead.live@ybl"] in (
        [("case", "conversation")], [("conversation", "case")])
    assert not [x for x in got if x.shared_value in ("synlead.gone@ybl", "not a upi")]
