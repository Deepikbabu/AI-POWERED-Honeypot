"""Check the synthetic data.

1. RULES: every phone, UPI ID, email, website, IFSC, handle and bank account in the conversations,
   complaints and chats must be inside the reserved synthetic range (CLAUDE.md rule 2).
2. GOLD CROSS-CHECK: a deliberately simple regex sweep lists identifier-like strings that the
   hand-written gold does not mention, to catch human omissions. It is a QA aid only; the gold
   itself is not generated from it.

    python scripts/check_synthetic_data.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TAMIL = str.maketrans("௦௧௨௩௪௫௬௭௮௯", "0123456789")
ALLOWED_REAL_SITES = {"amazon.in"}          # S7 complaint: a common site on purpose (must never match)

PHONE = re.compile(r"(?<![\w@])(?:\+?[\dO௦-௯][\dO௦-௯\s\-]{8,16}[\dO௦-௯])(?![\w@])")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
UPI = re.compile(r"(?<![\w.@])[\w.\-]+\s?@\s?[a-z]{2,}\b(?!\.)", re.I)
URL = re.compile(r"https?://[^\s,;)]+")
IFSC = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
HANDLE = re.compile(r"(?<![\w@.])@[A-Za-z][\w]{3,31}\b")
ACCT = re.compile(r"(?:account|a/c)[^\d]{0,30}((?:\d[\s]?){9,18})", re.I)


def digits(s: str) -> str:
    return re.sub(r"\D", "", s.translate(TAMIL).replace("O", "0"))


def scan_text(text: str) -> list[tuple[str, str, str]]:
    """Return [(rule_name, value, problem)] for values outside the reserved range."""
    bad = []
    covered: list[tuple[int, int]] = []

    def free(m):
        return not any(m.start() < e and s < m.end() for s, e in covered)

    for m in EMAIL.finditer(text):
        covered.append((m.start(), m.end()))
        if not m.group(0).lower().endswith(".example"):
            bad.append(("email", m.group(0), "must end in .example"))
    for m in URL.finditer(text):
        covered.append((m.start(), m.end()))
        host = re.sub(r"^https?://(www\.)?", "", m.group(0).rstrip(".")).split("/")[0].split(":")[0].lower()
        if not host.endswith(".example") and host not in ALLOWED_REAL_SITES:
            bad.append(("website", host, "must end in .example"))
    for m in UPI.finditer(text):
        if free(m):
            v = re.sub(r"\s", "", m.group(0)).lower()
            covered.append((m.start(), m.end()))
            if not v.startswith("syn"):
                bad.append(("upi", v, "must start with syn"))
    for m in IFSC.finditer(text):
        covered.append((m.start(), m.end()))
        if not m.group(0).startswith("SYNR"):
            bad.append(("ifsc", m.group(0), "must start with SYNR"))
    for m in HANDLE.finditer(text):
        if free(m) and not m.group(0).lower().startswith("@syn_"):
            bad.append(("handle", m.group(0), "must start with syn_"))
    for m in ACCT.finditer(text):
        d = digits(m.group(1))
        if not d.startswith("9000"):
            bad.append(("bank_account", d, "synthetic accounts start with 9000"))
        covered.append((m.start(1), m.end(1)))
    for m in PHONE.finditer(text):
        if not free(m):
            continue
        raw = m.group(0).strip()
        d = digits(raw)
        # only strings that can be a phone number: +country form, or an Indian mobile (10 digits starting 6-9)
        looks_like_phone = raw.startswith("+") or (len(d) == 10 and d[0] in "6789") or (len(d) == 12 and d.startswith("91"))
        if looks_like_phone and 10 <= len(d) <= 13:
            local = d[-10:]
            if not local.startswith("90000"):
                bad.append(("phone", m.group(0).strip(), "must be +91 90000 xxxxx"))
    return bad


def conversation_files():
    return sorted((DATA / "synthetic" / "conversations").glob("HCONV-*.json"))


def check_rules() -> int:
    problems = 0
    for p in conversation_files():
        conv = json.loads(p.read_text(encoding="utf-8"))
        texts = [(f"{conv['conversation_id']} m{m['index']}", m["text"]) for m in conv["messages"]]
        texts.append((conv["conversation_id"] + " suspect_account", conv["suspect_account"]))
        for where, t in texts:
            for rule, val, why in scan_text(t):
                problems += 1
                print(f"RULE {where}: {rule} {val!r} {why}")
    for name in ("complaints", "chats"):
        for line in (DATA / "synthetic" / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            blob = json.dumps(rec, ensure_ascii=False)
            assert rec.get("synthetic") is True, (name, rec.get("complaint_id") or rec.get("conversation_id"))
            for rule, val, why in scan_text(blob):
                problems += 1
                print(f"RULE {name} {rec.get('complaint_id') or rec.get('conversation_id')}: {rule} {val!r} {why}")
    return problems


def gold_crosscheck() -> int:
    missing = 0
    for p in conversation_files():
        cid = p.stem
        conv = json.loads(p.read_text(encoding="utf-8"))
        gold = json.loads((DATA / "eval" / "gold" / f"{cid}.json").read_text(encoding="utf-8"))
        have = {(g["message_index"], re.sub(r"\W", "", str(g["raw"])).lower()) for g in gold["identifiers"] + gold["decoys_not_suspect"]}
        for m in conv["messages"]:
            t = m["text"]
            cands = [x.group(0) for x in EMAIL.finditer(t)] + [x.group(0) for x in URL.finditer(t)] + \
                    [re.sub(r"\s", "", x.group(0)) for x in UPI.finditer(t)] + [x.group(0) for x in IFSC.finditer(t)] + \
                    [x.group(0) for x in HANDLE.finditer(t)]
            for c in cands:
                key = re.sub(r"\W", "", c).lower()
                if not any(i == m["index"] and (key in raw or raw in key) for i, raw in have):
                    missing += 1
                    print(f"GOLD? {cid} m{m['index']}: {c!r} looks like an identifier but is not in the gold")
    return missing


if __name__ == "__main__":
    r = check_rules()
    g = gold_crosscheck()
    print(f"\nRule violations: {r}   Possible gold omissions: {g}")
    sys.exit(1 if r else 0)
