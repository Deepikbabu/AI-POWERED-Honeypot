"""Stated-loss detection: phrase families in English, Tanglish and Tamil, and what must NOT count."""
import pytest

from extraction.rules import extract_message, loss_statement


def msg(text, role="victim", index=1):
    return {"message_id": f"L-M{index:03d}", "index": index, "role": role, "text": text}


def loss(*pairs):
    conv = {"messages": [msg(t, r, i + 1) for i, (r, t) in enumerate(pairs)]}
    hits = [h for m in conv["messages"] for h in extract_message(m)[0]]
    return loss_statement(conv, hits)


def v(text):
    return loss(("victim", text))


# ---- stated losses -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text,amount", [
    # English: subject + verb
    ("I paid Rs 5000 already", 5000), ("I sent 45k just now", 45000), ("we transferred Rs 1,20,000", 120000),
    ("I deposited ₹3,000 as fee", 3000), ("I gave them 20000 rupees", 20000), ("I have lost Rs 75,000", 75000),
    ("I invested rs 10000 and it is gone", 10000), ("Yesterday I wired 50000 to that account", 50000),
    # English: no subject
    ("paid rs5000 already. balance showing but cant withdraw", 5000), ("sent 30k on UPI. send me proof", 30000),
    ("already paid 8k", 8000), ("just transferred Rs 4,250", 4250),
    # English: gone / lost / debit
    ("2,40,000 gone from my account", 240000), ("my money Rs 18,900 is gone", 18900), ("total lost 50k", 50000),
    ("Rs 1,299 was debited but no product", 1299), ("a Rs 18,900 debit appeared", 18900),
    ("Rs 7,000 deducted from my account", 7000), ("Rs 9,500 got withdrawn without OTP", 9500),
    ("Rs 6,000 was taken from my account", 6000), ("I was cheated of Rs 12,000", 12000),
    # Tanglish
    ("₹1,000 anuppitten", 1000), ("2000 anuppiten sir", 2000), ("rs 500 anupinen", 500), ("5000 pay panniten", 5000),
    ("payment pannitten 3000", 3000), ("Rs 4500 kattitten", 4500), ("kattiten 700", 700), ("10000 koduthuten", 10000),
    ("kaasu poiduchu 15000", 15000), ("Rs 25000 poyiduchu", 25000), ("account la irundhu 1.2L eduthutaanga", 120000),
    ("account la irundhu 20000 kazhinjiduchu", 20000), ("ellam pochu 5000", 5000), ("rs 3000 ilandhuten", 3000),
    ("40000 poiruchu sir", 40000),
    # Tamil script
    ("நான் ஒன்பது லட்சம் ரூபாய் அனுப்பிவிட்டேன்.", 900000), ("அனுப்பிட்டேன் ரூ.12000", 12000),
    ("கட்டிட்டேன் சார் ரூ.4500", 4500), ("ரூ.18,500 கழிஞ்சுடுச்சு!", 18500), ("பணம் ரூ 5000 போச்சு", 5000),
    ("ரூ.2,000 இழந்தேன்", 2000), ("5000 ரூபாய் செலுத்தினேன்", 5000), ("ரூ.8000 கொடுத்துட்டேன்", 8000),
    ("ரூ 3000 போய்டுச்சு", 3000), ("ரூ 3000 போயிடுச்சு", 3000), ("௪௫,௦௦௦ ரூபாய் அனுப்பிட்டேன்", 45000),
    ("மொத்தம் ரூ.14,999 போச்சு", 14999), ("ரூ.3,000 ஏமாந்துட்டேன்", 3000), ("ரூ.50000 எடுத்துட்டாங்க", 50000),
    ("பே பண்ணிட்டேன் ரூ 500", 500),
])
def test_a_stated_loss_is_detected(text, amount):
    got = v(text)
    assert got is not None and got["amount_inr"] == amount


def test_the_largest_amount_wins_because_victims_end_with_a_total():
    got = loss(("victim", "paid rs 4500 already"), ("suspect", "send more"), ("victim", "I sent 45k"),
               ("suspect", "..."), ("victim", "total I lost 49500 now"))
    assert got["amount_inr"] == 49500 and got["index"] == 5


def test_a_phrase_with_no_amount_uses_the_previous_victim_message():
    got = loss(("victim", "ok I will pay Rs 45,000 now"), ("suspect", "send the screenshot"), ("victim", "done, I sent it"))
    assert got["amount_inr"] == 45000 and got["index"] == 3
    assert got["amount_index"] == 1 and got["amount_message_id"] == "L-M001"


def test_the_previous_message_is_only_used_when_this_message_names_no_amount_at_all():
    got = loss(("victim", "I will pay 9000 now"), ("victim", "I sent Rs 500 only"))
    assert got["amount_inr"] == 500 and "amount_index" not in got


def test_only_the_previous_victim_message_counts_not_a_suspect_one():
    assert loss(("suspect", "send Rs 5,000"), ("victim", "done, I sent it")) is None


def test_the_amount_must_come_from_the_previous_victim_message_not_an_older_one():
    assert loss(("victim", "pay 9000?"), ("victim", "what is this"), ("victim", "I sent it")) is None


# ---- who says it -----------------------------------------------------------------------------------------------------------
def test_only_the_victim_can_state_a_loss():
    for role in ("suspect", "ai_persona", "officer"):
        assert loss((role, "I transferred Rs 4,250.")) is None
        assert loss((role, "2,40,000 gone from my account")) is None


