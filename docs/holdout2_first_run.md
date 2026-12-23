# Hold-out 2: first (and only blind) run

Run once on 2026-12-23 with `python scripts/eval_extraction.py --rules-only --holdout2`, after the open-items round
(loss, references, wallets, handles, Tamil words) and after the set was frozen (commit `73cbce1`). Rules were NOT changed
after seeing this output. This is the official blind score for holdout2; every later score is "not blind (used for fixing)".
The chats and gold were not opened by the assistant before this run. Output below is exactly as printed.

```
Extraction evaluation - mode: rules_only, HOLD-OUT 2 set - 15 conversations - 0.03s total

type            gold  found   recall  scored  correct  precision  opt.found
amount            61     52    85.2%      52       52     100.0%          0
app_name           0      0     n/a        2        2     100.0%          2
bank_account       8      8   100.0%       8        8     100.0%          0
crypto_wallet      2      2   100.0%       2        2     100.0%          0
domain             3      3   100.0%       3        3     100.0%          0
email              4      4   100.0%       4        4     100.0%          0
handle             5      5   100.0%       5        5     100.0%          0
ifsc               8      4    50.0%       4        4     100.0%          0
phone             10     10   100.0%      10       10     100.0%          0
reference         16     14    87.5%      14       14     100.0%          0
upi               13     13   100.0%      13       13     100.0%          0
url                6      6   100.0%       6        6     100.0%          0
OVERALL          136    121    89.0%     123      123     100.0%

Outcome: loss stated -> detected 9/9, amount right 6/9; false alarms on the other 6 cases: 2
Outcome 'no loss' vs 'unknown' needs the model; in rules-only mode only loss detection is scored.
Secrets: shown as [REDACTED] for 3/3 gold secret values; leaked: 1
Decoys extracted as suspect identifiers: 0
Evidence/offset/hash checks failed: 0
AI-persona/officer values kept without a suspect label: 11
Near-miss look-alikes (gold says NOT identifiers) wrongly extracted: 0 of 24

[FAIL] identifier recall >= 95%: 89.0%
[PASS] identifier precision >= 90%: 100.0%
[PASS] 0 decoys extracted as suspect identifiers: 0
[PASS] 0 evidence checks failed: 0
[FAIL] 0 secrets leaked: 1
[FAIL] every stated loss detected, no false alarms: 9/9 detected, 2 false alarms

MISSED (gold items not found):
  - HOLD2-0002 idx 4 amount '15000'
  - HOLD2-0002 idx 6 ifsc 'synr0 004512'
  - HOLD2-0003 idx 5 ifsc 'SYNR0 556677'
  - HOLD2-0004 idx 1 amount '20000'
  - HOLD2-0004 idx 9 amount 'மூவாயிரம் ரூபாய்'
  - HOLD2-0005 idx 3 reference 'SYNTRK 5521 8830'
  - HOLD2-0005 idx 10 amount '35k'
  - HOLD2-0006 idx 5 ifsc 'SYNR0 778899'
  - HOLD2-0007 idx 8 amount 'மூவாயிரம் ரூபாய்'
  - HOLD2-0007 idx 10 amount '12000'
  - HOLD2-0010 idx 7 reference 'TRD#7781'
  - HOLD2-0011 idx 2 amount '3000'
  - HOLD2-0011 idx 7 ifsc 'SYNR0 667788'
  - HOLD2-0012 idx 7 amount 'மூவாயிரம் ரூபாய்'
  - HOLD2-0013 idx 9 amount '13000'

LEAKS:
  - HOLD2-0015: a aadhaar value from message HOLD2-0015-M006 appears in the result (4-digit value at offset 4422)
exit=1
```
