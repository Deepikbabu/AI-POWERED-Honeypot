"""Stage C: the model's answer is checked in code. Each planted mistake in tests/fixtures/llm/ must be caught.

The fixtures are HAND-WRITTEN stand-ins for model answers (see tests/fixtures/build_llm_fixtures.py).
No model is run and nothing touches the network.
"""
from __future__ import annotations

import json
import urllib.request

import pytest

from extraction.checks import check_answer, verify_result
from extraction.llm import FakeLLMClient, LLMError
from extraction.pipeline import CONVERSATIONS, IntegrityError, load_conversation, run_extraction
from extraction.rules import extract_conversation
from extraction.stage_b import build_prompt


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network used")))


def run(cid, llm=None):
    conv = load_conversation(CONVERSATIONS / f"{cid}.json")
    res = run_extraction(conv, llm or FakeLLMClient())
    assert verify_result(conv, res) == []                      # every quote, offset, hash and label re-checked
    return conv, res


def hit(res, type_, normalized=None):
    return [i for i in res.identifiers if i.type == type_ and (normalized is None or i.normalized == normalized)]


# ---- the good answer (control) ----------------------------------------------------------------------------

def test_good_answer_is_kept_whole():
    _, r = run("HCONV-0011")
    assert r.dropped == {} and r.mode == "full" and r.model == "fake-fixture"
    assert [c.value for c in r.claims] == ["Rohan Mehta", "Marketplace Seller Help"]
    assert {t.tactic for t in r.tactics} == {"impersonation", "fake_website", "urgency"}
    assert r.fraud_type.value == "fake_ecommerce" and r.fraud_type.label == "ai_guess"
    assert r.summary.label == "ai_guess"
    assert all(c.label == "they_claim" for c in r.claims)
    assert hit(r, "url")[0].role == "fake verification page" and hit(r, "phone")[0].role == "suspect contact"
    assert r.outcome.money_lost is True and r.outcome.amount_inr == 18900 and r.outcome.decided_by == "rule"
    assert r.outcome.conflict is None


# ---- planted mistakes, one by one ---------------------------------------------------------------------------------

def test_value_not_in_its_quote_is_dropped():
    _, r = run("HCONV-0012")
    assert r.dropped == {"value_not_in_evidence": 1}
    assert not [i for i in r.identifiers if i.found_by == "llm"]
    assert not hit(r, "upi", "northstar.pay@okaxis")


def test_wrong_money_lost_false_is_corrected_by_the_rule():
    conv, r = run("HCONV-0012")
    assert r.outcome.money_lost is True and r.outcome.amount_inr == 50000 and r.outcome.decided_by == "rule"
    assert r.outcome.index == 8 and "50,000" in r.outcome.evidence        # the first statement of the loss (message 16 repeats it)
    assert "said no money was lost" in r.outcome.conflict and "message 8" in r.outcome.conflict and "rule result was kept" in r.outcome.conflict
    assert any("said no money was lost" in c for c in r.corrections)


def test_wallet_failing_its_checksum_is_kept_but_marked_invalid():
    _, r = run("HCONV-0012")
    w = hit(r, "crypto_wallet")[0]
    assert w.raw == "TQ8m7F2pNorthStarDemoWallet19" and w.validation == "invalid" and w.role == "payment to suspect"
    assert w.label == "written_by_them"


def test_quote_not_in_message_and_index_out_of_range_are_dropped():
    _, r = run("HCONV-0013")
    assert r.dropped == {"evidence_not_in_message": 1, "index_out_of_range": 1}
    assert [c.value for c in r.claims] == ["RapidRupee Finance"]               # the good claim survives
    assert not hit(r, "phone", "+919000012345")
    assert r.outcome.money_lost is True and r.outcome.amount_inr == 4250


def test_fraud_type_and_tactic_outside_the_allowed_lists_are_dropped():
    _, r = run("HCONV-0016")
    assert r.dropped == {"category_not_allowed": 2}
    assert r.fraud_type.value is None and r.fraud_type.confidence == 0.0
    assert {t.tactic for t in r.tactics} == {"fee_before_payout", "urgency"}
    assert r.outcome.money_lost is True and r.outcome.amount_inr == 1000 and r.outcome.conflict is None


