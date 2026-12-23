"""Stated-loss detection (rules only, no model).

A loss is stated when a *victim* message says money already left: "I paid", "sent 30k", "2,40,000 gone", "debited",
"anuppiten", "pay panniten", "kaasu poiduchu", "பணம் போச்சு", "அனுப்பிட்டேன்", "கட்டிட்டேன்" ...

Rules that keep it honest:
  * only messages whose role is `victim` (never the suspect, never the AI persona);
  * the phrase must be a *completed* event: future ("will send"), wishes, conditions ("if I pay"), questions
    ("Should I transfer?") and negations ("I have not paid") never count;
  * an amount must be named close to the phrase in the same message, or, when the message names no amount at all,
    in the previous victim message ("ok sending 45k" ... "done, sent");
  * the largest such amount wins, because victims often finish with a total ("total I lost 50k").

The phrase lists are word FAMILIES with spelling variants (Tanglish and Tamil are written many ways), not the exact
strings of any one chat.
"""
from __future__ import annotations

import re

from extraction.validators import fold_digits

# "lost" is not a money loss in "the Lost Ark", "soldiers lost their lives", "I lost my job"
_LOST_NOT = r"(?!\s+(?:their|his|her|my|our|the)\s+(?:lives|life|job|jobs|way|battle|battles|game|games|match|hope|faith|trust|mind|cool|temper|interest|chance|opportunity))"

# --- phrase families --------------------------------------------------------------------------------------------------
_EN_SUBJECT = re.compile(
    r"(?i)\b(?:i|we)\b[^.!?\n]{0,30}?\b(?:transferred|sent|paid|deposited|lost" + _LOST_NOT + r"|wired|remitted|gave|given|invested|"
    r"withdrew|handed|credited|put\s+in)\b")
# "paid 8k", "sent 30k on UPI", "already paid Rs 500": a past participle with no subject, amount straight after it
_EN_BARE_PAST = re.compile(r"(?i)(?:^|[\s.!?,;:(])(?:already\s+|just\s+|now\s+|total\s+|also\s+)?(?:paid|sent|transferred|deposited)\b")
_EN_GONE = re.compile(
    r"(?i)\b(?:gone|vanished|disappeared|(?<!the )lost" + _LOST_NOT + r"|stolen|looted|siphoned|swindled|cheated|scammed\s+of|robbed\s+of)\b")
_EN_DEBIT = re.compile(
    r"(?i)\bdebit(?:ed)?\b(?!\s+cards?)|\b(?:deducted|withdrawn|siphoned)\b|"
    r"\b(?:taken|cut|removed|transferred)\s+(?:out\s+)?(?:from|of)\s+my\b")

# "total 13000 loss", "loss of 40k": the noun, not a verb. "no loss" and "loss of weight / hair / life" are not money.
_EN_LOSS_NOUN = re.compile(r"(?i)(?<!\bno )(?<!profit or )(?<!profit and )(?<!profit/)\blosse?s?\b(?!\s+of\s+(?:weight|hair|life|lives|data|signal|appetite|sleep|memory|face|hope)|\s+to\b)")

_TANGLISH_SENT = re.compile(
    r"(?i)\banup{1,2}i(?:tt?|nn?)?(?:en|aen|ean)\b|"                       # anuppiten, anuppitten, anupinen
    r"\b(?:pay|payment|transfer|send|gpay|phonepe|paytm)\s+pann?(?:i|e)(?:t{1,2}|n)?(?:en|aen)\b|"   # pay panniten
    r"\bkatt?i(?:t{1,2}|n)(?:en|aen)\b|"                                    # kattitten, kattinen
    r"\b(?:kudu|kodu)(?:thu(?:t{1,2}|n)?|th)(?:en|aen)\b")                  # koduthuten, kuduthen
_TANGLISH_LOST = re.compile(r"(?i)\b(?:ilandh?u|ilanth?u)(?:t{1,2}|n)(?:en|aen)\b|\bye?mand?h?u(?:t{1,2}|d)(?:en|aen)\b")
_TANGLISH_GONE = re.compile(
    r"(?i)\b(?:poc?hu|poche|poachu|poyi?duchu|poi?duchu|poyi?ruchu|poi?ruchu|poyi?dichu|poi?dichu)\b|"
    r"\bka[lz]h?inj\w*|\bedu[th]{1,3}u?t{1,2}(?:aa|a)ng(?:a|aa)\b")          # kazhinjiduchu, eduthutaanga

