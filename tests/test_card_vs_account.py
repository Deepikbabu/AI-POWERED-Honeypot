"""The card rule must not swallow bank account numbers, and must still redact real card numbers.

Account side: "debited from a/c", "credited to account", "acc no", "a/c ... debited" near 9-18 digits stay a
bank_account (with the IFSC if present). Card side: only the word "card" itself (debit card, credit card, ATM
card, card no/number, Tamil கார்டு) makes a number a card number; "debit"/"credit"/"ATM" alone do not.
"""
from __future__ import annotations

import pytest

from extraction.rules import extract_message, scan_secrets


def msg(text):
    return {"message_id": "X-M001", "index": 1, "role": "suspect", "text": text, "sha256": ""}


def kinds(text):
    hits, secrets = extract_message(msg(text))
    return [h.type for h in hits if h.type not in ("amount",)], [s.type for s in secrets]


ACCOUNTS = [
    ("Rs 5000 debited from a/c 9000 1234 5678 90 on 20-12", "900012345678 90".replace(" ", "")),
    ("credited to account 9000 1234 5678 9012 IFSC SYNR0001234", "9000123456789012"),
    ("debit from acc no 9000123456789", "9000123456789"),
    ("A/c 9000 7788 9900 12 debited", "90007788990012"),
    ("Rs 2000 credited 9000 1234 5678 9012", "9000123456789012"),
    ("debited 9000 1234 5678 9012", "9000123456789012"),
    ("money transferred to account 9000123456789012", "9000123456789012"),
    ("pay to a/c 4111 1111 1111 1111 ifsc SYNR0001234", "4111111111111111"),      # passes the Luhn check by chance
    ("my A.C. no 9000 7788 9900 ifsc SYNR0007788", "900077889900"),
]


@pytest.mark.parametrize("text,digits", ACCOUNTS)
def test_an_account_number_near_account_or_transaction_words_stays_a_bank_account(text, digits):
    hits, secrets = extract_message(msg(text))
    assert secrets == [], "an account number must not be treated as a secret"
    assert [h.normalized for h in hits if h.type == "bank_account"] == [digits]


def test_the_ifsc_next_to_the_account_is_still_extracted():
    k, s = kinds("credited to account 9000 1234 5678 9012 IFSC SYNR0001234")
    assert "ifsc" in k and "bank_account" in k and s == []


CARDS = [
    "my debit card 4111 1111 1111 1111", "debit card 9000 1234 5678 9012", "credit card number 9000123456789012",
    "ATM card 9000 1234 5678 9012 pin 4821", "card no 9000 1234 5678 9012", "card number: 9000-1234-5678-9012",
    "கார்டு 9000 1234 5678 9012", "9000 1234 5678 9012 is my card",
]


@pytest.mark.parametrize("text", CARDS)
def test_a_number_next_to_the_word_card_is_redacted_and_not_an_account(text):
    k, s = kinds(text)
    assert "card_number" in s and "bank_account" not in k


def test_debit_credit_or_atm_alone_do_not_make_a_card():
    for t in ("debited 9000 1234 5678 9012", "credit to 9000 1234 5678 9012", "ATM withdrawal from a/c 9000 1234 5678 9012"):
        assert "card_number" not in kinds(t)[1], t


def test_a_valid_card_number_with_no_context_at_all_is_still_a_secret():
    assert kinds("4111 1111 1111 1111")[1] == ["card_number"]


def test_a_phone_after_credited_to_is_still_a_phone():
    assert kinds("credited to +91 90000 41414 today")[0] == ["phone"]


def test_a_transaction_reference_after_credited_is_not_taken_for_an_account():
    assert "bank_account" not in kinds("Rs 500 credited. UPI Ref 412345678901")[0]
    assert "bank_account" not in kinds("Rs 500 debited, UTR 9000123456789012")[0]


def test_the_card_redaction_still_reaches_the_finished_result():
    import hashlib
    from extraction.pipeline import run_extraction
    t = "debited from a/c 9000 7788 9900 12 ifsc SYNR0007788. my card 9000 1234 5678 9012 cvv 417"
    c = {"conversation_id": "T", "platform": "sms", "synthetic": True, "messages": [{
        "message_id": "T-M001", "index": 1, "ts": "2026-12-20T10:00:00+05:30", "role": "victim", "text": t,
        "sha256": hashlib.sha256(t.encode()).hexdigest()}]}
    res = run_extraction(c)
    assert [i.normalized for i in res.identifiers if i.type == "bank_account"] == ["90007788990012"]
    assert "9000 1234 5678 9012" not in res.model_dump_json() and "card_number" in {s.type for s in res.secrets_seen}
