"""Evaluate extraction against the hand-written gold answers (data/eval/gold/).

  python scripts/eval_extraction.py --rules-only      Stage A + Stage C only. No model. Safe to run any time.
  python scripts/eval_extraction.py --full            Adds the model stage (Ollama). Refuses to run while
                                                      config/llm.yaml says `enabled: false`.
  python scripts/eval_extraction.py --full --llm fake Uses the saved fixtures in tests/fixtures/llm (no model);
                                                      only the conversations that have a fixture are scored.
  python scripts/eval_extraction.py --rules-only --holdout
                                                      Scores the blind hold-out set (data/eval/holdout). Its first
                                                      run is the number to report; see data/eval/holdout/README.md.

Scoring: an identifier is the pair (type, normalized value) inside one conversation. Only values written in
`suspect` or `victim` messages are scored; values an `ai_persona` or `officer` wrote are kept by the pipeline
but are never suspect identifiers, so they are reported separately. Gold items marked `optional` count as
correct if found but are not counted as misses.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from extraction.checks import verify_result  # noqa: E402
from extraction.validators import validate_identifier  # noqa: E402
from extraction.llm import (FakeLLMClient, LLMDisabledError, OllamaClient, load_llm_settings)  # noqa: E402
from extraction.pipeline import CONVERSATIONS, load_conversation, run_extraction  # noqa: E402
from extraction.validators import fold_digits  # noqa: E402

GOLD_DIR = ROOT / "data" / "eval" / "gold"
HOLDOUT2_DIR = ROOT / "data" / "eval" / "holdout2"   # second blind set (written after the first round of fixes)
HOLDOUT_DIR = ROOT / "data" / "eval" / "holdout"   # blind set: chats/ and gold/ written without seeing the rules
RESULTS_DIR = ROOT / "results" / "extraction"
TARGETS = {"recall": 0.95, "precision": 0.90}


def _squash(text: str) -> str:
    """Lower-case, digits folded, everything but letters and digits removed (to compare a hit with a decoy's raw text)."""
    return re.sub(r"[\W_]+", "", fold_digits(str(text)).lower())


def secret_leaks(msg: dict, gold: dict, dump_folded: str) -> list[str]:
    """Digit tokens of a secret-bearing message that show up in the result as WHOLE numbers.

    Numbers the gold lists as identifiers or amounts in that same message (e.g. the rupee amount next to an
    OTP) are not secrets and are skipped. A token only counts if it is not part of a longer number, so the
    '9000' start of a card number does not match inside the phone '90000 41414'. A grouped number is also
    checked joined ('9000 1234 5678 9012' -> '9000123456789012')."""
    text = fold_digits(msg["text"])
    own = set()
    for e in gold.get("identifiers", []):
        if e["message_index"] == msg["index"] or msg["index"] in (e.get("message_indexes") or []):
            own |= set(re.findall(r"\d+", fold_digits(f"{e['raw']} {e['normalized']}")))
    tokens = [t for t in re.findall(r"\d+", text) if len(t) >= 3 and t not in own]
    candidates = set(tokens)
    for m in re.finditer(r"\d+(?:[ \-]\d+)+", text):
        joined = re.sub(r"\D", "", m.group(0))
        if len(joined) >= 8 and not set(re.findall(r"\d+", m.group(0))) <= own:
            candidates.add(joined)
    hits = []
    for c in sorted(candidates):
        for m in re.finditer(r"(?<!\d)" + r"[ \-.]?".join(c) + r"(?!\d)", dump_folded):
            hits.append(f"{len(c)}-digit value at offset {m.start()}")
            break
    return hits


def _key(t: str, n) -> tuple[str, str]:
    """(type, normalized value). A wallet is compared on its normalized form, so a gold file that wrote an Ethereum-style
    address in mixed case still matches the lower-case value the pipeline reports (the same one normalizer is used)."""
    if t == "crypto_wallet":
        return (t, validate_identifier("crypto_wallet", str(n)).normalized or str(n))
    if t == "reference":                      # spaces and '#' inside a reference code do not make it a different code
        return (t, re.sub(r"[ #]", "", str(n)).upper())
    return (t, str(n))


def evaluate(results: dict, convs: dict, golds: dict) -> dict:
    """Pure function: compare results with gold. `results` maps conversation_id -> ExtractionResult."""
    per_type = defaultdict(lambda: {"gold": 0, "found": 0, "scored": 0, "correct": 0, "optional_found": 0})
    misses, extras = [], []
    decoys_extracted: list[str] = []
    near_miss_total = 0
    near_miss_extracted: list[str] = []
    persona_kept = 0
    evidence_failures: list[str] = []
    leaked: list[str] = []
    secrets_gold = secrets_found = 0
    outcome = {"true_cases": 0, "true_detected": 0, "amount_right": 0, "false_alarms": 0, "other_cases": 0,
               "strict_right": 0, "cases": 0}

    for cid, res in results.items():
        gold, conv = golds[cid], convs[cid]
        gold_items = {}
        for e in gold["identifiers"]:
            gold_items[_key(e["type"], e["normalized"])] = e
        scored = {}
        for i in res.identifiers:
            if i.source_role in ("suspect", "victim"):
                scored.setdefault(_key(i.type, i.normalized), i)
            else:
                persona_kept += 1
        for k, e in gold_items.items():
            t = k[0]
            if e.get("optional"):
                if k in scored:
                    per_type[t]["optional_found"] += 1
                continue
            per_type[t]["gold"] += 1
            if k in scored:
                per_type[t]["found"] += 1
            else:
                misses.append(f"{cid} idx {e['message_index']} {t} {e['raw']!r}")
        for k, i in scored.items():
            per_type[k[0]]["scored"] += 1
            if k in gold_items:
                per_type[k[0]]["correct"] += 1
            else:
                extras.append(f"{cid} idx {i.index} {k[0]} {i.raw!r} ({i.source_role})")

        decoy_keys = {_key(e["type"], e["normalized"]) for e in gold["decoys_not_suspect"]}
        for i in res.identifiers:
            if i.label == "written_by_them" and _key(i.type, i.normalized) in decoy_keys:
                decoys_extracted.append(f"{cid} idx {i.index} {i.type} {i.raw!r}")

        for nm in gold.get("near_miss_decoys", []):
            near_miss_total += 1
            want = _squash(nm["raw"])
            for i in res.identifiers:
                got = _squash(i.raw)
                if i.index == nm["message_index"] and got and (got in want or want in got):
                    near_miss_extracted.append(f"{cid} idx {i.index} {i.type} {i.raw!r} (look-alike of {nm.get('type', '?')}: {nm['raw']!r})")
                    break

        evidence_failures += [f"{cid}: {p}" for p in verify_result(conv, res)]

        dump = fold_digits(res.model_dump_json())
        for s in gold.get("secrets_seen", []):
            secrets_gold += 1
            if any(x.index == s["message_index"] and x.type == s["type"] for x in res.secrets_seen):
                secrets_found += 1
            msg = next(m for m in conv["messages"] if m["index"] == s["message_index"])
            for where in secret_leaks(msg, gold, dump):
                leaked.append(f"{cid}: a {s['type']} value from message {msg['message_id']} appears in the result ({where})")
        if any(x.value != "[REDACTED]" for x in res.secrets_seen):
            leaked.append(f"{cid}: a secrets_seen entry is not [REDACTED]")

        ml = gold["outcome"]["money_lost"]
        outcome["cases"] += 1
        got = res.outcome.money_lost
        if ml is True:
            outcome["true_cases"] += 1
            if got is True:
                outcome["true_detected"] += 1
                if res.outcome.amount_inr == gold["outcome"]["amount_inr"]:
                    outcome["amount_right"] += 1
            outcome["strict_right"] += int(got is True and res.outcome.amount_inr == gold["outcome"]["amount_inr"])
        else:
            outcome["other_cases"] += 1
            outcome["false_alarms"] += int(got is True)
            want = False if ml is False else None
            outcome["strict_right"] += int(got is want)

    tg = sum(v["gold"] for v in per_type.values())
    tf = sum(v["found"] for v in per_type.values())
    ts = sum(v["scored"] for v in per_type.values())
    tc = sum(v["correct"] for v in per_type.values())
    return {
        "per_type": {t: dict(v) for t, v in sorted(per_type.items())},
        "overall": {"gold": tg, "found": tf, "scored": ts, "correct": tc,
                    "recall": tf / tg if tg else None, "precision": tc / ts if ts else None},
        "near_miss": {"total": near_miss_total, "extracted": near_miss_extracted},
        "misses": misses, "extras": extras, "decoys_extracted": decoys_extracted, "persona_or_officer_hits_kept": persona_kept,
        "evidence_failures": evidence_failures, "leaked_secrets": leaked,
        "secrets": {"gold": secrets_gold, "found": secrets_found},
        "outcome": outcome,
    }


def _pct(a, b) -> str:
    return "  n/a " if not b else f"{100 * a / b:5.1f}%"


def format_report(rep: dict, mode: str, n: int, seconds: float, per_conv: list[tuple[str, float]] | None = None) -> str:
    L = [f"Extraction evaluation - mode: {mode} - {n} conversations - {seconds:.2f}s total", ""]
    L.append(f"{'type':<14}{'gold':>6}{'found':>7}{'recall':>9}{'scored':>8}{'correct':>9}{'precision':>11}{'opt.found':>11}")
    for t, v in rep["per_type"].items():
        L.append(f"{t:<14}{v['gold']:>6}{v['found']:>7}{_pct(v['found'], v['gold']):>9}{v['scored']:>8}"
                 f"{v['correct']:>9}{_pct(v['correct'], v['scored']):>11}{v['optional_found']:>11}")
    o = rep["overall"]
    L.append(f"{'OVERALL':<14}{o['gold']:>6}{o['found']:>7}{_pct(o['found'], o['gold']):>9}{o['scored']:>8}"
             f"{o['correct']:>9}{_pct(o['correct'], o['scored']):>11}")
    L.append("")
    oc = rep["outcome"]
    L.append(f"Outcome: loss stated -> detected {oc['true_detected']}/{oc['true_cases']}, amount right {oc['amount_right']}/{oc['true_cases']}; "
             f"false alarms on the other {oc['other_cases']} cases: {oc['false_alarms']}")
    if mode == "full":
        L.append(f"Outcome (strict, all cases): {oc['strict_right']}/{oc['cases']} correct")
    else:
        L.append("Outcome 'no loss' vs 'unknown' needs the model; in rules-only mode only loss detection is scored.")
    L.append(f"Secrets: shown as [REDACTED] for {rep['secrets']['found']}/{rep['secrets']['gold']} gold secret values; leaked: {len(rep['leaked_secrets'])}")
    L.append(f"Decoys extracted as suspect identifiers: {len(rep['decoys_extracted'])}")
    L.append(f"Evidence/offset/hash checks failed: {len(rep['evidence_failures'])}")
    L.append(f"AI-persona/officer values kept without a suspect label: {rep['persona_or_officer_hits_kept']}")
    nm = rep["near_miss"]
    if nm["total"]:
        L.append(f"Near-miss look-alikes (gold says NOT identifiers) wrongly extracted: {len(nm['extracted'])} of {nm['total']}")
    L.append("")
    checks = _targets(rep, mode)
    for name, ok, detail in checks:
        L.append(f"[{'PASS' if ok else 'FAIL' if ok is False else 'n/a '}] {name}: {detail}")
    for title, items in (("MISSED (gold items not found)", rep["misses"]), ("EXTRA (found, not in gold)", rep["extras"]),
                         ("DECOYS wrongly extracted", rep["decoys_extracted"]),
                         ("NEAR-MISS look-alikes wrongly extracted", rep["near_miss"]["extracted"]), ("EVIDENCE problems", rep["evidence_failures"]),
                         ("LEAKS", rep["leaked_secrets"])):
        if items:
            L += ["", title + ":"] + [f"  - {x}" for x in items[:300]] + ([f"  ... and {len(items) - 300} more"] if len(items) > 300 else [])
    if per_conv:
        slow = sorted(per_conv, key=lambda x: -x[1])
        L += ["", "Seconds per conversation: mean %.1f, slowest %s (%.1f)" % (sum(s for _, s in per_conv) / len(per_conv), slow[0][0], slow[0][1])]
    return "\n".join(L)


def _targets(rep: dict, mode: str) -> list[tuple[str, bool | None, str]]:
    o, oc = rep["overall"], rep["outcome"]
    out = [
        ("identifier recall >= 95%", (o["recall"] or 0) >= TARGETS["recall"], f"{100 * (o['recall'] or 0):.1f}%"),
        ("identifier precision >= 90%", (o["precision"] or 0) >= TARGETS["precision"], f"{100 * (o['precision'] or 0):.1f}%"),
        ("0 decoys extracted as suspect identifiers", not rep["decoys_extracted"], str(len(rep["decoys_extracted"]))),
        ("0 evidence checks failed", not rep["evidence_failures"], str(len(rep["evidence_failures"]))),
        ("0 secrets leaked", not rep["leaked_secrets"], str(len(rep["leaked_secrets"]))),
    ]
    if mode == "full":
        out.append(("outcome correct on every gold case", oc["strict_right"] == oc["cases"], f"{oc['strict_right']}/{oc['cases']}"))
    else:
        out.append(("every stated loss detected, no false alarms", oc["true_detected"] == oc["true_cases"] and oc["false_alarms"] == 0,
                    f"{oc['true_detected']}/{oc['true_cases']} detected, {oc['false_alarms']} false alarms"))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--rules-only", action="store_true", help="Stage A + C only; never touches a model")
    mode.add_argument("--full", action="store_true", help="add the model stage (needs `enabled: true` in config/llm.yaml)")
    ap.add_argument("--llm", choices=["ollama", "fake"], default="ollama", help="with --full: real Ollama or saved fixtures")
    ap.add_argument("--model", help="override the model name in config/llm.yaml")
    ap.add_argument("--holdout", action="store_true", help="score data/eval/holdout (blind set) instead of the tuning set")
    ap.add_argument("--holdout2", action="store_true", help="score data/eval/holdout2 (the second blind set). Run it ONCE; see its README")
    ap.add_argument("--only", nargs="*", help="conversation ids to run (default: all with a gold file)")
    ap.add_argument("--write-results", action="store_true", help=f"also write results/extraction/<id>.json")
    ap.add_argument("--json", help="also save the metrics as JSON to this path")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):      # Tamil text in the miss list must not crash printing on a cp1252 console
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    if args.holdout and args.holdout2:
        ap.error("use --holdout or --holdout2, not both")
    if args.holdout2:
        gold_dir, chat_dir, prefix = HOLDOUT2_DIR / "gold", HOLDOUT2_DIR / "chats", "HOLD2-"
    elif args.holdout:
        gold_dir, chat_dir, prefix = HOLDOUT_DIR / "gold", HOLDOUT_DIR / "chats", "HOLD-"
    else:
        gold_dir, chat_dir, prefix = GOLD_DIR, CONVERSATIONS, "HCONV-"
    ids = sorted(p.stem for p in gold_dir.glob(f"{prefix}*.json"))
    if not ids:
        print(f"No gold files found in {gold_dir}.", file=sys.stderr)
        return 2
    if args.only:
        ids = [i for i in ids if i in set(args.only)]
    client = None
    if args.full:
        if args.llm == "fake":
            client = FakeLLMClient()
            ids = [i for i in ids if client.has(i)]
        else:
            client = OllamaClient(load_llm_settings(model=args.model))
    convs = {i: load_conversation(chat_dir / f"{i}.json") for i in ids}
    golds = {i: json.loads((gold_dir / f"{i}.json").read_text(encoding="utf-8")) for i in ids}

    results, per_conv = {}, []
    t0 = time.perf_counter()
    for i in ids:
        t1 = time.perf_counter()
        try:
            results[i] = run_extraction(convs[i], client)
        except LLMDisabledError as e:
            print(f"Stopped: {e}\nNothing was sent to any model.", file=sys.stderr)
            return 2
        per_conv.append((i, time.perf_counter() - t1))
    total = time.perf_counter() - t0

    if args.write_results:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        for i, r in results.items():
            (RESULTS_DIR / f"{i}.json").write_text(r.model_dump_json(indent=2), encoding="utf-8")
    rep = evaluate(results, convs, golds)
    name = "rules_only" if args.rules_only else ("full (saved fixtures)" if args.llm == "fake" else "full")
    if args.holdout:
        name += ", HOLD-OUT set (not blind: used for fixing)"
    if args.holdout2:
        name += ", HOLD-OUT 2 set"
    print(format_report(rep, "rules_only" if args.rules_only else "full", len(ids), total,
                        per_conv if args.full and args.llm == "ollama" else None).replace("mode: rules_only", f"mode: {name}"))
    if args.full and args.llm == "fake":
        print("\nNOTE: these answers are HAND-WRITTEN fixtures (tests/fixtures/llm), some deliberately wrong. "
              "This run checks the wiring and Stage C; it is NOT model accuracy.")
    if args.json:
        Path(args.json).write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    failed = [n for n, ok, _ in _targets(rep, "rules_only" if args.rules_only else "full") if ok is False]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