_TAMIL_SENT = re.compile(
    r"(?:அனுப்பி|கட்டி|செலுத்தி|கொடுத்து|போட்டு)(?:ட்டேன்|விட்டேன்|ட்டோம்|விட்டோம்)|"
    r"அனுப்பி\s+விட்டேன்|"
    r"(?:அனுப்பினேன்|கட்டினேன்|செலுத்தினேன்|கொடுத்தேன்|அனுப்பினோம்|கட்டினோம்|செலுத்தினோம்|கொடுத்தோம்)|"
    r"(?:pay|payment|transfer|gpay|பே|பேமெண்ட்|பேமென்ட்|ட்ரான்ஸ்பர்|டிரான்ஸ்பர்)\s+பண்ணி(?:ட்டேன்|விட்டேன்)")
_TAMIL_LOST = re.compile(r"(?:இழந்தேன்|இழந்துவிட்டேன்|இழந்துட்டேன்|இழந்தோம்|ஏமாந்தேன்|ஏமாந்துட்டேன்|ஏமாந்துவிட்டேன்)")
_TAMIL_GONE = re.compile(
    r"போச்சு|போச்சி|போய்\s?விட்டது|போ(?:ய்|யி)(?:டு|ரு)ச்(?:சு|சி)|"
    r"கழி(?:ஞ்|ந்|க்கப்|ச்|த்)\S*|"
    r"எடு(?:த்து|த்தி)(?:ட்டாங்க|ட்டார்கள்|விட்டார்கள்|விட்டாங்க|ட்டார்)")

# a phrase is only an amount-bearing loss when an amount is this close (characters, either side)
_NEAR = 60
# a participle with no subject ("paid 8k") must have the amount right after it
_NEAR_BARE = 28

_FAMILIES: list[tuple[re.Pattern, int]] = [
    (_EN_SUBJECT, _NEAR), (_EN_GONE, _NEAR), (_EN_DEBIT, _NEAR), (_EN_LOSS_NOUN, _NEAR),
    (_TANGLISH_SENT, _NEAR), (_TANGLISH_LOST, _NEAR), (_TANGLISH_GONE, _NEAR),
    (_TAMIL_SENT, _NEAR), (_TAMIL_LOST, _NEAR), (_TAMIL_GONE, _NEAR),
]

# --- things that cancel a phrase ----------------------------------------------------------------------------------------
_NEGATION = re.compile(
    r"(?i)\b(?:not|never|won'?t|didn'?t|haven'?t|hasn'?t|hadn'?t|can'?t|cannot|couldn'?t|unable|no\s+longer)\b|"
    r"மாட்டேன்|இல்லை|இல்ல\b|பண்ணல|அனுப்பல|கட்டல|\b(?:pannala|anuppala|pannale|kattala|illa)\b")
_FUTURE_OR_WISH = re.compile(
    r"(?i)\b(?:if|will|would|shall|should|gonna|going\s+to|want\s+to|wanna|how\s+to|can\s+i|may\s+i|let\s+me|"
    r"about\s+to|planning\s+to|plan\s+to|after\s+i)\b")
# a full stop ends a sentence only when whitespace or the end follows it, and it does not belong to "Rs." / "INR." / "ரூ."
# ("Rs.5000", "ரூ.4500", "1.2L" are amounts, not sentence ends)
_STOP = r"(?<!\brs)(?<!\binr)(?<!ரூ)\.(?=\s|$)|[!?\n]"
_CLAUSE_BREAK = re.compile(r"(?i)" + _STOP + r"|[;,]|\bbut\b|\bhowever\b|\bthough\b|\bsince\b|ஆனால்|ஆனா\b|\baana(?:l)?\b")
_SENTENCE_BREAK = re.compile(r"(?i)" + _STOP)
_QUESTION_START = re.compile(
    r"(?i)^\W*(?:did|do|does|have|has|should|can|could|will|would|is|are|was|shall|may|how|what|why|when|if|whether)\b")


def _clause_before(text: str, start: int) -> str:
    """The clause the phrase sits in, up to the phrase (cut at . ! ? , ; or 'but')."""
    cut = 0
    for m in _CLAUSE_BREAK.finditer(text, 0, start):
        cut = m.end()
    return text[cut:start]


def _sentence(text: str, start: int, end: int) -> str:
    cut = 0
    for m in _SENTENCE_BREAK.finditer(text, 0, start):
        cut = m.end()
    nxt = _SENTENCE_BREAK.search(text, end)
    return text[cut:nxt.start() if nxt else len(text)]


