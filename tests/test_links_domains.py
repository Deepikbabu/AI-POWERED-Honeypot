"""Fix (c): links and domains. One normal form, [dot] / dot, tracking junk, links without http, bare domains.

Every new reading has tests for the look-alike that must NOT be read as a link."""
from __future__ import annotations

import hashlib

import pytest

from extraction.checks import verify_result
from extraction.pipeline import run_extraction
from extraction.rules import extract_message
from extraction.validators import normalize_url


def hits(text):
    h, _ = extract_message({"message_id": "X-M001", "index": 1, "role": "suspect", "text": text, "sha256": ""})
    return h


def one(text, kind):
    return [h.normalized for h in hits(text) if h.type == kind]


@pytest.mark.parametrize("raw,expected", [
    ("https://syn-a.example/pay", "https://syn-a.example/pay"),
    ("HTTPS://SYN-A.Example/Pay", "https://syn-a.example/Pay"),                # scheme and host lower-case, path kept
    ("www.syn-a.example/results", "https://syn-a.example/results"),
    ("syn-a.example/pay/", "https://syn-a.example/pay"),                        # no scheme -> https, trailing slash dropped
    ("http://syn-a.example/update", "http://syn-a.example/update"),            # a written http stays http
    ("syn-a.example/apk?utm_source=wa&fbclid=IwAR3x9Qz", "https://syn-a.example/apk"),
    ("https://syn-a.example/u?id=88121&utm_source=sms&gclid=Cj0K&utm_campaign=r9", "https://syn-a.example/u?id=88121"),
    ("syn-a.example/bill/5510?igshid=abc123", "https://syn-a.example/bill/5510"),
    ("syn-a[dot]example/app.apk", "https://syn-a.example/app.apk"),
    ("syn-a [dot] example/verify", "https://syn-a.example/verify"),
    ("https://syn-a.example/p#section", "https://syn-a.example/p"),
    ("https://syn-a.example:8443/p", "https://syn-a.example:8443/p"),
    ("https://syn-a.example:443/p", "https://syn-a.example/p"),
    ("https://syn-a.example/Ref?token=AbC", "https://syn-a.example/Ref?token=AbC"),   # other parameters are kept as written
])
def test_one_normal_form_for_a_link(raw, expected):
    assert normalize_url(raw) == expected


def test_no_host_means_no_normal_form():
    assert normalize_url("http://refund-powerKirari") is None
    assert normalize_url("") is None


@pytest.mark.parametrize("text,expected_url", [
    ("pay on syn-shopzone.example/pay now", "https://syn-shopzone.example/pay"),
    ("open www.syn-tradeguru.example/results", "https://syn-tradeguru.example/results"),
    ("get app syn-taskpro.example/apk?utm_source=wa&fbclid=IwAR3x9Qz and register", "https://syn-taskpro.example/apk"),
    ("go syn-bankkyc [dot] example/verify", "https://syn-bankkyc.example/verify"),
    ("go syn-cash-loan[dot]example/app.apk", "https://syn-cash-loan.example/app.apk"),
    ("go syn-post-track [dot] example/u?id=88121&utm_source=sms&fbclid=zzz9", "https://syn-post-track.example/u?id=88121"),
    ("see https://syn-carehelp.example/refund?utm_source=sms&utm_campaign=ref9&gclid=Cj0KCQ", "https://syn-carehelp.example/refund"),
    ("link syn-pay(dot)example/x1", "https://syn-pay.example/x1"),
])
def test_links_in_every_spelling_become_one_url_and_no_extra_domain(text, expected_url):
    h = hits(text)
    assert [x.normalized for x in h if x.type == "url"] == [expected_url]
    assert [x for x in h if x.type == "domain"] == [], "the host of a link must not also be reported as a bare domain"


@pytest.mark.parametrize("text,expected", [
    ("visit syn-tradeguru dot example for results", ["syn-tradeguru.example"]),
    ("visit syn-tradeguru[dot]example", ["syn-tradeguru.example"]),
    ("visit syn-megalotto.example now", ["syn-megalotto.example"]),
    ("visit syn99 dot example", ["syn99.example"]),
])
def test_a_bare_domain_with_no_path_stays_a_domain(text, expected):
    assert one(text, "domain") == expected and one(text, "url") == []


@pytest.mark.parametrize("text", [
    "she wore a polka dot com dress", "dot matrix printer", "the dot example was drawn", "a dot . com", "full stop dot",
    "build v3.2.1 only", "see syn-bill.pdf attached", "Rs.4500/- only", "e.g. this", "total 1.5.0 ok",
    "meet me at 10.30 am", "file.txt/abc",
])
def test_things_that_look_like_links_but_are_not(text):
    assert one(text, "url") == [] and one(text, "domain") == [], text


def test_the_host_of_an_email_is_not_also_a_domain_or_link():
    h = hits("mail help@syn-bank.example for refund")
    assert [x.type for x in h] == ["email"]
    assert [x.type for x in hits("mail help[at]syn-bank[dot]example")] == ["email"]


def test_a_link_without_a_usable_host_is_still_reported_but_marked_invalid():
    h = [x for x in hits("go http://refund-powerKirari today") if x.type == "url"]
    assert len(h) == 1 and h[0].validation == "invalid"


def test_spans_of_obfuscated_links_point_at_the_original_characters():
    text = "ok syn-bankkyc [dot] example/verify and syn-cash-loan[dot]example/rupeefast.apk bye"
    c = {"conversation_id": "T", "platform": "sms", "synthetic": True, "messages": [{
        "message_id": "T-M001", "index": 1, "ts": "2026-12-20T10:00:00+05:30", "role": "suspect", "text": text,
        "sha256": hashlib.sha256(text.encode()).hexdigest()}]}
    res = run_extraction(c)
    urls = [i for i in res.identifiers if i.type == "url"]
    assert [i.raw for i in urls] == ["syn-bankkyc [dot] example/verify", "syn-cash-loan[dot]example/rupeefast.apk"]
    assert [i.normalized for i in urls] == ["https://syn-bankkyc.example/verify", "https://syn-cash-loan.example/rupeefast.apk"]
    assert all(text[i.start:i.end] == i.raw for i in urls)
    assert verify_result(c, res) == []
    assert any(i.type == "app_name" for i in res.identifiers)       # the .apk name is still read from the link


def test_a_second_link_in_the_same_message_is_not_swallowed():
    assert len(one("a syn-a.example/x1 and syn-b.example/y2", "url")) == 2


def test_a_generic_apk_file_name_is_not_an_app_name():
    for name in ("app", "install", "update", "base", "release"):
        h = hits(f"get syn-x.example/{name}.apk now")
        assert [x for x in h if x.type == "app_name"] == [], name
        assert [x.normalized for x in h if x.type == "url"] == [f"https://syn-x.example/{name}.apk"]
    assert [x.normalized for x in hits("get syn-x.example/rupeefast.apk") if x.type == "app_name"] == ["rupeefast"]
