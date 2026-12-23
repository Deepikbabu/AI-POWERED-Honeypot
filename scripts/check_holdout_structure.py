"""Counts-only sanity check of the blind hold-out set (data/eval/holdout).

It prints file ids and the KIND of problem, never message text or identifier values, so the hold-out can be
checked without anyone reading it. It does not import or run any extraction code.

  python scripts/check_holdout_structure.py [--holdout2]
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

HOLD = Path(__file__).resolve().parent.parent / "data" / "eval" / "holdout"
PREFIX = "HOLD"
PLATFORMS = {"whatsapp", "telegram", "instagram", "sms", "website"}
LANGS = {"en", "ta", "tanglish"}
ROLES = {"suspect", "ai_persona", "victim", "officer"}
TYPES = {"phone", "upi", "email", "url", "domain", "ifsc", "bank_account", "crypto_wallet", "handle", "amount", "reference", "app_name"}


def fold(text: str) -> str:
    return "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c for c in text)


def synthetic_ok(t: str, n) -> bool:
    n = str(n)
    if t == "phone":
        return re.fullmatch(r"\+9190000\d{5}", n) is not None
    if t == "upi":
        return n.startswith("syn") and "@" in n
    if t == "email":
        return n.endswith(".example")
    if t in ("url", "domain"):
        host = re.sub(r"^[a-z]+://", "", n).split("/")[0].split("?")[0].split(":")[0]
        return host.endswith(".example")
    if t == "ifsc":
        return n.startswith("SYNR")
    if t == "bank_account":
        return n.startswith("9000")
    if t == "handle":
        return n.startswith("@syn_")
    return True


def main() -> int:
    global HOLD, PREFIX
    if "--holdout2" in sys.argv:                 # the second blind set: data/eval/holdout2, ids HOLD2-0001 ...
        HOLD, PREFIX = HOLD.parent / "holdout2", "HOLD2"
    problems: list[str] = []
    chats, golds = {}, {}
    for kind, store in (("chats", chats), ("gold", golds)):
        for p in sorted((HOLD / kind).glob(f"{PREFIX}-*.json")):
            try:
                store[p.stem] = json.loads(p.read_text(encoding="utf-8"))
            except Exception as e:  # noqa: BLE001
                problems.append(f"{p.name}: not valid JSON ({type(e).__name__})")
    if set(chats) != set(golds):
        problems.append(f"chat and gold ids differ: only chat {sorted(set(chats) - set(golds))}, only gold {sorted(set(golds) - set(chats))}")
    langs, plats, kinds, msgs = Counter(), Counter(), Counter(), 0
    types, decoy_types = Counter(), Counter()
    secrets = persona_decoys = split_items = 0
    for cid, c in chats.items():
        langs[c.get("language")] += 1
        plats[c.get("platform")] += 1
        kinds[c.get("kind")] += 1
        if c.get("language") not in LANGS or c.get("platform") not in PLATFORMS or c.get("synthetic") is not True:
            problems.append(f"{cid}: language/platform/synthetic flag is not as specified")
        ms = c.get("messages") or []
        msgs += len(ms)
        for n, m in enumerate(ms, 1):
            if m.get("index") != n or m.get("message_id") != f"{cid}-M{n:03d}":
                problems.append(f"{cid}: message {n} has a wrong index or message_id")
            if m.get("role") not in ROLES:
                problems.append(f"{cid}: message {n} has an unknown role")
            if m.get("sha256") != hashlib.sha256(str(m.get("text", "")).encode("utf-8")).hexdigest():
                problems.append(f"{cid}: message {n} sha256 does not match its text")
        roles = {m.get("role") for m in ms}
        if c.get("kind") == "honeypot" and not {"ai_persona", "suspect"} <= roles:
            problems.append(f"{cid}: honeypot chat without both ai_persona and suspect")
        # text-level look for real-looking values (coarse; names the kind only)
        for n, m in enumerate(ms, 1):
            t = fold(str(m.get("text", "")))
            for mail in re.findall(r"[\w.+-]+\s?@\s?[\w-]+(?:\.[\w-]+)*", t):
                tail = mail.split("@")[-1].strip().lower()
                user = re.sub(r"\s", "", mail.split("@")[0]).lower()
                if "." in tail and not tail.endswith(".example"):
                    problems.append(f"{cid}: message {n} has an email-like value that does not end in .example")
                elif "." not in tail and not user.lstrip("@").startswith(("syn", "test", "_")) and tail in {"ybl", "okaxis", "oksbi", "okhdfcbank", "paytm", "upi"}:
                    problems.append(f"{cid}: message {n} has a UPI-like value that does not start with syn")
            for url in re.findall(r"https?://[^\s)]+", t):
                if ".example" not in url.lower().split("/")[2] if len(url.split("/")) > 2 else True:
                    problems.append(f"{cid}: message {n} has a link whose host does not end in .example")
    for cid, g in golds.items():
        c = chats.get(cid)
        if not c:
            continue
        n_msgs = len(c.get("messages") or [])
        for k in ("identifiers", "near_miss_decoys", "decoys_not_suspect", "outcome", "secrets_requested", "secrets_seen"):
            if k not in g:
                problems.append(f"{cid}: gold has no '{k}'")
        for n, e in enumerate(g.get("identifiers", []), 1):
            if e.get("type") not in TYPES:
                problems.append(f"{cid}: gold item {n} has an unknown type")
                continue
            types[e["type"]] += 1
            idxs = e.get("message_indexes") or [e.get("message_index")]
            if e.get("split"):
                split_items += 1
            if any(not isinstance(i, int) or not 1 <= i <= n_msgs for i in idxs):
                problems.append(f"{cid}: gold item {n} points at a message that does not exist")
                continue
            if e.get("source_role") != c["messages"][idxs[0] - 1]["role"]:
                problems.append(f"{cid}: gold item {n} source_role differs from that message's role")
            if not synthetic_ok(e["type"], e.get("normalized")):
                problems.append(f"{cid}: gold item {n} ({e['type']}) breaks the synthetic-value rule")
            parts = e.get("raw_parts") if e.get("split") else [e.get("raw")]
            for part, i in zip(parts or [], idxs):
                if str(part) not in c["messages"][i - 1]["text"]:
                    problems.append(f"{cid}: gold item {n}: its raw text is not inside message {i}")
        for kind, lst in (("near_miss_decoys", g.get("near_miss_decoys", [])), ("decoys_not_suspect", g.get("decoys_not_suspect", []))):
            for n, e in enumerate(lst, 1):
                i = e.get("message_index")
                if not isinstance(i, int) or not 1 <= i <= n_msgs:
                    problems.append(f"{cid}: {kind} item {n} points at a message that does not exist")
                elif str(e.get("raw")) not in c["messages"][i - 1]["text"]:
                    problems.append(f"{cid}: {kind} item {n}: its raw text is not inside message {i}")
                if kind == "near_miss_decoys":
                    decoy_types[e.get("type")] += 1
                else:
                    persona_decoys += 1
        secrets += len(g.get("secrets_seen", []))
        oc = g.get("outcome", {})
        if oc.get("money_lost") not in (True, False, None):
            problems.append(f"{cid}: outcome.money_lost must be true, false or null")
    print(f"chats: {len(chats)}  gold files: {len(golds)}  messages: {msgs}")
    print(f"language: {dict(langs)}  platform: {dict(plats)}  kind: {dict(kinds)}")
    print(f"gold identifiers by type: {dict(sorted(types.items()))}  (split across messages: {split_items})")
    print(f"near-miss decoys by type: {dict(sorted(decoy_types.items()))}  ai_persona decoys: {persona_decoys}  secret values: {secrets}")
    expect = [(len(chats) == 15, "15 chats"), (langs == Counter({"en": 5, "ta": 5, "tanglish": 5}), "5 en / 5 ta / 5 tanglish"),
              (kinds["honeypot"] >= 3, ">= 3 honeypot chats"), (len(plats) >= 4, "mixed platforms"),
              (all(decoy_types.get(t, 0) >= 2 for t in ("phone", "upi", "email", "url", "ifsc", "bank_account", "crypto_wallet", "handle", "amount", "reference")),
               ">= 2 near-miss decoys for each of 10 types")]
    for ok, what in expect:
        print(f"[{'PASS' if ok else 'FAIL'}] {what}")
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems[:80]:
            print("  -", p)
    else:
        print("\nno structural problems")
    return 0 if not problems and all(ok for ok, _ in expect) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
