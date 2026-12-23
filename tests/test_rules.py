"""Stage A (rules) and the shared normalisers. No model anywhere."""
from __future__ import annotations

import pytest

from extraction.rules import extract_message, loss_statement, redact_text, scan_secrets
from extraction.validators import deobfuscate, fold_digits, validate_identifier


def msg(text, role="suspect", index=1):
    return {"message_id": f"T-M{index:03d}", "index": index, "role": role, "text": text}


def hits_of(text, role="suspect"):
    return extract_message(msg(text, role))[0]


def found(text, kind, role="suspect"):
    return [h.normalized for h in hits_of(text, role) if h.type == kind]


# ---- normalisers (validators.py) ------------------------------------------------------------------

def test_letter_o_in_a_phone_number():
    assert validate_identifier("phone", "9000O53183").normalized == "+919000053183"
    assert validate_identifier("phone", "+91-90000-5318o").normalized == "+919000053180"


def test_letter_o_is_not_touched_outside_phone_numbers():
    assert validate_identifier("phone", "Call me").validation == "invalid"
    assert validate_identifier("upi", "syn.o@ybl").normalized == "syn.o@ybl"


def test_tamil_digits():
    assert fold_digits("௯௦௦௦௦ ௬௧௨௩௪") == "90000 61234"
    assert validate_identifier("phone", "+91 ௯௦௦௦௦ ௬௧௨௩௪").normalized == "+919000061234"
    assert len(fold_digits("௧௨௩")) == 3                       # one character in, one out: offsets stay valid


def test_spaces_and_brackets_inside_values():
    assert validate_identifier("upi", "synvijay758 @ ybl").normalized == "synvijay758@ybl"
    assert validate_identifier("upi", "synvijay758 [at] ybl").normalized == "synvijay758@ybl"
    assert validate_identifier("email", "name [at] syn-shop [dot] example").normalized == "name@syn-shop.example"
    assert validate_identifier("website_url", "syn-shop[dot]example").normalized == "syn-shop.example"
    assert deobfuscate("a (dot) b") == "a.b"


def test_invalid_values_are_reported_not_repaired():
    v = validate_identifier("phone", "12345")
    assert v.validation == "invalid" and v.normalized is None
    assert validate_identifier("email", "offer@11.5").validation == "invalid"


# ---- finding values in messages ---------------------------------------------------------------------

def test_obfuscated_values_are_found_with_their_original_text():
    hs = hits_of("Pay to synvijay758 @ ybl or call 9000O53183 or +91 ௯௦௦௦௦ ௬௧௨௩௪.")
    raws = {(h.type, h.raw) for h in hs}
    assert ("upi", "synvijay758 @ ybl") in raws and ("phone", "9000O53183") in raws
    assert ("phone", "+91 ௯௦௦௦௦ ௬௧௨௩௪") in raws
    assert sorted(found("9000O53183 and ௯௦௦௦௦௬௧௨௩௪", "phone")) == ["+919000053183", "+919000061234"]


def test_offsets_point_at_the_original_text():
    text = "ஒன்று Pay to synvijay758 @ ybl now ₹௨,௫௦,௦௦௦"
    for h in hits_of(text):
        assert text[h.start:h.end] == h.raw
    assert "250000" in found(text, "amount")


@pytest.mark.parametrize("text,norm", [
    ("₹1,79,300", "179300"), ("Rs. 18,900", "18900"), ("INR 50000", "50000"), ("Rs 3.2 lakh", "320000"),
    ("2 crore rupees", "20000000"), ("ஒன்பது லட்சம் ரூபாய்", "900000"), ("₹10", "10")])
def test_amounts(text, norm):
    assert found(text, "amount") == [norm]


def test_a_number_after_a_rupee_sign_is_an_amount_not_a_phone():
    hs = hits_of("Earn ₹9583493758 daily")
    assert [h.type for h in hs] == ["amount"]


def test_account_numbers_phones_and_ifsc():
    assert found("Pay to A/C 9000 0055 1234, IFSC SYNR0000214", "bank_account") == ["900000551234"]
    assert found("Pay to A/C 9000 0055 1234, IFSC SYNR0000214", "ifsc") == ["SYNR0000214"]
    assert found("Pay to A/C 9000 0055 1234, IFSC SYNR0000214", "phone") == []
    assert found("Call me on 9000053183 please", "phone") == ["+919000053183"]
    assert found("my account is 9000053183", "bank_account") == ["9000053183"]
    assert found("account ending 4812", "bank_account") == ["4812"]


def test_wallet_that_fails_its_checksum_is_extracted_as_invalid():
    h = [x for x in hits_of("Send to this USDT wallet: TQ8m7F2pNorthStarDemoWallet19.") if x.type == "crypto_wallet"]
    assert len(h) == 1 and h[0].validation == "invalid" and h[0].normalized == "TQ8m7F2pNorthStarDemoWallet19"
    assert "checksum" in h[0].validation_note.lower() or "recognised" in h[0].validation_note.lower()


