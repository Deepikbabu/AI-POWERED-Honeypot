"""Fix (d): amounts. 45k, 1.2L, rs45000, lakh/crore, Tamil prefix and digits, Tamil number words, and the look-alikes
(percentages, times, counts, resolutions, litres, dollar amounts) that must NOT be read as rupees."""
from __future__ import annotations

import hashlib

import pytest

from extraction import tamil_numbers as ta
from extraction.checks import verify_result
from extraction.pipeline import run_extraction
from extraction.rules import extract_message


def amounts(text):
    h, _ = extract_message({"message_id": "X-M001", "index": 1, "role": "victim", "text": text, "sha256": ""})
    return sorted(int(x.normalized) for x in h if x.type == "amount")


@pytest.mark.parametrize("text,expected", [
    ("rs45000", [45000]), ("Rs 45000", [45000]), ("Rs.2,500 sir", [2500]), ("₹ 4,50,000", [450000]), ("INR 45000", [45000]),
    ("Rs 45k", [45000]), ("₹2L", [200000]), ("Rs 1.2 lakh", [120000]), ("Rs. 5 crore", [50000000]),
    ("45000 rs", [45000]), ("45,000 rupees", [45000]), ("4500 ரூபாய்", [4500]),
    ("ரூ.4500", [4500]), ("ரூ 2999", [2999]), ("ரூ.25,00,000", [2500000]), ("ரூ.14,999", [14999]),
    ("ரூ ௪௫௦௦", [4500]),                                   # Tamil digits after the Tamil rupee sign
])
def test_amounts_with_a_currency_sign_or_word(text, expected):
    assert amounts(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("I sent 45k to him", [45000]), ("fee is 1.5k only", [1500]), ("withdrew 80k from my account", [80000]),
    ("pay 1.2L now", [120000]), ("account la irundhu 1.2L eduthutaanga sir", [120000]),
    ("loan up to 2 lakh", [200000]), ("pay only 1.2 lac now", [120000]), ("5 crore prize", [50000000]), ("3 lakhs", [300000]),
])
def test_amounts_written_with_k_L_or_lakh_and_no_currency_sign(text, expected):
    assert amounts(text) == expected


@pytest.mark.parametrize("text", [
    "she has 10k followers", "401k plan", "4K video recording", "I ran 5k today", "a 5L water can", "my 3L engine",
    "k", "5 K", "grade 12L",
])
def test_k_and_L_without_a_money_word_nearby_are_not_amounts(text):
    assert amounts(text) == []


@pytest.mark.parametrize("text,expected", [
    ("transfer pannitten 2,40,000", [240000]),                    # Indian grouping is distinctive: no context needed
    ("பணம் ௪௫,௦௦௦ அனுப்பினேன்", [45000]),                           # Tamil digits, western grouping, money word near
    ("paid 45,000 yesterday", [45000]),
])
def test_amounts_with_thousands_separators(text, expected):
    assert amounts(text) == expected


@pytest.mark.parametrize("text", [
    "population 2,356,000", "the peak is 8,840 m high", "5,600 km of levees", "$959,500 in 2004", "£5,000 and US$2,800",
    "1,254 cc engine",
    "salary $5,000 per month", "bonus £2,500 prize", "balance US$12,000 in account", "income $45,000 and bonus",
])
def test_grouped_numbers_that_are_counts_or_foreign_money_are_not_amounts(text):
    assert amounts(text) == []


@pytest.mark.parametrize("text,expected", [
    ("சரி 12000 அனுப்புங்க", [12000]), ("send 12000 now", [12000]), ("paid 4500 already", [4500]),
])
def test_a_bare_number_next_to_a_word_for_sending_money(text, expected):
    assert amounts(text) == expected


@pytest.mark.parametrize("text", [
    "send 121", "bhejein 121 par", "pay $300 fine", "send OTP 4821", "order no 12000", "send 12000 days", "send 12000%",
    "call at 10.30", "12%", "11.30 am", "Rs Kumar", "meet at 2:30 pm", "pin code 600042", "room 4500",
])
def test_bare_numbers_and_other_look_alikes_that_are_not_amounts(text):
    assert amounts(text) == []


