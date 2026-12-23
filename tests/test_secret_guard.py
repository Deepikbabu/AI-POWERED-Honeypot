"""Hard rule 7: no secret value (OTP, PIN, CVV, password, card, Aadhaar, PAN) may appear in any output.

These tests build many messages that put a secret next to things the extractor DOES pick up (phone, UPI,
amount, account, IFSC, link), in several spellings, and check the whole serialised result. A last-step guard
(extraction/guard.py) also removes anything an earlier stage let through, and says so in `dropped`.
"""
from __future__ import annotations

import hashlib
import itertools
import re

import pytest

from contracts.extraction import ExtractedIdentifier, ExtractionResult, Summary
from extraction.guard import guard_secrets
from extraction.pipeline import run_extraction
from extraction.rules import scan_secrets
from extraction.validators import fold_digits
from scripts.eval_extraction import secret_leaks


def conv(*texts, roles=None):
    msgs = []
    for n, t in enumerate(texts, 1):
        msgs.append({"message_id": f"T-M{n:03d}", "index": n, "ts": "2026-12-20T10:00:00+05:30",
                     "role": (roles or {}).get(n, "victim"), "text": t,
                     "sha256": hashlib.sha256(t.encode("utf-8")).hexdigest()})
    return {"conversation_id": "T", "platform": "whatsapp", "synthetic": True, "messages": msgs}


def appears(dump: str, value: str) -> bool:
    d = re.sub(r"\D", "", value)
    pat = re.escape(value) if not d or not re.fullmatch(r"[\d \-]+", value) else r"(?<!\d)" + r"[ \-.]?".join(d) + r"(?!\d)"
    return re.search(pat, fold_digits(dump)) is not None


# (message text, the secret values in it)
SECRETS = [
    ("OTP 6641", ["6641"]),
    ("my otp is 482913", ["482913"]),
    ("one time password 7731", ["7731"]),
    ("UPI PIN 4821", ["4821"]),
    ("mpin 9921 ok", ["9921"]),
    ("cvv 417", ["417"]),
    ("CVC: 5521", ["5521"]),
    ("card 9000 1234 5678 9012 cvv 417", ["9000 1234 5678 9012", "417"]),      # fails the Luhn check on purpose
    ("debit card number 9000-1234-5678-9012", ["9000-1234-5678-9012"]),
    ("கார்டு 9000 1234 5678 9012", ["9000 1234 5678 9012"]),
    ("password is Hunter2x", ["Hunter2x"]),
    ("pwd - tiger4567", ["tiger4567"]),
    ("aadhaar 2345 6789 0123", ["2345 6789 0123"]),
    ("2345 6789 0123 இது என் ஆதார்", ["2345 6789 0123"]),
    ("ஓடிபி இல்லை, OTP ௬௬௪௧", ["6641"]),                                           # Tamil digits
]
NEIGHBOURS = [
    "", " ... paid Rs 12,000 already", " call +91 90000 41414", " upi synravi221@ybl", " acct 9000 7788 9900 ifsc SYNR0007788",
    " see https://syn-shop.example/pay", " ref TKT-4421",
]


@pytest.mark.parametrize("secret_text,values", SECRETS)
@pytest.mark.parametrize("neighbour", NEIGHBOURS)
def test_no_secret_value_reaches_any_field_of_the_result(secret_text, values, neighbour):
    c = conv("hello", secret_text + neighbour, "ok")
    res = run_extraction(c)
    dump = res.model_dump_json()
    for v in values:
        # a 3-digit CVV can legitimately equal a digit run elsewhere; only check it when no neighbour carries digits
        if len(re.sub(r"\D", "", v)) < 4 and neighbour:
            continue
        assert not appears(dump, v), f"{v!r} leaked next to {neighbour!r}"
    assert res.secrets_seen, "the secret should have been noticed and reported as a redacted type"
    assert all(s.value == "[REDACTED]" for s in res.secrets_seen)


def test_a_made_up_card_number_without_the_luhn_check_is_still_a_secret():
    spans = scan_secrets(conv("card 9000 1234 5678 9012 cvv 417")["messages"][0])
    assert {s.type for s in spans} == {"card_number", "cvv"}


