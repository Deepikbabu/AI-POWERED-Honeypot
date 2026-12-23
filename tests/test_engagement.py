import json

from tests.conftest import ADM, INV, INV2, SUP, h, new_case, new_lead, new_plan


def setup_case(api, platform="telegram", id_type="username", value="@syn_apex_work94"):
    cid = new_case(api)
    lid = new_lead(api, cid, platform, id_type, value)["lead"]["lead_id"]
    return cid, lid


def submit(api, plan_id):
    r = api.post(f"/api/plans/{plan_id}/submit", headers=h(INV))
    assert r.status_code == 200, r.text
    return r.json()


def approve(api, plan_id, version, officer=SUP, **extra):
    return api.post(f"/api/plans/{plan_id}/decision", json={"decision": "approve", "version": version, **extra}, headers=h(officer))


def approved_plan(api, platform="telegram", id_type="username", value="@syn_apex_work94", modes=None):
    cid, lid = setup_case(api, platform, id_type, value)
    r = new_plan(api, cid, [lid], modes or {})
    assert r.status_code == 201, r.text
    pid = r.json()["plan_id"]
    v = submit(api, pid)["version"]
    out = approve(api, pid, v)
    assert out.status_code == 200, out.text
    return cid, lid, pid


# ---- platform capability decides outbound mode ------------------------------------
def test_outbound_refused_where_platform_does_not_allow_it(api):
    for platform, id_type, value in [("telegram", "username", "@syn_a_user"), ("messenger", "username", "@syn_b_user"),
                                     ("instagram", "username", "@syn_c_user"), ("sms", "phone", "+91 90000 11111")]:
        cid, lid = setup_case(api, platform, id_type, value)
        r = new_plan(api, cid, [lid], {lid: "outbound_permitted"})
        assert r.status_code == 422, platform
        assert "not possible" in r.json()["detail"]
    cid, lid = setup_case(api)
    assert new_plan(api, cid, [lid], {lid: "incoming_only"}).status_code == 201


def test_conditional_platform_needs_the_approver_to_tick_the_condition(api):
    cid, lid = setup_case(api, "whatsapp", "phone", "+91 90000 22222")
    pid = new_plan(api, cid, [lid], {lid: "outbound_permitted"}).json()["plan_id"]
    v = submit(api, pid)["version"]
    r = approve(api, pid, v)
    assert r.status_code == 422 and "Tick the platform condition" in r.json()["detail"]
    ok = approve(api, pid, v, confirmed_conditions=[lid])
    assert ok.status_code == 200 and ok.json()["confirmed_conditions"] == [lid]


def test_capabilities_are_all_marked_unverified():
    import yaml
    caps = yaml.safe_load(open("config/platform_capabilities.yaml", encoding="utf-8"))["platforms"]
    assert caps and all(c["verified"] is False for c in caps.values())


# ---- plan content -------------------------------------------------------------------
def test_prohibited_list_is_fixed_config_not_client_input(api):
    cid, lid = setup_case(api)
    from api.main import create_app  # noqa: F401
    body = {"lead_ids": [lid], "objectives": ["document_modus_operandi"], "max_messages_per_day": 10,
            "valid_until": "2026-12-30T10:00:00+05:30", "prohibited": ["nothing is prohibited"]}
    plan = api.post(f"/api/cases/{cid}/plans", json=body, headers=h(INV)).json()
    assert plan["prohibited"] == api.svc.config.prohibited and len(plan["prohibited"]) == 6


def test_plan_rejects_invalid_or_foreign_leads_and_past_dates(api):
    cid, lid = setup_case(api)
    bad = new_lead(api, cid, "whatsapp", "phone", "123")["lead"]["lead_id"]
    assert new_plan(api, cid, [bad]).status_code == 422
    other, other_lid = setup_case(api)
    assert new_plan(api, cid, [other_lid]).status_code == 422
    assert new_plan(api, cid, [lid], hours=-1).status_code == 422
    assert new_plan(api, cid, []).status_code == 422


