"""Stage A: deterministic extraction (regex + the shared validators). No model, no network.

Every hit records the text exactly as written (`raw`), the clean form (`normalized`), where it is
(`message_id`, `index`, `start`/`end` offsets into the ORIGINAL message text) and the SHA-256 of that
message. Digits in other scripts (Tamil, ...) are folded to ASCII before matching; folding keeps one
character per character, so offsets stay valid.

Only values written in a `suspect` message get the label `written_by_them`. Values from `victim`,
`ai_persona` or `officer` messages are kept with their `source_role` but carry no label, so they can
never be mistaken for a suspect identifier.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from extraction.loss import find_loss
from extraction.tamil_numbers import COUNT_NOUN_PREFIXES, parse_amounts as parse_tamil_amounts
from extraction.validators import fold_digits, normalize_url, validate_identifier

# ---- result types ------------------------------------------------------------------


@dataclass
class Hit:
    type: str
    raw: str
    normalized: str | None
    message_id: str
    index: int
    source_role: str
    start: int
    end: int
    sha256: str
    validation: str = "valid"           # valid | invalid | unchecked | partial
    validation_note: str = ""
    synthetic: bool = False
    label: str | None = None            # "written_by_them" only for suspect-written values
    found_by: str = "rules"
    role: str | None = None             # what the value is used for (set by the model stage)
    partial: bool = False
    extra: dict = field(default_factory=dict)


@dataclass
class SecretSpan:
    type: str                           # otp | pin | cvv | password | card_number | aadhaar | pan | recovery_code
    message_id: str
    index: int
    start: int                          # span of the secret VALUE only
    end: int


# ---- small helpers -----------------------------------------------------------------

_HANDLE_STOPLIST_FILE = Path(__file__).resolve().parent.parent / "config" / "handle_stoplist.txt"


@lru_cache(maxsize=1)
def handle_stoplist() -> frozenset[str]:
    """Generic words that are not handles ("@admin", "@everyone"), read from config/handle_stoplist.txt."""
    if not _HANDLE_STOPLIST_FILE.exists():
        return frozenset()
    return frozenset(ln.strip().lstrip("@").lower() for ln in _HANDLE_STOPLIST_FILE.read_text(encoding="utf-8").splitlines()
                     if ln.strip() and not ln.lstrip().startswith("#"))


def message_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# PSP handles that may appear after `@` in a UPI ID. Used when the value is written with spaces
# (`name @ ybl`): without a known handle, "word @ word" in prose would be a false match.
KNOWN_PSP = {
    "ybl", "ibl", "axl", "okaxis", "okhdfcbank", "oksbi", "okicici", "paytm", "apl", "upi", "sbi",
    "icici", "hdfcbank", "axisbank", "pnb", "boi", "cnrb", "kotak", "barodampay", "fbl", "rbl",
    "idfcfirst", "indus", "federal", "airtel", "jio", "freecharge", "postbank", "yapl", "ikwik", "abfspay",
}
REMOTE_ACCESS_APPS = {"anydesk": "anydesk", "teamviewer": "teamviewer", "quicksupport": "quicksupport",
                      "rustdesk": "rustdesk", "airdroid": "airdroid", "ultraviewer": "ultraviewer"}
BARE_DOMAIN_TLDS = "example|com|in|net|org|co|xyz|top|online|site|info|shop|store|app|me|cc"

_CURRENCY_BEFORE = re.compile(r"(?i)(?:₹|\brs\.?|\binr|ரூ\.?)\s*$")
_ACCOUNT_WORDS = re.compile(r"(a/c|a\.c\b|\bacc\b|acct|account|bank ac|கணக்கு|खाता)", re.I)
# words that say "this number is where money moved": an account, not a card, when no card word is near
_TXN_WORDS = re.compile(r"(?i)\b(?:debited|credited|debit(?:ed)?\s+(?:from|in)|credit(?:ed)?\s+(?:to|in)|withdrawn\s+from|transferred\s+to|deposited\s+(?:in|to))\b")
_REF_WORDS_NEAR = re.compile(r"(?i)\b(?:ref(?:erence)?|utr|rrn|txn|transaction|order|id)\b")
_AADHAAR_WORDS = re.compile(r"(aadhaar|aadhar|ஆதார்|आधार)", re.I)

_UPI_PSP = "|".join(sorted(KNOWN_PSP, key=len, reverse=True))

# ---- regexes (all run on the digit-folded text) --------------------------------------

_URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)[A-Za-z0-9\-._~:/?#@!$&*+=%]+")
# a link written without http(s):// but with a path: "syn-shopzone.example/pay". A bare host with no path stays a domain.
_URL_PATH_RE = re.compile(
    rf"(?i)(?<![\w@./\-:])((?:[a-z0-9][a-z0-9\-]*\.)+(?:{BARE_DOMAIN_TLDS}))(?![a-z0-9\-])(/[A-Za-z0-9\-._~:/?#@!$&*+=%]*)")
# "[dot]", "(dot)", "{dot}" and the plain word " dot " written instead of the dot of a host name
_DOT_BRACKET_RE = re.compile(r"(?i)\s*[\[({]\s*dot\s*[\])}]\s*")
_DOT_WORD_RE = re.compile(rf"(?i)(?<=[a-z0-9\-])\s+dot\s+(?=(?:{BARE_DOMAIN_TLDS})(?![a-z0-9\-]))")
_EMAIL_RE = re.compile(
    r"[A-Za-z0-9._%+\-]+(?:@|\s*[\[({]\s*at\s*[\])}]\s*)[A-Za-z0-9\-]+"
    r"(?:(?:\.|\s*[\[({]\s*dot\s*[\])}]\s*)[A-Za-z0-9\-]+)+", re.I)
_UPI_PLAIN_RE = re.compile(
    r"(?<![\w.@\-])([A-Za-z0-9][A-Za-z0-9._\-]{1,48})@([A-Za-z][A-Za-z0-9]{1,20})(?![\w@\-]|\.[A-Za-z0-9])")
_UPI_SPACED_RE = re.compile(
    rf"(?<![\w.@\-])([A-Za-z0-9][A-Za-z0-9._\-]{{1,48}})\s?@\s?({_UPI_PSP})(?![\w@\-]|\.[A-Za-z0-9])", re.I)
_HANDLE_RE = re.compile(r"(?<![\w@./])@([A-Za-z][A-Za-z0-9_.]{2,31})")
_IFSC_RE = re.compile(r"(?<![A-Za-z0-9])[A-Z]{4}0[A-Z0-9]{6}(?![A-Za-z0-9])")
_NUMRUN_RE = re.compile(r"(?<![\w+@./\-])\+?[0-9Oo][0-9Oo \-\r\n]{7,24}[0-9Oo](?![\w@])")
# "+91.90000.55213": dots between groups are accepted only after an explicit +country code (version numbers,
# decimals and dates must not become phones)
_NUMRUN_DOT_RE = re.compile(r"(?<![\w+@./\-])\+[0-9]{1,3}(?:\.[0-9Oo]{2,6}){2,4}(?![\w@]|\.[0-9])")
# "synmegaloto at ybl", "name (at) ybl", "name[at]ybl": only with a known PSP handle, and the name must look like an ID
# (digit, dot, underscore, hyphen or the synthetic 'syn' start) so "pay at paytm" is not an ID
_UPI_AT_RE = re.compile(
    rf"(?<![\w.@\-])([A-Za-z0-9][A-Za-z0-9._\-]{{1,48}})\s*(?:\(at\)|\[at\]|\bat\b)\s*({_UPI_PSP})(?![\w@\-]|\.[A-Za-z0-9])", re.I)
# an IFSC written in lower case or with a space/hyphen after the bank letters: only right after the word IFSC
# (a space or hyphen may sit after the bank letters and/or after the 0: "SYNR0 556677", "synr 0 004512")
_IFSC_LOOSE_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]{4})[ \-]?0[ \-]?([A-Za-z0-9]{6})(?![A-Za-z0-9])")
_IFSC_WORD = re.compile(r"(?i)(?:ifsc|ifs\s*code|bank\s*code)")
_ACCT_ENDING_RE = re.compile(r"(?i)\b(?:account|a/c)\s+(?:number\s+)?ending\s+(?:in\s+|with\s+)?(\d{4})\b")
_WALLET_STRICT_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:0x[0-9a-fA-F]{40}|T[1-9A-HJ-NP-Za-km-z]{33}|bc1[a-z0-9]{25,60}|[13][1-9A-HJ-NP-Za-km-z]{25,34})(?![A-Za-z0-9])")
_WALLET_CTX_RE = re.compile(
    r"(?i)\b(?:wallet|usdt|trc-?20|erc-?20|btc|bitcoin|ethereum|crypto(?:currency)?\s+address|address)\b[^A-Za-z0-9\n]{0,25}"
    r"([A-Za-z0-9]{26,64})(?![A-Za-z0-9])")
# a currency sign or word in front of the number: ₹ / Rs / Rs. / INR / ரூ / ரூ.   (also "rs45000", "Rs 45k", "₹2L")
_AMOUNT_SYMBOL_RE = re.compile(
    r"(?i)(?:₹|\brs\.?|\binr\b|ரூ\.?)\s*(\d[\d,]*(?:\.\d+)?)(?:\s*(lakhs?|lacs?|crores?|thousand)\b|(k|l|cr)\b)?")
# the currency word after the number: "45000 rs", "45,000 rupees", "4500 ரூபாய்"
_AMOUNT_WORD_RE = re.compile(
    r"(?i)(?<![\w.,])(\d[\d,]*(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|thousand)?\s*(?:rupees?\b|rs\b|inr\b|ரூபாய்|ரூ(?![\u0B80-\u0BFF]))")
# digits followed by a Tamil multiplier word: "5 லட்சம்", "50 ஆயிரம்", "ரூ 2 கோடி" (not before a word for people: "50 ஆயிரம் பேர்")
_TAMIL_MULT_WORDS = {"ஆயிரம்": 1_000, "ஆயிரத்து": 1_000, "லட்சம்": 100_000, "இலட்சம்": 100_000, "லட்சத்து": 100_000,
                     "இலட்சத்து": 100_000, "கோடி": 10_000_000, "கோடியே": 10_000_000}
_TAMIL_COUNT_AFTER = re.compile(r"\s*(?:" + "|".join(COUNT_NOUN_PREFIXES) + r")")
_NUM = r"\d[\d,]*(?:\.\d+)?"
_AMOUNT_DIGIT_TAMIL_RE = re.compile(
    r"(?i)(?:(?P<sym>₹|\brs\.?|\binr\b|ரூ\.?)\s*(?P<n1>" + _NUM + r")|(?<![\w.,])(?P<n2>" + _NUM + r"))\s?(?P<mult>"
    + "|".join(_TAMIL_MULT_WORDS) + r")(?![\u0B80-\u0BFF])")
# no currency written, but the unit says it is money in India: "1.2 lakh", "5 crore"
_AMOUNT_LAKH_RE = re.compile(r"(?i)(?<![\w.,])(\d[\d,]*(?:\.\d+)?)\s?(lakhs?|lacs?|crores?)\b")
# "45k", "1.5k" (thousands); not "10k followers / steps / km"
_AMOUNT_K_RE = re.compile(
    r"(?<![\w.,])(\d{1,4}(?:\.\d+)?)\s?[kK]\b(?!\s*(?:views?|followers?|subscribers?|subs\b|steps?|likes?|km|mah|hz|run))")
# "1.2L", "5L" (lakhs): only in a message that is clearly about money, because "5L" is also five litres
_AMOUNT_L_RE = re.compile(r"(?<![\w.,])(\d{1,3}(?:\.\d+)?)\s?[lL]\b")
_MONEY_CONTEXT = re.compile(
    r"(?i)(?:₹|\brs\b|rupee|\binr\b|\bpay\w*|\bpaid\b|\bsend\b|\bsent\b|\btransfer\w*|\bamount\b|\bfee\b|\bdeposit\w*|"
    r"\binvest\w*|\bprofit\b|\bloss\b|\blost\b|\brefund\b|\bloan\b|\bsalary\b|\bwithdraw\w*|\bbhej\w*|\bkattu\w*|"
    r"\baccount\b|\ba/c\b|\bbank\b|\bbalance\b|\bdebit\w*|\bcredit\w*|\beduth\w*|\bwithdrew\b|\btook\b|"
    r"\bcash\b|\bsal(?:ary)?\b|\bin-?hand\b|\bincome\b|\bearn\w*|\bbonus\b|\bprice\b|\bcost\b|\bprem(?:ium)?\b|"
    r"\bcharges?\b|\bstipend\b|\bpackage\b|\bctc\b|\bpayment\b|\bwon\b|\bprize\b|\breward\b|\bgift\b|\bcommission\b|"
    r"\bgone\b|\bcheated\b|\bscammed\b|\bpoi(?:du|yidu)chu\b|\bpoyi(?:tu|du)\w*|\bpoch(?:u|e|chu)\b|"
    r"ரூ|பணம்|அனுப்ப|கட்ட|செலுத்த|இழ|போச்சு|போயிடு|போயிட|ஏமாற்)")
# a number written with thousands separators and no sign: "2,40,000", "45,000", "1,250.50" (not after $ / pound / euro)
_AMOUNT_GROUPED_RE = re.compile(
    r"(?<![\w.,$£€])(\d{1,3}(?:,\d{2})+,\d{3}|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?(?![\w,%]|\.\d)")


def _money_near(scan: str, start: int, end: int) -> bool:
    """A word about money within 40 characters before or 25 after the number. (Anywhere in the message is too loose:
    a long article mentions 'price' or 'bank' somewhere, and every count in it would become an amount.)"""
    return bool(_MONEY_CONTEXT.search(scan[max(0, start - 40):end + 25]))
# a bare 3-7 digit number right next to a word for sending money: "send 12000", "12000 அனுப்புங்க"
_BARE_BEFORE = re.compile(r"(?i)(?:\bsend|\bsent|\bpay|\bpaid|\btransfer(?:red)?|\bdeposit(?:ed)?|\bfee|\bcharges?|\bamount|\bkattu\w*)\W{0,3}$")
# A bare 4-7 digit number is also read as money when a word about paying or losing money is anywhere in the same message
# or in the message just before it ("₹5000 போட்டா ... 20000 ஆகும்", "app deducted fees ... i took only 3000").
_PAY_CONTEXT = re.compile(
    r"(?i)(?:\bsend\w*|\bsent\b|\bpay\w*|\btransfer\w*|\bdeposit\w*|\bfees?\b|\bcharges?\b|\bamount\b|\bdeduct\w*|"
    r"\bdebit\w*|\bcredit\w*|\binvest\w*|\brefund\w*|\blost\b|\bloss\b|\bprofit\b|\btotal\b|\bkatt\w*|\banupp\w*|"
    r"\bpod\w*|\bpott\w*|\bbhej\w*|\bpoch\w*|\bpoiduchu\b|"
    r"கட்ட|கட்டி|அனுப்ப|அனுப்பி|செலுத்த|போட்ட|போடு|இழ|போச்சு|போயிடு)")
# (a currency sign or "Rs" is NOT in this list: it already makes its own number an amount, and in a bill or a bank SMS it
# sits next to order numbers, dates and codes that are not money)
# a bare number that is a code, a phone short code, a pincode or a year, not money
_BARE_NOT_MONEY_WIDE_BEFORE = re.compile(
    r"(?i)(?:\b(?:call|dial|toll[\s\-]*free|helpline|sms|whatsapp|pin[\s\-]?code|pincode|zip|ext|extension|room|flat|door|account|a/c|acct|acc|mobile|phone|contact|upi|ifsc|"
    r"on|at|from|dated?|order|bill|invoice|till|until|since|before|after|from|to|in|during|born|died|year|by|jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b"
    r"|\bno\.?|number|\bid|code|otp|pin|ref|order|ticket|case|#|[-/])\W{0,3}$")
_BARE_AFTER = re.compile(r"^\s{0,2}(?:அனுப்ப|கட்ட|செலுத்த|போட்ட|bhej|kattu)")
# a number followed by one of these is a count of people, things or units, not money ("25,000 soldiers", "5000 people")
_COUNT_NOUN = (r"%|am\b|pm\b|days?\b|hrs?\b|hours?\b|min\w*\b|people\b|persons?\b|members?\b|items?\b|pcs\b|kg\b|gb\b|mb\b|km\b|"
               r"miles?\b|times\b|years?\b|soldiers?\b|troops?\b|personnel\b|men\b|women\b|students?\b|employees?\b|"
               r"workers?\b|passengers?\b|visitors?\b|users?\b|votes?\b|verses?\b|residents?\b|fans?\b|followers?\b|"
               r"subscribers?\b|views?\b|likes?\b|copies\b|units?\b|pieces?\b|casualt\w+\b|victims?\b|deaths?\b|"
               r"prisoners?\b|refugees?\b|families\b|households?\b|inhabitants?\b|civilians?\b|crore\s+(?:passengers|people|users)\b")
_BARE_NOT_MONEY_AFTER = re.compile(r"(?i)^\s*(?:" + _COUNT_NOUN + r")")
_BARE_NOT_MONEY_BEFORE = re.compile(r"(?i)(?:\bno\.?|number|\bid|code|otp|pin|ref|order|ticket|case|#)\s*$")
_BARE_AMOUNT_RE = re.compile(r"(?<![\w.:/,\-$£€])(\d{4,7})(?![\w.:/,\-]\d|\w)")
# A reference (ticket, case, order, tracking, loan, KYC, application ... number) is read only when a context word sits in
# front of it. "Strong" words are references on their own; "weak" words ("loan 500000" is an amount, not a reference)
# also need a filler such as "no", "id", "#" or ":" before a digits-only code.
_REF_STRONG = (r"ref(?:erence)?|ticket|tkt|case|complaint|order|txn|transaction|booking|tracking|awb|consignment|docket|"
               r"pnr|ack(?:nowledg(?:e)?ment)?|grievance|வழக்கு|புகார்|டிக்கெட்|ஆர்டர்")
_REF_WEAK = (r"loan|application|kyc|policy|claim|request|token|invoice|receipt|enquiry|inquiry|shipment|parcel|"
             r"பதிவு|குறிப்பு|எண்")
_REF_FILLER = r"(?:no\b\.?|num(?:ber)?\b|nu\b|id\b|ref(?:erence)?\b|code\b|எண்|நம்பர்|[#:=\-–])"
_REF_KEYWORD_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9_])(?:(?P<strong>" + _REF_STRONG + r")|(?P<weak>" + _REF_WEAK + r"))(?![A-Za-z])"
    r"(?P<fill>(?:\s*" + _REF_FILLER + r"){0,3})\s*"
    r"(?P<code>[A-Za-z0-9]+(?:(?:[/\-_#]|(?<=\d)\.(?=\d))[A-Za-z0-9]+)*)")
# a code written as letters, then digits in groups: "SYNTRK 5521 8830". Joined only when the letters stand alone and the
# digit groups add up to 6 or more digits (so "ref ABC 4500 rupees" is not a reference).
_REF_SPACED_TAIL = re.compile(r"((?:[ ]\d{3,5}){1,3})(?![\d\w])")
_REF_DOMAIN_END = re.compile(r"(?i)\.(?:com|in|net|org|co|example|io|app|xyz|top|info|biz|me|link|site|online|shop|store|apk)$")
# "Rs2000", "Rs5Lac", "5k": an amount stuck to the context word ("request Rs2000", "Claim Rs85,000"), not a reference
_REF_AMOUNT_SHAPE = re.compile(r"(?i)^(?:rs|inr|rupees?|usd|us)\.?\d|^\d+(?:\.\d+)?(?:k|l|lac|lacs|lakh|lakhs|cr|crore|crores)$")
_REF_DATE = re.compile(r"^\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}$|^\d{4}[/\-.]\d{1,2}[/\-.]\d{1,2}$")


_MONEY_WORD_AFTER = re.compile(r"(?i)\s*(?:rs\b|rupees?|inr\b|ரூ|/-)")


def _reference_ok(code: str, strong: bool, filled: bool) -> bool:
    """Is this code a plausible reference number? (a context word was already found in front of it)"""
    if not 4 <= len(code) <= 30 or not re.search(r"\d", code):
        return False
    if _REF_DOMAIN_END.search(code) or _REF_DATE.match(code) or _REF_AMOUNT_SHAPE.match(code):
        return False
    has_letter = bool(re.search(r"[A-Za-z]", code))
    if not has_letter:
        digits = re.sub(r"\D", "", code)
        if code.isdigit():
            if len(digits) < 6 or (len(digits) == 4 and 1900 <= int(digits) <= 2100):
                return False
            return strong or filled                       # "loan 500000" is an amount; "loan no 500000" is a reference
        return len(digits) >= 5 and (strong or filled)     # 2026/4471 style: digits with separators
    return strong or filled or bool(re.search(r"[A-Za-z]", code) and re.search(r"\d", code))
_REF_WORDS = re.compile(r"(?i)\b(?:ticket|ref(?:erence)?|case|note|id|order|txn|transaction|complaint|fir|ack(?:nowledg\w*)?|booking|token|application|claim|request|file)\b")
_REF_CODE_RE = re.compile(r"\b[A-Z]{2,6}[/\-]\d{2,6}(?:[/\-]\d{2,4})?\b")
_APP_NAMED_RE = re.compile(r"(?:செயலி|\bapp\s+called|\bapp\s+named|\bapplication\s+called)\s+([A-Z][A-Za-z0-9]{3,24})\b")
_APK_RE = re.compile(r"(?i)([A-Za-z0-9_\-]{3,40})\.apk\b")
# file names that say nothing about which app it is ("app.apk", "install.apk"): not reported as an app name
_GENERIC_APK_NAMES = {"app", "apk", "base", "install", "installer", "update", "download", "release", "setup", "main",
                      "file", "new", "latest", "client", "application"}
_REMOTE_APP_RE = re.compile(r"(?i)\b(" + "|".join(REMOTE_ACCESS_APPS) + r")\b")
_BARE_DOMAIN_RE = re.compile(
    rf"(?i)(?<![\w@./\-])((?:[a-z0-9][a-z0-9\-]*\.)+(?:{BARE_DOMAIN_TLDS}))(?![\w@\-]|\.[a-z0-9])")

# secrets
_OTP_RE = re.compile(r"(?i)\b(?:otp|one[\s\-]?time[\s\-]?(?:password|pin|code)|verification\s+code|security\s+code)\b[^\d\n]{0,20}?(\d{4,8})\b")
# the words right before a number that say it is an amount of money ("lost 15000", "paid Rs 500")
_MONEY_JUST_BEFORE = re.compile(r"(?i)(?:\blost|\bloss|\blose|\bpaid|\bsent|\bfees?|\bamount|\btotal|\bworth|\brs\.?|₹|\brupees?|\binr)\W{0,3}$")
_RECOVERY_RE = re.compile(r"(?i)\brecovery\s+code\b[^\d\n]{0,20}?(\d{4,10})\b")
_PIN_RE = re.compile(r"(?i)(?<![a-z])(?:m|upi\s?|atm\s?|net\s?)?pin\b[^\d\n]{0,15}?(\d{4,6})\b")
_CVV_RE = re.compile(r"(?i)\b(?:cvv2?|cvc2?|cvn)\b[^\d\n]{0,10}?(\d{3,4})\b")
_PASSWORD_RE = re.compile(r"(?i)\b(?:password|passwd|pwd)\s*(?:is|:|=)\s*(\S{3,})")
# "password abc123" / "pwd - abc123" without a joining word: only when the value has a digit in it
_PASSWORD_LOOSE_RE = re.compile(r"(?i)\b(?:password|passwd|pwd)\b[\s:=\-]{1,4}((?=\S*\d)\S{4,})")
# Only the word "card" itself (or its Tamil spelling) makes a number a card number. "debit"/"credit"/"ATM" alone do
# not: "debited from a/c ..." is an account.
_CARD_WORD = re.compile(r"(?i)\bcards?\b|கார்டு|கார்ட்|கார்டை")
_CARD_RE = re.compile(r"(?<![\w\-])(?:\d[ \-]?){13,19}(?![\w\-])")
_PAN_RE = re.compile(r"(?<![A-Za-z0-9])[A-Z]{5}\d{4}[A-Z](?![A-Za-z0-9])")
_AADHAAR_RE = re.compile(r"(?<!\d)\d{4}[ \-]?\d{4}[ \-]?\d{4}(?!\d)")
# Any PART of an Aadhaar number is as sensitive as the whole: "XXXX XXXX 1234", "Aadhaar ending 1234", "last 4 digits of
# Aadhaar 1234", "Aadhaar 1234 5678". Only the digits that are shown are marked as the secret.
_MASK_GROUP = r"[Xx*\u2022#]{4}"
# two mask groups ("XXXX XXXX 1234") is the Aadhaar layout; one group ("A/c No XXXX2210") is a bank account unless an Aadhaar word is next to it
_AADHAAR_MASKED_RE = re.compile(r"(?<![\w])(?:" + _MASK_GROUP + r"[ \-]?){2}(\d{4})(?!\d)")
_AADHAAR_FILLER = r"(?:\W{0,3}(?:no\b\.?|number|num|card|id|ending|ends|end|last\s*(?:4|four)\s*digits?|digits?|is|in|with|of|my|ன்|எண்|கடைசி|இலக்கங்கள்|இலக்கம்|இலக்க|\d{1,2}(?!\d)|:)){0,6}\W{0,3}"
_AADHAAR_PART_AFTER_RE = re.compile(
    r"(?i)(?:aadhaar|aadhar|ஆதார்|आधार)" + _AADHAAR_FILLER + r"(?:" + _MASK_GROUP + r"[ \-]?){0,2}(?<!\d)(\d{4}(?:[ \-]?\d{4}){0,2})(?!\d)")
_AADHAAR_PART_BEFORE_RE = re.compile(
    r"(?<!\d)(\d{4}(?:[ \-]?\d{4}){0,2})(?!\d)(?=\W{0,3}(?:(?:is|are|was|as)\s+(?:my\s+|the\s+|your\s+)?|(?:my|your)\s+)(?:aadhaar|aadhar|ஆதார்|आधार))", re.I)

# ---- scanning ------------------------------------------------------------------------

def _deobfuscate_hosts(scan: str) -> tuple[str, list[tuple[int, int]]]:
    """Write `[dot]` / `(dot)` / ` dot ` as a plain dot, returning the new text and, for each of its characters, the
    (start, end) of the original characters it stands for, so a span found in the new text maps back exactly.
    The plain word ' dot ' counts only in front of a known ending (.example, .com, ...) after an ID-shaped word
    (a hyphen, a digit or the synthetic 'syn' start), so 'polka dot com' is left alone."""
    spans = [m.span() for m in _DOT_BRACKET_RE.finditer(scan)]
    for m in _DOT_WORD_RE.finditer(scan):
        word = scan[:m.start()].split()[-1] if scan[:m.start()].split() else ""
        if re.search(r"[\d\-]", word) or word.lower().startswith("syn"):
            spans.append(m.span())
    spans.sort()
    out, mp, pos = [], [], 0
    for a, b in spans:
        if a < pos:
            continue
        out.extend(scan[pos:a])
        mp.extend((k, k + 1) for k in range(pos, a))
        out.append(".")
        mp.append((a, b))
        pos = b
    out.extend(scan[pos:])
    mp.extend((k, k + 1) for k in range(pos, len(scan)))
    return "".join(out), mp


def _clean_tail(s: str) -> str:
    return s.rstrip(".,;:!?")


def _digits_only(s: str) -> str:
    return re.sub(r"[^0-9]", "", s.replace("O", "0").replace("o", "0"))


def _luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def _txn_word_near(scan: str, start: int, end: int) -> bool:
    """'debited from' / 'credited to' just before a number (or 'debited' just after it). A reference word between
    the two ('credited ... UPI Ref 4123...') means the number is a transaction reference, not an account."""
    before = scan[max(0, start - 30):start]
    hits = list(_TXN_WORDS.finditer(before))
    if hits and not _REF_WORDS_NEAR.search(before[hits[-1].end():]):
        return True
    return bool(_TXN_WORDS.search(scan[end:end + 20]))


def scan_secrets(message: dict) -> list[SecretSpan]:
    """Find secret VALUES (OTP, PIN, CVV, password, card, Aadhaar, PAN). Used to redact, never to keep."""
    text = message["text"]
    scan = fold_digits(text)
    mid, idx = message["message_id"], message["index"]
    out: list[SecretSpan] = []

    def add(kind: str, m: re.Match, group: int = 1) -> None:
        out.append(SecretSpan(kind, mid, idx, m.start(group), m.end(group)))

    for m in _OTP_RE.finditer(scan):
        gap = scan[m.start():m.start(1)]
        if re.search(r"[.!?]\s", gap) and _MONEY_JUST_BEFORE.search(scan[max(0, m.start(1) - 14):m.start(1)]):
            continue                      # "i dont share otp. my friend lost 15000": a new sentence about money, not the code
        add("otp", m)
    for m in _RECOVERY_RE.finditer(scan):
        add("recovery_code", m)
    for m in _PIN_RE.finditer(scan):
        add("pin", m)
    for m in _CVV_RE.finditer(scan):
        add("cvv", m)
    for m in _PASSWORD_RE.finditer(scan):
        add("password", m)
    for m in _PASSWORD_LOOSE_RE.finditer(scan):
        add("password", m)
    for m in _PAN_RE.finditer(text):
        out.append(SecretSpan("pan", mid, idx, m.start(), m.end()))
    for m in _AADHAAR_RE.finditer(scan):
        if _AADHAAR_WORDS.search(scan[max(0, m.start() - 30):m.start()]) or _AADHAAR_WORDS.search(scan[m.end():m.end() + 20]):
            out.append(SecretSpan("aadhaar", mid, idx, m.start(), m.end()))
    for rx in (_AADHAAR_MASKED_RE, _AADHAAR_PART_AFTER_RE, _AADHAAR_PART_BEFORE_RE):
        for m in rx.finditer(scan):
            add("aadhaar", m)
    for m in _CARD_RE.finditer(scan):
        d = re.sub(r"\D", "", m.group(0))
        # A real card number passes the Luhn check; a mistyped or made-up one does not, so a card word
        # next to 13-19 digits is enough. Over-redacting a number is safe; leaking a card number is not.
        near_card_word = (_CARD_WORD.search(scan[max(0, m.start() - 25):m.start()])
                          or _CARD_WORD.search(scan[m.end():m.end() + 12]))
        account_context = (_ACCOUNT_WORDS.search(scan[max(0, m.start() - 40):m.start()])
                           or _txn_word_near(scan, m.start(), m.end())
                           or _IFSC_RE.search(scan[m.end():m.end() + 40]))
        if 13 <= len(d) <= 19 and (near_card_word or (_luhn_ok(d) and not account_context)):
            out.append(SecretSpan("card_number", mid, idx, m.start(), m.end()))
    return _merge_overlapping_secrets(out)


def _merge_overlapping_secrets(spans: list[SecretSpan]) -> list[SecretSpan]:
    spans = sorted(spans, key=lambda s: (s.start, -(s.end - s.start)))
    out: list[SecretSpan] = []
    for s in spans:
        if out and s.start < out[-1].end:
            continue
        out.append(s)
    return out


def redact_text(text: str, spans: list[tuple[int, int]], offset: int = 0) -> str:
    """Replace secret value spans inside `text` (which begins at `offset` in the original) with [REDACTED]."""
    pieces, pos = [], 0
    for s, e in sorted(spans):
        s, e = s - offset, e - offset
        if e <= 0 or s >= len(text):
            continue
        s, e = max(s, 0), min(e, len(text))
        pieces.append(text[pos:s])
        pieces.append("[REDACTED]")
        pos = e
    pieces.append(text[pos:])
    return "".join(pieces)


def _make_hit(kind: str, scan_span: tuple[int, int], message: dict, sha: str, *, normalized: str | None,
              validation: str = "valid", note: str = "", synthetic: bool = False, partial: bool = False,
              extra: dict | None = None) -> Hit:
    s, e = scan_span
    role = message["role"]
    return Hit(type=kind, raw=message["text"][s:e], normalized=normalized, message_id=message["message_id"],
               index=message["index"], source_role=role, start=s, end=e, sha256=sha, validation=validation,
               validation_note=note, synthetic=synthetic, partial=partial,
               label="written_by_them" if role == "suspect" else None, extra=extra or {})


# digits spoken as words (voice notes): English, Tamil script and Tamil in Latin letters
_DIGIT_WORDS = {
    **{w: "0" for w in ("zero", "பூஜ்யம்", "பூஜ்ஜியம்", "சுன்னம்", "poojyam", "pujyam", "sooniyam", "soonyam")},
    **{w: "1" for w in ("one", "ஒன்று", "ஒண்ணு", "ஒன்னு", "ondru", "onnu", "ondre")},
    **{w: "2" for w in ("two", "இரண்டு", "ரெண்டு", "rendu", "irandu")},
    **{w: "3" for w in ("three", "மூன்று", "மூணு", "moonu", "moondru")},
    **{w: "4" for w in ("four", "நான்கு", "நாலு", "naalu", "nangu")},
    **{w: "5" for w in ("five", "ஐந்து", "அஞ்சு", "anju", "ainthu")},
    **{w: "6" for w in ("six", "ஆறு", "aaru")},
    **{w: "7" for w in ("seven", "ஏழு", "ezhu", "yezhu", "elu")},
    **{w: "8" for w in ("eight", "எட்டு", "ettu")},
    **{w: "9" for w in ("nine", "ஒன்பது", "ஒம்பது", "onbadhu", "onbathu", "ombodhu")},
}


def _word_digit_phones(scan: str, text: str, message: dict, sha: str, hits: list) -> None:
    """A phone number spoken digit by digit: ten digit-words in a row (or twelve starting 'nine one')."""
    toks = list(re.finditer(r"[^\s,.\-\u2013\u2014;:|/]+", scan))
    i = 0
    while i < len(toks):
        j, digits = i, []
        while j < len(toks) and toks[j].group(0).lower() in _DIGIT_WORDS:
            digits.append(_DIGIT_WORDS[toks[j].group(0).lower()])
            j += 1
        if len(digits) in (10, 12):
            v = validate_identifier("phone", "".join(digits))
            if v.validation == "valid":
                hits.append(_make_hit("phone", (toks[i].start(), toks[j - 1].end()), message, sha,
                                      normalized=v.normalized, synthetic=v.synthetic,
                                      note="Spoken digit by digit (digit words)."))
        i = max(j, i + 1)


def _amount_value(num: str, mult: str | None) -> int | None:
    try:
        v = float(num.replace(",", "").rstrip("."))
    except ValueError:
        return None
    m = {"lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "lacs": 100_000, "crore": 10_000_000,
         "crores": 10_000_000, "thousand": 1_000, "k": 1_000, "l": 100_000, "cr": 10_000_000}.get((mult or "").lower(), 1)
    return int(round(v * m))


# higher number wins when two hits overlap in the same message
_PRIORITY = {"url": 9, "email": 8, "upi": 7, "crypto_wallet": 7, "handle": 6, "ifsc": 6, "bank_account": 5,
             "phone": 5, "reference": 4, "domain": 3, "amount": 3, "app_name": 2}


def extract_message(message: dict, prev_text: str = "") -> tuple[list[Hit], list[SecretSpan]]:
    """All Stage A hits for one message, plus the secret spans found in it. `prev_text` is the text of the message
    just before (any speaker); it only gives context for bare numbers."""
    text = message["text"]
    scan = fold_digits(text)
    sha = message_sha256(text)
    secrets = scan_secrets(message)
    secret_ranges = [(s.start, s.end) for s in secrets]
    hits: list[Hit] = []

    def in_secret(s: int, e: int) -> bool:
        return any(s < se and e > ss for ss, se in secret_ranges)

    # -- URLs ---------------------------------------------------------------------
    scan2, back = _deobfuscate_hosts(scan)            # hosts written with [dot] / dot; spans map back to `text`

    def orig(s2: int, e2: int) -> tuple[int, int]:
        return back[s2][0], back[e2 - 1][1]

    for rx in (_URL_RE, _URL_PATH_RE):
        for m in rx.finditer(scan2):
            raw2 = _clean_tail(m.group(0))
            if not raw2:
                continue
            norm = normalize_url(raw2) or raw2.lower()        # no usable host: still reported, marked invalid
            v = validate_identifier("website_url", raw2)
            extra = {"host": v.normalized, "apk": bool(re.search(r"(?i)\.apk(?:$|[?#])", raw2))}
            hits.append(_make_hit("url", orig(m.start(), m.start() + len(raw2)), message, sha, normalized=norm,
                                  validation=v.validation, note=v.note, synthetic=v.synthetic, extra=extra))
            am = _APK_RE.search(raw2)
            if am and am.group(1).lower() not in _GENERIC_APK_NAMES:
                hits.append(_make_hit("app_name", orig(m.start() + am.start(1), m.start() + am.end(1)), message, sha,
                                      normalized=am.group(1).lower(), validation="unchecked",
                                      note="Read from the .apk file name.", extra={"nested_in_url": True}))

    # -- emails ---------------------------------------------------------------------
    for m in _EMAIL_RE.finditer(scan):
        raw = _clean_tail(m.group(0))
        v = validate_identifier("email", raw)
        if v.validation == "valid":
            hits.append(_make_hit("email", (m.start(), m.start() + len(raw)), message, sha,
                                  normalized=v.normalized, synthetic=v.synthetic))

    # -- UPI IDs ---------------------------------------------------------------------
    seen_upi: set[tuple[int, int]] = set()
    for rx in (_UPI_PLAIN_RE, _UPI_SPACED_RE, _UPI_AT_RE):
        for m in rx.finditer(scan):
            if rx is _UPI_AT_RE and not (re.search(r"[\d._\-]", m.group(1)) or m.group(1).lower().startswith("syn")):
                continue
            if rx is _UPI_PLAIN_RE and m.group(2).lower() not in KNOWN_PSP and not (
                    len(m.group(1)) >= 5 and (re.search(r"[\d._\-]", m.group(1)) or m.group(1).lower().startswith("syn"))):
                continue                      # "name@domain", "syn@kyc": a word with @ and no real handle is not a UPI ID
            span = (m.start(), m.end())
            if span in seen_upi:
                continue
            seen_upi.add(span)
            raw = m.group(0)
            if re.search(r"(?i)\.(?:com|in|net|org|co|example)$", m.group(1)):
                continue
            v = validate_identifier("upi", f"{m.group(1)}@{m.group(2)}" if rx is _UPI_AT_RE else raw)
            if v.validation == "valid":
                hits.append(_make_hit("upi", span, message, sha, normalized=v.normalized, synthetic=v.synthetic))

    # -- handles ---------------------------------------------------------------------
    for m in _HANDLE_RE.finditer(scan):
        raw = m.group(0).rstrip(".")
        if re.match(r"(?i)@(?:rs|inr)\.?\d|@(?:rs|inr)\.", raw):
            continue
        if raw.lstrip("@").lower() in handle_stoplist():
            continue                                  # "@admin", "@everyone": a word, not an account
        v = validate_identifier("username", raw)
        if v.validation == "valid":
            hits.append(_make_hit("handle", (m.start(), m.start() + len(raw)), message, sha,
                                  normalized=v.normalized, synthetic=v.synthetic))

    # -- IFSC ---------------------------------------------------------------------------
    for m in _IFSC_RE.finditer(scan):
        hits.append(_make_hit("ifsc", (m.start(), m.end()), message, sha, normalized=m.group(0),
                              synthetic=m.group(0).startswith("SYNR")))

    for m in _IFSC_LOOSE_RE.finditer(scan):
        raw = m.group(0)
        code = (m.group(1) + "0" + m.group(2)).upper()
        if raw == code or not _IFSC_WORD.search(scan[max(0, m.start() - 30):m.start()]):
            continue                                  # the strict upper-case form is handled above
        if sum(ch.isdigit() for ch in m.group(2)) < 3:
            continue
        hits.append(_make_hit("ifsc", (m.start(), m.end()), message, sha, normalized=code, synthetic=code.startswith("SYNR")))

    # -- crypto wallets --------------------------------------------------------------------
    for m in _WALLET_STRICT_RE.finditer(text):
        v = validate_identifier("crypto_wallet", m.group(0))
        hits.append(_make_hit("crypto_wallet", (m.start(), m.end()), message, sha,
                              normalized=v.normalized or m.group(0), validation=v.validation, note=v.note))
    for m in _WALLET_CTX_RE.finditer(text):
        cand = m.group(1)
        if not re.search(r"[A-Za-z]", cand) or re.fullmatch(r"\d+", cand):
            continue
        v = validate_identifier("crypto_wallet", cand)
        hits.append(_make_hit("crypto_wallet", (m.start(1), m.end(1)), message, sha,
                              normalized=v.normalized or cand, validation=v.validation,
                              note=v.note or "Written next to the word wallet/address."))

    # -- partial account number --------------------------------------------------------------
    for m in _ACCT_ENDING_RE.finditer(scan):
        hits.append(_make_hit("bank_account", (m.start(1), m.end(1)), message, sha, normalized=m.group(1),
                              validation="partial", note="Only the last 4 digits are given.", partial=True))

    # -- phone numbers and bank accounts (digit runs) -----------------------------------------
    for m in _NUMRUN_RE.finditer(scan):
        _classify_number_run(scan, m, message, sha, hits)
    for m in _NUMRUN_DOT_RE.finditer(scan):
        _classify_number_run(scan, m, message, sha, hits)
    _word_digit_phones(scan, text, message, sha, hits)

    # -- amounts ------------------------------------------------------------------------------
    for m in _AMOUNT_SYMBOL_RE.finditer(scan):
        val = _amount_value(m.group(1), m.group(2) or m.group(3))
        if val is not None:
            hits.append(_make_hit("amount", (m.start(), m.end()), message, sha, normalized=str(val)))
    for m in _AMOUNT_WORD_RE.finditer(scan):
        val = _amount_value(m.group(1), m.group(2))
        if val is not None:
            hits.append(_make_hit("amount", (m.start(), m.end()), message, sha, normalized=str(val)))
    for m in _AMOUNT_DIGIT_TAMIL_RE.finditer(scan):
        if not m.group("sym") and (_TAMIL_COUNT_AFTER.match(scan[m.end():m.end() + 12]) or _BARE_NOT_MONEY_AFTER.search(scan[m.end():m.end() + 16])):
            continue                          # "50 ஆயிரம் பேர்": a head count
        try:
            val = int(round(float((m.group("n1") or m.group("n2")).replace(",", "")) * _TAMIL_MULT_WORDS[m.group("mult")]))
        except ValueError:
            continue
        hits.append(_make_hit("amount", (m.start(), m.end()), message, sha, normalized=str(val),
                              note="Amount written as digits with a Tamil word for thousand/lakh/crore."))
    for m in _AMOUNT_LAKH_RE.finditer(scan):
        val = _amount_value(m.group(1), m.group(2))
        if val is not None:
            hits.append(_make_hit("amount", (m.start(), m.end()), message, sha, normalized=str(val)))
    for m in _AMOUNT_K_RE.finditer(scan):
        if m.group(1) == "401" or not _money_near(scan, m.start(), m.end()) or _BARE_NOT_MONEY_AFTER.search(scan[m.end():m.end() + 16]):
            continue                          # "401k" is a US retirement plan; "4K video" is a resolution
        val = _amount_value(m.group(1), "k")
        if val is not None:
            hits.append(_make_hit("amount", (m.start(), m.end()), message, sha, normalized=str(val)))
    for m in _AMOUNT_L_RE.finditer(scan):
        if not _money_near(scan, m.start(), m.end()) or _BARE_NOT_MONEY_AFTER.search(scan[m.end():m.end() + 16]):
            continue                          # "5L" is also five litres
        val = _amount_value(m.group(1), "l")
        if val is not None:
            hits.append(_make_hit("amount", (m.start(), m.end()), message, sha, normalized=str(val)))
    for m in _AMOUNT_GROUPED_RE.finditer(scan):
        if _BARE_NOT_MONEY_AFTER.search(scan[m.end():m.end() + 16]):
            continue                          # "25,000 soldiers", "9,000 verses": a count of things, not money
        if not re.search(r",\d{2},", m.group(1)) and not _money_near(scan, m.start(), m.end()):
            continue                          # "population 2,356,000", "8,840 m": a plain count, not money
        hits.append(_make_hit("amount", (m.start(1), m.end(1)), message, sha, normalized=str(int(m.group(1).replace(",", ""))),
                              note="No currency written; read from the thousands separators."))
    pay_ctx = bool(_PAY_CONTEXT.search(scan) or _PAY_CONTEXT.search(fold_digits(prev_text)))
    for m in _BARE_AMOUNT_RE.finditer(scan):
        near_pay = bool(_BARE_BEFORE.search(scan[max(0, m.start() - 14):m.start()])
                        or _BARE_AFTER.search(scan[m.end():m.end() + 14]))
        wide_pay = pay_ctx and len(m.group(1)) <= 5 and not _BARE_NOT_MONEY_WIDE_BEFORE.search(scan[max(0, m.start() - 16):m.start()]) \
            and not (len(m.group(1)) == 4 and 1900 <= int(m.group(1)) <= 2100) \
            and not (len(m.group(1)) == 4 and 1000 <= int(m.group(1)) < 1900
                     and not _PAY_CONTEXT.search(scan[max(0, m.start() - 40):m.end() + 25])) \
            and not re.match(r"[ \-]\d", scan[m.end():m.end() + 2]) \
            and not re.search(r"\d[ \-]$", scan[max(0, m.start() - 2):m.start()]) \
            and not (scan[:m.start()].strip() == "" and re.search(r"\d\W{0,2}$", prev_text))
        if (near_pay or wide_pay) \
                and not _BARE_NOT_MONEY_AFTER.search(scan[m.end():m.end() + 14]) \
                and not _BARE_NOT_MONEY_BEFORE.search(scan[max(0, m.start() - 12):m.start()]):
            hits.append(_make_hit("amount", (m.start(), m.end()), message, sha, normalized=str(int(m.group(1))),
                                  note="No currency written; read from the word for sending money next to it."))
    for s_, e_, val in parse_tamil_amounts(text):
        hits.append(_make_hit("amount", (s_, e_), message, sha, normalized=str(val), note="Amount written in Tamil words."))

    # -- references --------------------------------------------------------------------------
    for m in _REF_KEYWORD_RE.finditer(scan):
        code = m.group("code")
        if scan[m.end():m.end() + 1] == "@" or scan[max(0, m.start("code") - 1):m.start("code")] == "@":
            continue                              # part of an e-mail address or UPI ID
        if re.match(r"\.[A-Za-z]", scan[m.end():m.end() + 2]):
            continue                              # "syn-shop2.example": the code is the start of a host name
        if re.match(r",\d{2,3}\b", scan[m.end():m.end() + 4]):
            continue                              # "Rs85,000": the number goes on, so this is an amount
        end = m.end("code")
        if re.fullmatch(r"[A-Za-z]{2,8}", code):
            tail = _REF_SPACED_TAIL.match(scan, end)
            if tail and sum(ch.isdigit() for ch in tail.group(1)) >= 6 \
                    and not _MONEY_WORD_AFTER.match(scan[tail.end():tail.end() + 12]):
                code, end = code + tail.group(1), tail.end()
        if not _reference_ok(code.replace(" ", ""), bool(m.group("strong")), bool(m.group("fill").strip())):
            continue
        hits.append(_make_hit("reference", (m.start("code"), end), message, sha,
                              normalized=re.sub(r"[ #]", "", code).upper(), validation="unchecked"))
    for m in _REF_CODE_RE.finditer(scan):
        around = scan[max(0, m.start() - 40):m.end() + 25]
        if not _REF_WORDS.search(around):
            continue                              # "COVID-19", "SEC-88", "SL-1200": a code, but not a reference
        hits.append(_make_hit("reference", (m.start(), m.end()), message, sha, normalized=m.group(0).upper(),
                              validation="unchecked"))

    # -- app names -----------------------------------------------------------------------------
    for m in _APP_NAMED_RE.finditer(text):
        hits.append(_make_hit("app_name", (m.start(1), m.end(1)), message, sha, normalized=m.group(1).lower(),
                              validation="unchecked"))
    for m in _REMOTE_APP_RE.finditer(scan):
        hits.append(_make_hit("app_name", (m.start(1), m.end(1)), message, sha,
                              normalized=REMOTE_ACCESS_APPS[m.group(1).lower()], validation="unchecked",
                              note="Remote-access app."))

    # -- bare domains (no https://) ---------------------------------------------------------------
    for m in _BARE_DOMAIN_RE.finditer(scan2):
        if re.search(r"\.[A-Z][a-z]+$", m.group(1)):
            continue                              # "procurement.In 1964": a missing space after a full stop, not a domain
        v = validate_identifier("website_url", m.group(1))
        if v.validation == "valid":
            hits.append(_make_hit("domain", orig(m.start(1), m.end(1)), message, sha, normalized=v.normalized,
                                  synthetic=v.synthetic))

    hits = _resolve_overlaps(hits, in_secret)
    hits.sort(key=lambda h: (h.start, h.type))
    return hits, secrets


def _classify_number_run(scan: str, m: re.Match, message: dict, sha: str, hits: list[Hit]) -> None:
    """A run of digits (and letter O). A valid mobile number is a phone, unless the words just before it
    say 'account'; a long run next to those words is a bank account."""
    if _CURRENCY_BEFORE.search(scan[max(0, m.start() - 6):m.start()]):
        return                                   # "₹9876543210" / "Rs 9876543210" is an amount, not a phone
    run = m.group(0)
    groups = [(g.start() + m.start(), g.end() + m.start()) for g in re.finditer(r"\+?[0-9Oo]+", run)]
    near = bool(_ACCOUNT_WORDS.search(scan[max(0, m.start() - 30):m.start()]))
    wide = bool(_ACCOUNT_WORDS.search(scan[max(0, m.start() - 60):m.start()]))
    ifsc_after = bool(_IFSC_RE.search(scan[m.end():m.end() + 40]))
    txn = _txn_word_near(scan, m.start(), m.end())
    i = 0
    while i < len(groups):
        found = None
        for j in range(len(groups) - 1, i - 1, -1):          # longest first
            s, e = groups[i][0], groups[j][1]
            digits = _digits_only(scan[s:e])
            if not 9 <= len(digits) <= 18 or not any(ch in "0123456789" for ch in scan[s:e]):
                continue
            span_text = scan[s:e]
            v = validate_identifier("phone", span_text)
            if v.validation == "valid" and not (near or ifsc_after):
                found = ("phone", s, e, v.normalized, v.synthetic)
                break
            if (near or ifsc_after or ((wide or txn) and v.validation != "valid")) and 9 <= len(digits) <= 18:
                found = ("bank_account", s, e, digits, digits.startswith("9000") or digits.startswith("90000"))
                break
        if found:
            kind, s, e, norm, syn = found
            vb = validate_identifier("bank_account", norm) if kind == "bank_account" else None
            hits.append(_make_hit(kind, (s, e), message, sha, normalized=norm,
                                  validation=(vb.validation if vb else "valid"), synthetic=syn))
            while i < len(groups) and groups[i][1] <= e:
                i += 1
        else:
            i += 1


def _resolve_overlaps(hits: list[Hit], in_secret) -> list[Hit]:
    """Keep the best hit where two overlap; drop anything that lies inside a secret value."""
    hits = [h for h in hits if not in_secret(h.start, h.end)]
    nested = [h for h in hits if h.extra.get("nested_in_url")]      # an app name read out of a URL lives inside it
    hits = [h for h in hits if not h.extra.get("nested_in_url")]
    hits.sort(key=lambda h: (-_PRIORITY.get(h.type, 0), -(h.end - h.start), h.start))
    kept: list[Hit] = []
    for h in hits:
        clash = [k for k in kept if h.start < k.end and h.end > k.start]
        if any(_contained(h, k) or _PRIORITY.get(k.type, 0) >= _PRIORITY.get(h.type, 0) for k in clash):
            continue
        kept.append(h)
    return kept + [n for n in nested if any(k.type == "url" and k.start <= n.start and n.end <= k.end for k in kept)]


def _contained(h: Hit, k: Hit) -> bool:
    return k.start <= h.start and h.end <= k.end


# ---- conversation level ---------------------------------------------------------------------

_DIGITISH_TOKEN = re.compile(r"^\+?[0-9Oo.\-]*[0-9][0-9Oo.\-]*$")
SPLIT_MAX_GAP_SECONDS = 600          # two pieces of one number are typed within a few minutes of each other


def _edge_digit_tokens(scan: str, tail: bool) -> tuple[int, int] | None:
    """Span of the digit-like tokens at the very END (tail) or very START (head) of a message."""
    toks = [(m.start(), m.end(), m.group(0)) for m in re.finditer(r"\S+", scan)]
    picked = []
    for t in (reversed(toks) if tail else toks):
        if not _DIGITISH_TOKEN.match(fold_digits(t[2])):
            break
        picked.append(t)
    if not picked:
        return None
    picked.sort()
    return picked[0][0], picked[-1][1]


def _seconds_apart(a: dict, b: dict) -> float | None:
    from datetime import datetime
    try:
        return abs((datetime.fromisoformat(b["ts"]) - datetime.fromisoformat(a["ts"])).total_seconds())
    except (KeyError, ValueError, TypeError):
        return None


def _split_number_hits(conv: dict, secrets: list[SecretSpan], known: list[Hit]) -> list[Hit]:
    """A phone number or bank account typed in two messages in a row by the same writer ('9000 0' / '53183').

    The end of one message and the start of the next are joined and put through the same phone/account rules as a
    single message (account words before, IFSC after, valid mobile shape). Only a result that really needs BOTH
    pieces is kept, and it records each piece (message, offsets, SHA-256) as a part."""
    out: list[Hit] = []
    msgs = conv["messages"]
    secret_spans = [(x.index, x.start, x.end) for x in secrets]
    seen = {(h.type, h.normalized) for h in known}
    for first, second in zip(msgs, msgs[1:]):
        if first["role"] != second["role"] or second["index"] != first["index"] + 1:
            continue
        gap = _seconds_apart(first, second)
        if gap is not None and gap > SPLIT_MAX_GAP_SECONDS:
            continue
        s1, s2 = fold_digits(first["text"]), fold_digits(second["text"])
        tail, head = _edge_digit_tokens(s1.rstrip(), True), _edge_digit_tokens(s2.lstrip(), False)
        if not tail or not head:
            continue
        head = (head[0] + (len(s2) - len(s2.lstrip())), head[1] + (len(s2) - len(s2.lstrip())))
        (a, b), (c, d) = tail, head
        before, after = s1[max(0, a - 60):a], s2[d:d + 40]
        virt = before + s1[a:b] + " " + s2[c:d] + after
        ta = len(before)
        tb, hc = ta + (b - a), ta + (b - a) + 1
        hd = hc + (d - c)
        if any(i == first["index"] and x < b and y > a for i, x, y in secret_spans) or \
           any(i == second["index"] and x < d and y > c for i, x, y in secret_spans):
            continue
        dummy = {"message_id": first["message_id"], "index": first["index"], "text": virt, "role": first["role"]}
        for m in _NUMRUN_RE.finditer(virt):
            if not (m.start() < tb and m.end() > hc):
                continue
            tmp: list[Hit] = []
            _classify_number_run(virt, m, dummy, "", tmp)
            for h in tmp:
                if not (h.start < tb and h.end > hc) or (h.type, h.normalized) in seen:
                    continue
                s_in_first = a + (max(h.start, ta) - ta)
                e_in_second = c + (min(h.end, hd) - hc)
                parts = [
                    {"message_id": first["message_id"], "index": first["index"], "start": s_in_first, "end": b,
                     "text": first["text"][s_in_first:b], "sha256": message_sha256(first["text"])},
                    {"message_id": second["message_id"], "index": second["index"], "start": c, "end": e_in_second,
                     "text": second["text"][c:e_in_second], "sha256": message_sha256(second["text"])}]
                seen.add((h.type, h.normalized))
                out.append(Hit(type=h.type, raw=" ".join(p["text"] for p in parts), normalized=h.normalized,
                               message_id=first["message_id"], index=first["index"], source_role=first["role"],
                               start=s_in_first, end=b, sha256=message_sha256(first["text"]), validation=h.validation,
                               validation_note="Written across two messages.", synthetic=h.synthetic,
                               label="written_by_them" if first["role"] == "suspect" else None,
                               extra={"parts": parts}))
    return out


def extract_conversation(conv: dict) -> tuple[list[Hit], list[SecretSpan]]:
    hits: list[Hit] = []
    secrets: list[SecretSpan] = []
    prev = ""
    for msg in conv["messages"]:
        h, s = extract_message(msg, prev)
        prev = msg["text"]
        hits.extend(h)
        secrets.extend(s)
    hits.extend(_split_number_hits(conv, secrets, hits))
    return hits, secrets


def loss_statement(conv: dict, hits: list[Hit], secrets: list[SecretSpan] = ()) -> dict | None:
    """If a victim message states a completed loss AND names an amount, return the evidence.

    Rule-based on purpose: the model is not trusted to decide this. The phrase families, the negation / future /
    question rules and the amount lookup live in `extraction/loss.py`.
    """
    return find_loss(conv, hits, secrets)
