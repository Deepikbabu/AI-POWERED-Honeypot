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

## (d) Amounts ("45k", "1.2L", "rs45000", Tamil number words)

All hold-out figures below are **not blind (used for fixing)**. The official blind score is still the first run, 55.0%.

First-run misses: 41 of 42 gold amounts after (c) were still missing or only partly read. Forms not read: `45k`, `1.2L`,
`rs45000`, `Rs.2,500`, `Rs 1,79,300`, `rupees 5000`, `₹` with a multiplier word, lakh/crore with no currency sign, bare
numbers next to "send/pay/fee", `ரூ`/`ரூபாய்`, and Tamil number words (`ஒன்பது லட்சம்`, `ஐம்பதாயிரம்`).

- **Currency sign or word:** `₹`, `Rs`, `Rs.`, `INR`, `ரூ`, `ரூ.` before the number; `rupees`, `rs`, `inr`, `ரூபாய்`, `ரூ`
  after it; multiplier words and `k`, `L`, `cr` suffixes.
- **lakh / lac / crore** without a currency sign are amounts.
- **`45k`, `1.2L`** need a money word within 40 characters before or 25 after (salary, bonus, balance, fee, prize, send ...).
  `401k`, followers, steps and km are not amounts.
- **Grouped numbers:** Indian grouping (`1,79,300`) is always accepted. Western grouping (`50,000`) needs a money word
  nearby. A number right after `$`, `£` or `€` is never an amount (foreign money).
- **Bare numbers (4 to 7 digits)** are amounts only next to a send/pay/fee/transfer/deposit word (English, Tanglish or Tamil
  verb). An OTP next to "send" is still an OTP: secrets are checked first.
- **Tamil number words** are built from parts in `extraction/tamil_numbers.py` (units, teens, tens, hundreds, thousand, lakh,
  crore, and the fused forms such as `ஐம்பதாயிரம்`). A word run is an amount only with a thousand/lakh/crore multiplier or a
  rupee word next to it. A lone `ஆயிரம்` / `லட்சம்` is not an amount, and `நூறு பேர்` ("100 people") is not.
- Generic file names (`app.apk`, `update.apk`, `setup.apk`) are no longer reported as an app name. This surfaced when (c)
  started reading links, and one older test was updated to use `rupeefast.apk`.
- Tests: `tests/test_amounts.py` (97 cases, including 30+ look-alikes). Mutation checks: money-context rule off, 10 fail;
  Tamil words off, 1 fails; bare-number verb rule off, 2 fail; lone `ஆயிரம்` accepted, 4 fail; `$£€` exclusion off, 4 fail.
  The `$£€` mutation first survived all tests because the existing cases had no money word nearby. I added 4 cases with a
  money word next to a foreign-currency figure, and it is now caught.

| Set | Before (c) | After (d) |
|---|---|---|
| Tuning set (29) | recall 100%, precision 100% | unchanged, leaks 0 |
| Hold-out (not blind) | recall 71.7% (86/120), precision 95.6% (86/90) | **recall 95.0% (114/120), precision 98.3% (114/116)**; amount 41/42, url 13/13, domain 2/2, phone 11/11, bank account 6/6, upi 13/13, ifsc 6/6; leaks 0; evidence checks failed 0; near-miss wrongly extracted 1 of 28 |
| india-spam-sms (20,010) | - | 0 new amount hits, 0 disappeared |
| ScamShield-IN (8,066) | - | 35 new amount hits (371 on my first, looser version of the rule) |

**False matches on the public SMS sets (reviewed by hand).** The sets have no gold labels, so I counted hits that are new
compared with the code before (d). Of the 35 new ScamShield-IN hits, about 29 are real amounts (25 lakh/crore prices and 6
salary or premium `k` amounts). About 7 are wrong, all in encyclopedia-style prose, not SMS: "9,000 verses", "paid 25,000
soldiers", "27,000 French soldiers lost", "500,000 personnel", "crore passengers" (2 hits), "usage-30p/50K". The first,
looser version of the rule produced 371 new hits on this set. I tightened it (money word must be near the number, not just
anywhere in the message; `$£€` excluded; 4+ digits for a bare number; `401k` excluded) before keeping it.

