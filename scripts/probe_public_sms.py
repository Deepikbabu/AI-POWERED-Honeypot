"""Before/after check of the rules on real public SMS (no gold labels, so it compares two code versions).

  python scripts/probe_public_sms.py run  --repo <path to a checkout> --data india_spam.jsonl --out hits_after.json
  python scripts/probe_public_sms.py diff hits_before.json hits_after.json [--show 40]

`run` feeds every message through Stage A of the given checkout as if a suspect had written it and records every
hit (type, normalized value, raw text). `diff` prints hits per type for both runs and lists what appeared or
disappeared, so a person can judge whether each NEW hit is a real identifier or a false match.
The data files are not in the repo (they are large and public); pass their path. Nothing is sent anywhere.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def run(repo: str, data: str, out: str) -> None:
    sys.path.insert(0, str(Path(repo).resolve()))
    from extraction.rules import extract_message
    hits, n, secrets = [], 0, Counter()
    for line in open(data, encoding="utf-8"):
        r = json.loads(line)
        n += 1
        msg = {"message_id": r["id"], "index": 1, "role": "suspect", "text": r["text"], "sha256": ""}
        hs, sp = extract_message(msg)
        for h in hs:
            hits.append({"id": r["id"], "label": r.get("label"), "type": h.type, "raw": h.raw, "normalized": str(h.normalized),
                         "validation": h.validation})
        for s in sp:
            secrets[s.type] += 1
    Path(out).write_text(json.dumps({"messages": n, "hits": hits, "secrets": dict(secrets)}, ensure_ascii=False), encoding="utf-8")
    print(f"{n} messages, {len(hits)} hits, secrets {dict(secrets)} -> {out}")


def diff(a: str, b: str, show: int) -> None:
    A, B = json.loads(Path(a).read_text(encoding="utf-8")), json.loads(Path(b).read_text(encoding="utf-8"))
    ca, cb = Counter(h["type"] for h in A["hits"]), Counter(h["type"] for h in B["hits"])
    print(f"{'type':<14}{'before':>8}{'after':>8}")
    for t in sorted(set(ca) | set(cb)):
        print(f"{t:<14}{ca[t]:>8}{cb[t]:>8}")
    print(f"{'ALL':<14}{len(A['hits']):>8}{len(B['hits']):>8}\nsecrets before {A['secrets']} after {B['secrets']}")
    # A hit is identified by message + type + the exact text matched. A different normalized value for the same
    # text is a RE-NORMALISATION; a different type for the same message is a TYPE CHANGE.
    raw = lambda h: (h["id"], h["type"], h["raw"])  # noqa: E731
    ra, rb = {raw(h): h for h in A["hits"]}, {raw(h): h for h in B["hits"]}
    renorm = [(ra[k], rb[k]) for k in ra if k in rb and ra[k]["normalized"] != rb[k]["normalized"]]
    new = [h for k, h in rb.items() if k not in ra]
    gone = [h for k, h in ra.items() if k not in rb]
    new_ids = {(h["id"], h["raw"]): h for h in new}
    changed = [(h, new_ids[(h["id"], h["raw"])]) for h in gone if (h["id"], h["raw"]) in new_ids]
    changed_keys = {(o["id"], o["raw"]) for o, _ in changed}
    new = [h for h in new if (h["id"], h["raw"]) not in changed_keys]
    gone = [h for h in gone if (h["id"], h["raw"]) not in changed_keys]
    print(f"\nRE-NORMALISED (same text, new normalized value): {len(renorm)}")
    for o, n in renorm[:show]:
        print(f"  {o['id']} {o['type']:<8} {o['raw']!r}\n      {o['normalized']!r} -> {n['normalized']!r}")
    print(f"\nTYPE CHANGED (same text, other type): {len(changed)}")
    for o, n in changed[:show]:
        print(f"  {o['id']} {o['raw']!r}: {o['type']} -> {n['type']}")
    for title, lst in (("NEW hits (check each: real identifier or false match?)", new), ("hits that DISAPPEARED", gone)):
        print(f"\n{title}: {len(lst)}")
        for h in lst[:show]:
            print(f"  {h['id']} {h['type']:<12} {h['raw']!r} -> {h['normalized']!r} [{h['validation']}]")
        if len(lst) > show:
            print(f"  ... and {len(lst) - show} more")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--repo", required=True); r.add_argument("--data", required=True); r.add_argument("--out", required=True)
    d = sub.add_parser("diff"); d.add_argument("before"); d.add_argument("after"); d.add_argument("--show", type=int, default=40)
    a = ap.parse_args()
    run(a.repo, a.data, a.out) if a.cmd == "run" else diff(a.before, a.after, a.show)
