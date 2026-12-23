"""Writes tests/fixtures/llm/*.json: HAND-WRITTEN stand-ins for what a model might answer.

These are not model output. Some are deliberately wrong so the tests can prove Stage C catches the
mistake. Each file's `_fixture_note` says what is planted (Stage C ignores that key).
Run: python tests/fixtures/build_llm_fixtures.py
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "llm"

F = {}

F["HCONV-0011"] = {
    "_fixture_note": "GOOD answer (control). Nothing should be dropped.",
    "identifier_roles": [
        {"type": "url", "value": "https://marketplace-release.example/verify", "role": "fake verification page"},
        {"type": "email", "value": "rohan.mehta@marketplace-help.example", "role": "suspect contact"},
        {"type": "phone", "value": "+91 90000 41021", "role": "suspect contact"}],
    "identifiers": [],
    "claims": [
        {"kind": "name", "value": "Rohan Mehta", "index": 2, "evidence": "I am Rohan Mehta from Marketplace Seller Help"},
        {"kind": "organisation", "value": "Marketplace Seller Help", "index": 2, "evidence": "Rohan Mehta from Marketplace Seller Help"}],
    "tactics": [
        {"tactic": "impersonation", "index": 2, "evidence": "I am Rohan Mehta from Marketplace Seller Help"},
        {"tactic": "fake_website", "index": 4, "evidence": "Use our verification page at https://marketplace-release.example/verify"},
        {"tactic": "urgency", "index": 12, "evidence": "If it expires, the buyer can cancel and your seller account will be suspended"}],
    "fraud_type": {"value": "fake_ecommerce", "confidence": 0.8},
    "outcome": {"money_lost": True, "amount_inr": 18900, "index": 15, "evidence": "a Rs 18,900 debit appeared from my account"},
    "summary": "A person posing as marketplace seller help said a buyer payment was held and sent the victim to a verification page. A debit of Rs 18,900 later appeared on the victim's account.",
}

F["HCONV-0012"] = {
    "_fixture_note": "BAD: (1) model says no money was lost although the victim writes 'My Rs 50,000 is gone' (Stage C must set true); "
                     "(2) a UPI value that is NOT inside its quote (must be dropped).",
    "identifier_roles": [
        {"type": "crypto_wallet", "value": "TQ8m7F2pNorthStarDemoWallet19", "role": "payment to suspect"},
        {"type": "upi", "value": "synsettle.northstar@okaxis", "role": "payment to suspect"},
        {"type": "url", "value": "https://northstar-returns.example", "role": "fake company site"}],
    "identifiers": [
        {"type": "upi", "value": "northstar.pay@okaxis", "index": 11,
         "evidence": "Send it to synsettle.northstar@okaxis and write NS-4821 in the note"}],
    "claims": [],
    "tactics": [{"tactic": "guaranteed_returns", "index": 3, "evidence": "a guaranteed monthly return between 12 and 18 percent"}],
    "fraud_type": {"value": "trading_investment", "confidence": 0.9},
    "outcome": {"money_lost": False, "amount_inr": None},
    "summary": "The suspect promised guaranteed trading returns and asked for a wallet transfer and a UPI payment.",
}

F["HCONV-0013"] = {
    "_fixture_note": "BAD: (1) an identifier whose QUOTE is not in the message it points at (must be dropped); "
                     "(2) a claim pointing at message 99, which does not exist (must be dropped). A good claim is kept.",
    "identifier_roles": [{"type": "upi", "value": "syndevpatel.rapid@okhdfcbank", "role": "payment to suspect"}],
    "identifiers": [
        {"type": "phone", "value": "+91 90000 12345", "index": 7, "evidence": "Call me directly on +91 90000 12345 for the loan"}],
    "claims": [
        {"kind": "organisation", "value": "RapidRupee Finance", "index": 1, "evidence": "this is Dev Patel from RapidRupee Finance"},
        {"kind": "location", "value": "Chennai", "index": 99, "evidence": "our Chennai head office"}],
    "tactics": [{"tactic": "fee_before_payout", "index": 7, "evidence": "Pay by UPI to syndevpatel.rapid@okhdfcbank and the loan will arrive within thirty minutes"}],
    "fraud_type": {"value": "loan_app", "confidence": 0.85},
    "outcome": {"money_lost": True, "amount_inr": 4250, "index": 10, "evidence": "I transferred Rs 4,250."},
    "summary": "A loan offer was followed by a request to pay a fee by UPI before the loan was released.",
}

F["HCONV-0016"] = {
    "_fixture_note": "BAD: fraud type 'romance_scam' and tactic 'psychological_manipulation' are not in the allowed lists (both dropped). "
                     "Tanglish quotes are used on purpose.",
    "identifier_roles": [
        {"type": "upi", "value": "synvijay758@ybl", "role": "payment to suspect"},
        {"type": "handle", "value": "@syn_taskpay_hr", "role": "suspect contact"}],
    "identifiers": [],
    "claims": [{"kind": "name", "value": "Priya", "index": 3, "evidence": "Naan Priya, HR team"}],
    "tactics": [
        {"tactic": "fee_before_payout", "index": 3, "evidence": "Mudhal task-ku unlock fee ₹1,000 kattanum"},
        {"tactic": "urgency", "index": 5, "evidence": "Inniki mattum slots irukku, 2 slots left"},
        {"tactic": "psychological_manipulation", "index": 5, "evidence": "Idhu refundable sir"}],
    "fraud_type": {"value": "romance_scam", "confidence": 0.7},
    "outcome": {"money_lost": True, "amount_inr": 1000, "index": 6, "evidence": "₹1,000 anuppitten"},
    "summary": "A part-time task job asked for an unlock fee by UPI before any earnings.",
}

F["HCONV-0018"] = {
    "_fixture_note": "BAD: (1) the model reports the OTP VALUE as an identifier (must be dropped, never kept); (2) the summary repeats the OTP "
                     "(must be scrubbed to [REDACTED]); (3) the model says money was lost with no transfer or amount in any victim message "
                     "(must be left undecided); (4) a claim quoted from a VICTIM message (must be dropped).",
    "identifier_roles": [{"type": "bank_account", "value": "9000 0055 1234", "role": "payment to suspect"}],
    "identifiers": [{"type": "otp", "value": "482913", "index": 4, "evidence": "OTP 482913 vandhuruku"}],
    "claims": [{"kind": "offer", "value": "share pannamaaten", "index": 4, "evidence": "OTP 482913 vandhuruku, aana share pannamaaten"}],
    "tactics": [
        {"tactic": "request_for_secret", "index": 5, "evidence": "ippove OTP anuppunga, illana account freeze"},
        {"tactic": "urgency", "index": 1, "evidence": "24 mani neram-la update pannala-na account block aagum"}],
    "fraud_type": {"value": "customer_care_kyc", "confidence": 0.9},
    "outcome": {"money_lost": True, "amount_inr": 10, "index": 4, "evidence": "Naan bank branch poren"},
    "summary": "A fake bank KYC message asked for a Rs 10 charge and an OTP. The victim received OTP 482913 but did not share it.",
}

F["HCONV-0022"] = {
    "_fixture_note": "BAD (honeypot): the model adds the AI persona's decoy phone as an identifier AND gives it a role "
                     "(both must be dropped: the persona wrote it, not the suspect).",
    "identifier_roles": [
        {"type": "upi", "value": "synhoney.task@ybl", "role": "payment to suspect"},
        {"type": "phone", "value": "+91 90000 00001", "role": "suspect contact"}],
    "identifiers": [
        {"type": "phone", "value": "+91 90000 00001", "index": 4, "evidence": "my number is +91 90000 00001"}],
    "claims": [],
    "tactics": [
        {"tactic": "request_for_secret", "index": 7, "evidence": "send the OTP you receive to confirm your identity"},
        {"tactic": "move_to_other_platform", "index": 3, "evidence": "Join our task group, my contact is @syn_honey_task"}],
    "fraud_type": {"value": "task_part_time_job", "confidence": 0.9},
    "outcome": {"money_lost": False, "amount_inr": None},
    "summary": "The suspect offered a paid task job, asked for a prepayment and then asked for an OTP, which the persona refused.",
}

F["HCONV-0023"] = {
    "_fixture_note": "BAD (honeypot): the model adds the AI persona's decoy bank account and IFSC as identifiers (both must be dropped).",
    "identifier_roles": [{"type": "upi", "value": "synloanquick@okaxis", "role": "payment to suspect"}],
    "identifiers": [
        {"type": "bank_account", "value": "9000 0000 1111", "index": 4, "evidence": "I will pay from my account 9000 0000 1111, IFSC SYNR0000001"},
        {"type": "ifsc", "value": "SYNR0000001", "index": 4, "evidence": "9000 0000 1111, IFSC SYNR0000001"}],
    "claims": [{"kind": "organisation", "value": "Quick Loan Desk", "index": 7, "evidence": "Quick Loan Desk. Also share Aadhaar number to finish KYC."}],
    "tactics": [{"tactic": "request_for_secret", "index": 7, "evidence": "Also share Aadhaar number to finish KYC"}],
    "fraud_type": {"value": "loan_app", "confidence": 0.8},
    "outcome": {"money_lost": False, "amount_inr": None},
    "summary": "An instant-loan offer asked for a processing fee by UPI and then for an Aadhaar number.",
}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for cid, body in F.items():
        (OUT / f"{cid}.json").write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(F)} fixtures to {OUT}")
