import json
import re

from tests.conftest import INV, h, new_case, new_lead


def check_for(api, platform, id_type, value, **case_over):
    cid = new_case(api, **case_over)
    out = new_lead(api, cid, platform, id_type, value)
    res = out["intake_check"]["results"][0]
    return cid, out, res


def by_type(res):
    comps = [m for m in res["matches"] if m["source_type"] == "complaint"]
    chats = [m for m in res["matches"] if m["source_type"] == "chat"]
    return comps, chats


def test_s1_upi_returns_4_complaints_and_1_chat(api):
    cid, out, res = check_for(api, "telegram", "upi", "synvijay758@ybl")
    comps, chats = by_type(res)
    assert len(comps) == 4 and len(chats) == 1
    assert {m["district"] for m in comps} == {"Coimbatore", "Madurai", "Salem", "Vellore"}
    assert sum(m["amount_inr"] for m in comps) == 320000
    assert all(m["tier"] == "exact" and m["synthetic"] is True for m in res["matches"])
    assert chats[0]["platform"] == "telegram" and chats[0]["case_id"] == "CASE-2026-000142"
    assert chats[0]["evidence"] == ["CONV-S1-TG-001-M007"] or "CONV-S1-TG-001-M007" in chats[0]["evidence"]
    assert res["summary"] == ("Shares identifier with 4 complaints (Coimbatore, Madurai, Salem, Vellore; \u20b93.2 lakh reported lost) "
                              "and 1 Telegram chat.")


def test_s1_matches_written_differently_still_match(api):
    for raw in ("SynVijay758@YBL", "synvijay758 @ ybl"):
        _, _, res = check_for(api, "telegram", "upi", raw)
        assert len(by_type(res)[0]) == 4, raw


def test_s9_decoys_return_nothing(api):
    for id_type, value in [("upi", "synvijay785@ybl"), ("phone", "+91 90000 53138"), ("website_url", "syn-workzen.example"),
                           ("website_url", "synworkzen.example")]:
        _, _, res = check_for(api, "telegram", id_type, value)
        comps, chats = by_type(res)
        # each decoy only matches its OWN complaint (the one that reported it), never the S1 records
        assert not any(m["source_id"].startswith("CMP-2026-S1") for m in res["matches"]), (id_type, value)
        assert not chats, (id_type, value)
    def complaint_ids(res):
        return [m["source_id"] for m in res["matches"] if m["source_type"] == "complaint"]

    _, _, res = check_for(api, "telegram", "website_url", "syn-workzen.example")
    assert complaint_ids(res) == ["CMP-2026-S9-002"]                 # NOT the no-hyphen S9-003
    _, _, res = check_for(api, "telegram", "website_url", "synworkzen.example")
    assert complaint_ids(res) == ["CMP-2026-S9-003"]
    _, _, res = check_for(api, "telegram", "upi", "synvijay785@ybl")
    assert complaint_ids(res) == ["CMP-2026-S9-001"]


def test_one_swapped_digit_phone_does_not_match_s1_phone(api):
    _, _, res = check_for(api, "whatsapp", "phone", "+91 90000 53183")
    assert [m["source_id"] for m in res["matches"]] == ["CMP-2026-S1-004"]
    _, _, res = check_for(api, "whatsapp", "phone", "+91 90000 53138")
    assert "CMP-2026-S1-004" not in [m["source_id"] for m in res["matches"]]


def test_common_domain_returns_nothing(api):
    for value in ("amazon.in", "https://www.amazon.in/dp/anything", "bit.ly", "mail.google.com"):
        _, _, res = check_for(api, "ecommerce", "website_url", value)
        assert res["matches"] == [] and res["ignored_reason"] == "common_domain", value
        assert "Common website" in res["summary"]


def test_near_match_same_website_different_host(api):
    _, _, res = check_for(api, "ecommerce", "website_url", "syn-shopzone.example")
    tiers = {(m["source_id"], m["tier"]) for m in res["matches"]}
    assert ("CMP-2026-S5-001", "near") in tiers                 # pay.syn-shopzone.example
    assert ("CONV-S5-WEB-001", "exact") in tiers                # chat quoted the bare site
    assert "possible match" in res["summary"] and "same website name" in res["summary"]


