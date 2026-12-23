"""Step 4 API: extraction routes, link GROUP routes, report evidence and the bot service token."""
from __future__ import annotations

import re

from fastapi.testclient import TestClient

from tests.conftest import ADM, BOT_TOKEN, INV, SUP, h

S1 = "synvijay758@ybl"
GID = None


def prime(api):
    """Run extraction on the S1 chat and its sibling so the S1 group exists."""
    for cid in ("HCONV-0016", "HCONV-0017"):
        r = api.post("/api/extraction/run", json={"conversation_id": cid}, headers=h(INV))
        assert r.status_code == 200, r.text
    return api.get("/api/links", params={"q": S1}, headers=h(INV)).json()


def test_extraction_run_and_get(api):
    r = api.post("/api/extraction/run", json={"conversation_id": "HCONV-0016"}, headers=h(INV))
    assert r.status_code == 200
    d = r.json()
    assert d["mode"] == "rules_only" and d["version"] == 1 and d["conversation_id"] == "HCONV-0016"
    assert any(i["type"] == "upi" and i["normalized"] == S1 and i["label"] == "written_by_them" for i in d["identifiers"])
    assert any(g.startswith("GRP-") for g in d["link_groups"])
    got = api.get("/api/extraction/HCONV-0016", headers=h(SUP)).json()
    assert got["identifiers"] == d["identifiers"]
    again = api.post("/api/extraction/run", json={"conversation_id": "HCONV-0016"}, headers=h(INV)).json()
    assert again["version"] == 2


def test_extraction_errors_and_roles(api):
    assert api.post("/api/extraction/run", json={"conversation_id": "HCONV-0016"}).status_code == 401
    assert api.get("/api/extraction/HCONV-0016").status_code == 401
    assert api.get("/api/extraction/HCONV-0016", headers=h(INV)).status_code == 404          # not run yet
    assert api.post("/api/extraction/run", json={"conversation_id": "NOPE-1"}, headers=h(INV)).status_code == 404
    for bad in ("../secret", "a/b", "..%5Cx", "x" * 80, ""):
        assert api.post("/api/extraction/run", json={"conversation_id": bad}, headers=h(INV)).status_code in (404, 422)
    assert api.get("/api/extraction/..%2Fx", headers=h(INV)).status_code in (404, 422)
    r = api.post("/api/extraction/run", json={"conversation_id": "HCONV-0016", "mode": "full"}, headers=h(INV))
    assert r.status_code == 503 and "switched off" in r.json()["detail"]


def test_links_groups_search_and_kinds(api):
    groups = prime(api)
    assert len(groups) == 1 and groups[0]["shared_value"] == S1 and groups[0]["value_kind"] == "upi"
    g = groups[0]
    assert {m["record"]["record_id"] for m in g["members"]} >= {"HCONV-0016", "CMP-2026-S1-001", "CMP-2026-S1-004"}
    assert "4 complaints from 4 districts" in g["why"] and g["status"] == "suggested"
    assert api.get("/api/links", params={"kind": "past"}, headers=h(INV)).json()
    assert api.get("/api/links", params={"kind": "web"}, headers=h(INV)).json() == []
    assert api.get("/api/links", params={"kind": "bogus"}, headers=h(INV)).status_code == 422
    assert api.get("/api/links", params={"q": "amazon.in"}, headers=h(INV)).json() == []
    assert api.get("/api/links").status_code == 401


