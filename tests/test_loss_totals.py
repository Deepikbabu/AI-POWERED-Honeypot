"""Stated loss: the total in the next sentence, the noun 'loss', and the wrong-amount / false-alarm cases found on holdout2."""
import pytest

from tests.test_loss import loss, v


# ---- a sentence that opens with a total word gives the loss its amount -----------------------------------------------------
@pytest.mark.parametrize("text,amount", [
    ("கட்டிட்டேன். மொத்தம் மூவாயிரம் ரூபாய். இன்னும் பரிசு வரல", 3000),
    ("I paid. Total 30000 rupees", 30000),
    ("I sent the money. Altogether Rs 12,500", 12500),
    ("anuppitten. motham 4500 rupees", 4500),
    ("I paid it. Overall 8k gone", 8000),
    ("paid the fees. In all 2500", 2500),
])
def test_total_sentence_after_the_loss(text, amount):
    assert v(text)["amount_inr"] == amount


def test_total_sentence_needs_a_total_word():
    assert v("I paid. The other thing costs 30000 rupees") is None or v("I paid. The other thing costs 30000 rupees")["amount_inr"] != 30000


def test_total_in_a_later_message_wins_over_the_first_payment():
    got = loss(("victim", "pay panniten 500"), ("suspect", "send more"), ("victim", "ippo total 13000 loss. help pannunga"))
    assert got["amount_inr"] == 13000


def test_first_payment_and_total_in_the_same_message():
    got = loss(("victim", "ayyo en account la irunthu 12,500 pochu!! pay pannitten 500 um"),
               ("victim", "ippo total 13000 loss"))
    assert got["amount_inr"] == 13000


# ---- the noun 'loss' --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text,amount", [
    ("ippo total 13000 loss", 13000), ("my loss is Rs 40,000", 40000), ("total loss of ₹50 lakh", 5_000_000),
    ("loss 25000 sir", 25000), ("I have a loss of 70k", 70000),
])
def test_loss_noun(text, amount):
    assert v(text)["amount_inr"] == amount


@pytest.mark.parametrize("text", [
    "no loss of money, but I am afraid", "there was no loss 5000", "a 121—116 loss to the Lakers", "and 10 assists in a 121—116 loss to the Los Angeles Lakers",
    "loss of weight 5000 steps", "if I get a loss of 5000 I will tell you", "will there be loss 5000?",
    "profit or loss, who knows 4000",                  # 'who' -> not the victim's statement
])
def test_loss_noun_not_a_loss(text):
    got = v(text)
    assert got is None, (text, got)


# ---- somebody else's loss, or no completed payment --------------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "my friend lost 15000 last month to same type fraud",
    "என் தம்பி போன மாசம் இதே மாதிரி 12000 இழந்தான்",
    "i will pay 5000 tomorrow", "should I send 5000?", "I can pay 5000 if you refund first",
    "i want to send 3000 but bank is closed", "ok sending 4000 now",
])
def test_not_a_stated_loss(text):
    assert v(text) is None


def test_a_suspect_message_never_counts():
    assert loss(("suspect", "I paid 5000 already, total loss 5000")) is None