def test_an_otp_next_to_send_is_a_secret_and_never_an_amount():
    res = run_extraction({"conversation_id": "T", "platform": "sms", "synthetic": True, "messages": [{
        "message_id": "T-M001", "index": 1, "ts": "2026-12-20T10:00:00+05:30", "role": "victim", "text": "send OTP 482913",
        "sha256": hashlib.sha256("send OTP 482913".encode()).hexdigest()}]})
    assert [i for i in res.identifiers if i.type == "amount"] == [] and "482913" not in res.model_dump_json()


# ---- Tamil number words ------------------------------------------------------------------------------

TAMIL_AMOUNTS = {
    "ஐம்பதாயிரம்": 50000, "நாற்பத்தொன்பதாயிரத்து ஐநூறு": 49500, "இருபத்தைந்தாயிரம்": 25000, "பத்தாயிரம்": 10000,
    "ஒரு லட்சம்": 100000, "ஒன்பது லட்சம்": 900000, "ஆயிரத்து ஐநூறு": 1500, "இரண்டு லட்சத்து ஐம்பதாயிரம்": 250000,
    "ஐநூறு ரூபாய்": 500, "தொண்ணூற்றொன்பதாயிரம்": 99000, "ஐந்து ஆயிரம்": 5000, "முப்பத்து மூன்று ஆயிரம்": 33000,
    "ஆயிரம் ரூபாய்": 1000, "ரூபாய் ஐம்பதாயிரம்": 50000, "பன்னிரண்டாயிரம்": 12000, "எழுபத்தைந்தாயிரம்": 75000,
    "இரண்டு கோடி": 20000000, "அறுபத்தொன்பது ஆயிரம்": 69000, "எண்பத்தெட்டாயிரம்": 88000, "பதினைந்தாயிரம்": 15000,
}


@pytest.mark.parametrize("words,value", list(TAMIL_AMOUNTS.items()))
def test_tamil_number_words(words, value):
    assert [v for _, _, v in ta.parse_amounts(words)] == [value]


@pytest.mark.parametrize("text", [
    "நூறு பேர்", "ஆயிரம் பேர்", "லட்சம் வேண்டும்", "நான் ஆறு மணிக்கு வருவேன்", "ஒன்பது பூஜ்யம்", "ஐந்து பேர் வந்தார்கள்", "கோடி நன்றி",
    "இருபது நிமிடம்", "ஆயிரம் நன்றி",
])
def test_tamil_words_that_are_not_money(text):
    assert ta.parse_amounts(text) == []


def test_tamil_amount_in_a_sentence_has_exact_offsets_and_passes_the_evidence_check():
    text = "நான் நாற்பத்தொன்பதாயிரத்து ஐநூறு ரூபாய் அனுப்பினேன் sir"
    c = {"conversation_id": "T", "platform": "whatsapp", "synthetic": True, "messages": [{
        "message_id": "T-M001", "index": 1, "ts": "2026-12-20T10:00:00+05:30", "role": "victim", "text": text,
        "sha256": hashlib.sha256(text.encode()).hexdigest()}]}
    res = run_extraction(c)
    am = [i for i in res.identifiers if i.type == "amount"]
    assert [i.normalized for i in am] == ["49500"] and text[am[0].start:am[0].end] == am[0].raw
    assert "நாற்பத்தொன்பதாயிரத்து ஐநூறு" in am[0].raw
    assert verify_result(c, res) == []


def test_the_tamil_table_is_built_not_guessed():
    # every fused thousand maps back to the number it was built from, and no two different values share a word
    assert ta.FUSED_THOUSANDS["ஐம்பதாயிரம்"] == 50000 and ta.SMALL["நாற்பத்தொன்பது"] == 49
    assert ta.SMALL["இருபத்தைந்து"] == 25 and ta.SMALL["தொண்ணூற்றொன்பது"] == 99
    assert all(1 <= v <= 999 for v in ta.SMALL.values())
