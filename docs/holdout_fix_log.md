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

## (b) Split numbers and spaced / broken identifiers

Hold-out misses behind this group (all in the first-run report): phone `9000 0` + `53183` and account `9000 0055` + `1234`
typed in two messages; accounts with a newline between digit groups; a phone as Tamil digit words; `+91.90000.55213`;
UPI `synmegaloto at ybl`.

- **Split across messages** (`_split_number_hits`): the end of one message and the start of the next are joined when the
  two are by the same writer, next to each other, within 10 minutes, and the joined text goes through the same phone /
  account rules as a single message (account words before, IFSC after, valid mobile shape, not after a rupee sign). Only a
  result that needs BOTH pieces is kept. A piece that overlaps a secret value blocks the join. The result has `parts`
  (message id, offsets, text, SHA-256 of each piece); `raw` is the pieces joined by one space; the evidence check
  verifies every part. New contract field `ExtractedIdentifier.parts`; schema re-exported.
- **Inside one message:** a newline between digit groups; a dotted number only after an explicit `+<country code>` (so
  `v3.2.1`, `1.50.00`, dates and IP addresses stay out); phones spoken digit by digit (English, Tamil script, Tamil in
  Latin letters; exactly 10 or 12 digit-words in a row); UPI with "at" written as a word, `(at)` or `[at]` (only with a
  known PSP handle and an ID-shaped name, so "pay at paytm" is not an ID); IFSC in lower case or with a space/hyphen
  (only right after the word IFSC).
- **UPI look-alikes** (`name@domain`, `syn@kyc`, which the first run had extracted): a plain `x@handle` with a handle that is
  not a known PSP now needs an ID-shaped name (5+ characters with a digit, dot, underscore, hyphen, or the synthetic `syn`
  start).
- Tests: `tests/test_split_and_broken.py` (39 cases, including every case that must NOT join). With the joiner removed 2
  fail; with the digit-word rule removed 3 fail.

| Set | Before (a2) | After (b) |
|---|---|---|
| Tuning set (29) | recall 100%, precision 100% | unchanged |
| Hold-out (not blind) | recall 55.0% (66/120), precision 84.6% (66/78) | **recall 60.8% (73/120), precision 88.0% (73/83)**; phone 11/11, bank_account 6/6, upi 13/13, ifsc 6/6; near-miss look-alikes wrongly extracted 3 -> 1; leaks 0; evidence checks failed 0 |
| 28,076 public SMS | - | 0 new hits, 0 disappeared |

**Limits.** The public SMS sets are single messages, so they cannot exercise the cross-message join or newline joins; those
are covered only by the unit tests and the hold-out. An IFSC split across two messages is not handled. Still open on the
hold-out (groups c and d, plus one handle look-alike `@admin`): links and domains, amounts, references, the wallet.

## (c) Links and domains

First-run misses (url recall 1 of 13, domain 1 of 2): links written without `http` but with a path
(`syn-shopzone.example/pay`) were read as a bare domain, so each was a miss AND an extra; `www.` links kept `www.` and had
no scheme; tracking junk (`?utm_source=..&fbclid=..`, `igshid`, `gclid`) was not removed and the whole link was
lower-cased; hosts written `syn-bankkyc [dot] example` or `syn-tradeguru dot example` were not read.

- **One normal form** (`validators.normalize_url`, the single copy): lower-case scheme and host, `www.` dropped, `https://`
  added when no scheme was written, trailing slash and #fragment dropped, `[dot]`/`(dot)` as a dot, tracking parameters
  (`utm_*`, `fbclid`, `gclid`, `igshid`, `msclkid`, `dclid`, `gbraid`, `wbraid`, `yclid`, `mc_eid`, `mc_cid`, `_ga`, `_gl`,
  `ref_src`, `ref_url`) removed. **The path and the other query parameters keep the case they were typed in** (the old code
  lower-cased everything). Convention chosen by me; the hold-out author's gold follows the same rule.
- **Obfuscated hosts:** `[dot]`, `(dot)`, `{dot}` anywhere; the plain word ` dot ` only before a known ending (.example, .com,
  .in ...) after an ID-shaped word (hyphen, digit or `syn`), so "polka dot com" is left alone. The rewrite is done on a
  mapped copy of the text, so offsets still point at the original characters (`raw` keeps the `[dot]`).
- **Links without http(s)://:** a host followed by a path is a **url**; a bare host with no path stays a **domain**; the host
  of a link is not also reported as a domain.
- A link with no usable host (`http://refund-powerKirari`) is still reported, marked invalid, as before.
- Tests: `tests/test_links_domains.py` (43 cases incl. 12 look-alikes). With the `[dot]` rewrite removed 8 fail, with the
  no-http rule removed 8 fail, with tracking removal off 12 fail.

| Set | Before (b) | After (c) |
|---|---|---|
| Tuning set (29) | recall 100%, precision 100% | unchanged |
| Hold-out (not blind) | recall 60.8% (73/120), precision 88.0% (73/83) | **recall 71.7% (86/120), precision 95.6% (86/90)**; url 13/13, domain 2/2; leaks 0; evidence checks failed 0; near-miss look-alikes wrongly extracted 1 of 28 |
| india-spam-sms (20,010) | - | 0 new, 0 disappeared; 561 re-normalised, **all only because path/query case is now kept** (checked by script) |
| ScamShield-IN (8,066) | - | 7 bare-domain hits became a url with its path (e.g. `hdfc-verify.in/update`, `t.me/...`); 31 `www.x` links now normalise to `https://x`; nothing lost or invented |

Still open on the hold-out after (c): amounts (group d), 4 references (`KYC/2026/4471`, `SML/8841/26`, `SYN7000445566`,
`LN/55/2026`), 1 Ethereum-style wallet, and the `@admin` handle look-alike. The references, the wallet and `@admin` are
not in groups a to d; I will list them for approval rather than fix them without asking.
