"""Any PART of an Aadhaar number (masked or last digits) is a secret: it is redacted and never read as money."""
import json

import pytest

from extraction.guard import guard_secrets
from extraction.pipeline import run_extraction
from extraction.rules import SecretSpan, extract_message, scan_secrets


def msg(text, role="victim", index=1):
    return {"message_id": f"A-M{index:03d}", "index": index, "role": role, "text": text}


def secret_texts(text):
    return [text[s.start:s.end] for s in scan_secrets(msg(text)) if s.type == "aadhaar"]


@pytest.mark.parametrize("text,shown", [
    ("my Aadhaar 1234 5678 9012", "1234 5678 9012"), ("aadhaar no: 1234-5678-9012", "1234-5678-9012"),
    ("Aadhar 123456789012", "123456789012"), ("என் ஆதார் ௧௨௩௪ ௫௬௭௮ ௯௦௧௨", "௧௨௩௪ ௫௬௭௮ ௯௦௧௨"),
    ("XXXX XXXX 1234", "1234"), ("xxxx-xxxx-1234", "1234"), ("**** **** 1234", "1234"), ("•••• •••• 1234", "1234"),
    ("Aadhaar XXXX XXXX 1234", "1234"),
    ("Aadhaar ending 1234", "1234"), ("aadhaar ending in 1234", "1234"), ("last 4 digits of Aadhaar 1234", "1234"),
    ("my aadhaar last four digits: 1234", "1234"), ("Aadhaar no 1234 5678", "1234 5678"), ("Aadhaar 1234", "1234"),
    ("ஆதார் எண் கடைசி 4 இலக்கம் 1234", "1234"),
    ("1234 5678 9012 is my Aadhaar", "1234 5678 9012"), ("1234 is my aadhaar last four", "1234"),
    ("1234 5678 9012 my Aadhaar", "1234 5678 9012"), ("9012 was my aadhaar", "9012"), ("Aadhaar XXXX1234", "1234"),
    ("my Aadhaar: XXXX XXXX 1234", "1234"),
])
def test_every_visible_part_of_an_aadhaar_is_a_secret(text, shown):
    assert secret_texts(text) == [shown]


@pytest.mark.parametrize("text", [
    "Aadhaar update fee Rs 5000", "Aadhaar linking deadline 2026", "send Rs 1234 for Aadhaar", "my Aadhaar is lost",
    "order 1234 5678", "last 4 digits 1234", "XXXX is hidden", "card ending 1234",
    "A/c No XXXX2210 will be deactivated", "account XXXX2210", "XXXX1234 is your a/c",
    "the Aadhaar (Targeted Delivery) Act, 2016", "On 11 March 2016, the Aadhaar Act was passed", "Aadhaar Act, 2016. Aadhaar is the world's largest",
    "in 2016 Aadhaar became", "2016, Aadhaar", "2016 the Aadhaar",
])
def test_ordinary_numbers_near_the_word_aadhaar_or_masks_without_it_are_left_alone(text):
    assert secret_texts(text) == []


# ---- never read as money ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "என் Aadhaar 1234 5678 9012 அனுப்பிட்டேன்", "my Aadhaar 1234 5678 9012 I sent", "I sent Aadhaar 1234 5678 9012 sir",
    "Aadhaar XXXX XXXX 1234 anuppiten", "paid aadhaar ending 1234", "I sent my Aadhaar 123456789012",
])
def test_a_victim_sending_an_aadhaar_is_not_a_loss_of_its_digits(text):
    conv = {"conversation_id": "A", "platform": "whatsapp", "messages": [msg(text)]}
    r = run_extraction(conv)
    dump = r.model_dump_json()
    for g in ("1234", "5678", "9012", "123456789012"):
        assert g not in dump.replace("A-M001", ""), g
    assert r.outcome.money_lost is not True


def test_the_digits_do_not_appear_anywhere_in_the_result_even_in_evidence():
    conv = {"conversation_id": "A", "platform": "whatsapp", "messages": [
        msg("send your Aadhaar", "suspect", 1), msg("Aadhaar 1234 5678 9012 sent, also paid Rs 3000", "victim", 2)]}
    r = run_extraction(conv)
    dump = r.model_dump_json()
    assert all(g not in dump for g in ("1234", "5678", "9012"))
    assert r.outcome.money_lost is True and r.outcome.amount_inr == 3000


# ---- the guard is a safety net on its own -----------------------------------------------------------------------------------
def test_the_guard_drops_an_amount_that_is_a_piece_of_a_secret_and_clears_an_outcome_amount():
    from contracts.extraction import ExtractedIdentifier, ExtractionResult, Outcome
    text = "my Aadhaar 1234 5678 9012"
    conv = {"messages": [msg(text)]}
    secrets = [SecretSpan("aadhaar", "A-M001", 1, text.index("1234"), len(text))]
    ident = ExtractedIdentifier(type="amount", raw="9012", normalized="9012", label=None, source_role="victim",
                                message_id="A-M001", index=1, start=text.index("9012"), end=len(text),
                                evidence=text, sha256="x", found_by="rules", validation="valid")
    res = ExtractionResult(conversation_id="A", platform="whatsapp", mode="rules_only", model=None, processed_at="2026-12-23T00:00:00+05:30",
                           identifiers=[ident], outcome=Outcome(money_lost=True, amount_inr=9012, message_id="A-M001", index=1,
                                                                evidence="[REDACTED]", decided_by="rule"))
    out = guard_secrets(res, conv, secrets)
    assert out.identifiers == [] and out.outcome.amount_inr is None
    assert out.dropped["secret_in_output"] >= 2


def test_a_real_amount_in_another_message_is_not_touched():
    conv = {"conversation_id": "A", "platform": "whatsapp", "messages": [
        msg("Aadhaar 1234 5678 9012", "victim", 1), msg("I sent Rs 1234 to them", "victim", 2)]}
    r = run_extraction(conv)
    assert r.outcome.amount_inr == 1234


def test_the_guard_alone_scrubs_the_last_four_and_each_group_from_evidence_of_the_same_message():
    from contracts.extraction import ExtractionResult, Outcome
    text = "my Aadhaar 1234 5678 9012"
    conv = {"messages": [msg(text), msg("unrelated 9012 in another message", "suspect", 2)]}
    secrets = [SecretSpan("aadhaar", "A-M001", 1, text.index("1234"), len(text))]
    res = ExtractionResult(conversation_id="A", platform="whatsapp", mode="rules_only", model=None,
                           processed_at="2026-12-23T00:00:00+05:30",
                           outcome=Outcome(money_lost=None, message_id="A-M001", index=1,
                                           evidence="sent it, ends 9012 and starts 1234", decided_by="rule"))
    out = guard_secrets(res, conv, secrets)
    assert "9012" not in out.outcome.evidence and "1234" not in out.outcome.evidence
    other = res.model_copy(deep=True)
    other.outcome.index, other.outcome.message_id = 2, "A-M002"
    assert "9012" in guard_secrets(other, conv, secrets).outcome.evidence      # another message is left alone