def test_lead_in_a_plan_cannot_be_removed(api):
    cid, lid = setup_case(api)
    new_plan(api, cid, [lid])
    assert api.delete(f"/api/cases/{cid}/leads/{lid}", headers=h(INV)).status_code == 409


# ---- approval -------------------------------------------------------------------------
def test_investigator_and_admin_cannot_approve(api):
    cid, lid = setup_case(api)
    pid = new_plan(api, cid, [lid]).json()["plan_id"]
    v = submit(api, pid)["version"]
    assert approve(api, pid, v, officer=INV2).status_code == 403
    assert approve(api, pid, v, officer=ADM).status_code == 403
    assert approve(api, pid, v, officer=INV).status_code == 403             # own plan, flag is off
    assert api.get(f"/api/cases/{cid}/plans", headers=h(INV)).json()[0]["status"] == "pending_approval"


def test_supervisor_approves_and_case_becomes_approved(api):
    cid, lid, pid = approved_plan(api)
    plan = api.get(f"/api/cases/{cid}/plans", headers=h(SUP)).json()[0]
    assert plan["status"] == "approved" and plan["decided_by"] == SUP and plan["self_approved"] is False
    assert api.get(f"/api/cases/{cid}", headers=h(SUP)).json()["status"] == "approved"


def test_self_approval_only_with_flag_and_is_audit_flagged(api_self_approve):
    api = api_self_approve
    cid, lid = setup_case(api)
    pid = new_plan(api, cid, [lid]).json()["plan_id"]
    v = submit(api, pid)["version"]
    assert approve(api, pid, v, officer=INV2).status_code == 403            # someone else's plan: still no
    r = approve(api, pid, v, officer=INV)
    assert r.status_code == 200 and r.json()["self_approved"] is True
    flagged = [a for a in api.get("/api/audit", headers=h(INV)).json() if a["flagged"] == "self_approval"]
    assert len(flagged) == 1 and flagged[0]["action"] == "plan.approve"


def test_reject_needs_a_reason_and_decision_needs_current_version(api):
    cid, lid = setup_case(api)
    pid = new_plan(api, cid, [lid]).json()["plan_id"]
    v = submit(api, pid)["version"]
    r = api.post(f"/api/plans/{pid}/decision", json={"decision": "reject", "version": v}, headers=h(SUP))
    assert r.status_code == 422
    stale = approve(api, pid, v - 1)
    assert stale.status_code == 409 and "changed" in stale.json()["detail"]
    r = api.post(f"/api/plans/{pid}/decision", json={"decision": "reject", "version": v, "remarks": "Scope too wide"}, headers=h(SUP))
    assert r.status_code == 200 and r.json()["status"] == "rejected"


def test_approved_plan_is_locked_changes_need_fresh_approval(api):
    cid, lid, pid = approved_plan(api)
    assert len(api.get("/api/engagements/active").json()) == 1
    r = api.put(f"/api/plans/{pid}", json={"max_messages_per_day": 99}, headers=h(INV))
    assert r.status_code == 200 and r.json()["status"] == "pending_approval"
    history = api.svc.store.versions("engagement_plans", "plan_id", pid)
    assert "superseded" in [x["status"] for x in history] and "approved" in [x["status"] for x in history]
    assert api.get("/api/engagements/active").json() == []                  # bot loses permission until re-approved
    out = approve(api, pid, r.json()["version"])
    assert out.status_code == 200 and len(api.get("/api/engagements/active").json()) == 1


def test_revoke_stops_the_bot(api):
    cid, lid, pid = approved_plan(api)
    assert api.post(f"/api/plans/{pid}/revoke", json={"remarks": ""}, headers=h(SUP)).status_code == 422
    assert api.post(f"/api/plans/{pid}/revoke", json={"remarks": "Scope changed"}, headers=h(SUP)).status_code == 200
    assert api.get("/api/engagements/active").json() == []