def test_complainant_sensitive_values_never_appear(api):
    # a lead equal to a victim's phone must not match anything, and no victim data may be in any result
    _, out, res = check_for(api, "whatsapp", "phone", "+91 90000 99001")
    assert res["matches"] == []
    cid, out2, res2 = check_for(api, "telegram", "upi", "synvijay758@ybl")
    blob = json.dumps(out2) + json.dumps(api.get(f"/api/cases/{cid}/intake-check", headers=h(INV)).json())
    for secret in ("Synthetic Victim", "+91 90000 9900", "SYNTHETIC:", "SYNTHETIC DECOY", "victim_name", "victim_phone"):
        assert secret not in blob, secret
    log = json.dumps(api.get("/api/audit", headers=h(INV)).json())
    assert "Synthetic Victim" not in log


def test_invalid_leads_are_not_checked(api):
    _, _, res = check_for(api, "whatsapp", "phone", "12345")
    assert res["matches"] == [] and res["ignored_reason"] == "invalid_or_unchecked"


def test_leads_of_other_cases_are_matched(api):
    first = new_case(api)
    new_lead(api, first, "telegram", "username", "@syn_shared_handle")
    second = new_case(api)
    out = new_lead(api, second, "instagram", "username", "@Syn_Shared_Handle")
    res = out["intake_check"]["results"][0]
    assert [(m["source_type"], m["source_id"]) for m in res["matches"]] == [("case", first)]
    assert "other case" in res["summary"] and "platforms" in res["matches"][0]["note"]
    # ... but a case never matches itself
    again = api.post(f"/api/cases/{first}/check-leads", headers=h(INV)).json()
    assert [m["source_id"] for m in again["results"][0]["matches"]] == [second]


def test_accept_adds_related_ref_and_dismiss_needs_a_reason(api):
    cid, out, res = check_for(api, "telegram", "upi", "synvijay758@ybl")
    comps, chats = by_type(res)
    # accept one: related_refs gets it, with source intake_match
    r = api.post(f"/api/cases/{cid}/matches/{comps[0]['match_id']}/accept", headers=h(INV))
    assert r.status_code == 200
    refs = r.json()["related_refs"]
    assert refs[0]["source"] == "intake_match" and refs[0]["ref_id"] == comps[0]["source_id"] and refs[0]["ref_type"] == "complaint"
    assert api.post(f"/api/cases/{cid}/matches/{comps[0]['match_id']}/accept", headers=h(INV)).status_code == 409
    # dismiss needs a reason
    mid = comps[1]["match_id"]
    assert api.post(f"/api/cases/{cid}/matches/{mid}/dismiss", json={"reason": " "}, headers=h(INV)).status_code == 422
    assert api.post(f"/api/cases/{cid}/matches/{mid}/dismiss", json={"reason": "Different payment page"}, headers=h(INV)).status_code == 200
    # status is remembered by the next check; dismissed matches drop out of the summary count
    again = api.post(f"/api/cases/{cid}/check-leads", headers=h(INV)).json()["results"][0]
    st = {m["source_id"]: m["status"] for m in again["matches"]}
    assert st[comps[0]["source_id"]] == "accepted" and st[comps[1]["source_id"]] == "dismissed"
    assert "3 complaints" in again["summary"]
    # nothing was linked on its own: the other two stay "suggested", and related_refs holds only the accepted one
    assert sum(1 for s in st.values() if s == "suggested") == 3
    assert len(api.get(f"/api/cases/{cid}", headers=h(INV)).json()["related_refs"]) == 1
    actions = [a["action"] for a in api.get(f"/api/audit?case_id={cid}", headers=h(INV)).json()]
    assert "intake.match.accept" in actions and "intake.match.dismiss" in actions


def test_each_run_is_saved_with_time_and_officer(api):
    cid, out, res = check_for(api, "telegram", "upi", "synvijay758@ybl")
    api.post(f"/api/cases/{cid}/check-leads", headers=h(INV))
    runs = [r for r in api.svc.store.read_all("intake_checks") if r["case_id"] == cid]
    assert [r["trigger"] for r in runs] == ["lead_saved", "manual"]
    assert all(r["run_by"] == INV and r["run_at"] for r in runs)


def test_no_same_person_wording_anywhere(api):
    cid, out, res = check_for(api, "telegram", "upi", "synvijay758@ybl")
    texts = json.dumps(out) + json.dumps(api.get("/api/audit", headers=h(INV)).json())
    assert not re.search(r"same (person|suspect|individual)", texts, re.I)
    # and not in the source tree either (this test file and docs excluded)
    import pathlib
    for p in list(pathlib.Path("api").glob("*.py")) + list(pathlib.Path("correlation").glob("*.py")) + \
             list(pathlib.Path("extraction").glob("*.py")) + list(pathlib.Path("config").glob("*")) + \
             list(pathlib.Path("contracts").glob("*.py")):
        assert not re.search(r"same (person|suspect|individual)", p.read_text(encoding="utf-8"), re.I), p
