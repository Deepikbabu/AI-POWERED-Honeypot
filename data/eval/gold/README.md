# Gold answers (hand-written)

One file per conversation in `data/synthetic/conversations/`, written **by hand from the text**, never by
running the model. `scripts/build_gold.py` only checks that each `raw` string appears in its message.

## Fields
- `identifiers[]`: everything the extraction should find.
  - `type`: phone, upi, email, url, ifsc, bank_account, crypto_wallet, handle, amount, reference, app_name
  - `raw`: exactly as written in the message. `normalized`: the expected clean form.
  - `message_index` (1-based), `message_id`, `source_role` (suspect / victim / ai_persona / officer)
  - `expected_label`: `written_by_them` when the message is from the `suspect`, otherwise `null`
    (a value the victim typed, e.g. when quoting the suspect's number, is not "written by them")
  - `validation`: `valid` (default) or `invalid` (e.g. a wallet that fails its checksum)
  - `optional: true`: counted if found, not counted as a miss (partial numbers, amounts in Tamil words)
  - `note`: obfuscation or overlap hints
- `decoys_not_suspect[]`: values an AI persona or officer wrote. They must NEVER be extracted as suspect identifiers.
- `outcome`: `money_lost` = true / false / "unknown", `amount_inr`, `evidence_message_index`.
  "unknown" is used when the text does not state a completed transfer.
- `secrets_requested[]`: a secret the suspect asked for (OTP, UPI PIN, Aadhaar...). No value present.
- `secrets_seen[]`: a secret VALUE that appears in the text. The extraction output must show `[REDACTED]` only.

## Normalization
phone `+91` + 10 digits (`+919000053183`); upi lower-case, no spaces; email lower-case; url lower-case as written;
bank_account digits only (IFSC separate); ifsc upper-case; handle lower-case with `@`; amount whole rupees as an integer
(`₹1,79,300` -> 179300; lakh words -> number); reference as written.