@pytest.mark.parametrize("text", [
    "my friend paid 45k, it's gone", "en friend pay pannitu 45k poiduchu", "he sent Rs 5000 to them",
    "The person who messaged me says they already paid Rs 31,500.", "my uncle lost Rs 80,000 last year",
    "she transferred 3000 and got cheated", "நண்பர் ரூ.5000 போச்சு என்றார்",
    "my brother's Rs 9000 gone", "avanga 10000 eduthutaanga", "அக்கா ரூ 4000 போச்சு",
])
def test_somebody_elses_loss_is_not_the_victims(text):
    assert v(text) is None


def test_polite_words_to_the_police_are_not_other_people():
    assert v("sir I paid Rs 500")["amount_inr"] == 500
    assert v("ok sir sent 5000 now")["amount_inr"] == 5000
    assert v("madam Rs 5000 anuppitten")["amount_inr"] == 5000


# ---- what must not count ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    # negated
    "I have not paid Rs 5000", "I never sent Rs 500", "I didn't transfer Rs 2000", "I haven't lost any money, Rs 500 safe",
    "I can't send Rs 500 now.", "not yet paid 5000", "நான் இனி ₹5,000 அனுப்ப மாட்டேன்.", "Naan innum Rs 500 pay pannala",
    "5000 anuppala sir", "இன்னும் ரூ 5000 கட்டல",
    # future, wish, condition
    "I will pay Rs 5000 tomorrow", "I want to send Rs 4000", "if I paid Rs 500 will I get it back", "I am going to send 5000",
    "should I send Rs 5000", "how to pay Rs 3000", "I'm about to send 5000", "let me pay Rs 500 first",
    "I will send 45k now first", "ok I send 45k now first. account number?",
    # questions
    "Should I transfer Rs 4,000?", "Did I lose Rs 5000?", "Is my Rs 5000 gone?", "Have I paid Rs 500 already?",
    "Can I get back the Rs 3000 I paid?", "What if I sent Rs 5000?",
    # no amount close to the phrase
    "I transferred the money.", "I sent the screenshot to you, the fee is Rs 5000 you said",
    "I lost my job last year and my phone is old, anyway the plan costs 5000 per month and I think about it later and so on",
    "கட்டிட்டேன் சார்", "அனுப்பிட்டேன்", "kaasu poiduchu", "I paid already",
    # words that look like a loss but are not
    "my debit card 5000 limit", "debit card Rs 5000 limit", "install panniten. approve aagiduchu 80k nu vandhuruku",
    "click panniten sir 5000 nu kekuthu", "salary 30k", "balance 5000", "they asked 50000",
])
def test_it_is_not_a_stated_loss(text):
    assert v(text) is None, text


def test_a_negation_in_another_clause_does_not_cancel_the_loss():
    assert v("I sent Rs 5000 already, but I will not send more")["amount_inr"] == 5000
    assert v("I sent Rs 5000 already. I will not pay more.")["amount_inr"] == 5000
    assert v("paid 5000 but not the rest")["amount_inr"] == 5000


def test_the_amount_must_be_close_to_the_phrase():
    far = "I paid the electricity bill yesterday and then I went to the market with my family to buy vegetables and rice, Rs 5000 only"
    assert v(far) is None


def test_the_subjectless_form_needs_the_amount_right_after_the_verb():
    assert v("paid it. Rs 5000 was the fee, said you") is None


def test_the_word_card_after_debit_is_not_a_debit_event():
    assert v("my debit card Rs 5000 daily limit") is None
    assert v("my debit card was debited Rs 5000")["amount_inr"] == 5000


# ---- false-positive families found by running the rule on public text (a stress test, not a real use) ----------------------
@pytest.mark.parametrize("text", [
    "Land of the Lost (2009) was a film", "Raiders of the Lost Ark (1981) Main article", "27,000 French soldiers lost their lives",
    "paid 25,000 soldiers to fight", "I lost my job in 2020 and I earn 5000", "we lost our way 5000 steps",
    "I lost my job (2019)", "500,000 personnel lost", "9,000 verses were paid",
])
def test_titles_years_lives_and_head_counts_are_not_a_loss(text):
    assert v(text) is None


def test_a_forwarded_bank_debit_alert_is_a_loss_when_a_victim_writes_it():
    assert v("INR 6075 debited from HDFC Bank A/C XX13406")["amount_inr"] == 6075
    assert loss(("suspect", "INR 6075 debited from HDFC Bank A/C XX13406")) is None


@pytest.mark.parametrize("text,amount", [
    ("I wired 50000", 50000), ("2000 anuppiten", 2000), ("kaasu poiduchu 15000", 15000), ("ellam pochu 5000", 5000),
])
def test_a_plain_number_next_to_a_loss_phrase_is_the_amount(text, amount):
    assert v(text)["amount_inr"] == amount


@pytest.mark.parametrize("text", [
    "I sent otp 482913", "I paid, my number is 9000012345", "I sent the code 5821 to him", "I lost it near door 1204",
    "I sent order 123456", "I sent it to account 3456", "paid in 2024 for 3 months",
])
def test_a_plain_number_that_is_a_secret_an_id_or_a_year_is_not_the_amount(text):
    assert v(text) is None, text


@pytest.mark.parametrize("text", [
    "tell me what to do if I paid Rs 5000 by mistake", "I would have sent Rs 500 but the app failed",
    "I want to know whether I lost Rs 5000", "I am planning to say I sent 5000 to them", "let me check if I paid Rs 3000 already",
    "how to get back the money if I transferred Rs 4000",
])
def test_a_past_phrase_inside_a_condition_or_wish_is_not_a_stated_loss(text):
    assert v(text) is None, text
