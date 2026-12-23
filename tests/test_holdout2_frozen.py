"""The second blind hold-out set must not change after it was frozen (see data/eval/holdout2/README.md)."""
import hashlib
from pathlib import Path

HOLD = Path(__file__).resolve().parent.parent / "data" / "eval" / "holdout2"


def test_holdout_files_match_the_frozen_manifest():
    expected = {}
    for line in (HOLD / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        expected[name] = digest
    actual = {p.relative_to(HOLD).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in HOLD.rglob("*") if p.is_file() and p.name != "MANIFEST.sha256"}
    assert actual == expected, "a hold-out file was added, removed or edited after the set was frozen"
    assert len([n for n in expected if n.startswith("chats/")]) == 15 and len([n for n in expected if n.startswith("gold/")]) == 15
