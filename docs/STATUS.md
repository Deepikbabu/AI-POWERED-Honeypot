# STATUS: handover note

**Date:** 23 December 2026
**Branch:** `backend` (never merged into `main`; no pull request opened)
**Work up to commit:** `9fbe856` ("Export the LinkGroup schema"). The commit that adds this note is the branch tip.
**Tests:** `pytest -q` -> 1,077 passed. No test uses a model or the network.
**Models:** none pulled, none run. Everything below was built and checked without Ollama.

One thing to know first: Step 4 (the API routes) was already built and committed before the "stop all new work"
message arrived (commits `40d864c`, `2277945`, `9fbe856`). It is tested, so it is kept and listed as done below. Step 5
and everything after it were NOT started.

All data is synthetic (`CLAUDE.md` rule 2). Never put real phone numbers, UPI IDs or chats in this repo.

---

## 1. What is done, stage by stage

| Stage | What it is | Tests (total at that point) |
|---|---|---|
| Checkpoint A | Cases, suspect leads, engagement plans (approval, platform capability, allow-list), the bot hand-off endpoints, audit log, intake check (exact + near matches against complaints, chats and other cases). `api/`, `contracts/`, `store/`, `config/`, `correlation/intake.py` | 46 |
| Step 1: data | 29 synthetic chats in the honeypot chat format with hand-written gold (`data/synthetic/`, `data/eval/gold/`); Harsh's values replaced with reserved synthetic ones (`harsh_value_map.json`) | 60 |
| Step 2: extraction (build-only) | Stage A rules (`extraction/rules.py`, `validators.py`), Stage B model code (never called), Stage C output checks, pipeline, eval script, `doctor.py`, Makefile. Stage B/C proven with 7 hand-written bad-model fixtures | 152 |
| Fix (a): leaks | The secret-leak check: Aadhaar/card digits can no longer leak into amounts or other fields | 269 |
| Fixes (b), (c), (d) | Split and spaced numbers (phones, UPI, bank accounts, IFSC), links and domains (`[dot]`, tracking junk), amounts (`45k`, `1.2L`, `rs45000`, Tamil number words); card rule does not swallow bank accounts | 472 after (d) |
| Open-items round | Loss detection (English, Tanglish, Tamil; victim messages only), references with a context word, Ethereum raw/normalized, handle stop list, HOLD-0014 gold fix, `docs/tamil_number_words_check.md` | (part of the totals below) |
| Holdout2 fixes | Aadhaar leak into a loss amount, IFSC and references with spaces or `#`, Tamil irregular forms, `35k`, bare numbers with payment context, loss totals | (part of the totals below) |
| Step 3: correlation | Index (suspect-written values only), match rules, past/live/web runs, status flow, audit, report bundle, embedder interface with a fake one, calibration script (built, not run). 26 deliberate breaks of the code, all caught | 1,045 |
| Step 4: API + groups | One GROUP per shared value, per-member "not related", widened "same payment on two sites", page snapshots, extraction and link routes, report evidence, bot service token, `docs/api_examples.md` | 1,077 |

### Routes added in Step 4 (all under `/api`)
- `POST /extraction/run`, `GET /extraction/{conversation_id}` (rules-only; asking for the model answers 503)
- `GET /links?kind=past|live|web&q=` (groups), `GET /links/{group_id}`, `POST /links/run` (refresh the past or web tab)
- `POST /links/{group_id}/decision`, `POST /links/{group_id}/members/{record_id}/not-related`
- `POST /links/send-for-approval`, `POST /links/{group_id}/approval` (supervisor only)
- `GET /reports/{case_id}/evidence` (approved groups, approved members only, with SHA-256)
- **Bot service token:** `/engagements/active` and `/engagements/check` need the header `X-Service-Token` equal to the
  server's `BOT_SERVICE_TOKEN`. No token set on the server = both refuse everyone (503). Missing = 401, wrong = 403.
  Real examples from the synthetic data: `docs/api_examples.md`.

---

## 2. Blind test history

The first run on each hold-out set is the official blind score. The sets were written by a separate sub-agent that was not
shown the rules, and the rules were not changed while looking at them.

| Set | Recall | Precision | Notes |
|---|---|---|---|
| Hold-out 1, first run (BLIND) | **55.0%** | **84.6%** | 3 flagged leaks; `docs/holdout_first_run.md` |
| Hold-out 2, first run (BLIND) | **89.0%** (121/136) | **100.0%** | 1 leak; loss amount right 6 of 9, 2 false alarms; `docs/holdout2_first_run.md` |

After fixing, on the same sets. **These are NOT blind (used for fixing)**, so they show fit, not quality:

| Set | Recall | Precision | Loss | Leaks |
|---|---|---|---|---|
| Tuning set (29 chats) | 100% (122/122) | 100% (125/125) | 11/11, 0 false alarms | 0 |
| Hold-out 1 | 100% (119/119) | 100% | 8/8 | 0 |
| Hold-out 2 | 100% (136/136) | 100% (138/138) | 9/9 detected, 9/9 amounts right, **1 false alarm left** (HOLD2-0011, a gold judgement call) | 0 |

No third hold-out exists. A new blind set is the only honest next score. See `docs/holdout_fix_log.md` for every fix.

---

## 3. Decisions made so far
- **No models yet.** `qwen3:8b` (extraction meaning) and `bge-m3` (embeddings) are the defaults for later; `config/llm.yaml`
  has `enabled: false`. Do not pull or run anything until the owner says so.
- **Links are shown as one group per shared value** (e.g. UPI `synvijay758@ybl`: 1 chat + 4 complaints). Pairwise links stay
  behind it as the audit trail. The officer decides on the group and can mark single members "not related" with a reason;
  the Inspector approves the group.
