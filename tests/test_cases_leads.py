import json

from tests.conftest import CASE, INV, SUP, h, new_case, new_lead


def test_case_needs_a_reference(api):
    body = {k: v for k, v in CASE.items() if k != "case_ref"}
    r = api.post("/api/cases", json=body, headers=h(INV))
    assert r.status_code == 422 and "at least one" in r.json()["detail"].lower()
    for field, val in [("isr_no", "ISR-12/2026"), ("ncrp_ack_no", "NCRP-SYN-1")]:
        assert api.post("/api/cases", json={**body, field: val}, headers=h(INV)).status_code == 201


def test_case_id_versions_and_audit(api):
    cid = new_case(api)
    assert cid.startswith("CASE-2026-")
    r = api.put(f"/api/cases/{cid}", json={"police_station": "Another Synthetic PS"}, headers=h(INV))
    assert r.status_code == 200 and r.json()["version"] == 2
    versions = api.svc.store.versions("cases", "case_id", cid)
    assert [x["version"] for x in versions] == [1, 2]                      # append-only: v1 still there
    assert versions[0]["police_station"] == "Synthetic Cyber Crime PS"
    actions = [a["action"] for a in api.get(f"/api/audit?case_id={cid}", headers=h(INV)).json()]
    assert "case.create" in actions and "case.update" in actions


def test_only_investigator_creates_and_unknown_officer_rejected(api):
    assert api.post("/api/cases", json=CASE, headers=h(SUP)).status_code == 403
    assert api.post("/api/cases", json=CASE).status_code == 401
    assert api.post("/api/cases", json=CASE, headers=h("OFF-NOPE")).status_code == 401


def test_district_must_be_in_list(api):
    assert api.post("/api/cases", json={**CASE, "district": "Atlantis"}, headers=h(INV)).status_code == 422


def test_lead_is_normalized_and_original_value_kept(api):
    cid = new_case(api)
    out = new_lead(api, cid, "whatsapp", "phone", "+91-90000-53183")["lead"]
    assert out["value"] == "+91-90000-53183" and out["normalized_value"] == "+919000053183"
    assert out["validation"] == "valid" and out["synthetic"] is True


def test_invalid_lead_stored_as_invalid_never_changed(api):
    cid = new_case(api)
    out = new_lead(api, cid, "whatsapp", "phone", "98765")["lead"]
    assert out["validation"] == "invalid" and out["normalized_value"] is None and out["value"] == "98765"
    assert out["validation_note"]


def test_removing_a_lead_is_a_new_version(api):
    cid = new_case(api)
    lid = new_lead(api, cid, "telegram", "username", "@syn_one_user")["lead"]["lead_id"]
    assert api.delete(f"/api/cases/{cid}/leads/{lid}", headers=h(INV)).status_code == 200
    assert api.get(f"/api/cases/{cid}/leads", headers=h(INV)).json() == []
    assert [x["version"] for x in api.svc.store.versions("leads", "lead_id", lid)] == [1, 2]


def test_case_status_moves_to_leads_entered(api):
    cid = new_case(api)
    assert api.get(f"/api/cases/{cid}", headers=h(INV)).json()["status"] == "draft"
    new_lead(api, cid, "telegram", "username", "@syn_one_user")
    assert api.get(f"/api/cases/{cid}", headers=h(INV)).json()["status"] == "leads_entered"


def test_background_only_on_detail_page_and_never_logged(api, caplog):
    import logging
    caplog.set_level(logging.DEBUG)
    cid = new_case(api)
    new_lead(api, cid, "telegram", "username", "@syn_one_user")
    listing = api.get("/api/cases", headers=h(INV)).json()
    assert "background" not in listing[0] and "SECRET BACKGROUND" not in json.dumps(listing)
    assert "SECRET BACKGROUND" in api.get(f"/api/cases/{cid}", headers=h(INV)).text
    assert "SECRET BACKGROUND" not in caplog.text
    audit = json.dumps(api.get("/api/audit", headers=h(INV)).json())
    assert "SECRET BACKGROUND" not in audit
