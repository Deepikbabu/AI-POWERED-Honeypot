"""Fix (b): numbers split across messages, and phones/UPI/accounts/IFSC written in broken or spaced ways.

For every new way of reading a value there is a test for the guard against the false match it could cause.
Values are synthetic (CLAUDE.md rule 2).
"""
from __future__ import annotations

import hashlib

import pytest

from extraction.checks import verify_result
from extraction.pipeline import run_extraction
from extraction.rules import extract_conversation, extract_message


def conv(*pairs, minutes=1):
    """pairs: (role, text). Messages are `minutes` apart."""
    msgs = []
    for n, (role, text) in enumerate(pairs, 1):
        msgs.append({"message_id": f"T-M{n:03d}", "index": n, "ts": f"2026-12-20T10:{(n - 1) * minutes:02d}:00+05:30",
                     "role": role, "text": text, "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()})
    return {"conversation_id": "T", "platform": "whatsapp", "synthetic": True, "messages": msgs}


def found(c, kind=None):
    hits, _ = extract_conversation(c)
    return [(h.type, h.normalized) for h in hits if kind is None or h.type == kind]


def one(text, kind):
    hits, _ = extract_message({"message_id": "X-M001", "index": 1, "role": "suspect", "text": text, "sha256": ""})
    return [h.normalized for h in hits if h.type == kind]


# ---- split across messages ---------------------------------------------------------------------------

def test_a_phone_split_over_two_messages_is_joined_and_keeps_both_parts():
    c = conv(("suspect", "then msg our manager on whatsapp 9000 0"), ("suspect", "53183  this is manager number pls"))
    res = run_extraction(c)
    ph = [i for i in res.identifiers if i.type == "phone"]
    assert [i.normalized for i in ph] == ["+919000053183"]
    i = ph[0]
    assert i.label == "written_by_them" and i.raw == "9000 0 53183" and i.index == 1
    assert [(p.index, p.text) for p in i.parts] == [(1, "9000 0"), (2, "53183")]
    assert verify_result(c, res) == []                     # offsets, texts and SHA-256 of both parts check out


def test_a_bank_account_split_over_two_messages_is_joined_with_its_ifsc():
    c = conv(("suspect", "account 9000 0055"), ("suspect", "1234 IFSC SYNR0004321 name Ravi Traders"))
    got = found(c)
    assert ("bank_account", "900000551234") in got and ("ifsc", "SYNR0004321") in got
    assert verify_result(c, run_extraction(c)) == []


@pytest.mark.parametrize("pairs,why", [
    ((("suspect", "call 9000 0"), ("victim", "53183")), "different writers"),
    ((("suspect", "call 9000 0"), ("victim", "ok"), ("suspect", "53183")), "not next to each other"),
    ((("suspect", "my number 9000041414"), ("suspect", "2000 pls")), "the first message already holds a whole phone"),
    ((("suspect", "pay Rs 9000"), ("suspect", "0053183")), "a rupee amount, not a phone"),
    ((("suspect", "call 1234 5"), ("suspect", "678")), "the joined number is not a phone"),
    ((("suspect", "order 5 items"), ("suspect", "9 pcs")), "too few digits"),
])
def test_pieces_that_do_not_make_one_number_are_not_joined(pairs, why):
    c = conv(*pairs)
    assert [x for x in found(c) if x[0] in ("phone", "bank_account")] in ([], [("phone", "+919000041414")]), why
    assert not any(i.parts for i in run_extraction(c).identifiers), why


def test_pieces_typed_far_apart_are_not_joined():
    c = conv(("suspect", "call 9000 0"), ("suspect", "53183"), minutes=30)
    assert found(c, "phone") == []


def test_a_secret_in_a_piece_stops_the_join():
    c = conv(("suspect", "your otp 90000"), ("suspect", "53183"))
    assert found(c, "phone") == []


# ---- inside one message --------------------------------------------------------------------------------

def test_account_number_broken_over_lines():
    assert one("A/c 9000 1100\n2233 4455 IFSC SYNR0002200 Name X", "bank_account") == ["9000110022334455"]
    assert one("account number\n9000 3344\n5566\nIFSC SYNR0003344", "bank_account") == ["900033445566"]


def test_a_list_of_numbers_on_separate_lines_does_not_become_one_account():
    assert one("1500\n2000\n3000\nthanks", "bank_account") == []


def test_dotted_phone_only_after_a_country_code():
    assert one("WhatsApp +91.90000.55213", "phone") == ["+919000055213"]
    for text in ("build v3.2.1 now", "total 1.50.00 only", "date 20.12.2026", "ip 192.168.100.200"):
        assert one(text, "phone") == [], text


@pytest.mark.parametrize("text,expected", [
    ("call ஒன்பது பூஜ்யம் பூஜ்யம் பூஜ்யம் பூஜ்யம் நான்கு நான்கு இரண்டு ஒன்பது ஒன்பது", ["+919000044299"]),
    ("call nine zero zero zero zero four four two nine nine", ["+919000044299"]),
    ("number onbadhu poojyam poojyam poojyam poojyam naalu naalu rendu onbadhu onbadhu", ["+919000044299"]),
    ("nine zero zero zero zero four four two nine", []),                      # only nine words
    ("one two three four", []),
    ("I have nine one days and zero hope", []),
])
def test_a_phone_spoken_digit_by_digit(text, expected):
    assert one(text, "phone") == expected


def test_spoken_digits_do_not_break_tamil_amounts():
    assert one("ஒன்பது லட்சம் ரூபாய்", "phone") == []
    assert one("ஒன்பது லட்சம் ரூபாய்", "amount") == ["900000"]


@pytest.mark.parametrize("text,expected", [
    ("UPI synmegaloto at ybl pay", ["synmegaloto@ybl"]),
    ("send to ravi.kumar (at) okaxis", ["ravi.kumar@okaxis"]),
    ("send to syn99pay[at]ybl", ["syn99pay@ybl"]),
    ("pay at paytm counter", []),
    ("available at paytm today", []),
    ("meet me at ybl", []),
    ("name@domain", []),
    ("syn@kyc", []),
    ("syn@6pm", []),
])
def test_upi_with_at_written_as_a_word_and_the_look_alikes_that_must_not_match(text, expected):
    assert one(text, "upi") == expected


def test_a_real_looking_upi_with_an_unknown_handle_is_still_found():
    assert one("pay synravi221@xyzbank now", "upi") == ["synravi221@xyzbank"]


@pytest.mark.parametrize("text,expected", [
    ("IFSC SYNR0004321", ["SYNR0004321"]),
    ("IFSC synr0004321", ["SYNR0004321"]),
    ("IFSC: SYNR 0004321", ["SYNR0004321"]),
    ("ifsc code SYNR-0004321", ["SYNR0004321"]),
    ("SYNR 0004321", []),                        # no IFSC word, so a space-separated code is not read as one
    ("IFSC SYNR-ZONE-99", []),
    ("offer code SYNR2026", []),
    ("text 0123456 hmm", []),
])
def test_ifsc_in_broken_or_lowercase_forms_and_the_look_alikes(text, expected):
    assert one(text, "ifsc") == expected


def test_the_near_miss_numbers_stay_unextracted():
    for text in ("customer id 190005128", "consumer no 90000531839", "pin code 600042"):
        assert one(text, "phone") == [] and one(text, "bank_account") == [], text