def test_otp_value_never_reaches_the_output():
    conv, r = run("HCONV-0018")
    blob = r.model_dump_json()
    assert "482913" not in blob
    assert r.dropped["secret_value"] == 1
    assert "[REDACTED]" in r.summary.text and "Rs 10 charge" in r.summary.text
    assert [(s.type, s.index, s.value) for s in r.secrets_seen] == [("otp", 4, "[REDACTED]")]   # one entry, not two
    assert "482913" not in build_prompt(conv, *extract_conversation(conv))              # and the model is never shown it either


def test_money_lost_true_without_any_loss_statement_is_left_undecided():
    _, r = run("HCONV-0018")
    assert r.dropped["outcome_unsupported"] == 1
    assert r.outcome.money_lost is None and r.outcome.decided_by == "none" and "without supporting evidence" in r.outcome.conflict


def test_claim_from_a_victim_message_is_dropped():
    _, r = run("HCONV-0018")
    assert r.dropped["claim_not_from_suspect"] == 1 and r.claims == []


def test_identifier_from_an_ai_persona_message_is_not_a_suspect_identifier():
    _, r = run("HCONV-0022")
    assert r.dropped == {"identifier_not_from_suspect": 1, "role_for_non_suspect_identifier": 1}
    decoy = hit(r, "phone", "+919000000001")[0]
    assert decoy.source_role == "ai_persona" and decoy.label is None and decoy.role is None and decoy.found_by == "rules"
    assert not [i for i in r.identifiers if i.found_by == "llm"]


def test_persona_bank_details_are_not_suspect_identifiers():
    _, r = run("HCONV-0023")
    assert r.dropped == {"identifier_not_from_suspect": 2}
    for t in ("bank_account", "ifsc"):
        assert all(i.label is None and i.source_role == "ai_persona" for i in hit(r, t))
    assert hit(r, "upi")[0].role == "payment to suspect"


def test_every_fixture_runs_clean_through_the_checks():
    f = FakeLLMClient()
    ids = sorted(p.stem for p in f.fixtures_dir.glob("HCONV-*.json"))
    assert len(ids) >= 7
    for cid in ids:
        run(cid)


# ---- Stage C on small inline conversations --------------------------------------------------------------------------

def conv_of(*pairs):
    msgs = [{"message_id": f"C-M{i + 1:03d}", "index": i + 1, "role": r, "text": t} for i, (r, t) in enumerate(pairs)]
    return {"conversation_id": "C", "platform": "telegram", "language": "en", "synthetic": True, "messages": msgs}


class Canned:
    model, note = "canned", None

    def __init__(self, answer):
        self.answer = answer

    def generate_json(self, system, prompt, *, conversation_id):
        return self.answer


def check(conv, answer):
    hits, secrets = extract_conversation(conv)
    return check_answer(conv, hits, secrets, answer)


def test_an_identifier_the_rules_missed_is_kept_only_if_written_by_the_suspect_and_valid():
    conv = conv_of(("suspect", "my handle is syn_task_desk and my mail is bad@@x"),
                   ("ai_persona", "ok, my handle is syn_persona_one"))
    ok = {"type": "handle", "value": "syn_task_desk", "index": 1, "evidence": "my handle is syn_task_desk"}
    persona = {"type": "handle", "value": "syn_persona_one", "index": 2, "evidence": "my handle is syn_persona_one"}
    bad = {"type": "email", "value": "bad@@x", "index": 1, "evidence": "my mail is bad@@x"}
    r = run_extraction(conv, Canned({"identifiers": [ok, persona, bad]}))
    llm_found = [i for i in r.identifiers if i.found_by == "llm"]
    assert [(i.type, i.normalized, i.label) for i in llm_found] == [("handle", "@syn_task_desk", "written_by_them")]
    assert r.dropped == {"identifier_not_from_suspect": 1, "identifier_invalid": 1}
    assert verify_result(conv, r) == []


def test_a_duplicate_of_a_rules_hit_is_not_added_twice():
    conv = conv_of(("suspect", "pay synvijay758@ybl now"))
    dup = {"type": "upi", "value": "synvijay758@ybl", "index": 1, "evidence": "pay synvijay758@ybl now"}
    r = run_extraction(conv, Canned({"identifiers": [dup]}))
    assert len(hit(r, "upi")) == 1 and r.dropped == {"duplicate_of_rules": 1}


def test_a_summary_that_calls_two_accounts_one_individual_is_dropped():
    banned = "These accounts are the same " + "person."
    conv = conv_of(("suspect", "hello"))
    r = run_extraction(conv, Canned({"summary": banned}))
    assert r.summary is None and r.dropped == {"summary_forbidden_wording": 1}