def cancelled(text: str, start: int, end: int) -> bool:
    """True when the phrase at [start, end) is negated, still in the future, a wish, a condition or a question."""
    before = text[_clause_from(text, start):end]          # the clause up to the end of the phrase, phrase included
    after_m = _CLAUSE_BREAK.search(text, end)
    after = text[end:min(after_m.start() if after_m else len(text), end + 16)]
    if _NEGATION.search(before) or _NEGATION.search(after):
        return True
    if _FUTURE_OR_WISH.search(before):
        return True
    if _QUESTION_START.match(_sentence(text, start, end)):
        return True
    return False


# "the buyer says they already paid Rs 31,500", "my friend paid 45k, it's gone": somebody ELSE paid or lost. A phrase whose
# clause has another person as its subject and no first-person word does not count ("sir", "madam" are only polite
# words to the police, not subjects).
_OTHER_SUBJECT = re.compile(
    r"(?i)\b(?:they|he|she|you|it|buyer|seller|customer|someone|somebody|who|that|which|bank|company|person|"
    r"friend|frnd|friends|neighbou?r|relative|uncle|aunty?|brother|sister|bro|wife|husband|father|mother|mom|dad|"
    r"colleague|cousin|boss|others|people|avar|avanga|avan|ava|avaru)\b|"
    r"அவர்கள்|அவர்|அவங்க|அவன்|நண்பர்|நண்பன்|நண்பி|அண்ணன்|அக்கா|தம்பி|தங்கை|மாமா|உறவினர்|பக்கத்து")
_FIRST_PERSON = re.compile(r"(?i)\b(?:i|we|myself|naan|nan|naa|naanga)\b|நான்|நாங்கள்|நாங்க|நானே")


def _clause_from(text: str, start: int) -> int:
    cut = 0
    for m in _CLAUSE_BREAK.finditer(text, 0, start):
        cut = m.end()
    return cut


def _other_subject(text: str, start: int, end: int) -> bool:
    cut = _clause_from(text, start)
    return bool(_OTHER_SUBJECT.search(text[cut:start])) and not _FIRST_PERSON.search(text[cut:end])


def _amounts_of(hits, message_id: str) -> list:
    return [h for h in hits if h.type == "amount" and h.message_id == message_id]


# a sentence that opens with a total word and follows the loss sentence gives that loss its amount:
# "கட்டிட்டேன். மொத்தம் மூவாயிரம் ரூபாய்", "I paid. Total 30k".
_TOTAL_OPENER = re.compile(
    r"(?i)^\W*(?:(?:total|altogether|overall|in\s+all|all\s+together|motham|mottham|mothama)\b|மொத்தம்|மொத்தமா|சேர்த்து)")


def _total_next(text: str, end: int, own: list):
    """The amount in the sentence right after the phrase's sentence, if that sentence opens with a total word."""
    brk = _SENTENCE_BREAK.search(text, end)
    if not brk or not _TOTAL_OPENER.match(text[brk.end():brk.end() + 30]):
        return None
    stop = _SENTENCE_BREAK.search(text, brk.end() + 1)
    limit = stop.start() if stop else len(text)
    inside = [a for a in own if brk.end() <= a.start < limit]
    return min(inside, key=lambda a: a.start) if inside else None


_HARD_STOP = _SENTENCE_BREAK
_SOFT_STOP = re.compile(r"[,;]")


def _reachable(text: str, a: int, b: int) -> bool:
    """Can the phrase and the number (the stretch text[a:b] lies between them) belong to one statement? Never across a
    sentence end; across a comma or semicolon only when they are close together."""
    seg = text[a:b]
    if _HARD_STOP.search(seg):
        return False
    return not (_SOFT_STOP.search(seg) and len(seg) > 25)


# A plain 3-7 digit number ("I wired 50000", "kaasu poiduchu 15000") is an amount for THIS purpose when it sits right
# next to a completed-loss phrase. It must not be part of an identifier, or follow a secret/identifier word, or be a year.
_BARE = re.compile(r"(?<![\w.,:/\-@₹])(\d{3,7})(?![\w]|[.,:/\-]\d)")
_BARE_NOT_MONEY_BEFORE = re.compile(
    r"(?i)(?:otp|pin|cvv|cvc|code|password|pwd|ref|reference|id|no\.?|number|order|ticket|txn|utr|case|fir|"
    r"account|a/c|acc|flat|door|room|age|aged|year|years|in|since|during|from|of|on|jan|feb|mar|apr|may|jun|jul|aug|"
    r"sep|oct|nov|dec)[\s:#\-]*$")
_BARE_NEAR = 15