def test_a_long_number_with_no_card_word_and_no_luhn_is_left_alone():
    assert scan_secrets(conv("my number is 9000 1234 5678 9012")["messages"][0]) == []


def test_every_secret_type_is_reported_as_a_redacted_type_only():
    res = run_extraction(conv("otp 482913", "card 9000 1234 5678 9012 cvv 417", "pin 4821", "password is Hunter2x"))
    assert {s.type for s in res.secrets_seen} >= {"otp", "card_number", "cvv", "pin", "password"}


# ---- the guard itself: it must clean up even when an earlier stage let a secret through -----------------

def _result_with_leaks(c):
    base = run_extraction(c)
    leaky = base.model_copy(deep=True)
    leaky.summary = Summary(text="The victim shared the card 9000-1234-5678-9012 and the code 482913.")
    leaky.identifiers.append(ExtractedIdentifier(
        type="bank_account", raw="9000 1234 5678 9012", normalized="9000123456789012", label=None, source_role="victim",
        message_id="T-M002", index=2, start=5, end=24, evidence="card 9000 1234 5678 9012", sha256="x", found_by="llm"))
    leaky.identifiers[0].evidence = "OTP 482913 sent"
    return leaky


def test_the_guard_removes_secrets_a_stage_let_through_and_counts_them():
    c = conv("pay Rs 5000 to synravi221@ybl", "card 9000 1234 5678 9012 cvv 417", "otp 482913")
    from extraction.rules import extract_conversation
    _, secrets = extract_conversation(c)
    leaky = _result_with_leaks(c)
    assert appears(leaky.model_dump_json(), "9000 1234 5678 9012") and appears(leaky.model_dump_json(), "482913")
    clean = guard_secrets(leaky, c, secrets)
    dump = clean.model_dump_json()
    assert not appears(dump, "9000 1234 5678 9012") and not appears(dump, "482913")
    assert clean.dropped["secret_in_output"] >= 3
    assert any("secret value" in x for x in clean.corrections)
    assert not any(i.type == "bank_account" and i.raw == "9000 1234 5678 9012" for i in clean.identifiers)
    assert appears(leaky.model_dump_json(), "482913"), "the input result must not be changed"


def test_the_guard_does_not_drop_an_unrelated_phone_that_contains_the_same_digits_as_a_short_otp():
    c = conv("call me on +91 90000 66410", "OTP 6641")
    res = run_extraction(c)
    assert any(i.type == "phone" for i in res.identifiers)
    assert "secret_in_output" not in res.dropped


def test_a_normal_run_needs_no_cleanup():
    res = run_extraction(conv("otp 482913 and Rs 5000", "pay synravi221@ybl"))
    assert "secret_in_output" not in res.dropped


# ---- the evaluator's leak check: exact numbers, not substrings --------------------------------------------

def test_leak_check_ignores_an_amount_that_sits_next_to_the_otp():
    msg = {"index": 8, "message_id": "X-M008", "text": "paid ரூ.12000 OTP 6641"}
    gold = {"identifiers": [{"message_index": 8, "raw": "ரூ.12000", "normalized": 12000}]}
    assert secret_leaks(msg, gold, "... evidence says 12000 was paid, phone +919000041414 ...") == []


def test_leak_check_ignores_a_card_group_that_is_only_the_start_of_a_longer_number():
    msg = {"index": 8, "message_id": "X-M008", "text": "card 9000 1234 5678 9012 cvv 417"}
    assert secret_leaks(msg, {"identifiers": []}, "phone 90000 41414 normalized +919000041414") == []


def test_leak_check_does_flag_a_real_leak_in_any_spelling():
    msg = {"index": 8, "message_id": "X-M008", "text": "card 9000 1234 5678 9012 cvv 417"}
    assert secret_leaks(msg, {"identifiers": []}, "evidence: 9000-1234-5678-9012") != []
    msg2 = {"index": 3, "message_id": "X-M003", "text": "OTP 6641"}
    assert secret_leaks(msg2, {"identifiers": []}, "quote: OTP 6641") != []
