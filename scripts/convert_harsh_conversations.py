"""Convert Harsh's 15 conversations into our honeypot chat format, with every value outside
the reserved synthetic range replaced (mapping: data/synthetic/harsh_value_map.json).

    python scripts/convert_harsh_conversations.py --src <path to tncyberhackathon>/conversations

Harsh's `scammer` -> `suspect`; `victim` -> `victim` (these are complaint-style chats, not
honeypot chats, so there is no `ai_persona`). Platform, suspect_account and timestamps are NOT in
Harsh's files: they are assigned here for testing and the conversation is marked accordingly.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chatfmt import ROOT, make_conversation, write_conversation  # noqa: E402

# source file -> (platform, language). Platform is assigned from the scenario text, for testing only.
PLATFORM = {
    "01_bank_account_phishing": "call_transcript", "02_upi_refund_remote_access": "call_transcript",
    "03_fake_remote_job": "whatsapp", "04_crypto_investment_group": "telegram",
    "05_customs_police_impersonation": "call_transcript", "06_advance_fee_loan": "whatsapp",
    "07_friend_impersonation_emergency": "whatsapp", "08_lottery_prize_fee": "sms",
    "09_email_recovery_code": "whatsapp", "10_romance_emergency_giftcards": "instagram",
    "01_marketplace_payment_redirect": "whatsapp", "02_fake_investment_recovery": "whatsapp",
    "03_loan_identity_theft": "whatsapp", "04_customs_authority_impersonation": "call_transcript",
    "05_romance_job_crypto_combo": "instagram",
}
ORDER = [f"{n}" for n in PLATFORM]          # insertion order = HCONV-0001 ... HCONV-0015


def load_map() -> list[tuple[str, str]]:
    m = json.loads((ROOT / "data" / "synthetic" / "harsh_value_map.json").read_text(encoding="utf-8"))
    pairs = []
    for section in ("phone", "ifsc", "bank_account", "upi"):
        pairs += list(m[section].items())
    return sorted(pairs, key=lambda p: -len(p[0]))      # longest first


def suspect_account(platform: str, n: int) -> str:
    return f"+91 90000 {70000 + n}" if platform in ("whatsapp", "sms", "call_transcript") else f"@syn_h{n:04d}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, required=True)
    args = ap.parse_args()
    pairs = load_map()
    replaced = {old: 0 for old, _ in pairs}
    for n, name in enumerate(ORDER, 1):
        path = args.src / f"{name}.json"
        if not path.exists():
            path = args.src / "detailed_conversations" / f"{name}.json"
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        msgs = []
        for m in data["messages"]:
            text = m["text"]
            for old, new in pairs:
                if old in text:
                    replaced[old] += text.count(old)
                    text = text.replace(old, new)
            msgs.append(("suspect" if m["speaker"] == "scammer" else "victim", text))
        platform = PLATFORM[name]
        conv = make_conversation(f"HCONV-{n:04d}", platform, suspect_account(platform, n), "en", msgs,
                                 kind="complaint_style", origin=f"harsh:{path.name} (id {data.get('id')})",
                                 notes="Platform, suspect_account and timestamps are assigned for testing; the original has none.")
        write_conversation(conv)
    unused = [o for o, c in replaced.items() if c == 0]
    print(f"Converted {len(ORDER)} conversations. Replacements: {sum(replaced.values())}. Unused map entries: {unused}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