**Known limits**
- Tanglish number words (`pathu ayiram`, `onbathu latcham`) are not read.
- The Tamil forms were generated from rules and have **not** been checked by a native speaker.
- A count with a money word nearby ("paid 25,000 soldiers") can still be read as an amount.
- Amounts written by the `ai_persona` or officer are not scored. The hold-out gold lists `Rs.2,500` (HOLD-0014, written by
  the persona) under identifiers, so it shows as a miss. That is a gold/scorer convention gap, not an extraction miss.

**Still open on the hold-out after (d), for your approval, not fixed:**
- 4 references: `KYC/2026/4471`, `SML/8841/26`, `SYN7000445566`, `LN/55/2026`.
- The Ethereum-style wallet `0x9fA3...`: it is found, but my validator lower-cases it while the gold says "as written".
- The look-alike handle `@admin` (1 of 28 near-miss wrongly extracted).
- The persona-written `Rs.2,500` gold/scorer gap above.
- Loss detection, 2 of 8 (outside a to d): it needs a loss phrase in English, Tanglish or Tamil.

## Open items round (loss, references, wallets, handles, one gold entry, Tamil words)

Not blind (used for fixing). The official blind score is still the first run, 55.0%. Every change is a general rule, not
the strings seen in the hold-out. `holdout2` (a new blind set) comes after this round.

| Item | What changed |
|---|---|
| Loss detection | New `extraction/loss.py`. Phrase *families* with spelling variants in English (paid, sent, transferred, gone, lost, debited, deducted ...), Tanglish (anuppiten, pay panniten, kattiten, kaasu poiduchu, eduthutaanga, kazhinjiduchu ...) and Tamil script (அனுப்பிட்டேன், கட்டிட்டேன், போச்சு, இழந்தேன், கழிஞ்சுடுச்சு, எடுத்துட்டாங்க ...). Victim messages only. A phrase counts only as a completed event: negation, future, wish, condition, question, and another person as the subject ("my friend paid ...") cancel it. The amount is taken from the same sentence (close to the phrase), or from the previous victim message when this one names no amount; a plain number right next to the phrase counts, unless it is an id, OTP, account or year. `Outcome` records `amount_message_id / amount_index / amount_evidence` when the amount came from an earlier message. |
| References | A context word (strong: ref, ticket, case, order, txn, tracking, awb, வழக்கு, புகார் ...; weak: loan, application, KYC, policy, claim, எண் ...) followed by a code with `- / _` separators. Weak words need a filler ("no", "id", "#", ":") before a digits-only code, so "loan 500000" stays an amount. Years, dates, amounts glued to the word (Rs2000), hosts and e-mail/UPI parts are rejected. |
| Wallets | `raw` stays as written; `normalized` is lower case for Ethereum-style addresses. The scorer compares wallets on the normalized value through the one shared normalizer. EIP-55 checksum stays in TODO.md. |
| Handles | `config/handle_stoplist.txt` (whole-handle match): @admin, @support, @help, @team, @user, @everyone ... `@syn_support_desk` is still a handle. |
| HOLD-0014 gold | The AI persona's `Rs.2,500` moved from `identifiers` to `decoys_not_suspect` (it was already marked `ai_persona`). Gold-only change, no extraction change; `data/eval/holdout/MANIFEST.sha256` regenerated for that one file. |
| Count nouns | A number followed by a count noun ("25,000 soldiers", "50 ஆயிரம் பேர்") is not an amount. |
| Tamil number words | `docs/tamil_number_words_check.md` is generated from the code's tables, and each of its 376 rows was run through the real extractor. Writing it exposed three bugs, now fixed: `எழுபத்து ஐந்தாயிரம்` was read as 5,070 (now 75,000); `5 லட்சம்` / `50 ஆயிரம்` (digits + Tamil word) were not read, and `ரூ 5 லட்சம்` read as 5; `ஐம்பது ஆயிரம் பேர்` was read as money. Half forms (ஒன்றரை லட்சம் = 150,000) were added. |

