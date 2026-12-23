import hashlib

from extraction.validators import (_B58, hostname_of, registrable_domain, validate_identifier as v)


def _b58encode(raw: bytes) -> str:
    n = int.from_bytes(raw, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = _B58[r] + out
    return "1" * (len(raw) - len(raw.lstrip(b"\x00"))) + out


def _tron(body: bytes) -> str:
    payload = b"\x41" + body
    return _b58encode(payload + hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4])


def test_phone_forms_normalize_to_e164():
    for raw in ["+91 90000 53183", "+91-90000-53183", "90000 53183", "09000053183", "919000053183"]:
        r = v("phone", raw)
        assert r.validation == "valid" and r.normalized == "+919000053183", raw
        assert r.synthetic is True
    assert v("phone", "+44 7700 900123").normalized == "+447700900123"


def test_bad_phone_is_invalid_not_repaired():
    for raw in ["12345", "+91 1234567890", "abc", "5000053183"]:
        r = v("phone", raw)
        assert r.validation == "invalid" and r.normalized is None, raw


def test_upi_vs_email():
    assert v("upi", "SynVijay758 @ YBL").normalized == "synvijay758@ybl"
    assert v("upi", "synvijay758@ybl").synthetic is True
    assert v("upi", "someone@mail.example").validation == "invalid"      # looks like an email
    assert v("email", "someone@mail.example").validation == "valid"
    assert v("email", "someone@mail.example").synthetic is True
    assert v("email", "synvijay758@ybl").validation == "invalid"


def test_hostnames_strip_www_and_port():
    assert hostname_of("https://WWW.Syn-Shop.example:8080/path?x=1") == "syn-shop.example"
    assert v("website_url", "www.syn-workzen.example").normalized == "syn-workzen.example"
    assert v("website_url", "not a url").validation == "invalid"
    assert registrable_domain("pay.syn-shop.example") == "syn-shop.example"
    assert registrable_domain("shop.example.co.in") == "example.co.in"


def test_handles():
    assert v("username", "@Syn_Apex_Work94").normalized == "@syn_apex_work94"
    assert v("username", "@Syn_Apex_Work94").synthetic is True
    assert v("username", "@ab").validation == "invalid"
    assert v("messaging_id", "+91 90000 53183").normalized == "+919000053183"


def test_bank_account_and_ifsc():
    r = v("bank_account", "0012 3456 7890 / SYNR0000123")
    assert r.validation == "valid" and r.normalized == "001234567890/SYNR0000123" and r.synthetic
    assert v("bank_account", "12345").validation == "invalid"
    assert v("bank_account", "001234567890 IFSC SYN123").validation == "invalid"


def test_wallet_checksums():
    good = _tron(bytes(range(20)))
    assert good.startswith("T") and len(good) == 34
    assert v("crypto_wallet", good).validation == "valid"
    bad = good[:-1] + ("a" if good[-1] != "a" else "b")
    assert v("crypto_wallet", bad).validation == "invalid"
    assert v("crypto_wallet", "0x" + "ab" * 20).validation == "valid"
    assert v("crypto_wallet", "TQ8m7F2pNorthStarDemoWallet19").validation == "invalid"


def test_empty_and_other():
    assert v("phone", "  ").validation == "invalid"
    assert v("other", "free text").validation == "unchecked"
