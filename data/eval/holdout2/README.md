# HOLD2 blind evaluation set

Written on 2026-12-23 by a separate sub-agent (Claude) without seeing any extraction code, tests, rules, earlier gold or earlier evaluation sets.
15 synthetic conversations (5 en, 5 ta, 5 tanglish) with hand-written gold. All values are invented.

## Protocol (added by the project owner's assistant, 2026-12-23)

- This set is **frozen** the moment `MANIFEST.sha256` was written. `tests/test_holdout2_frozen.py` fails if any file here changes.
- It was written AFTER the first round of fixes, by a new sub-agent that saw neither the extraction rules nor the first hold-out.
- Its first `--rules-only --holdout2` run is the new blind score. The chats and gold were not opened by the assistant before that run.
- Only a counts-only structure check (`scripts/check_holdout_structure.py --holdout2`) was run before scoring.
- Convention note: `reference` is normalized to upper case in this brief's conventions; the first hold-out said "as written".