| Set | Before this round (after d) | After |
|---|---|---|
| Tuning set (29) | recall 100%, precision 100%, loss 11/11, 0 false alarms | unchanged |
| Hold-out (**not blind**) | recall 95.0% (114/120), precision 98.3% (114/116); loss detected 2/8; near-miss wrongly extracted 1 of 28 | **recall 100% (119/119), precision 100% (119/119)**; loss 8/8 with the right amount, 0 false alarms; near-miss 0 of 28; leaks 0; evidence checks failed 0. The denominator is 119, not 120, because of the HOLD-0014 gold fix. |
| india-spam-sms (20,010) | none | 0 new, 0 disappeared (all rules of this round) |
| ScamShield-IN (8,066) | none | **3 disappeared** (the false counts "9,000 verses", "500,000 personnel", "paid 25,000 soldiers"), **2 new** (both genuine: `Policy No.0007421`, `Policy#- 0000717414`). A first, looser reference rule produced 4 false references (`request Rs2000`, `Claim Rs85,000`, `Loan Rs5Lac`, `loan avlble.Call-956...`); they were fixed before keeping the rule. |

**Loss rule stress test on public text.** Loss applies only to victim messages, so the public sets cannot score it. As a
stress test I fed every SMS to the loss rule as if a victim had written it. india-spam-sms: 641 hits, all of them bank
"debited" alerts (a real loss if a victim forwards one). ScamShield-IN: 5 hits at first, 4 of them false ("Land of the
Lost (2009)", "Raiders of the Lost Ark (1981)", "27,000 soldiers lost their lives", "paid 25,000 soldiers"); after
fixing titles, years in brackets, "lost their lives/job/way" and head counts: 1 hit, a genuine "A/c debited Rs49,990".

Tests: `test_loss.py` (139), `test_references.py` (91), `test_handles_wallets.py` (69), `test_tamil_amounts.py` (52) and the
existing suites: 823 pass. Mutation checks: loss rule 9 mutants (the "future/wish ignored" one first survived, then a
test was added), reference rule 9 mutants (2 first survived, tests added), handles/wallets 2, Tamil 6; all caught.


## Round 3: fixes after the holdout2 first run (labelled: not blind, used for fixing)

holdout2's first run (blind) was recall 89.0% / precision 100.0%; see `docs/holdout2_first_run.md`. That number stays the
official one. After opening the chats to diagnose, every change below is a general rule, not the strings seen.

| Item | What was wrong | General rule now |
|---|---|---|
| Leak | A victim sent a full Aadhaar number (message `HOLD2-0015-M006`). It was redacted, but the loss rule read its last four digits as the loss amount, and those digits reached `outcome.amount_inr`. | Partial and masked Aadhaar forms are secrets; the loss rule never reads a number inside a secret span; the final guard drops any amount equal to a secret's digit groups or last four. |
| IFSC | `SYNR0 556677`, `synr0 004512`: a space after the 0 was not accepted. | A space or hyphen is accepted after the bank letters and after the 0, still only next to the word IFSC. |
| References | `SYNTRK 5521 8830` (spaces in the code) and `TRD#7781` (a `#` inside). | `#` is a code separator; letters followed by 1-3 digit groups (6+ digits, no money word after) are one code. Normalised without spaces or `#`; raw stays as written. The scorer compares references the same way. |
| `35k` | `total 35k poiduchu`: no listed money word in the message. | Loss words (poiduchu/pochu, gone, cheated, scammed, இழ, போச்சு ...) join the money context for k and L amounts. |
| Bare numbers | `15000`, `3000`, `12000`, `13000`, `20000` had payment words in the same message, not next to the number. | A bare 4-5 digit number counts when a pay/loss word is in the same message or the one before. Not after `account / call / sms / to / on / at / from / order / by / month names`, not a year (1900-2100), not a number group of a longer number, not a continuation of a number split over two messages. 1000-1899 needs the word within 40 characters. 6-7 digit numbers still need the word next to them. A currency sign alone is no context (see the SMS result below). |
| Tamil | `மூவாயிரம் ரூபாய்` (3,000): irregular joined forms. | Stems for 1, 3, 4, 5, 13 before ஆயிரம் (ஓராயிரம், மூவாயிரம், நாலாயிரம், ஐயாயிரம், பதின்மூவாயிரம்) and the `...த்து` forms. The check document is regenerated and asks a native speaker about the other numbers. |
| OTP gap | `i dont share otp. my friend lost 15000`: the OTP rule took a number 20 characters later, in the next sentence. | Skipped only when a sentence end lies between the word and the number AND a money word (lost, paid, Rs, fee ...) sits right before the number. `otp. 482913` is still redacted. |
| Loss amounts | Two wrong: the victim restated a total in a later sentence or message, or wrote the noun "loss". | A sentence opening with a total word (total, altogether, motham, மொத்தம்) right after a loss sentence gives that loss its amount; the noun `loss` is a phrase (not `no loss`, `profit or loss`, `loss of weight`, `loss to <team>`). |

**Not changed:** `HOLD2-0011` (gold says "unclear") stays a false alarm in the scorer. The victim writes "ok ok i paid Rs
5,000 yesterday to different upi, check", which is a completed payment, so the rule reports it. Whether that payment was
to the scammer is a judgement the rules cannot make; the model or the officer decides.

| Set | Before round 3 | After round 3 |
|---|---|---|
| Tuning set (29) | recall 100%, precision 100%, loss 11/11 | unchanged |
| Hold-out 1 (not blind) | recall 100%, precision 100%, loss 8/8 | unchanged |
| Hold-out 2 (**not blind**) | recall 89.0% (121/136), precision 100.0%; loss detected 9/9, amount right 6/9, 2 false alarms, 1 leak | **recall 100% (136/136), precision 100% (138/138)**; loss 9/9, amount right 9/9, 1 false alarm (the judgement case), 0 leaks, near-miss 0 of 24 |
| india-spam-sms (20,010) | | 0 disappeared; **397 new amounts, all one template** ("MSEDCL: Bill amount INR May for 1608. Pay at ...", a genuine bill amount) |
| ScamShield-IN (8,066) | | 0 disappeared; **12 new amounts**: 2 genuine prices (`@2800/-`, `@1599`), 1 SMS short code read as money (`MM 54321`), 9 numbers inside long encyclopedia-style rows the file mixes in (ISO 27001, `3000`, `9500`, `4000 BCE`, `3380`). **10 of the 12 new hits are false matches**; none is an SMS the bank or the scam would send. |

How the false matches shrank: the first version of the bare-number rule produced 1,583 new hits on india-spam-sms and 180
on ScamShield-IN (order numbers next to a bill's rupee sign, dates, years in history text, `to 56070` short codes). Dropping
the currency sign as context, limiting to 4-5 digits, and adding the word and year exclusions above took that to 397 (all
genuine) and 12.

Loss stress test (every SMS treated as a victim message): india-spam-sms 641 hits, unchanged; ScamShield-IN 1 -> 2 (one
genuine "total loss of Rs 50 lakh"; the sports score "121-116 loss to the Lakers" was fixed with the `loss to` exclusion).

Tests: 994 pass. New: `test_spaced_codes.py` (27), `test_amounts_context.py` (64), `test_loss_totals.py` (30). Mutation
checks: spaced codes 5, amounts 12, loss 7; all caught (survivors found and fixed with new tests or by removing a clause that
was redundant).
