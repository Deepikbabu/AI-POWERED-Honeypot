# Blind hold-out set

Synthetic data only. Every phone number, UPI ID, domain, account, handle and wallet is invented.

**Authorship.** Written on 2026-12-23 by a separate sub-agent (Claude) that was not shown, and did not read, any extraction code, tests, the existing gold files, or the known-limits notes. The gold was written by hand from the chat text, without seeing the extraction rules.

**Layout**
- `chats/HOLD-0001.json` ... `HOLD-0015.json`: the conversations (5 English, 5 Tamil, 5 Tanglish; WhatsApp, Telegram, Instagram, SMS, website chat; complaint-style and honeypot).
- `gold/HOLD-0001.json` ... `HOLD-0015.json`: the answers: identifiers, near-miss decoys, AI-persona decoys, outcome, secrets requested and seen.

**Normalized conventions**
- phone: `+91` + 10 digits, no spaces.
- upi: lower-case `name@handle`, no spaces ("at" resolved).
- email: lower-case.
- url: full link; lower-case scheme and host; "[dot]" / " dot " turned into "."; leading "www." dropped; trailing slash dropped; tracking parameters (utm_*, fbclid, gclid, igshid) removed, other query kept; `https://` if no scheme was written.
- domain: bare host, lower-case, no "www.", no scheme or path.
- ifsc: upper-case.
- bank_account: digits only; a "last 4 digits" mention is the 4 digits, marked partial and optional.
- crypto_wallet: as written.
- handle: lower-case with leading "@".
- amount: integer rupees (45k, 1.2L, Tamil words and Tamil digits converted).
- reference: as written.
- app_name: lower-case, optional.
- Split identifiers carry `split`, `raw_parts` and `message_indexes`.
- Values the AI persona wrote are in `decoys_not_suspect`, not `identifiers`.
- Only app_name and last-4 mentions are optional.

## Protocol (added by the project owner's assistant, 2026-12-23)

- This set is **frozen**. `MANIFEST.sha256` holds the SHA-256 of every file here, and `tests/test_holdout_frozen.py` fails if any file changes.
- It was committed **before** it was ever scored. The extraction rules were not changed because of it.
- The score from the **first** run (`python scripts/eval_extraction.py --rules-only --holdout`) is the number to report. Fixes may be made later, but only after the owner approves, and later scores must be labelled "after tuning on hold-out failures". Once the rules have been tuned on these failures it is no longer a blind set.
- The assistant that runs the evaluation did not open the chats or the gold files before that first run.