def _bare_amount(text: str, start: int, end: int, taken: list[tuple[int, int]]):
    """The plain number closest to the phrase (within _BARE_NEAR characters, same statement), as (value, s, e)."""
    best = None
    for m in _BARE.finditer(text):
        s_, e_ = m.start(1), m.end(1)
        if any(s_ < te and ts < e_ for ts, te in taken):
            continue                                       # part of a phone, account, reference, link ...
        if e_ <= start:
            gap = start - e_
            if gap > _BARE_NEAR or not _reachable(text, e_, start):
                continue
        elif s_ >= end:
            gap = s_ - end
            if gap > _BARE_NEAR or not _reachable(text, end, s_):
                continue
        else:
            continue
        if _BARE_NOT_MONEY_BEFORE.search(text[max(0, s_ - 14):s_]):
            continue
        if len(m.group(1)) == 4 and 1900 <= int(m.group(1)) <= 2039 and (text[max(0, s_ - 1):s_] == "(" or text[e_:e_ + 1] == ")"):
            continue                                        # "Land of the Lost (2009)": a year in brackets
        if len(m.group(1)) == 4 and 1990 <= int(m.group(1)) <= 2039 and re.search(r"(?i)\byears?\b|\bin\b|\bsince\b", text[max(0, s_ - 14):e_ + 8]):
            continue
        if best is None or gap < best[3]:
            best = (int(m.group(1)), s_, e_, gap)
    return best


def _phrases(text: str):
    """Yield (start, end, near) for every loss phrase in the text."""
    for rx, near in _FAMILIES:
        for m in rx.finditer(text):
            yield m.start(), m.end(), near
    for m in _EN_BARE_PAST.finditer(text):
        yield m.start(), m.end(), -_NEAR_BARE          # negative: the amount must come after the phrase


def find_loss(conv: dict, hits: list, secrets=()) -> dict | None:
    """The largest completed loss a victim states, with the evidence span; None if there is none."""
    best: dict | None = None
    prev_victim: dict | None = None
    for msg in conv["messages"]:
        if msg["role"] != "victim":
            continue
        text = fold_digits(msg["text"])
        own = _amounts_of(hits, msg["message_id"])
        taken = [(h.start, h.end) for h in hits if h.message_id == msg["message_id"] and h.type != "amount"]
        taken += [(sp.start, sp.end) for sp in secrets if sp.message_id == msg["message_id"]]   # never read a secret as money
        for start, end, near in _phrases(text):
            if cancelled(text, start, end):
                continue
            if _other_subject(text, start, end):
                continue
            value = a_start = a_end = None
            via = None
            if near < 0:                                    # "paid 8k": the amount must follow
                after = [a for a in own if end - 1 <= a.start <= end + abs(near) and _reachable(text, end, a.start)]
                if after:
                    a0 = min(after, key=lambda a: a.start - end)
                    value, a_start, a_end = int(a0.normalized), a0.start, a0.end
                else:
                    t0 = _total_next(text, end, own)
                    b0 = None if t0 else _bare_amount(text, start, end, taken)
                    if t0:
                        value, a_start, a_end = int(t0.normalized), t0.start, t0.end
                    elif b0 and b0[1] >= end:
                        value, a_start, a_end = b0[0], b0[1], b0[2]
            else:
                close = [a for a in own
                         if (a.start - end <= near and (a.start < end or _reachable(text, end, a.start)))
                         and (start - a.end <= near and (a.end > start or _reachable(text, a.end, start)))]
                if close:
                    a0 = min(close, key=lambda a: min(abs(a.start - end), abs(a.end - start)))
                    value, a_start, a_end = int(a0.normalized), a0.start, a0.end
                else:
                    t0 = _total_next(text, end, own)
                    b0 = None if t0 else _bare_amount(text, start, end, taken)
                    if t0:
                        value, a_start, a_end = int(t0.normalized), t0.start, t0.end
                    elif b0:
                        value, a_start, a_end = b0[0], b0[1], b0[2]
                    elif not own and prev_victim is not None:   # nothing named here: use the previous victim message
                        prev_amts = _amounts_of(hits, prev_victim["message_id"])
                        if prev_amts:
                            a0 = max(prev_amts, key=lambda a: a.end)
                            value, a_start, a_end = int(a0.normalized), a0.start, a0.end
                            via = prev_victim
            if value is None:
                continue
            cand = {"index": msg["index"], "message_id": msg["message_id"], "amount_inr": value,
                    "start": start, "end": end}
            if via is not None:
                cand.update({"amount_index": via["index"], "amount_message_id": via["message_id"],
                             "amount_start": a_start, "amount_end": a_end})
            if best is None or cand["amount_inr"] > best["amount_inr"]:
                best = cand
        prev_victim = msg
    return best
