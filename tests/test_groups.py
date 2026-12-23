"""Link groups (Step 4): one group per shared value, officer + Inspector flow on the group, per-member "not related",
snapshots and the widened "same payment on two sites" rule."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from chatfmt import make_conversation  # noqa: E402
from correlation.groups import group_id  # noqa: E402
from correlation.links import LinkError  # noqa: E402
from extraction.pipeline import run_extraction  # noqa: E402
from test_correlation import BANNED, OFF, make_engine  # noqa: E402

S1 = "synvijay758@ybl"


@pytest.fixture()
def e(tmp_path):
    eng = make_engine(tmp_path)
    eng.run_past()
    eng.run_web()
    return eng


def g_of(eng, value=S1, mt="same_detail"):
    return eng.groups.get(group_id(mt, value))


def test_one_group_per_shared_value_with_all_members(e):
    g = g_of(e)
    assert g.status == "suggested" and g.strength == "strong" and g.value_kind == "upi"
    ids = sorted(m.record.record_id for m in g.members)
    assert len([i for i in ids if i.startswith("CMP-2026-S1")]) == 4 and "HCONV-0016" in ids and len(ids) == 5
    assert "4 complaints from 4 districts" in g.why and "1 Telegram chat" in g.why and "3.2 lakh" in g.why
    assert len(g.pair_link_ids) == 10                       # pairwise links stay behind it (5 records -> 10 pairs)
    assert sum(1 for x in e.groups.all() if x.shared_value == S1) == 1


def test_decoy_values_never_join_the_s1_group(e):
    g = g_of(e)
    assert not any("-S9-" in m.record.record_id for m in g.members)
    assert all("synvijay785" not in x.shared_value for x in e.groups.all() if x.shared_value == S1)
    assert all(x.shared_value != "synvijay785@ybl" or not any(m.record.record_id == "HCONV-0016" for m in x.members)
               for x in e.groups.all())


def test_list_groups_by_kind_and_search(e):
    assert all("past" in g.kinds for g in e.list_groups("past"))
    assert all("web" in g.kinds for g in e.list_groups("web")) and e.list_groups("web")
    hit = e.list_groups(q=S1)
    assert [g.shared_value for g in hit] == [S1]
    assert [g.shared_value for g in e.list_groups(q="synvijay758 @ ybl")] == [S1]      # typed with spaces
    assert e.list_groups(q="amazon.in") == [] and e.list_groups(q="") != []
    by_id = e.list_groups(q="HCONV-0016")
    assert by_id and all(any(m.record.record_id == "HCONV-0016" for m in g.members) for g in by_id)


def test_status_flow_on_the_group_and_propagates_to_pairs(e):
    gid = group_id("same_detail", S1)
    e.groups.decide(gid, OFF["investigator"], "correct")
    assert e.groups.get(gid).status == "officer_correct"
    assert {e.links.get(i).status for i in e.groups.get(gid).pair_link_ids} == {"officer_correct"}
    with pytest.raises(LinkError) as x:
        e.groups.approval(gid, OFF["supervisor"], "approve")           # not sent yet
    assert x.value.status == 409
    e.groups.send_for_approval([gid], OFF["investigator"])
    with pytest.raises(LinkError) as x:
        e.groups.approval(gid, OFF["investigator"], "approve")
    assert x.value.status == 403
    g = e.groups.approval(gid, OFF["supervisor"], "approve", "checked the evidence")
    assert g.status == "approved" and g.approved_by == "OFF-supervisor" and all(m.approved for m in g.members)
    assert {e.links.get(i).status for i in g.pair_link_ids} == {"approved"}
    acts = [r["action"] for r in e.store.read_all("audit") if r["target_id"] == gid]
    assert acts[0] == "group.create" and {"group.officer_correct", "group.send_for_approval", "group.approved"} <= set(acts)
    assert any(r["action"] == "link.approved" and r["detail"].get("via_group") == gid for r in e.store.read_all("audit"))


def test_decision_rules_need_reasons_and_roles(e):
    gid = group_id("same_detail", S1)
    with pytest.raises(LinkError) as x:
        e.groups.decide(gid, OFF["investigator"], "not_correct", "  ")
    assert x.value.status == 422
    with pytest.raises(LinkError) as x:
        e.groups.decide(gid, OFF["investigator"], "maybe")
    assert x.value.status == 422
    from contracts.models import Officer
    adm = Officer(officer_id="A", name="a", rank="x", police_station="t", district="d", role="admin")
    with pytest.raises(LinkError) as x:
        e.groups.decide(gid, adm, "correct")
    assert x.value.status == 403
    e.groups.decide(gid, OFF["investigator"], "not_correct", "Different payment app users.")
    assert e.groups.get(gid).status == "officer_not_correct" and e.groups.get(gid).reason
    e.groups.decide(gid, OFF["investigator"], "correct")                # may change their mind
    assert e.groups.get(gid).status == "officer_correct"


def test_mark_one_member_not_related_with_a_reason(e):
    gid = group_id("same_detail", S1)
    with pytest.raises(LinkError) as x:
        e.groups.mark_not_related(gid, OFF["investigator"], "CMP-2026-S1-004", "")
    assert x.value.status == 422
    with pytest.raises(LinkError) as x:
        e.groups.mark_not_related(gid, OFF["investigator"], "NOPE", "r")
    assert x.value.status == 404
    g = e.groups.mark_not_related(gid, OFF["investigator"], "CMP-2026-S1-004", "Typed by a different victim; the UPI is a common one.")
    m = next(m for m in g.members if m.record.record_id == "CMP-2026-S1-004")
    assert not m.related and m.not_related_reason and m.marked_by == "OFF-investigator"
    assert g.status == "suggested" and len([m for m in g.members if m.related]) == 4
    e.groups.decide(gid, OFF["investigator"], "correct")
    e.groups.send_for_approval([gid], OFF["investigator"])
    g = e.groups.approval(gid, OFF["supervisor"], "approve")
    assert not next(m for m in g.members if m.record.record_id == "CMP-2026-S1-004").approved
    # the pairs that touch the excluded complaint are recorded as not correct, the rest as approved
    st = {e.links.get(i).status for i in g.pair_link_ids}
    assert st == {"approved", "officer_not_correct"}
    assert any(r["action"] == "group.member_not_related" for r in e.store.read_all("audit"))


def test_decide_can_mark_members_and_a_group_needs_two_related_records(e):
    gid = group_id("same_detail", S1)
    ids = [m.record.record_id for m in g_of(e).members]
    with pytest.raises(LinkError) as x:
        e.groups.decide(gid, OFF["investigator"], "correct", not_related=[{"record_id": i, "reason": "no"} for i in ids[:4]])
    assert x.value.status == 422
    e2 = e.groups.get(gid)
    assert e2.status == "suggested"                                    # the refused decision did not change the status


def test_marking_leaves_fewer_than_two_makes_the_group_not_correct(e):
    gid = group_id("same_detail", S1)
    for rid in [m.record.record_id for m in g_of(e).members][:4]:
        g = e.groups.mark_not_related(gid, OFF["investigator"], rid, "unrelated")
    assert g.status == "officer_not_correct" and "Fewer than two" in g.reason


def test_a_new_member_after_the_decision_needs_review_and_blocks_approval(e):
    gid = group_id("same_detail", S1)
    e.groups.decide(gid, OFF["investigator"], "correct")
    e.groups.send_for_approval([gid], OFF["investigator"])
    n = len(g_of(e).members)
    c = make_conversation("HNEW-1", "whatsapp", "+91 90000 99999", "en", [("suspect", f"pay to {S1} now")], "t", "t")
    e.index_conversation(run_extraction(c), c)
    e.run_past(conversation_id="HNEW-1")
    g = g_of(e)
    assert len(g.members) == n + 1 and g.needs_review and g.status == "sent_for_approval"
    with pytest.raises(LinkError) as x:
        e.groups.approval(gid, OFF["supervisor"], "approve")
    assert x.value.status == 409
    e.groups.approval(gid, OFF["supervisor"], "send_back", "A new chat joined; please re-check.")
    g = e.groups.decide(gid, OFF["investigator"], "correct")
    assert not g.needs_review
    e.groups.send_for_approval([gid], OFF["investigator"])
    assert next(m for m in e.groups.approval(gid, OFF["supervisor"], "approve").members if m.record.record_id == "HNEW-1").approved


def test_a_member_added_after_approval_is_not_in_the_report(e):
    gid = group_id("same_detail", S1)
    e.groups.decide(gid, OFF["investigator"], "correct")
    e.groups.send_for_approval([gid], OFF["investigator"])
    e.groups.approval(gid, OFF["supervisor"], "approve")
    c = make_conversation("HNEW-2", "whatsapp", "+91 90000 99998", "en", [("suspect", f"pay to {S1} now")], "t", "t")
    e.index_conversation(run_extraction(c), c)
    e.run_past(conversation_id="HNEW-2")
    g = g_of(e)
    assert g.status == "approved" and g.needs_review
    rep = e.groups.build_report_evidence("HCONV-0016")
    items = {ev.item for r in rep.groups for ev in r.evidence}
    assert rep.groups and "HNEW-2-M001" not in items and all(re.fullmatch(r"[0-9a-f]{64}", ev.sha256) for r in rep.groups for ev in r.evidence if ev.sha256)


def test_report_has_only_approved_groups_and_only_for_the_case(e):
    assert e.groups.build_report_evidence("HCONV-0016").groups == []
    gid = group_id("same_detail", S1)
    e.groups.decide(gid, OFF["investigator"], "correct")
    assert e.groups.build_report_evidence("HCONV-0016").groups == []     # decided but not approved
    e.groups.send_for_approval([gid], OFF["investigator"])
    assert e.groups.build_report_evidence("HCONV-0016").groups == []
    e.groups.approval(gid, OFF["supervisor"], "approve")
    rep = e.groups.build_report_evidence("HCONV-0016")
    assert [r.group.group_id for r in rep.groups] == [gid] and len(rep.groups[0].evidence) >= 5
    assert e.groups.build_report_evidence("CASE-NONE").groups == []
    assert e.groups.build_report_evidence("CMP-2026-S1-001").groups                 # a complaint's own record counts too


def test_self_approval_blocked_unless_allowed(tmp_path):
    for allow in (False, True):
        eng = make_engine(tmp_path / str(allow), allow_self_approval=allow)
        eng.run_past()
        gid = group_id("same_detail", S1)
        eng.groups.decide(gid, OFF["supervisor"], "correct")
        eng.groups.send_for_approval([gid], OFF["supervisor"])
        if allow:
            eng.groups.approval(gid, OFF["supervisor"], "approve")
            assert any(r["flagged"] == "self_approval" for r in eng.store.read_all("audit") if r["target_id"] == gid)
        else:
            with pytest.raises(LinkError) as x:
                eng.groups.approval(gid, OFF["supervisor"], "approve")
            assert x.value.status == 403
            eng.groups.approval(gid, OFF["supervisor2"], "approve")


def test_syncing_again_changes_nothing(e):
    n = len(e.store.read_all("link_groups"))
    assert e.groups.sync() == [] and len(e.store.read_all("link_groups")) == n


def test_wording_in_group_text(e):
    for g in e.groups.all():
        text = (g.why + " " + g.note + " " + " ".join(g.context) + " " + g.reason).lower()
        assert not any(b in text for b in BANNED)


def test_no_complainant_data_in_groups(e):
    blob = " ".join(r for r in (str(x) for x in e.store.read_all("link_groups"))).lower()
    for w in ("victim_name", "victim_phone", "background"):
        assert w not in blob


# ---- widened "same payment on two sites" + snapshots ---------------------------------------------------------------
def _chat(e, cid, text, role="suspect"):
    c = make_conversation(cid, "telegram", f"@syn_{cid[-1].lower()}", "en", [(role, text)], "t", "t")
    e.index_conversation(run_extraction(c), c)


def test_two_sites_with_one_upi_in_different_messages_of_a_chat_are_possible(tmp_path):
    eng = make_engine(tmp_path, convs=False, complaints=False)
    c = make_conversation("HP-1", "telegram", "@syn_p1", "en", [("suspect", "visit https://syn-shopa.example"),
                                                                   ("suspect", "also https://syn-shopb.example"),
                                                                   ("suspect", "pay to synpay.shared@ybl")], "t", "t")
    eng.index_conversation(run_extraction(c), c)
    web = [x for x in eng.run_web() if x.match_type == "same_payment_on_two_sites"]
    assert len(web) == 1 and web[0].strength == "possible" and web[0].value_kind == "upi"
    g = eng.list_groups("web")[0]
    assert g.strength == "possible" and "synpay.shared@ybl" in g.shared_value


def test_two_sites_linked_to_one_bank_account_in_different_records(tmp_path):
    eng = make_engine(tmp_path, convs=False, complaints=False)
    for cid, host in (("HB-1", "syn-shopa.example"), ("HB-2", "syn-shopb.example")):
        _chat(eng, cid, f"order at https://{host}/x and pay account 900000771122 IFSC SYNR0000771")
    got = [x for x in eng.run_web() if x.match_type == "same_payment_on_two_sites"]
    assert len(got) == 1 and got[0].value_kind == "bank_account" and got[0].shared_value == "900000771122"


def test_page_snapshots_are_records_too(tmp_path):
    eng = make_engine(tmp_path, convs=False, complaints=False)
    _chat(eng, "HS-1", "pay at https://syn-shopa.example/buy to synpay.snap@ybl")
    sha = "c" * 64
    new = eng.index_snapshot({"snapshot_id": "SNAP-1", "url": "https://syn-shopb.example/checkout", "sha256": sha,
                              "identifiers": [{"type": "upi", "value": "synpay.snap@ybl"}], "synthetic": True})
    assert {e.kind for e in new} == {"domain", "upi"} and all(e.source_type == "snapshot" and e.sha256 == sha for e in new)
    got = [x for x in eng.run_web() if x.match_type == "same_payment_on_two_sites"]
    assert len(got) == 1 and {got[0].record_a.record_id, got[0].record_b.record_id} == {"syn-shopa.example", "syn-shopb.example"}
    assert any(i.sha256 == sha for i in got[0].evidence)
    eng.run_past()                                                  # the snapshot also links to the chat on the shared UPI
    g = next(x for x in eng.groups.all() if x.shared_value == "synpay.snap@ybl" and x.match_type == "same_detail")
    assert {m.record.record_type for m in g.members} == {"conversation", "snapshot"} and "page snapshot" in g.why


def test_one_site_and_two_different_upis_stay_unlinked_and_common_sites_never_link(tmp_path):
    eng = make_engine(tmp_path, convs=False, complaints=False)
    _chat(eng, "HQ-1", "see https://amazon.in/x and https://syn-shopa.example pay synpay.q1@ybl")
    _chat(eng, "HQ-2", "see https://amazon.in/y and https://syn-shopb.example pay synpay.q2@ybl")
    assert eng.run_web() == []
