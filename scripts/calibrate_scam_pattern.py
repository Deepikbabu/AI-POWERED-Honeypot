"""Calibrate the "same scam pattern" threshold from labelled pairs of conversations.

BUILT, NOT RUN: it needs the local embedding model (bge-m3 in Ollama). Until the threshold is calibrated,
config/correlation.yaml keeps `scam_pattern.enabled: false` and `threshold: null`, and the rule produces nothing.

  python scripts/calibrate_scam_pattern.py --pairs data/eval/pattern_pairs.json          # needs Ollama + enabled: true
  python scripts/calibrate_scam_pattern.py --pairs ... --write-config                    # also writes the threshold

Pairs file: {"pairs": [{"a": "<conversation_id>", "b": "<conversation_id>", "same_script": true|false, "note": "..."}]}
  * same_script = a human judged that both chats were written from one script / template;
  * negatives must be HARD negatives: the same type of fraud, different script. (A task-job chat against a
    digital-arrest chat is not a useful negative: the fraud-type check already separates them.)

Rules this script keeps:
  * the threshold is the LOWEST score at which precision on the labelled pairs is at least --min-precision (default 0.95),
    so a link is rarely wrong; it never goes by recall;
  * it refuses to write anything with fewer than --min-pairs positives or negatives (default 20 each);
  * it refuses to write anything from the fake embedder, whose numbers say nothing about bge-m3;
  * it never turns `enabled` on. A person does that after reading the report.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from correlation.embedder import FakeEmbedder, OllamaEmbedder, cosine  # noqa: E402
from extraction.llm import LLMDisabledError, LLMError  # noqa: E402

CONFIG = ROOT / "config" / "correlation.yaml"


def choose_threshold(scores: list[float], labels: list[bool], *, min_precision: float = 0.95,
                     min_pairs: int = 20) -> dict:
    """Pure function. Returns {"ok": bool, "threshold", "precision", "recall", "n_pos", "n_neg", "reason"}."""
    n_pos, n_neg = sum(labels), len(labels) - sum(labels)
    res = {"ok": False, "threshold": None, "precision": None, "recall": None, "n_pos": n_pos, "n_neg": n_neg, "reason": ""}
    if n_pos < min_pairs or n_neg < min_pairs:
        res["reason"] = f"Need at least {min_pairs} same-script and {min_pairs} different-script pairs; have {n_pos} and {n_neg}."
        return res
    best = None
    for t in sorted(set(scores)):
        tp = sum(1 for s, y in zip(scores, labels) if s >= t and y)
        fp = sum(1 for s, y in zip(scores, labels) if s >= t and not y)
        if tp == 0:
            continue
        prec = tp / (tp + fp)
        if prec >= min_precision:
            best = (t, prec, tp / n_pos)
            break                                              # the lowest such score keeps the most true pairs
    if best is None:
        res["reason"] = f"No threshold reaches precision {min_precision} on these pairs: the script similarity does not separate them."
        return res
    res.update(ok=True, threshold=round(best[0], 4), precision=round(best[1], 4), recall=round(best[2], 4))
    return res


def write_config(result: dict, pairs_file: str, model: str, path: Path = CONFIG) -> None:
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"(?m)^(\s*threshold:)\s*\S+.*$", rf"\1 {result['threshold']}", text, count=1)
    text = re.sub(r"(?m)^(\s*calibrated_on:)\s*.*$",
                  rf'\1 "{pairs_file}; {result["n_pos"]} same-script / {result["n_neg"]} different-script pairs; '
                  rf'model {model}; precision {result["precision"]}, recall {result["recall"]}; {date.today().isoformat()}"',
                  text, count=1)
    path.write_text(text, encoding="utf-8")


def _suspect_text(conv_dir: Path, cid: str) -> str:
    conv = json.loads((conv_dir / f"{cid}.json").read_text(encoding="utf-8"))
    return "\n".join(m["text"] for m in conv["messages"] if m["role"] == "suspect")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pairs", default=str(ROOT / "data" / "eval" / "pattern_pairs.json"))
    ap.add_argument("--convs", default=str(ROOT / "data" / "synthetic" / "conversations"))
    ap.add_argument("--embedder", choices=["ollama", "fake"], default="ollama")
    ap.add_argument("--min-precision", type=float, default=0.95)
    ap.add_argument("--min-pairs", type=int, default=20)
    ap.add_argument("--write-config", action="store_true")
    ap.add_argument("--report", default=None, help="also save the scores to this JSON file")
    a = ap.parse_args(argv)

    pairs = json.loads(Path(a.pairs).read_text(encoding="utf-8"))["pairs"]
    emb = OllamaEmbedder() if a.embedder == "ollama" else FakeEmbedder()
    conv_dir = Path(a.convs)
    ids = sorted({p[k] for p in pairs for k in ("a", "b")})
    try:
        vectors = dict(zip(ids, emb.embed([_suspect_text(conv_dir, i) for i in ids])))
    except LLMDisabledError as e:
        print(f"Not run: {e}\nSet `enabled: true` in config/llm.yaml and pull the model yourself (see README: Running the models later).")
        return 2
    except LLMError as e:
        print(f"Not run: {e}")
        return 2
    scores = [cosine(vectors[p["a"]], vectors[p["b"]]) for p in pairs]
    labels = [bool(p["same_script"]) for p in pairs]
    res = choose_threshold(scores, labels, min_precision=a.min_precision, min_pairs=a.min_pairs)
    print(f"embedder: {emb.model}   pairs: {len(pairs)} ({res['n_pos']} same script, {res['n_neg']} different)")
    if scores:
        pos = [s for s, y in zip(scores, labels) if y]
        neg = [s for s, y in zip(scores, labels) if not y]
        print(f"same-script scores:      min {min(pos, default=float('nan')):.3f}  max {max(pos, default=float('nan')):.3f}")
        print(f"different-script scores: min {min(neg, default=float('nan')):.3f}  max {max(neg, default=float('nan')):.3f}")
    if a.report:
        Path(a.report).write_text(json.dumps({"embedder": emb.model, "result": res, "pairs": [
            {**p, "score": round(s, 4)} for p, s in zip(pairs, scores)]}, indent=1), encoding="utf-8")
    if not res["ok"]:
        print("NOT calibrated:", res["reason"])
        return 1
    print(f"threshold {res['threshold']}  (precision {res['precision']}, recall {res['recall']} on the labelled pairs)")
    if a.embedder == "fake":
        print("The fake embedder says nothing about bge-m3: nothing was written.")
        return 1
    if a.write_config:
        write_config(res, Path(a.pairs).name, emb.model)
        print(f"Wrote the threshold to {CONFIG}. `enabled` is still false: turn it on yourself after reading the report.")
    else:
        print("Dry run: nothing written. Add --write-config to save the threshold.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
