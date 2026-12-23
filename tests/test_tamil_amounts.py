"""Tamil number words: the fixes found while writing docs/tamil_number_words_check.md, and the document itself."""
import pytest

from extraction.rules import extract_message
from extraction.tamil_numbers import parse_amounts
from scripts import gen_tamil_number_doc as doc


def amounts(text):
    m = {"message_id": "A-M001", "index": 1, "role": "suspect", "text": text}
    return sorted(int(h.normalized) for h in extract_message(m)[0] if h.type == "amount")


def test_the_generated_document_is_up_to_date_and_every_row_checks_out():
    text = doc.build()                      # raises if any row's value is not what the extractor reads
    assert doc.OUT.read_text(encoding="utf-8") == text, "run scripts/gen_tamil_number_doc.py"
    assert text.count("\n| ") > 300


# ---- a tens word followed by a fused unit-thousand ------------------------------------------------------------------------
@pytest.mark.parametrize("text,value", [
    ("எழுபத்து ஐந்தாயிரம் ரூபாய்", 75000), ("இருபத்து ஆறாயிரம் ரூபாய்", 26000), ("முப்பத்தி இரண்டாயிரம்", 32000),
    ("அறுபத்து ஒன்பதாயிரம்", 69000), ("எண்பத்தி எட்டாயிரம் ரூபாய்", 88000),
    ("இருபத்தி ஐந்து ஆயிரம்", 25000), ("ஐம்பதாயிரம்", 50000), ("இருபத்தைந்து ஆயிரம்", 25000),
])
def test_a_tens_word_in_front_of_a_fused_thousand_adds_up(text, value):
    assert amounts(text) == [value]


# ---- half and quarter forms ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text,value", [
    ("ஒன்றரை லட்சம்", 150000), ("இரண்டரை லட்சம் ரூபாய்", 250000), ("அரை லட்சம்", 50000), ("கால் லட்சம்", 25000),
    ("ஒன்றரை ஆயிரம் ரூபாய்", 1500), ("மூன்றரை கோடி", 35000000), ("அரை கோடி", 5000000),
])
def test_half_and_quarter_forms_in_front_of_a_multiplier_are_read(text, value):
    assert amounts(text) == [value]


@pytest.mark.parametrize("text", ["அரை ரூபாய்", "அரை", "ஒன்றரை", "அரை அரை லட்சம்", "கால் மணி"])
def test_a_half_form_with_no_multiplier_is_not_an_amount(text):
    assert amounts(text) == []


# ---- digits followed by a Tamil multiplier word --------------------------------------------------------------------------------
@pytest.mark.parametrize("text,value", [
    ("5 லட்சம்", 500000), ("50 ஆயிரம் அனுப்பினேன்", 50000), ("2 கோடி", 20000000), ("ரூ 5 லட்சம்", 500000),
    ("₹2 கோடி வென்றுள்ளீர்கள்", 20000000), ("2.5 லட்சம் போச்சு", 250000), ("10 லட்சம்", 1000000), ("5 இலட்சம்", 500000),
    ("௫ லட்சம் அனுப்பினேன்", 500000), ("௫௦ ஆயிரம் கட்டினேன்", 50000), ("ரூ.50 ஆயிரம்", 50000),
])
def test_digits_with_a_tamil_multiplier_word_are_read(text, value):
    assert value in amounts(text)
    assert max(amounts(text)) == value, "a shorter overlapping read must not win"


# ---- head counts are not money -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "ஐம்பது ஆயிரம் பேர்", "50 ஆயிரம் பேர் வந்தனர்", "5 லட்சம் மக்கள்", "2 கோடி நபர்கள்", "ஆயிரம் மாணவர்கள்", "நூறு பேர்",
    "இரண்டு லட்சம் வாக்குகள்", "ஐம்பது ஆயிரம் வீரர்கள்", "3 ஆயிரம் ஆண்டுகள்",
])
def test_a_head_count_in_tamil_is_not_an_amount(text):
    assert amounts(text) == []


@pytest.mark.parametrize("text,value", [
    ("ஐம்பது ஆயிரம் ரூபாய் பேர் இல்லை", 50000), ("ரூ 5 லட்சம் மக்கள்", 500000),
])
def test_a_rupee_word_or_sign_makes_it_money_even_with_a_count_word_after(text, value):
    assert value in amounts(text)


# ---- things that must stay unread --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text", ["ஆயிரம்", "லட்சம்", "கோடி", "ஐநூறு", "ஐம்பது ரூபாய்", "ஒன்று", "pathu ayiram rupai", "aimbathu ayiram"])
def test_these_are_not_amounts(text):
    assert amounts(text) == []


def test_parse_amounts_returns_the_character_span_of_the_words():
    t = "நான் நாற்பத்தொன்பதாயிரத்து ஐநூறு ரூபாய் அனுப்பினேன்"
    (s, e, v), = parse_amounts(t)
    assert v == 49500 and t[s:e] == "நாற்பத்தொன்பதாயிரத்து ஐநூறு ரூபாய்"
