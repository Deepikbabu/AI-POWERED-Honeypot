"""Amounts: bare numbers with payment context in the same or the previous message, '35k' with loss words,
irregular Tamil thousands, and an OTP word that must not swallow a number in the next sentence."""
import re

import pytest

from extraction.rules import extract_conversation, extract_message, scan_secrets


def amounts(text, prev="", role="suspect"):
    m = {"message_id": "A-M001", "index": 2, "role": role, "text": text}
    return sorted(int(h.normalized) for h in extract_message(m, prev)[0] if h.type == "amount")


# ---- bare 4-7 digit numbers: payment context in the same message ----------------------------------------------------
@pytest.mark.parametrize("text,expected", [
    ("pay 2500 today", [2500]),
    ("you need to pay the fee soon, it is 15000", [15000]),
    ("i took only 3000 only. app deducted fees already", [3000]),
    ("my friend lost 15000 last month", [15000]),
    ("ippo total 13000 loss", [13000]),
    ("₹5000 போட்டா ஒரு வாரத்துல 20000 ஆகும்", [5000, 20000]),
    ("என் தம்பி 12000 இழந்தான். கட்ட மாட்டேன்", [12000]),
    ("profit will be 45000 in a week, invest first", [45000]),
    ("amount credited 12345 to you", [12345]),
])
def test_bare_number_with_payment_word_in_message(text, expected):
    assert amounts(text) == expected


@pytest.mark.parametrize("text", [
    "i have 15000 followers",                           # no payment word
    "the number is 55012",
    "call 18001234 for help, pay later",                # phone short code
    "pay by 2026",                                      # a year
    "send it before 2030",
    "i will pay at 1030 am",                            # a time
    "pay to a/c 9000 1234",                             # digit groups of a longer number
    "send to account 3456",
    "pay the fee, pincode 600001",
    "ref no 55123, pay now",
    "pay 4500 people",                                  # a count of people
    "pay now ticket 7788",
    "the fee is due, 9000 1234",                        # digit groups of a longer number, no word before them
    "fee due. 5521-8830 is my number",
    "fee due, call 8830 5521 now",
    "paid the fee, then 1234 5678 9012 3456",
    "cyber crime 1930 ku report panren. payments failed also",   # helpline number: a year-like number
    "pay the fee. in 1802 the british came",                  # a year in prose
    "send a message to 57333 and pay later",                  # SMS short code after "to"
    "sms JOB to 65656, fee applies",
    "paid on 12 May 1797 (fee)",
    "fee due 1500-1800 per month range",                       # a range is not one amount
    "fee is due, it is 150000",                                # 6-7 digit numbers need the payment word right next to them
    "i lost money last week. we walked a very long way down the main road, 1500 ok",   # payment word too far away
    "pay today, the payment in 1250 BC was",
])
def test_bare_number_not_money(text):
    number = int(re.search(r"\d{4,7}", text).group(0))
    assert number not in amounts(text), (text, amounts(text))


# ---- the message just before supplies the context ----------------------------------------------------------------
def test_previous_message_gives_context():
    assert amounts("ok i gave 3000", prev="you must pay the registration fee") == [3000]
    assert amounts("ok i gave 3000", prev="how are you today") == []
    assert amounts("3000 only", prev="the fee is small") == [3000]


def test_conversation_passes_previous_message():
    conv = {"conversation_id": "C", "messages": [
        {"message_id": "C-M001", "index": 1, "role": "suspect", "text": "pay the registration fee now"},
        {"message_id": "C-M002", "index": 2, "role": "victim", "text": "ok i gave 3000"}]}
    hits, _ = extract_conversation(conv)
    assert [h.normalized for h in hits if h.type == "amount"] == ["3000"]


def test_number_continuing_a_split_number_is_not_money():
    conv = {"conversation_id": "C", "messages": [
        {"message_id": "C-M001", "index": 1, "role": "suspect", "text": "pay fee, call or whatsapp 9000 0"},
        {"message_id": "C-M002", "index": 2, "role": "suspect", "text": "53183 sorry network problem"}]}
    hits, _ = extract_conversation(conv)
    assert not [h for h in hits if h.type == "amount"]


# ---- 35k and friends -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text,expected", [
    ("ennala mudiyathu. total 35k poiduchu", [35000]),
    ("35k gone", [35000]),
    ("they cheated me of 12k", [12000]),
    ("scammed 2.5k", [2500]),
    ("போச்சு 40k", [40000]),
    ("lost 35k", [35000]),
])
def test_k_amount_with_loss_words(text, expected):
    assert amounts(text, role="victim") == expected


@pytest.mark.parametrize("text", ["it has 35k followers", "my total 35k views", "the video is 4k", "401k plan"])
def test_k_not_money(text):
    assert amounts(text) == []


# ---- irregular Tamil thousands -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text,value", [
    ("மூவாயிரம் ரூபாய்", 3000), ("ஐயாயிரம் ரூபாய் அனுப்பினேன்", 5000), ("ஓராயிரம் ரூபாய்", 1000),
    ("நாலாயிரம் ரூபாய் கட்டினேன்", 4000), ("பதின்மூவாயிரம் ரூபாய்", 13000), ("மூவாயிரத்து ஐநூறு ரூபாய்", 3500),
    ("ஐயாயிரத்து இருநூறு ரூபாய்", 5200), ("இருபத்து மூவாயிரம் ரூபாய்", 23000), ("மூவாயிரம் பேர்", None),
])
def test_irregular_tamil_thousands(text, value):
    got = amounts(text)
    assert got == ([value] if value else [])


# ---- the OTP word must not swallow a number in the next sentence ---------------------------------------------------------
@pytest.mark.parametrize("text,secret", [
    ("i dont share otp. my friend lost 15000 last month", False),
    ("never share otp! he paid 4500 yesterday", False),
    ("otp? i sent Rs 5000 already", False),
    ("send otp 482913", True),
    ("otp is 482913", True),
    ("otp. 482913", True),                                  # no money word before the number: still redacted
    ("share your otp. then you get 4829", True),
])
def test_otp_gap(text, secret):
    got = [s for s in scan_secrets({"message_id": "O-M001", "index": 1, "role": "victim", "text": text}) if s.type == "otp"]
    assert bool(got) is secret


def test_amount_is_kept_when_not_an_otp():
    assert amounts("i dont share otp. my friend lost 15000 last month", role="victim") == [15000]