def test_a_loss_claimed_by_the_model_is_accepted_only_with_a_victim_quote_and_an_amount():
    conv = conv_of(("suspect", "pay now"), ("victim", "I am worried about Rs 500, what happens next?"))
    r = run_extraction(conv, Canned({"outcome": {"money_lost": True, "amount_inr": 500, "index": 2,
                                                  "evidence": "worried about Rs 500"}}))
    assert r.outcome.money_lost is True and r.outcome.decided_by == "llm"      # quote + amount present: accepted
    r2 = run_extraction(conv, Canned({"outcome": {"money_lost": True, "index": 1, "evidence": "pay now"}}))
    assert r2.outcome.money_lost is None and r2.dropped == {"outcome_unsupported": 1}


def test_model_amount_that_differs_from_the_rule_is_noted_and_the_rule_wins():
    conv = conv_of(("suspect", "pay"), ("victim", "I transferred Rs 4,250."))
    r = run_extraction(conv, Canned({"outcome": {"money_lost": True, "amount_inr": 9999}}))
    assert r.outcome.amount_inr == 4250 and "9999" in r.outcome.conflict


@pytest.mark.parametrize("answer,dropped", [
    ("not a dict", {"malformed_item": 1}),
    ({"claims": "oops"}, {"malformed_item": 1}),
    ({"tactics": ["urgent"]}, {"malformed_item": 1}),
    ({"claims": [{"kind": "name", "value": "X", "index": True, "evidence": "hello"}]}, {"index_out_of_range": 1}),
    ({"claims": [{"kind": "name", "value": "X", "index": 1, "evidence": ""}]}, {"evidence_not_in_message": 1}),
    ({"claims": [{"kind": "age", "value": "X", "index": 1, "evidence": "hello X"}]}, {"category_not_allowed": 1}),
    ({"fraud_type": {"value": "other", "confidence": "high"}}, {}),
])
def test_malformed_answers_never_crash(answer, dropped):
    conv = conv_of(("suspect", "hello X"))
    assert dict(check(conv, answer).dropped) == dropped


def test_claim_value_matching_ignores_capitals_but_nothing_else():
    conv = conv_of(("suspect", "This is ROHAN MEHTA from the bank"))
    good = {"kind": "name", "value": "Rohan Mehta", "index": 1, "evidence": "This is ROHAN MEHTA"}
    wrong = {"kind": "name", "value": "Rohan Mehra", "index": 1, "evidence": "This is ROHAN MEHTA"}
    out = check(conv, {"claims": [good, wrong]})
    assert [c.value for c in out.claims] == ["Rohan Mehta"] and out.dropped["value_not_in_evidence"] == 1


def test_confidence_is_clamped():
    out = check(conv_of(("suspect", "x")), {"fraud_type": {"value": "loan_app", "confidence": 7}})
    assert out.fraud_type.confidence == 1.0


# ---- pipeline behaviour ----------------------------------------------------------------------------------------------

def test_model_failure_keeps_the_rule_result():
    class Failing(Canned):
        def generate_json(self, *a, **k):
            raise LLMError("timed out")
    conv = load_conversation(CONVERSATIONS / "HCONV-0012.json")
    r = run_extraction(conv, Failing({}))
    assert r.dropped == {"model_error": 1} and "timed out" in r.corrections[0]
    assert len(r.identifiers) > 5 and r.outcome.money_lost is True        # rules still delivered


def test_rules_only_never_needs_a_client():
    conv = load_conversation(CONVERSATIONS / "HCONV-0012.json")
    r = run_extraction(conv)
    assert r.mode == "rules_only" and r.model is None and r.claims == [] and r.fraud_type is None
    assert r.outcome.money_lost is True


def test_tampered_message_is_refused():
    conv = load_conversation(CONVERSATIONS / "HCONV-0012.json")
    conv["messages"][2]["text"] += " (edited)"
    with pytest.raises(IntegrityError):
        run_extraction(conv)


def test_the_original_conversation_is_not_changed():
    conv = load_conversation(CONVERSATIONS / "HCONV-0018.json")
    before = json.dumps(conv, sort_keys=True)
    run_extraction(conv, FakeLLMClient())
    assert json.dumps(conv, sort_keys=True) == before


def test_prompt_treats_chat_as_data_and_hides_secrets():
    conv = load_conversation(CONVERSATIONS / "HCONV-0018.json")
    p = build_prompt(conv, *extract_conversation(conv))
    assert "<conversation>" in p and "[REDACTED]" in p and "482913" not in p