def test_urls_emails_handles_references():
    t = "See https://app.syn-x.example/login. Mail hr@syn-x.example. Telegram @syn_hr_desk. Use note NS-4821, Ticket 884291."
    assert found(t, "url") == ["https://app.syn-x.example/login"]
    assert found(t, "email") == ["hr@syn-x.example"]
    assert found(t, "handle") == ["@syn_hr_desk"]
    assert sorted(found(t, "reference")) == ["884291", "NS-4821"]
    assert found("download http://syn-rupeefast.example/rupeefast.apk", "app_name") == ["rupeefast"]


# ---- things that must NOT be found ----------------------------------------------------------------------

def test_prose_is_not_mistaken_for_identifiers():
    t = "Loan @11.5% interest. Offer@11.4 Lacs. COVID-19 and SEC-88. Priced @Rs.4150. word @ word. gmail.com@name"
    assert [h.type for h in hits_of(t) if h.type != "amount"] == []


def test_a_near_miss_value_is_a_different_value():
    assert found("pay synvijay785@ybl", "upi") == ["synvijay785@ybl"]
    assert found("pay synvijay758@ybl", "upi") != found("pay synvijay785@ybl", "upi")


def test_email_is_not_split_into_a_upi_id():
    assert found("mail rohan.mehta@marketplace-help.example", "upi") == []


# ---- labels ----------------------------------------------------------------------------------------------------

def test_only_suspect_written_values_get_the_label():
    t = "my number is 9000053183"
    assert hits_of(t, "suspect")[0].label == "written_by_them"
    for role in ("victim", "ai_persona", "officer"):
        h = hits_of(t, role)[0]
        assert h.label is None and h.source_role == role


# ---- secrets ------------------------------------------------------------------------------------------------------

def test_secret_values_are_found_and_redacted():
    m = msg("OTP 482913 vandhuruku. Card 4111 1111 1111 1111, CVV 123, PIN: 4321")
    kinds = {s.type for s in scan_secrets(m)}
    assert {"otp", "card_number", "cvv", "pin"} <= kinds
    out = redact_text(m["text"], [(s.start, s.end) for s in scan_secrets(m)])
    for v in ("482913", "4111", "123", "4321"):
        assert v not in out
    assert out.count("[REDACTED]") == 4


def test_a_secret_value_is_never_also_an_identifier():
    m = msg("your OTP is 482913, PIN 123456 and password: hunter22")
    hs, secrets = extract_message(m)
    assert hs == [] and {s.type for s in secrets} == {"otp", "pin", "password"}


def test_account_number_is_not_mistaken_for_aadhaar():
    assert not [s for s in scan_secrets(msg("A/C 9000 0055 1234")) if s.type == "aadhaar"]
    assert [s for s in scan_secrets(msg("Aadhaar 1234 5678 9012")) if s.type == "aadhaar"]


# ---- loss rule ---------------------------------------------------------------------------------------------------------

def conv_with(*pairs):
    return {"messages": [msg(t, r, i + 1) for i, (r, t) in enumerate(pairs)]}


def loss(*pairs):
    c = conv_with(*pairs)
    hs = [h for m in c["messages"] for h in extract_message(m)[0]]
    return loss_statement(c, hs)


@pytest.mark.parametrize("text,amount", [
    ("I transferred Rs 4,250.", 4250), ("My Rs 50,000 is gone.", 50000), ("a Rs 18,900 debit appeared", 18900),
    ("I got frightened and sent Rs 2,40,000 from my savings.", 240000), ("₹1,000 anuppitten", 1000),
    ("நான் ஒன்பது லட்சம் ரூபாய் அனுப்பிவிட்டேன்.", 900000)])
def test_a_stated_loss_is_detected(text, amount):
    assert loss(("victim", text))["amount_inr"] == amount


@pytest.mark.parametrize("text", [
    "I will not send Rs 5,000.", "I will not pay for recovery of Rs 3,000.", "I can't send Rs 500 now.",
    "Should I transfer Rs 4,000?", "நான் இனி ₹5,000 அனுப்ப மாட்டேன்.", "Naan innum Rs 500 pay pannala"])
def test_negated_or_future_statements_are_not_a_loss(text):
    assert loss(("victim", text)) is None


def test_only_the_victim_can_state_a_loss():
    assert loss(("suspect", "I transferred Rs 4,250.")) is None
    assert loss(("ai_persona", "I sent Rs 4,250.")) is None


def test_a_loss_needs_an_amount():
    assert loss(("victim", "I transferred the money.")) is None
