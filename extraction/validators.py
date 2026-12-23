"""The ONE copy of identifier validators and normalizers.

Used by extraction, by case leads and by correlation. Every function is pure
(no I/O). Invalid values are reported, never silently repaired.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlparse

# ---- result type ---------------------------------------------------------------

IDENTIFIER_TYPES = ("phone", "username", "profile_url", "messaging_id", "website_url",
                    "upi", "email", "bank_account", "crypto_wallet", "other")


@dataclass(frozen=True)
class Validated:
    identifier_type: str
    normalized: str | None
    validation: str            # "valid" | "invalid" | "unchecked"
    note: str = ""
    synthetic: bool = False
    kind: str | None = None    # match kind used by correlation (None = never matched)


# ---- small helpers --------------------------------------------------------------

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_IFSC = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
_HANDLE = re.compile(r"^[A-Za-z0-9_.]{3,32}$")
_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_EMAIL = re.compile(r"^[a-z0-9._%+-]+@(?=[a-z0-9.-]*[a-z])[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}$")   # letters-only last label: `offer@11.5` is not an email
_UPI = re.compile(r"^[a-z0-9][a-z0-9._-]{1,48}@[a-z][a-z0-9]{1,20}$")
_TWO_LEVEL_SUFFIXES = {"co.in", "org.in", "net.in", "gov.in", "nic.in", "ac.in", "edu.in",
                       "co.uk", "org.uk", "com.au", "co.nz", "co.za", "com.sg", "com.my"}


# ---- obfuscation normalisers ----------------------------------------------------
# People (and scammers) write values in ways that defeat a plain pattern. These helpers undo the
# common tricks. They only ever make a value MORE readable; a value that still fails validation
# afterwards is reported as invalid, never guessed.

def fold_digits(text: str) -> str:
    """Turn digits of other scripts (Tamil, Devanagari, ...) into ASCII 0-9.

    One character in, one character out, so character offsets in the original text stay valid.
    """
    return "".join(str(unicodedata.decimal(c)) if (not c.isascii() and c.isdecimal()) else c for c in text)


_AT_WORD = re.compile(r"\s*[\[(\{]\s*at\s*[\])\}]\s*", re.I)
_DOT_WORD = re.compile(r"\s*[\[(\{]\s*dot\s*[\])\}]\s*", re.I)


def deobfuscate(value: str) -> str:
    """`name [at] bank [dot] example` -> `name@bank.example`; spaces inside the value are removed."""
    v = fold_digits(value)
    v = _AT_WORD.sub("@", v)
    v = _DOT_WORD.sub(".", v)
    return re.sub(r"\s+", "", v)


def _letter_o_to_zero(s: str) -> str:
    """`9000O53183` -> `9000053183`, but only when the whole value is otherwise digits and separators."""
    if re.fullmatch(r"[+0-9Oo\s\-().]+", s) and re.search(r"[0-9]", s):
        return re.sub(r"[Oo]", "0", s)
    return s


def _b58decode(s: str) -> bytes | None:
    n = 0
    for ch in s:
        i = _B58.find(ch)
        if i < 0:
            return None
        n = n * 58 + i
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    pad = len(s) - len(s.lstrip("1"))
    return b"\x00" * pad + raw


def _b58check_ok(s: str, versions: tuple[int, ...], total_len: int = 25) -> bool:
    raw = _b58decode(s)
    if raw is None or len(raw) != total_len or raw[0] not in versions:
        return False
    return hashlib.sha256(hashlib.sha256(raw[:-4]).digest()).digest()[:4] == raw[-4:]


def hostname_of(value: str) -> str | None:
    """Lower-case hostname, `www.` stripped, port removed. None if it is not a host."""
    v = value.strip()
    if not v:
        return None
    parsed = urlparse(v if "://" in v else "//" + v)
    host = (parsed.hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    if not host or "." not in host:
        return None
    if not all(_LABEL.match(p) for p in host.split(".")):
        return None
    return host


_TRACKING_PARAM = re.compile(r"(?i)^(?:utm_.*|fbclid|gclid|igshid|msclkid|dclid|gbraid|wbraid|yclid|mc_eid|mc_cid|_ga|_gl|ref_src|ref_url)$")


def normalize_url(value: str) -> str | None:
    """One normal form for a link, so the same page written two ways compares equal.

    Lower-case scheme and host, `www.` dropped, `https://` added when no scheme was written, trailing slash and
    #fragment dropped, `[dot]` / `(dot)` written as a dot, tracking parameters (utm_*, fbclid, gclid, igshid, ...)
    removed. The path and the other query parameters are kept exactly as written (they can be case-sensitive).
    None if there is no host."""
    v = _DOT_WORD.sub(".", fold_digits(value.strip()))
    m = re.match(r"(?i)^([a-z][a-z0-9+.\-]*)://", v)
    scheme = m.group(1).lower() if m else "https"
    host = hostname_of(v)
    if not host:
        return None
    parsed = urlparse(v if m else "//" + v)
    try:
        port = parsed.port
    except ValueError:
        port = None
    query = "&".join(p for p in parsed.query.split("&") if p and not _TRACKING_PARAM.match(p.split("=", 1)[0]))
    return f"{scheme}://{host}{f':{port}' if port not in (None, 80, 443) else ''}{parsed.path.rstrip('/')}" + (f"?{query}" if query else "")


def registrable_domain(host: str) -> str:
    parts = host.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in _TWO_LEVEL_SUFFIXES:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


# ---- per-type validators --------------------------------------------------------

def _phone(value: str) -> Validated:
    s = re.sub(r"[\s\-().]", "", _letter_o_to_zero(fold_digits(value.strip())))
    digits = re.sub(r"\D", "", s)
    e164 = None
    if s.startswith("+"):
        if 8 <= len(digits) <= 15 and not digits.startswith("0"):
            e164 = "+" + digits
        else:
            return Validated("phone", None, "invalid", "Number has the wrong length for an international number.")
    elif len(digits) == 10 and digits[0] in "6789":
        e164 = "+91" + digits
    elif len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        e164 = "+" + digits
    elif len(digits) == 11 and digits.startswith("0") and digits[1] in "6789":
        e164 = "+91" + digits[1:]
    if e164 is None:
        return Validated("phone", None, "invalid", "Not a valid Indian mobile number (10 digits starting 6-9) or +country number.")
    if e164.startswith("+91") and (len(e164) != 13 or e164[3] not in "6789"):
        return Validated("phone", None, "invalid", "Indian mobile numbers have 10 digits starting 6-9.")
    return Validated("phone", e164, "valid", "", e164.startswith("+9190000"), "phone")


def _upi(value: str) -> Validated:
    v = deobfuscate(value.strip()).lower()
    if _EMAIL.match(v):
        return Validated("upi", None, "invalid", "This looks like an email address, not a UPI ID.")
    if not _UPI.match(v):
        return Validated("upi", None, "invalid", "A UPI ID looks like name@bank (letters/digits, no dot after the @).")
    return Validated("upi", v, "valid", "", v.startswith("syn"), "upi")


def _email(value: str) -> Validated:
    v = deobfuscate(value.strip()).lower()
    if not _EMAIL.match(v):
        return Validated("email", None, "invalid", "Not a valid email address.")
    return Validated("email", v, "valid", "", v.endswith(".example"), "email")


def _website(value: str) -> Validated:
    host = hostname_of(_DOT_WORD.sub(".", value))
    if not host:
        return Validated("website_url", None, "invalid", "Could not read a website name from this value.")
    return Validated("website_url", host, "valid", "", registrable_domain(host).endswith(".example"), "domain")


def _profile_url(value: str) -> Validated:
    v = _DOT_WORD.sub(".", value.strip())
    host = hostname_of(v)
    if not host:
        return Validated("profile_url", None, "invalid", "Could not read a web address from this value.")
    parsed = urlparse(v if "://" in v else "//" + v)
    path = (parsed.path or "").rstrip("/").lower()
    return Validated("profile_url", host + path, "valid", "", registrable_domain(host).endswith(".example"), "profile_url")


def _handle(value: str, as_type: str) -> Validated:
    v = value.strip().lstrip("@")
    if _HANDLE.match(v):
        n = "@" + v.lower()
        return Validated(as_type, n, "valid", "", v.lower().startswith("syn_"), "handle")
    return Validated(as_type, None, "invalid", "A handle has 3-32 letters, digits, dots or underscores.")


def _messaging_id(value: str) -> Validated:
    p = _phone(value)
    if p.validation == "valid":
        return Validated("messaging_id", p.normalized, "valid", "Read as a phone number.", p.synthetic, "phone")
    v = value.strip()
    if re.fullmatch(r"\d{5,15}", v):
        return Validated("messaging_id", "id:" + v, "valid", "Numeric account ID.", False, "numeric_id")
    return _handle(value, "messaging_id")


def _bank_account(value: str) -> Validated:
    v = fold_digits(value.strip()).upper()
    ifsc_m = re.search(r"[A-Z]{4}0[A-Z0-9]{6}", v)
    ifsc = ifsc_m.group(0) if ifsc_m else None
    rest = v.replace(ifsc, " ") if ifsc else v
    digits = re.sub(r"[\s\-/]", "", rest)
    if not digits.isdigit() or not 9 <= len(digits) <= 18:
        return Validated("bank_account", None, "invalid", "Account numbers have 9 to 18 digits.")
    if re.search(r"IFSC", v) and not ifsc:
        return Validated("bank_account", None, "invalid", "The IFSC code is not valid (4 letters, 0, then 6 letters/digits).")
    norm = f"{digits}/{ifsc}" if ifsc else digits
    return Validated("bank_account", norm, "valid", "" if ifsc else "No IFSC given.",
                     bool(ifsc and ifsc.startswith("SYNR")), "bank_account")


def _wallet(value: str) -> Validated:
    v = value.strip()
    if re.fullmatch(r"0x[0-9a-fA-F]{40}", v):
        return Validated("crypto_wallet", v.lower(), "valid", "Ethereum-style address; mixed-case checksum not verified.", False, "crypto_wallet")
    if v.startswith("T") and len(v) == 34:
        if _b58check_ok(v, (0x41,)):
            return Validated("crypto_wallet", v, "valid", "TRON address, checksum verified.", False, "crypto_wallet")
        return Validated("crypto_wallet", None, "invalid", "TRON-style address failed its checksum.")
    if v[:1] in "13" and 26 <= len(v) <= 35:
        if _b58check_ok(v, (0x00, 0x05)):
            return Validated("crypto_wallet", v, "valid", "Bitcoin address, checksum verified.", False, "crypto_wallet")
        return Validated("crypto_wallet", None, "invalid", "Bitcoin-style address failed its checksum.")
    if re.fullmatch(r"bc1[a-z0-9]{25,60}", v.lower()):
        return Validated("crypto_wallet", v.lower(), "unchecked", "Bech32 address; checksum not verified.", False, "crypto_wallet")
    return Validated("crypto_wallet", None, "invalid", "Not a recognised Ethereum, TRON or Bitcoin address.")


def validate_identifier(identifier_type: str, value: str) -> Validated:
    """Normalize and validate one identifier. Never raises for bad user input."""
    if value is None or not str(value).strip():
        return Validated(identifier_type, None, "invalid", "The value is empty.")
    v = str(value)
    if identifier_type == "phone":
        return _phone(v)
    if identifier_type == "upi":
        return _upi(v)
    if identifier_type == "email":
        return _email(v)
    if identifier_type == "website_url":
        return _website(v)
    if identifier_type == "profile_url":
        return _profile_url(v)
    if identifier_type == "username":
        return _handle(v, "username")
    if identifier_type == "messaging_id":
        return _messaging_id(v)
    if identifier_type == "bank_account":
        return _bank_account(v)
    if identifier_type == "crypto_wallet":
        return _wallet(v)
    return Validated("other", v.strip(), "unchecked", "Free-form value; not checked or matched.")


# extraction-stage type names -> lead identifier types (used when correlating chat indicators)
EXTRACTION_TO_LEAD_TYPE = {
    "phone": "phone", "upi": "upi", "upi_id": "upi", "email": "email", "url": "website_url",
    "domain": "website_url", "bank_account": "bank_account", "crypto_wallet": "crypto_wallet",
    "username": "username", "handle": "username", "telegram_id": "username",
    "whatsapp_id": "messaging_id", "profile_url": "profile_url",
}