# ---- hand-off to the bot --------------------------------------------------------------
def check(api, pid, platform, account, direction="incoming"):
    return api.post("/api/engagements/check", json={"plan_id": pid, "platform": platform, "account": account, "direction": direction}).json()


def test_active_payload_has_allow_list_and_no_sensitive_text(api, clock):
    cid = new_case(api)
    lid = api.post(f"/api/cases/{cid}/leads", json={"platform": "telegram", "identifier_type": "username",
                   "value": "@syn_apex_work94", "notes": "PRIVATE OFFICER NOTE"}, headers=h(INV)).json()["lead"]["lead_id"]
    r = new_plan(api, cid, [lid]).json()
    api.put(f"/api/plans/{r['plan_id']}", json={"objective_note": "PRIVATE OBJECTIVE NOTE"}, headers=h(INV))
    v = submit(api, r["plan_id"])["version"]
    assert approve(api, r["plan_id"], v).status_code == 200
    active = api.get("/api/engagements/active").json()
    assert len(active) == 1 and active[0]["leads"][0]["account"] == "@syn_apex_work94"
    assert active[0]["leads"][0]["mode"] == "incoming_only" and active[0]["prohibited"]
    text = json.dumps(active)
    for secret in ("SECRET BACKGROUND", "PRIVATE OFFICER NOTE", "PRIVATE OBJECTIVE NOTE"):
        assert secret not in text


def test_check_allows_only_listed_accounts(api):
    cid, lid, pid = approved_plan(api)
    assert check(api, pid, "telegram", "@syn_apex_work94")["allowed"] is True
    assert check(api, pid, "telegram", "@SYN_Apex_Work94")["allowed"] is True       # same handle, other case
    other = check(api, pid, "telegram", "@syn_someone_else")
    assert other["allowed"] is False and "not in the approved plan" in other["reason"]
    assert check(api, pid, "whatsapp", "@syn_apex_work94")["allowed"] is False       # right name, wrong platform
    assert check(api, "PLAN-NOPE", "telegram", "@syn_apex_work94")["allowed"] is False


def test_outbound_needs_outbound_mode(api):
    cid, lid, pid = approved_plan(api)
    r = check(api, pid, "telegram", "@syn_apex_work94", "outbound")
    assert r["allowed"] is False and "incoming-only" in r["reason"]
    cid2, lid2 = setup_case(api, "whatsapp", "phone", "+91 90000 33333")
    pid2 = new_plan(api, cid2, [lid2], {lid2: "outbound_permitted"}).json()["plan_id"]
    v = submit(api, pid2)["version"]
    assert approve(api, pid2, v, confirmed_conditions=[lid2]).status_code == 200
    ok = check(api, pid2, "whatsapp", "9000033333", "outbound")                     # number written another way
    assert ok["allowed"] is True and ok["mode"] == "outbound_permitted"


def test_unapproved_and_expired_plans_deny_everything(api, clock):
    cid, lid = setup_case(api)
    pid = new_plan(api, cid, [lid]).json()["plan_id"]
    assert check(api, pid, "telegram", "@syn_apex_work94")["allowed"] is False      # draft
    v = submit(api, pid)["version"]
    assert check(api, pid, "telegram", "@syn_apex_work94")["allowed"] is False      # pending
    assert approve(api, pid, v).status_code == 200
    assert check(api, pid, "telegram", "@syn_apex_work94")["allowed"] is True
    clock.advance(hours=49)
    r = check(api, pid, "telegram", "@syn_apex_work94")
    assert r["allowed"] is False and "expired" in r["reason"]
    assert api.get("/api/engagements/active").json() == []
    assert api.get(f"/api/cases/{cid}/plans", headers=h(INV)).json()[0]["effective_status"] == "expired"


def test_denied_checks_are_audited(api):
    cid, lid, pid = approved_plan(api)
    check(api, pid, "telegram", "@syn_unknown_acct")
    assert any(a["action"] == "engagement.check.denied" for a in api.get("/api/audit", headers=h(SUP)).json())
