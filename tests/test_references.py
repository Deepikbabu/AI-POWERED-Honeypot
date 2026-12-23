"""Reference numbers (ticket, case, order, tracking, loan, KYC, application ...) are read only with a context word."""
import pytest

from extraction.rules import extract_message


def refs(text, role="suspect"):
    m = {"message_id": "R-M001", "index": 1, "role": role, "text": text}
    return sorted(h.normalized for h in extract_message(m)[0] if h.type == "reference")


def raws(text):
    m = {"message_id": "R-M001", "index": 1, "role": "suspect", "text": text}
    return [h.raw for h in extract_message(m)[0] if h.type == "reference"]


@pytest.mark.parametrize("text,expected", [
    # different context words, different fillers
    ("ref no KYC/2026/4471", ["KYC/2026/4471"]), ("Ref SML/8841/26", ["SML/8841/26"]), ("sis ref LN/55/2026", ["LN/55/2026"]),
    ("ticket no CC-558201", ["CC-558201"]), ("ticket ID INV-2026-0099", ["INV-2026-0099"]), ("ticket created CS-90210", ["CS-90210"]),
    ("case no CR-2026-77410", ["CR-2026-77410"]), ("order id SYN-ORD-55120", ["SYN-ORD-55120"]), ("order no TSK-88213 .", ["TSK-88213"]),
    ("tracking SYN7000445566", ["SYN7000445566"]), ("AWB: SYN8800112233", ["SYN8800112233"]), ("txn ref SYN90021ABC77", ["SYN90021ABC77"]),
    ("txn id SYNTXN90551288", ["SYNTXN90551288"]), ("wallet id  ref FX-2210-A", ["FX-2210-A"]), ("complaint number SYN2026C4471", ["SYN2026C4471"]),
    ("booking # BK_44821_X", ["BK_44821_X"]), ("PNR: SYNP882341", ["SYNP882341"]), ("grievance no. GRV/2026/00412", ["GRV/2026/00412"]),
    ("acknowledgement no 23111260004471", ["23111260004471"]), ("docket DK-44-2026", ["DK-44-2026"]),
    # weak context words with a filler, or a letters+digits code
    ("loan id LN/55/2026", ["LN/55/2026"]), ("loan no 884291", ["884291"]), ("application no: 5528841", ["5528841"]),
    ("application SYN-APP-5521", ["SYN-APP-5521"]), ("KYC ref KYC-44-2026", ["KYC-44-2026"]), ("policy no 0007421", ["0007421"]),
    ("Policy#- 0000717414", ["0000717414"]), ("claim id CLM-2026-1188", ["CLM-2026-1188"]), ("request no REQ/2026/77", ["REQ/2026/77"]),
    ("invoice INV-88-2026", ["INV-88-2026"]), ("token no: TK-5521-A", ["TK-5521-A"]),
    # Tamil, Tanglish
    ("வழக்கு எண் CR-2026-77410", ["CR-2026-77410"]), ("புகார் எண்: CMP/2026/1188", ["CMP/2026/1188"]), ("ஆர்டர் எண் SYN-ORD-1182", ["SYN-ORD-1182"]),
    ("டிக்கெட் எண் TK-88-2026", ["TK-88-2026"]), ("எண்: SYN-77-2026", ["SYN-77-2026"]), ("case number nu CR-2026-1", ["CR-2026-1"]),
    ("உங்கள் ref no KYC/2026/4471 sir", ["KYC/2026/4471"]), ("ticket 884291", ["884291"]),
])
def test_a_reference_with_a_context_word_is_read(text, expected):
    assert refs(text) == expected


def test_the_raw_value_is_kept_exactly_as_written_and_the_normalized_one_is_upper_case():
    assert raws("ref no kyc/2026/4471") == ["kyc/2026/4471"]
    assert refs("ref no kyc/2026/4471") == ["KYC/2026/4471"]


@pytest.mark.parametrize("text", [
    # no context word
    "KYC/2026/4471", "SYN7000445566", "LN/55/2026 done", "the code is ZX-9912",
    # context word but no usable code
    "ref no please", "ticket created", "case number nu", "order id", "application form", "tracking number soon",
    "ref 5", "ticket 4521", "order 12345", "case 2024", "ref no 99", "case no 1999",
    # years, dates, versions
    "ref 2024", "order dated 12/05/2026", "ticket 2026-05-12", "case 12.05.2026", "ref 1.2.3",
    # weak words with a plain number are amounts or counts
    "loan 500000", "claim 85000 approved", "policy 120000 due", "request 7500000", "token 1234567",
    # amounts and currency glued to the context word
    "request Rs2000 recd", "Claim Rs85,000 Approved", "Loan Rs5Lac @0%", "order Rs.2,500", "claim 5k", "ticket 2.5L",
    "order 85,000", "ref 1,20,000",
    # domains, emails, UPI IDs, prose
    "order syn-shop2.example now", "ref abc123@ybl", "ticket mail syn5@kyc", "loan avlble.Call-956079603", "case from police",
    "ref no TN 09 AB", "tracking id is not working", "order the book",
    "ref 123456,789", "ticket no 884291,000", "ref abc123@x", "order no abc123@", "case xyz789@",
])
def test_it_is_not_a_reference(text):
    assert refs(text) == [], text


def test_a_phone_number_after_ref_stays_a_phone():
    m = {"message_id": "R-M001", "index": 1, "role": "suspect", "text": "ref no 9000012345"}
    types = [h.type for h in extract_message(m)[0]]
    assert "phone" in types and "reference" not in types


def test_an_otp_after_ref_is_a_secret_not_a_reference():
    m = {"message_id": "R-M001", "index": 1, "role": "suspect", "text": "ref OTP 482913 share"}
    hits, secrets = extract_message(m)
    assert not [h for h in hits if h.type == "reference"] and [s for s in secrets if s.type == "otp"]


def test_two_references_in_one_message():
    assert refs("ticket no CC-558201 and order id TSK-88213") == ["CC-558201", "TSK-88213"]


def test_a_value_split_across_a_line_break_is_still_one_reference_when_on_one_line():
    assert refs("ref no:\nKYC/2026/4471") == ["KYC/2026/4471"]
