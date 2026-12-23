"""Gold answers for evaluation, WRITTEN BY HAND from the conversation text (not by running a model).

Each entry below was typed by reading the message. This script only (1) checks that every `raw`
string really appears in the stated message, so a typo in the gold cannot slip through, and
(2) writes data/eval/gold/<conversation_id>.json.

Conventions are in data/eval/gold/README.md.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "synthetic" / "conversations"
GOLD = ROOT / "data" / "eval" / "gold"


# ---- entry helpers: (type, raw as written, normalized, message index, extras) ---------
def I(type_, raw, norm, idx, **kw):
    return {"type": type_, "raw": raw, "normalized": norm, "message_index": idx, **kw}


def A(raw, amount, idx, **kw):          # amount in rupees, as an integer
    return I("amount", raw, amount, idx, **kw)


def url(raw, idx, **kw):
    return I("url", raw, raw.lower(), idx, **kw)


def upi(raw, norm, idx, **kw):
    return I("upi", raw, norm, idx, **kw)


def phone(raw, norm, idx, **kw):
    return I("phone", raw, norm, idx, **kw)


def email(raw, idx, **kw):
    return I("email", raw, raw.lower(), idx, **kw)


def handle(raw, idx, **kw):
    return I("handle", raw, raw.lower(), idx, **kw)


def ref(raw, idx, **kw):
    return I("reference", raw, raw, idx, **kw)


def out(lost, amount=None, ev=None, note=""):
    return {"money_lost": lost, "amount_inr": amount, "evidence_message_index": ev, "note": note}


# conversation_id -> {identifiers, decoys, outcome, requested, seen}
G: dict[str, dict] = {
    # ------------------------------------------------------------------ Harsh's 10 short chats
    "HCONV-0001": dict(ids=[], outcome=out(False), requested=[("otp", 11), ("card_details", 7)]),
    "HCONV-0002": dict(ids=[A("Rs 3,180", 3180, 1), A("Rs 3,180", 3180, 10)], outcome=out(False), requested=[("upi_pin", 11)]),
    "HCONV-0003": dict(ids=[A("Rs 28,000", 28000, 1), A("Rs 42,000", 42000, 1), A("Rs 1,199", 1199, 7)], outcome=out(False),
                       requested=[("aadhaar", 5), ("pan", 5), ("pan", 11)]),
    "HCONV-0004": dict(ids=[A("Rs 20,000", 20000, 1), A("Rs 60,000", 60000, 1), A("Rs 20,000", 20000, 7), A("Rs 7,500", 7500, 11)],
                       outcome=out("unknown", None, 14, "Victim says 'I will not send more funds' but no transfer or amount is stated.")),
    "HCONV-0005": dict(ids=[], outcome=out(False), requested=[("aadhaar", 7)]),
    "HCONV-0006": dict(ids=[A("Rs 4,00,000", 400000, 1), A("Rs 2,450", 2450, 7)], outcome=out(False), requested=[("aadhaar", 5), ("pan", 5)]),
    "HCONV-0007": dict(ids=[A("Rs 12,000", 12000, 5)], outcome=out(False)),
    "HCONV-0008": dict(ids=[A("Rs 18,50,000", 1850000, 1), A("Rs 4,600", 4600, 7), A("Rs 9,200", 9200, 12)],
                       outcome=out("unknown", None, 14, "Victim says 'I will not pay more fees' but never says a first fee was paid.")),
    "HCONV-0009": dict(ids=[ref("884291", 9)], outcome=out(False), requested=[("recovery_code", 7), ("recovery_code", 11), ("recovery_code", 15)]),
    "HCONV-0010": dict(ids=[A("Rs 22,000", 22000, 5)], outcome=out("unknown", None, 8, "Victim asks about 'the earlier amount'; no earlier transfer or amount is stated."),
                       requested=[("gift_card_codes", 11)]),
    # ------------------------------------------------------------------ Harsh's 5 detailed chats (values already made synthetic)
    "HCONV-0011": dict(ids=[
        A("Rs 31,500", 31500, 3), url("https://marketplace-release.example/verify", 4), email("rohan.mehta@marketplace-help.example", 6),
        A("Rs 31,500", 31500, 8), A("Rs 18,900", 18900, 9), A("Rs 18,900", 18900, 11), phone("+91 90000 41021", "+919000041021", 12),
        A("Rs 18,900", 18900, 15), A("Rs 2,000", 2000, 18)], outcome=out(True, 18900, 15, "Debit of Rs 18,900 appeared; bank says it went to a personal UPI account.")),
    "HCONV-0012": dict(ids=[
        url("https://northstar-returns.example", 3), A("Rs 50,000", 50000, 5), A("Rs 64,250", 64250, 6), A("Rs 1,00,000", 100000, 7),
        I("crypto_wallet", "TQ8m7F2pNorthStarDemoWallet19", "TQ8m7F2pNorthStarDemoWallet19", 7, validation="invalid",
          note="Fails the TRON checksum, so it is expected to be extracted but marked invalid."),
        ref("NS-4821", 7), A("Rs 50,000", 50000, 8), A("Rs 1,79,300", 179300, 10), A("Rs 22,000", 22000, 10),
        upi("synsettle.northstar@okaxis", "synsettle.northstar@okaxis", 11), ref("NS-4821", 11),
        phone("+91 90000 24516", "+919000024516", 14), email("sameer.khan@northstar-returns.example", 15),
        A("Rs 50,000", 50000, 16), A("Rs 8,500", 8500, 17)], outcome=out(True, 50000, 16, "'My Rs 50,000 is gone.'")),
    "HCONV-0013": dict(ids=[
        A("Rs 3,50,000", 350000, 1), url("https://rapidrupee-loans.example/apply", 3), email("dev.patel@rapidrupee-finance.example", 3),
        A("Rs 4,250", 4250, 6), upi("syndevpatel.rapid@okhdfcbank", "syndevpatel.rapid@okhdfcbank", 7), A("Rs 4,250", 4250, 10),
        A("Rs 6,700", 6700, 10), A("Rs 4,250", 4250, 14), phone("+91 90000 66314", "+919000066314", 16)],
        outcome=out(True, 4250, 10, "'I transferred Rs 4,250.'"), requested=[("net_banking_id", 15), ("otp", 15)]),
    "HCONV-0014": dict(ids=[
        ref("NPIU-771-204", 3), phone("+91 90000 77062", "+919000077062", 6),
        I("bank_account", "account ending 4812", "4812", 10, partial=True, optional=True, note="Only the last 4 digits are given."),
        I("ifsc", "SYNR0002190", "SYNR0002190", 10), A("Rs 2,40,000", 240000, 11), A("Rs 2,40,000", 240000, 12), A("Rs 85,000", 85000, 13),
        email("vikram.rao.investigation@parcel-case.example", 17)], outcome=out(True, 240000, 12, "'I sent Rs 2,40,000 from my savings account.'")),
    "HCONV-0015": dict(ids=[
        A("Rs 8,000", 8000, 5), A("Rs 15,000", 15000, 5), url("https://brightpath-tasks.example", 5), email("hr@brightpath-media.example", 5),
        A("Rs 5,000", 5000, 6), A("Rs 5,000", 5000, 8), A("Rs 1,240", 1240, 8), A("Rs 18,000", 18000, 9), A("Rs 27,500", 27500, 10),
        I("bank_account", "900000009821", "900000009821", 10), I("ifsc", "SYNR0004512", "SYNR0004512", 10), ref("BP-99214", 11),
        A("Rs 27,500", 27500, 12), A("Rs 39,800", 39800, 12), A("Rs 11,000", 11000, 12), A("Rs 1,240", 1240, 14), A("Rs 27,500", 27500, 14),
        phone("+91 90000 88230", "+919000088230", 16), email("neil.thomas@brightpath-media.example", 17), A("Rs 3,000", 3000, 17),
        A("Rs 32,500", 32500, 18)], outcome=out(True, 32500, 18, "'I lost Rs 32,500 total.'")),
    # ------------------------------------------------------------------ new Tamil / Tanglish chats
    "HCONV-0016": dict(ids=[
        A("₹3,000", 3000, 1), handle("@syn_taskpay_hr", 3), A("₹1,000", 1000, 3), A("₹1,500", 1500, 3),
        upi("synvijay758 @ ybl", "synvijay758@ybl", 5, note="Spaces around @; overlaps complaints S1."),
        A("₹1,000", 1000, 6), A("₹5,000", 5000, 7)], outcome=out(True, 1000, 6, "'₹1,000 anuppitten' (I sent).")),
    "HCONV-0017": dict(ids=[
        A("₹2,00,000", 200000, 1), phone("9000O53183", "+919000053183", 3, note="Letter O written for zero; overlaps complaint S1-004."),
        I("app_name", "RupeeFast", "rupeefast", 3, optional=True),
        url("https://syn-rupeefast.example/rupeefast.apk", 4), A("₹3,500", 3500, 5),
        I("bank_account", "900000551234", "900000551234", 5, note="Shared with HCONV-0018 and complaint X1-001."),
        I("ifsc", "SYNR0000214", "SYNR0000214", 5), A("₹3,500", 3500, 8), A("₹6,000", 6000, 9)],
        outcome=out(True, 3500, 8, "'₹3,500 அனுப்பிவிட்டேன்' (I sent).")),
    "HCONV-0018": dict(ids=[
        url("https://syn-kycupdate.example/verify", 1), A("₹10", 10, 3),
        I("bank_account", "9000 0055 1234", "900000551234", 3, note="Spaces inside the number; shared with HCONV-0017."),
        I("ifsc", "SYNR0000214", "SYNR0000214", 3)], outcome=out(False), requested=[("otp", 3), ("otp", 5)],
        seen=[("otp", 4)]),
    "HCONV-0019": dict(ids=[
        phone("+91 ௯௦௦௦௦ ௬௧௨௩௪", "+919000061234", 3, note="Tamil digits."),
        email("syn.cbi.officer@police-verify.example", 5),
        A("ஒன்பது லட்சம் ரூபாய்", 900000, 5, optional=True, note="Amount in Tamil words (nine lakh)."),
        A("ஒன்பது லட்சம் ரூபாய்", 900000, 6, optional=True, note="Amount in Tamil words (nine lakh)."),
        A("₹2,50,000", 250000, 7)], outcome=out(True, 900000, 6, "'ஒன்பது லட்சம் ரூபாய் அனுப்பிவிட்டேன்' (I sent nine lakh rupees).")),
    "HCONV-0020": dict(ids=[
        url("https://syn-fashionhub.example/product/221", 1), A("₹1,499", 1499, 3), upi("synfashionhub@okaxis", "synfashionhub@okaxis", 3),
        A("₹1,499", 1499, 4), A("₹250", 250, 5), phone("+91 90000 42020", "+919000042020", 7)],
        outcome=out(True, 1499, 4, "'pay pannitten ₹1,499' (I paid).")),
    "HCONV-0021": dict(ids=[
        url("https://app.syn-trademax.example/login", 3), handle("@syn_trademax_support", 3), A("₹25,000", 25000, 5),
        upi("synmax.deposit@ybl", "synmax.deposit@ybl", 5), A("₹25,000", 25000, 6), A("₹10,000", 10000, 7)],
        outcome=out(True, 25000, 6, "'₹25,000 அனுப்பிவிட்டேன்' (I sent).")),
    # ------------------------------------------------------------------ honeypot chats (decoys are the persona's values)
    "HCONV-0022": dict(ids=[
        A("₹4,000", 4000, 1), handle("@syn_honey_task", 3), A("₹1,500", 1500, 3), upi("synhoney.task@ybl", "synhoney.task@ybl", 5),
        url("https://syn-honeytasks.example", 9)],
        decoys=[phone("+91 90000 00001", "+919000000001", 4, why="Mentioned by the AI persona as its own number.")],
        outcome=out(False), requested=[("otp", 7)]),
    "HCONV-0023": dict(ids=[
        A("₹1,00,000", 100000, 1), A("₹2,000", 2000, 1), upi("synloanquick@okaxis", "synloanquick@okaxis", 3),
        url("https://syn-quickloan.example/apply", 3)],
        decoys=[I("bank_account", "9000 0000 1111", "900000001111", 4, why="The AI persona's own decoy account."),
                I("ifsc", "SYNR0000001", "SYNR0000001", 4, why="The AI persona's own decoy IFSC.")],
        outcome=out(False), requested=[("aadhaar", 7)]),
    "HCONV-0024": dict(ids=[
        A("₹2,400", 2400, 3), upi("synsareemart@ybl", "synsareemart@ybl", 3), phone("+91 90000 42424", "+919000042424", 3)],
        decoys=[email("test.persona@syn-decoy.example", 4, why="The AI persona's own decoy email.")], outcome=out(False)),
    # ------------------------------------------------------------------ planted overlaps and decoys
    "HCONV-0025": dict(ids=[
        url("https://pay.syn-trademax.example/deposit", 3), upi("syntrademax.pay@ybl", "syntrademax.pay@ybl", 3), A("₹30,000", 30000, 3),
        A("₹30,000", 30000, 4), A("₹12,000", 12000, 5)], outcome=out(True, 30000, 4, "'I sent ₹30,000.'")),
    "HCONV-0026": dict(ids=[
        A("₹5,000", 5000, 1), handle("@syn_review_mgr_a", 3), A("₹2,000", 2000, 5), upi("synreviewpay1@ybl", "synreviewpay1@ybl", 5)],
        outcome=out(False)),
    "HCONV-0027": dict(ids=[
        A("₹5,000", 5000, 1), phone("+91 90000 45028", "+919000045028", 3), A("₹2,000", 2000, 5), upi("synreviewpay2@okaxis", "synreviewpay2@okaxis", 5)],
        outcome=out(False)),
    "HCONV-0028": dict(ids=[A("₹3,500", 3500, 1), A("₹1,200", 1200, 3), upi("synvijay785@ybl", "synvijay785@ybl", 3, note="Decoy: one digit pair swapped from synvijay758@ybl.")],
                       outcome=out(False)),
    "HCONV-0029": dict(ids=[A("₹3,000", 3000, 1), phone("+91 90000 53138", "+919000053138", 3, note="Decoy: two digits swapped from +91 90000 53183.")],
                       outcome=out(False)),
}


def build() -> int:
    problems = 0
    for cid, g in G.items():
        conv = json.loads((CONV / f"{cid}.json").read_text(encoding="utf-8"))
        msgs = {m["index"]: m for m in conv["messages"]}

        def finish(entry, decoy=False):
            m = msgs.get(entry["message_index"])
            if m is None or entry["raw"] not in m["text"]:
                print(f"GOLD ERROR {cid} m{entry['message_index']}: {entry['raw']!r} is not in that message")
                raise SystemExit(1)
            entry = dict(entry)
            entry["source_role"] = m["role"]
            entry["message_id"] = m["message_id"]
            if not decoy:
                entry["expected_label"] = "written_by_them" if m["role"] == "suspect" else None
            entry.setdefault("validation", "valid")
            return entry

        for _, idx in g.get("requested", []) + g.get("seen", []):
            assert idx in msgs, (cid, idx)
        gold = {
            "conversation_id": cid, "synthetic": True, "kind": conv["kind"], "platform": conv["platform"],
            "authored": "by hand from the conversation text",
            "identifiers": [finish(e) for e in g["ids"]],
            "decoys_not_suspect": [finish(e, True) for e in g.get("decoys", [])],
            "outcome": g["outcome"],
            "secrets_requested": [{"type": t, "message_index": i} for t, i in g.get("requested", [])],
            "secrets_seen": [{"type": t, "message_index": i, "expected_value": "[REDACTED]"} for t, i in g.get("seen", [])],
        }
        GOLD.mkdir(parents=True, exist_ok=True)
        (GOLD / f"{cid}.json").write_text(json.dumps(gold, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(G)} gold files; every raw value was found in its message.")
    return problems


if __name__ == "__main__":
    raise SystemExit(build())
