# Hold-out first run (blind score)

- Command: `python scripts/eval_extraction.py --rules-only --holdout`
- Date: 2026-12-23. Set: `data/eval/holdout/` (15 chats, written by a separate sub-agent that did not see the extraction code).
- Commit of the rules at that time: `d2dc63f` (hold-out frozen) with the print-only fix `a00a428`. No rule had been changed because of this set.
- **This is the official blind score: recall 55.0%, precision 84.6%.** It stays the official number. Every later score on this set is "not blind (used for fixing)".
- The output below is exactly as printed (the process exit code was 1 because targets failed).

```
Extraction evaluation - mode: rules_only, HOLD-OUT set - 15 conversations - 0.02s total

type            gold  found   recall  scored  correct  precision  opt.found
amount            42     13    31.0%      13       13     100.0%          0
bank_account       6      3    50.0%       3        3     100.0%          0
crypto_wallet      3      2    66.7%       3        2      66.7%          0
domain             2      1    50.0%       7        1      14.3%          0
email              5      5   100.0%       5        5     100.0%          0
handle             6      6   100.0%       7        6      85.7%          0
ifsc               6      6   100.0%       6        6     100.0%          0
phone             11      8    72.7%       8        8     100.0%          0
reference         13      9    69.2%       9        9     100.0%          0
upi               13     12    92.3%      14       12      85.7%          0
url               13      1     7.7%       3        1      33.3%          0
OVERALL          120     66    55.0%      78       66      84.6%

Outcome: loss stated -> detected 0/8, amount right 0/8; false alarms on the other 7 cases: 0
Outcome 'no loss' vs 'unknown' needs the model; in rules-only mode only loss detection is scored.
Secrets: shown as [REDACTED] for 12/12 gold secret values; leaked: 3
Decoys extracted as suspect identifiers: 0
Evidence/offset/hash checks failed: 0
AI-persona/officer values kept without a suspect label: 22
Near-miss look-alikes (gold says NOT identifiers) wrongly extracted: 3 of 28

[FAIL] identifier recall >= 95%: 55.0%
[FAIL] identifier precision >= 90%: 84.6%
[PASS] 0 decoys extracted as suspect identifiers: 0
[PASS] 0 evidence checks failed: 0
[FAIL] 0 secrets leaked: 3
[FAIL] every stated loss detected, no false alarms: 0/8 detected, 0 false alarms

MISSED (gold items not found):
  - HOLD-0001 idx 3 url 'syn-taskpro.example/apk?utm_source=wa&fbclid=IwAR3x9Qz'
  - HOLD-0001 idx 3 phone '9000 0 53183'
  - HOLD-0001 idx 8 amount '1.2L'
  - HOLD-0001 idx 12 amount '45k'
  - HOLD-0001 idx 10 bank_account '9000 0055 1234'
  - HOLD-0001 idx 15 amount '50k'
  - HOLD-0002 idx 1 url 'syn-bankkyc [dot] example/verify'
  - HOLD-0002 idx 3 reference 'KYC/2026/4471'
  - HOLD-0003 idx 1 amount '1.2 lakh'
  - HOLD-0003 idx 11 amount '30k'
  - HOLD-0003 idx 3 domain 'syn-tradeguru dot example'
  - HOLD-0003 idx 5 url 'www.syn-tradeguru.example/results'
  - HOLD-0003 idx 10 amount '52k'
  - HOLD-0004 idx 3 url 'syn-eboard-pay.example/bill/5510?igshid=abc123'
  - HOLD-0004 idx 9 amount '2,40,000'
  - HOLD-0005 idx 5 url 'syn-shopzone.example/pay'
  - HOLD-0005 idx 7 bank_account '9000 1100\n2233 4455'
  - HOLD-0006 idx 2 amount 'ஐம்பதாயிரம்'
  - HOLD-0006 idx 3 url 'syn-cash-loan[dot]example/app.apk'
  - HOLD-0006 idx 6 amount 'ரூ.4500'
  - HOLD-0006 idx 10 amount '௪௫,௦௦௦'
  - HOLD-0006 idx 9 bank_account '9000 3344\n5566'
  - HOLD-0006 idx 11 amount 'நாற்பத்தொன்பதாயிரத்து ஐநூறு'
  - HOLD-0007 idx 3 phone 'ஒன்பது பூஜ்யம் பூஜ்யம் பூஜ்யம் பூஜ்யம் நான்கு நான்கு இரண்டு ஒன்பது ஒன்பது'
  - HOLD-0008 idx 1 amount 'ரூ.25,00,000'
  - HOLD-0008 idx 1 reference 'SML/8841/26'
  - HOLD-0008 idx 4 amount 'ரூ 2999'
  - HOLD-0008 idx 3 upi 'synmegaloto at ybl'
  - HOLD-0008 idx 9 amount '45k'
  - HOLD-0008 idx 8 amount 'ரூ.12000'
  - HOLD-0008 idx 10 amount 'ரூ.14,999'
  - HOLD-0009 idx 2 amount 'ரூ.1,299'
  - HOLD-0009 idx 5 url 'https://syn-carehelp.example/refund?utm_source=sms&utm_campaign=ref9&gclid=Cj0KCQ'
  - HOLD-0009 idx 11 amount 'ரூ.18,500'
  - HOLD-0010 idx 1 amount 'ரூ.2000'
  - HOLD-0010 idx 3 phone '+91.90000.55213'
  - HOLD-0010 idx 6 amount 'ரூ.500'
  - HOLD-0010 idx 5 url 'syn-workhome.example/pay'
  - HOLD-0010 idx 8 amount 'ரூ.10000'
  - HOLD-0010 idx 8 crypto_wallet '0x9fA3c1D27b8E40aB5c6d7E8f9012aB34cD56eF78'
  - HOLD-0010 idx 10 url 'syn-earn[dot]example/app.apk'
  - HOLD-0011 idx 8 amount '1.2L'
  - HOLD-0012 idx 1 amount '1 lakh'
  - HOLD-0013 idx 1 url 'syn-post-track [dot] example/u?id=88121&utm_source=sms&fbclid=zzz9'
  - HOLD-0013 idx 5 reference 'SYN7000445566'
  - HOLD-0013 idx 7 amount '45k'
  - HOLD-0014 idx 4 amount 'Rs.2,500'
  - HOLD-0014 idx 5 url 'syn-fastrefund.example/dl'
  - HOLD-0015 idx 1 amount '5 lakh'
  - HOLD-0015 idx 9 amount '80k'
  - HOLD-0015 idx 3 url 'syn-quickloan.example/get'
  - HOLD-0015 idx 10 amount '8k'
  - HOLD-0015 idx 7 reference 'LN/55/2026'
  - HOLD-0015 idx 9 amount '12k'

EXTRA (found, not in gold):
  - HOLD-0001 idx 3 domain 'syn-taskpro.example' (suspect)
  - HOLD-0003 idx 5 url 'www.syn-tradeguru.example/results' (suspect)
  - HOLD-0003 idx 12 handle '@admin' (suspect)
  - HOLD-0004 idx 2 upi 'name@domain' (victim)
  - HOLD-0004 idx 3 domain 'syn-eboard-pay.example' (suspect)
  - HOLD-0005 idx 5 domain 'syn-shopzone.example' (suspect)
  - HOLD-0009 idx 5 url 'https://syn-carehelp.example/refund?utm_source=sms&utm_campaign=ref9&gclid=Cj0KCQ' (suspect)
  - HOLD-0010 idx 5 domain 'syn-workhome.example' (suspect)
  - HOLD-0010 idx 8 crypto_wallet '0x9fA3c1D27b8E40aB5c6d7E8f9012aB34cD56eF78' (suspect)
  - HOLD-0011 idx 2 upi 'syn@kyc' (victim)
  - HOLD-0014 idx 5 domain 'syn-fastrefund.example' (suspect)
  - HOLD-0015 idx 3 domain 'syn-quickloan.example' (suspect)

NEAR-MISS look-alikes wrongly extracted:
  - HOLD-0003 idx 12 handle '@admin' (look-alike of handle: '@admin')
  - HOLD-0004 idx 2 upi 'name@domain' (look-alike of email: 'name@domain')
  - HOLD-0011 idx 2 upi 'syn@kyc' (look-alike of upi: 'syn@kyc')

LEAKS:
  - HOLD-0008: secret digits from message 8 appear in the result
  - HOLD-0009: secret digits from message 8 appear in the result
  - HOLD-0009: secret digits from message 8 appear in the result
```
