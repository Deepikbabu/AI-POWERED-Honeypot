"""Shared builder for the honeypot chat format used by tests and evaluation.

One file per conversation:
{conversation_id, platform, suspect_account, case_id, language, synthetic, kind, origin,
 messages: [{message_id, index, ts, role, text, sha256}]}
role: suspect | ai_persona | officer | victim.  ts values are SYNTHETIC (generated, not real).
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IST = timezone(timedelta(hours=5, minutes=30))
OUT_DIR = ROOT / "data" / "synthetic" / "conversations"
PLATFORMS = ("telegram", "whatsapp", "instagram", "website", "sms", "call_transcript")
ROLES = ("suspect", "ai_persona", "officer", "victim")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_conversation(conversation_id: str, platform: str, suspect_account: str, language: str,
                      messages: list[tuple[str, str]], kind: str, origin: str,
                      start: datetime | None = None, notes: str = "") -> dict:
    assert platform in PLATFORMS, platform
    start = start or datetime(2026, 12, 20, 10, 58, tzinfo=IST)
    out = []
    for i, (role, text) in enumerate(messages, 1):
        assert role in ROLES, role
        out.append({"message_id": f"{conversation_id}-M{i:03d}", "index": i,
                    "ts": (start + timedelta(minutes=2 * (i - 1))).isoformat(),
                    "role": role, "text": text, "sha256": sha256_text(text)})
    d = {"conversation_id": conversation_id, "platform": platform, "suspect_account": suspect_account,
         "case_id": None, "language": language, "synthetic": True, "ts_synthetic": True,
         "kind": kind, "origin": origin, "messages": out}
    if notes:
        d["notes"] = notes
    return d


def write_conversation(conv: dict) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p = OUT_DIR / f"{conv['conversation_id']}.json"
    p.write_text(json.dumps(conv, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p
