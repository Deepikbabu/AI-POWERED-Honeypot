"""IFSC codes and reference codes written with spaces, hyphens or '#' inside: normalised, raw kept as written."""
import pytest

from extraction.rules import extract_message


def hits(text, typ, role="suspect"):
    m = {"message_id": "S-M001", "index": 1, "role": role, "text": text}
    return [(h.raw, h.normalized) for h in extract_message(m)[0] if h.type == typ]


@pytest.mark.parametrize("text,raw,norm", [
    ("send to ifsc SYNR0 556677", "SYNR0 556677", "SYNR0556677"),
    ("ifsc synr0 004512 . do fast", "synr0 004512", "SYNR0004512"),
    ("IFSC: SYNR0 667788", "SYNR0 667788", "SYNR0667788"),
    ("and IFSC SYNR0 778899", "SYNR0 778899", "SYNR0778899"),
    ("ifsc SYNR 0 123456", "SYNR 0 123456", "SYNR0123456"),
    ("IFSC code synr-0-112233", "synr-0-112233", "SYNR0112233"),
    ("ifsc synr0330055", "synr0330055", "SYNR0330055"),
    ("IFS code SYNR0 12AB34", "SYNR0 12AB34", "SYNR012AB34"),
    ("ifsc SYNR0556677", "SYNR0556677", "SYNR0556677"),
])
def test_ifsc_spaced(text, raw, norm):
    assert hits(text, "ifsc") == [(raw, norm)]


@pytest.mark.parametrize("text", [
    "SYNR0 556677 is my number",                 # no IFSC word in front
    "ifsc SYNR0 55",                             # too short
    "ifsc SYNR0 abcdef",                         # fewer than 3 digits in the last six
    "we spoke at 10 am, call back SYNR0 556677",  # IFSC word too far away
])
def test_ifsc_not_without_context(text):
    assert hits(text, "ifsc") == []


@pytest.mark.parametrize("text,raw,norm", [
    ("courier tracking SYNTRK 5521 8830", "SYNTRK 5521 8830", "SYNTRK55218830"),
    ("trade ref TRD#7781", "TRD#7781", "TRD7781"),
    ("ticket no TKT 55218 8830", "TKT 55218 8830", "TKT552188830"),
    ("order id ABCD 5521 8830 7712 .", "ABCD 5521 8830 7712", "ABCD552188307712"),
    ("ref: SYN#55-21", "SYN#55-21", "SYN55-21"),
    ("case no CR#2026#77410", "CR#2026#77410", "CR202677410"),
])
def test_reference_spaced_or_hash(text, raw, norm):
    assert hits(text, "reference") == [(raw, norm)]


@pytest.mark.parametrize("text", [
    "ref ABC 4500 rupees",                      # amount after the letters
    "ref ABC 4500 Rs",
    "ref ABC 4500",                              # only 4 digits in total
    "ticket price is ok 5521 8830",             # words, not a code
    "ticket no 5521 8830",                       # digits only: not joined, and 4 digits alone is not a reference
    "my ref SYNTRK 5521 8830 rupees",           # the number is read as an amount here
])
def test_reference_not_joined(text):
    got = hits(text, "reference")
    assert all(" " not in raw for raw, _ in got)
    assert "SYNTRK55218830" not in [n for _, n in got] or "rupees" not in text


def test_hash_only_after_context():
    assert hits("see TRD#7781 and ABC#1234", "reference") == []   # no context word
    assert hits("tel #7781 ref", "reference") == []


def test_evidence_span_matches_raw():
    m = {"message_id": "S-M001", "index": 1, "role": "suspect", "text": "courier tracking SYNTRK 5521 8830 pls"}
    h = [x for x in extract_message(m)[0] if x.type == "reference"][0]
    assert m["text"][h.start:h.end] == h.raw == "SYNTRK 5521 8830"
