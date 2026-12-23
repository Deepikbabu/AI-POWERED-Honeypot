# TODO

## Standing decision: models (recorded 2026-12-23, do not ask again)
- **Do NOT pull any model and do NOT run any model for now.** That includes `qwen3:8b`, `bge-m3` and llama models.
  We are only setting things up.
- The defaults stay `qwen3:8b` (extraction meaning, summaries) and `bge-m3` (embeddings), with `qwen2.5:3b` as the
  fallback if `qwen3:8b` is missing. They live in `config/llm.yaml`.
- `config/llm.yaml` has `enabled: false`. While it is false, the Ollama client refuses to make any request.
  The tests and `--rules-only` never use a model at all.
- When the owner decides to start: follow README -> "Running the models later".

## Done
- [x] Case creation, leads, engagement plans, intake correlation (Checkpoint A)
- [x] Step 1: 29 synthetic conversations + hand-written gold
- [x] Step 2 (build-only): Stage A rules, Stage B code (never called), Stage C checks, pipeline, eval, doctor

## Next (needs the owner's go-ahead)
- [x] Step 3: correlation built and tested without any model (see README "Correlation"). The scam-pattern rule is OFF
      until calibrated; the calibration script is built, not run.
- [ ] Step 4: API routes for extraction and links
- [ ] Step 5: README polish, commits (no push until told)

## Later, when models are allowed
- [ ] `python scripts/doctor.py`, then `python scripts/eval_extraction.py --full` (needs `enabled: true`)
- [ ] Compare against Harsh's old results (before vs after); report time per conversation and GPU vs CPU
- [ ] Calibrate the scam-pattern threshold: pull `bge-m3`, add 20+ person-judged same-script and 20+ hard-negative pairs to
      `data/eval/pattern_pairs.json` (it has only a starter), run `python scripts/calibrate_scam_pattern.py --write-config`,
      read the report, then set `scam_pattern.enabled: true` in `config/correlation.yaml` yourself

## Open technical items
- [ ] Ethereum EIP-55 mixed-case checksum is NOT verified (it needs Keccak-256, which is not in Python's standard
      library). Ethereum-style addresses are reported `raw` as written and `normalized` in lower case, and are never
      marked checksum-valid. The scorer compares wallets on the normalized value.
- [ ] Tamil number words: the forms were generated from rules and have not been checked by a native speaker
      (see `docs/tamil_number_words_check.md`). Tanglish number words (`pathu ayiram`) are not read.

## Known limits (rules-only)
- Rules were tuned while looking at the 29 synthetic conversations, so the 100% there is optimistic. A separate
  read-only probe on public SMS data (not committed) found and fixed several false matches; some remain
  (see README "Known limits").
- Tamil number words: see README "Known limits" and `docs/tamil_number_words_check.md`.
- Image/OCR evidence is not handled.
