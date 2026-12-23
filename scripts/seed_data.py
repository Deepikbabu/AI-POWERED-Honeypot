"""Copy the synthetic officers, complaints and chats into the store (default data/store/).

    python scripts/seed_data.py [--store-dir DIR]
Existing complaints/chats files are replaced; cases, leads and plans are never touched.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from api.config import Settings  # noqa: E402


def seed(store_dir: Path) -> None:
    store_dir.mkdir(parents=True, exist_ok=True)
    src = ROOT / "data" / "synthetic"
    shutil.copy(src / "officers.json", store_dir / "officers.json")
    shutil.copy(src / "complaints.jsonl", store_dir / "complaints.jsonl")
    shutil.copy(src / "chats.jsonl", store_dir / "chats.jsonl")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--store-dir", type=Path, default=Settings().store_dir)
    a = ap.parse_args()
    seed(a.store_dir)
    print(f"Seeded synthetic officers, complaints and chats into {a.store_dir}")
