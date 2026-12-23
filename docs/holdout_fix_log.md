# Hold-out fix log

The **official blind score** is in `docs/holdout_first_run.md`: recall 55.0%, precision 84.6% (hold-out frozen in `d2dc63f`).
Every number below is **not blind (used for fixing)**: the hold-out chats were opened and used to guide the fixes.
The honest new blind score will come from a fresh `holdout2` written by a different sub-agent that never saw the
rules or the first hold-out (planned after fixes (a) to (d)).

Each group is checked on three sets: the original 29 tuning conversations, the hold-out (not blind), and 28,076
real public SMS (`scripts/probe_public_sms.py`, which diffs the hits of the code before and after the group; the SMS
have no gold labels, so "false matches" means NEW hits, each of which is reviewed by hand).

## (a) Secret leak check and guard

What the 3 flagged leaks of the first run were (none was a real leak of an OTP, PIN or card number):

| Flag | Message | Cause |
|---|---|---|
| HOLD-0008 | message 8 (victim, OTP) | The evaluator matched the rupee amount `12000` that sits next to the OTP; it also appears in a suspect message. The OTP itself appeared nowhere. |
| HOLD-0009 (x2) | message 8 (victim, card + CVV) | The evaluator matched the card's first group `9000` as a substring of a victim phone number. |

Real weaknesses found while checking, and fixed:
1. A card number was only recognised if it passed the Luhn check. A mistyped or made-up number (as in HOLD-0009) was not recognised as a secret at all (`secrets_seen` had `cvv` but no `card_number`). Now a card word next to 13-19 digits is enough. Also wider coverage: `mpin`/`UPI PIN`, `CVC`/`CVV2`, `pwd`, `password abc123` (value with a digit), and Aadhaar with the word after the number.
2. Redaction happened only where each stage built text. New `extraction/guard.py` scans the FINISHED result and removes any secret value left in evidence, claims, tactics, outcome or summary, drops an identifier that IS a secret, and counts it in `dropped["secret_in_output"]` so an upstream bug shows up in the numbers.
3. The evaluator's leak check compared digit substrings. It now compares whole numbers (and a grouped number joined), skipping numbers that are gold identifiers/amounts in the same message. Secrets are matched by type, not just message index.

Tests: `tests/test_secret_guard.py` (114 cases). With the fix removed, 23 of them fail.

| Set | Before | After |
|---|---|---|
| Tuning set (29) | recall 100%, precision 100%, leaks 0 | recall 100%, precision 100%, leaks 0 |
| Hold-out (not blind) | recall 55.0%, precision 84.6%, leaks 3 (all false alarms), secrets 12/12 by message | recall 55.0%, precision 84.6%, **leaks 0, secrets 12/12 by type** |
| 28,076 public SMS | - | **0 new hits, 0 disappeared**; one more password value detected (redacted) in ScamShield-IN |

## (a2) The card rule must not swallow bank account numbers

Found by checking my own (a) fix: it listed `debit`, `credit` and `ATM` as card words on their own, and "debited" contains
"debit". Before this change, 5 of 9 account messages such as `debited from a/c 9000 1234 5678 90`, `credited to account ...`,
`debit from acc no ...`, `A/c ... debited` and `pay to a/c 4111 1111 1111 1111 ifsc ...` (a Luhn-valid number) came out as a
card-number secret and no bank_account.

- Only the word **card** itself (debit card, credit card, ATM card, card no/number, Tamil கார்டு) makes a number a card number.
- A number that passes the Luhn check with no card word is a secret only if no account context is near (`a/c`, `acc`, `account`,
  `debited`, `credited`, `debit from`, `credit to`, an IFSC after it).
- `acc no` / `acc` / `A.C.` now count as account words. `debited`/`credited` near 9-18 digits make a bank account, but only
  when the number is not a valid phone ("credited to +91 90000 41414" stays a phone), and a reference word in between
  ("credited ... UPI Ref 4123...") means a transaction reference, not an account.
- Tests: `tests/test_card_vs_account.py` (23 cases, both sides).

| Set | Result |
|---|---|
| Tuning set (29) | unchanged: recall 100%, precision 100%, leaks 0 |
| Hold-out (not blind) | recall and precision unchanged, leaks 0 |
| 28,076 public SMS vs the code before this change | 0 new hits, 0 disappeared. **Neither dataset has any bank_account hit, so real SMS cannot test this rule; the unit tests do.** |