def test_group_flow_through_the_api(api):
    g = prime(api)[0]
    gid = g["group_id"]
    d = api.get(f"/api/links/{gid}", headers=h(INV)).json()
    assert len(d["pair_links"]) == len(d["group"]["pair_link_ids"]) == 4
    # an investigator cannot approve; a group must be marked correct first
    assert api.post(f"/api/links/{gid}/approval", json={"decision": "approve"}, headers=h(INV)).status_code == 403
    assert api.post(f"/api/links/send-for-approval", json={"group_ids": [gid]}, headers=h(INV)).status_code == 409
    assert api.post(f"/api/links/{gid}/decision", json={"decision": "not_correct"}, headers=h(INV)).status_code == 422
    r = api.post(f"/api/links/{gid}/members/CMP-2026-S1-004/not-related", json={"reason": "Different UPI app user."}, headers=h(INV))
    assert r.status_code == 200 and [m for m in r.json()["members"] if not m["related"]][0]["record"]["record_id"] == "CMP-2026-S1-004"
    assert api.post(f"/api/links/{gid}/members/CMP-2026-S1-004/not-related", json={"reason": " "}, headers=h(INV)).status_code == 422
    r = api.post(f"/api/links/{gid}/decision", json={"decision": "correct", "reason": "Same UPI in all of them."}, headers=h(INV))
    assert r.status_code == 200 and r.json()["status"] == "officer_correct"
    r = api.post("/api/links/send-for-approval", json={"link_ids": [gid]}, headers=h(INV))            # alias name
    assert r.status_code == 200 and r.json()[0]["status"] == "sent_for_approval"
    assert api.post("/api/links/send-for-approval", json={}, headers=h(INV)).status_code == 422
    assert api.post(f"/api/links/{gid}/approval", json={"decision": "approve"}, headers=h(INV)).status_code == 403
    assert api.post(f"/api/links/{gid}/approval", json={"decision": "send_back"}, headers=h(SUP)).status_code == 422
    r = api.post(f"/api/links/{gid}/approval", json={"decision": "approve", "remarks": "Evidence checked."}, headers=h(SUP))
    assert r.status_code == 200 and r.json()["status"] == "approved" and r.json()["approved_by"] == SUP
    # report: only the approved group, only the approved members, with hashes
    rep = api.get("/api/reports/HCONV-0016/evidence", headers=h(INV)).json()
    assert [x["group"]["group_id"] for x in rep["groups"]] == [gid]
    items = {e["item"] for e in rep["groups"][0]["evidence"]}
    assert "CMP-2026-S1-001" in items and "CMP-2026-S1-004" not in items
    assert all(re.fullmatch(r"[0-9a-f]{64}", e["sha256"]) for e in rep["groups"][0]["evidence"] if e["sha256"])
    assert api.get("/api/reports/CASE-NONE/evidence", headers=h(INV)).json()["groups"] == []
    assert api.get("/api/reports/HCONV-0016/evidence").status_code == 401
    actions = [a["action"] for a in api.get("/api/audit", headers=h(INV)).json() if a["target_id"] == gid]
    assert {"group.create", "group.officer_correct", "group.send_for_approval", "group.approved", "group.member_not_related"} <= set(actions)


def test_roles_on_group_routes(api):
    gid = prime(api)[0]["group_id"]
    adm = api.post(f"/api/links/{gid}/decision", json={"decision": "correct"}, headers=h(ADM))
    assert adm.status_code == 403
    assert api.post(f"/api/links/GRP-nope/decision", json={"decision": "correct"}, headers=h(INV)).status_code == 404
    assert api.get("/api/links/GRP-nope", headers=h(INV)).status_code == 404


def test_self_approval_flag_over_the_api(api_self_approve):
    api = api_self_approve
    gid = prime(api)[0]["group_id"]
    api.post(f"/api/links/{gid}/decision", json={"decision": "correct"}, headers=h(SUP))
    api.post("/api/links/send-for-approval", json={"group_ids": [gid]}, headers=h(SUP))
    assert api.post(f"/api/links/{gid}/approval", json={"decision": "approve"}, headers=h(SUP)).status_code == 200
    assert any(a["flagged"] == "self_approval" for a in api.get("/api/audit", headers=h(SUP)).json())


def test_self_approval_refused_by_default_over_the_api(api):
    gid = prime(api)[0]["group_id"]
    api.post(f"/api/links/{gid}/decision", json={"decision": "correct"}, headers=h(SUP))
    api.post("/api/links/send-for-approval", json={"group_ids": [gid]}, headers=h(SUP))
    assert api.post(f"/api/links/{gid}/approval", json={"decision": "approve"}, headers=h(SUP)).status_code == 403