- **Handles:** an equal handle is strong on the same platform and possible across platforms.
- **"Same payment on two sites":** two different websites linked to the same UPI ID or bank account in ANY record
  (messages, complaints, case leads, page snapshots) = possible.
- **Scam-pattern matching is OFF** until calibrated (`config/correlation.yaml`, `threshold: null`). It is never strong.
- **No holdout3 for now.**
- Nothing is linked or contacted automatically; the words "same person" / "same suspect" never appear in output.

---

## 4. What is next, in order
1. **Step 5 (cleanup):** `make correlate` target, credit Harsh in the README (his agents are the base of Stage B), `.gitignore`
   review, final report (what changed from Harsh's version, final eval numbers, notes for the bot teammate on the message
   format and the `ai_persona` rule).
2. **Missing scenarios S2 to S8 and S10** with `data/synthetic/SCENARIOS.md` (only S1 and S9 exist, plus a few added for tests).
3. **Wire `web/` to `/api`** (the React console still uses demo data).
4. **Run the models** (when allowed): `python scripts/doctor.py`, then `python scripts/eval_extraction.py --full`; compare with
   Harsh's old results; time per conversation; GPU vs CPU on the RTX 5060 Ti.
5. **Calibrate the scam-pattern threshold:** needs 20+ person-judged same-script pairs and 20+ hard negatives in
   `data/eval/pattern_pairs.json` (it has 1 and 4). Then `python scripts/calibrate_scam_pattern.py --write-config`, read the
   report, and switch the rule on by hand.
6. **A third blind hold-out** (fresh sub-agent, never shown the rules or the first two sets).

The two spec files `docs/case-intake-spec.md` and `docs/EXTRACTION_CORRELATION_TASK.md` are **not in the repo** and were not
found on the build machine. Add them, then compare them with what was built (not yet done).

---

## 5. Known gaps
- **Tamil number words** are generated from rules and have not been checked by a native speaker
  (`docs/tamil_number_words_check.md` lists every form). **Tanglish number words** are not read.
- **Ethereum** mixed-case (EIP-55) checksum is not verified (needs a hash not in Python's standard library); Bech32 Bitcoin
  addresses come back as `unchecked`.
- **No OCR or image evidence.**
- **ScamShield-IN:** the bare-number rule gives about 10 false amounts on those messages (9 inside encyclopedia-style rows).
- **Open bot endpoints:** only the service token protects `/engagements/*`; officer sign-in is a dev-only `X-Officer-Id` header.
- **Complaints carry no SHA-256**, so a complaint's evidence item in a report has `sha256: null` (chat messages and files do).
- **The model stage has never run:** claims, tactics, fraud type, summary, the claim-context rule and the scam-pattern rule have
  no real-model results. Only fixtures and a fake embedder.
- **Platform capabilities** (`config/platform_capabilities.yaml`) are marked `verified: false` until the connector teammate confirms.
- **Not built:** platform connectors, the conversation bot, dashboard controls, PDF/CSV/XLSX export, a route to add page snapshots.
- The new conversations and hold-out chats were written by an AI, not by real scammers, so real-world accuracy will be lower.

---

## 6. Set up on a new laptop

```bash
git clone -b backend https://github.com/Deepikbabu/AI-POWERED-Honeypot.git
cd AI-POWERED-Honeypot
```

Python **3.11 or newer** (built and tested on 3.12).

```bash
python -m venv .venv
.venv/Scripts/activate                  # Windows.  On Linux/Mac: source .venv/bin/activate
pip install -e ".[dev]"                 # installs the pinned dependencies (fastapi, uvicorn, pydantic, PyYAML, pytest, httpx)
pytest -q                               # expect: 1077 passed (no model, no network)
```

Evaluations (rules only, no model):
```bash
python scripts/eval_extraction.py --rules-only                 # the 29-chat tuning set
python scripts/eval_extraction.py --rules-only --holdout       # hold-out 1 (NOT blind any more)
python scripts/eval_extraction.py --rules-only --holdout2      # hold-out 2 (NOT blind any more)
```
(`make test`, `make eval-rules`, `make doctor` do the same if `make` is installed; it was not on the build machine.)

Run the API (dev sign-in is the `X-Officer-Id` header: `OFF-INV-01`, `OFF-SUP-01`, `OFF-ADM-01`):
```bash
python scripts/seed_data.py                                    # synthetic officers, complaints, chats -> data/store/
export BOT_SERVICE_TOKEN=choose-a-long-random-value            # Windows PowerShell: $env:BOT_SERVICE_TOKEN="..."
uvicorn api.main:app --port 8000
```

Run the officer console:
```bash
cd web && npm install && npm run dev
```

**Not in the repo:**
- **Public SMS datasets** used by `scripts/probe_public_sms.py`: `CloveAI/india-spam-sms` (MIT) and `haxrits/ScamShield-IN`
  (OpenRAIL), both from Hugging Face. They are large and are not tracked. Download them yourself and export them to a
  `.jsonl` file (one `{"id", "text", "label"}` per line); see the top of the script. Two more public sets were downloaded
  for robustness tests but are not used by any script yet: `BothBosu/Scammer-Conversation` and
  `BothBosu/youtube-scam-conversations` (both Apache-2.0).
- **Ollama models:** pull them separately and only when allowed: `ollama pull qwen3:8b` and `ollama pull bge-m3`. Then see
  README -> "Running the models later" and run `python scripts/doctor.py` first.
- **Never commit** a Hugging Face token, `.env`, `.venv/`, `node_modules/` or model files.