def test_run_web_links_route(api):
    r = api.post("/api/links/run", json={"kind": "web"}, headers=h(INV))
    assert r.status_code == 200 and r.json() == []                       # nothing indexed yet
    for cid in ("HCONV-0021", "HCONV-0025"):
        api.post("/api/extraction/run", json={"conversation_id": cid}, headers=h(INV))
    r = api.post("/api/links/run", json={"kind": "web"}, headers=h(INV))
    assert any(g["match_type"] == "same_website" and "web" in g["kinds"] for g in r.json())
    assert api.post("/api/links/run", json={"kind": "live"}, headers=h(INV)).status_code == 422
    assert api.post("/api/links/run", json={"kind": "web"}, headers=h(ADM)).status_code == 200


def test_group_responses_carry_no_complainant_data(api):
    prime(api)
    blob = api.get("/api/links", headers=h(INV)).text + api.get("/api/reports/HCONV-0016/evidence", headers=h(INV)).text
    for w in ("victim_name", "victim_phone", "background"):
        assert w not in blob
    for phrase in ("same " + "person", "same " + "suspect"):
        assert phrase not in blob.lower()


# ---- the bot service token --------------------------------------------------------------------------------------------------
def anon(api):
    return TestClient(api.app)


def test_bot_endpoints_refuse_without_the_token(api):
    c = anon(api)
    body = {"plan_id": "P", "platform": "telegram", "account": "@x"}
    for r in (c.get("/api/engagements/active"), c.post("/api/engagements/check", json=body)):
        assert r.status_code == 401 and "X-Service-Token" in r.json()["detail"]
    # an officer header is not a service token
    assert c.get("/api/engagements/active", headers=h(SUP)).status_code == 401


def test_bot_endpoints_refuse_a_wrong_token_and_accept_the_right_one(api):
    c = anon(api)
    body = {"plan_id": "P", "platform": "telegram", "account": "@x"}
    bad = {"X-Service-Token": BOT_TOKEN + "x"}
    assert c.get("/api/engagements/active", headers=bad).status_code == 403
    assert c.post("/api/engagements/check", json=body, headers=bad).status_code == 403
    assert c.get("/api/engagements/active", headers={"X-Service-Token": BOT_TOKEN}).status_code == 200
    r = c.post("/api/engagements/check", json=body, headers={"X-Service-Token": BOT_TOKEN})
    assert r.status_code == 200 and r.json()["allowed"] is False
    assert BOT_TOKEN not in r.text


def test_bot_endpoints_fail_closed_when_no_token_is_configured(tmp_path, clock):
    from api.config import Settings
    from api.main import create_app
    from scripts.seed_data import seed
    seed(tmp_path / "s")
    app = create_app(Settings(store_dir=tmp_path / "s", bot_service_token=None), clock)
    c = TestClient(app)
    for hdr in ({}, {"X-Service-Token": ""}, {"X-Service-Token": "anything"}):
        r = c.get("/api/engagements/active", headers=hdr)
        assert r.status_code == 503 and "BOT_SERVICE_TOKEN" in r.json()["detail"]
    assert c.post("/api/engagements/check", json={"plan_id": "P", "platform": "x", "account": "y"}).status_code == 503


def test_a_denied_bot_call_is_not_audited_as_a_plan_check(api):
    c = anon(api)
    c.post("/api/engagements/check", json={"plan_id": "P", "platform": "x", "account": "y"})
    assert not any(a["action"].startswith("engagement.check") for a in api.get("/api/audit", headers=h(INV)).json())


def test_a_path_in_the_conversation_id_is_refused_not_read(api):
    # data/synthetic/officers.json really exists one folder up: it must not be reachable
    for bad in ("../officers", "..\\officers", "HCONV-0016/../../officers", "/etc/passwd", "C:/Windows/win"):
        r = api.post("/api/extraction/run", json={"conversation_id": bad}, headers=h(INV))
        assert r.status_code == 422, (bad, r.status_code)
