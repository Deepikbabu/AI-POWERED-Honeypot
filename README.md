# AI-Powered Honeypot (TN Police Cyber Crime Wing hackathon)

Officer console + backend for agentic AI honeypots. Read `CLAUDE.md` first: it holds the hard rules
(local AI only, synthetic data only, no "same person" wording, nothing linked or contacted automatically).

- `web/`  React officer console (see `web/README.md`)
- `api/`  FastAPI app: cases, suspect leads, engagement plans, bot hand-off, intake check
- `contracts/` Pydantic models and exported JSON schemas (`contracts/schemas/`)
- `config/` platform capabilities (UNVERIFIED), prohibited actions, common domains, districts
- `extraction/validators.py` the one copy of identifier validators and normalizers
- `correlation/intake.py` lead check against complaints, chats and other cases
- `store/` Store interface + JSONL implementation; `data/synthetic/` synthetic test data

## Run the backend

```bash
python -m venv .venv && .venv/Scripts/activate        # Windows; use bin/activate on Linux
pip install -e ".[dev]"
python scripts/seed_data.py                           # synthetic officers, complaints, chats -> data/store/
uvicorn api.main:app --port 8000                      # the web/ dev server proxies /api to this
pytest -q
```

Dev sign-in: send header `X-Officer-Id` (`OFF-INV-01` investigator, `OFF-SUP-01` supervisor, `OFF-ADM-01` admin).
`ALLOW_SELF_APPROVAL=true` lets an investigator approve their own plan for demos (default off; always audit-flagged).

## Information extraction (`extraction/`)

Three stages. Only the first and last are code you can trust without a model.

| Stage | File | What it does |
|---|---|---|
| A. Rules | `extraction/rules.py` + `validators.py` | Regex + the shared validators on every message: phone, UPI, email, URL, domain, IFSC, bank account, crypto wallet, handle, amount, reference, app name. Undoes letter-O, Tamil digits, `@ ybl`, `[dot]`. Records `raw`, `normalized`, `message_id`, `index`, offsets and the message SHA-256. Only `suspect`-written values get the label `written_by_them`. Secrets (OTP, PIN, CVV, password, card, Aadhaar, PAN) become `[REDACTED]`. |
| B. Model | `extraction/stage_b.py`, `llm.py` | Asks a local Ollama model for meaning only: identifier roles, claims, tactics, fraud type, outcome, a short summary. Behind an `LLMClient` interface. **Switched off** (`enabled: false` in `config/llm.yaml`); never called by tests or `--rules-only`. |
| C. Checks | `extraction/checks.py` | Rejects or fixes what the model said: quote not in the message, value not in the quote, bad index, category not allowed, identifier not written by the suspect, secret values, wrong `money_lost`. Everything dropped is counted in `dropped`. |

`extraction/pipeline.py` ties them together: `run_extraction(conversation)` is rules-only; pass an `LLMClient` for the full run.
The result model is `contracts/extraction.py` (schema: `contracts/schemas/ExtractionResult.schema.json`).

```bash
python scripts/eval_extraction.py --rules-only        # score Stage A+C against data/eval/gold (no model)
python scripts/eval_extraction.py --rules-only --write-results   # also writes results/extraction/<id>.json (git-ignored)
python scripts/doctor.py --skip-ollama                # environment check without touching Ollama
make test | eval-rules | eval-full | doctor           # same, if `make` is installed
```

The tests use hand-written stand-ins for model answers (`tests/fixtures/llm/`, built by
`tests/fixtures/build_llm_fixtures.py`). Some are deliberately wrong so the tests can prove Stage C catches the mistake.
They are not model output.

### Known limits
- Stage A was tuned while looking at the 29 synthetic conversations, so a perfect score there is optimistic.
  A read-only probe on public SMS datasets (about 28,000 messages, not committed) found false matches that were
  fixed (numbers after `₹` read as phones, `word@11.5` read as an email, `@Rs.4150` as a handle, `COVID-19` as a
  reference). Some remain: e.g. `APPTS@2772p.sq.ft` still reads as an email, and place names glued to `.in` in
  broken SMS text read as bare domains.
- Bare domains (no `https://`) are found only for common endings (`.example .com .in .net .org .co .xyz ...`).
- Tamil number words: numbers up to 999 plus thousand/lakh/crore, fused forms (ஐம்பதாயிரம்), half forms (ஒன்றரை லட்சம்)
  and digits with a Tamil multiplier (5 லட்சம்). Generated from rules and **not yet checked by a native speaker**:
  see `docs/tamil_number_words_check.md`. Tanglish number words (`pathu ayiram`) are not read. Other Indian scripts'
  digits are folded, but only Tamil has been tested. No image/OCR evidence.
- A claim's `value` is matched inside its quote ignoring capitals and spacing; an identifier must match exactly.
- The loss rule (`extraction/loss.py`) reads completed-loss phrase families in English, Tanglish and Tamil, from victim
  messages only. A loss worded in another way is left to the model. When several amounts are stated, the largest wins
  (victims often end with a total), so a total is only right if the victim states it. The "previous victim message"
  fallback takes the last amount there even if it was a promise ("ok sending 45k").
- References need a context word (ref, ticket, case, order, tracking, loan id, KYC ...). A reference with no word in
  front of it is not read. Handles in `config/handle_stoplist.txt` (@admin, @everyone ...) are ignored.

## Correlation (`correlation/`)

Suggests links between chats, complaints and cases. **Nothing is linked automatically**: every link starts as `suggested`,
an investigator marks it correct or not correct, sends the correct ones up, and a supervisor (Inspector) approves or sends
them back. Every change is a new version of the link plus an audit entry. A link is a lead, not proof; the wording is
"shares identifier" or "possible match".

| Match | Rule | Strength |
|---|---|---|
| Same detail | equal normalized phone, UPI, e-mail, bank account (+IFSC when both chats/complaints give one; a different IFSC means no match), crypto wallet | strong |
| Same handle | equal handle: same platform / a different platform | strong / possible |
| Same website | same registrable domain, the host may differ (`pay.x.example` / `x.example`) | strong |
| Same payment on two sites | two different websites that show the same UPI ID next to their address (web run) | possible |
| Same file | equal SHA-256 of an attachment | strong |
| Same scam pattern | embedding similarity of the suspect messages >= a calibrated threshold, plus the same fraud type | possible, never strong; **off until calibrated** |
| Same claimed name / organisation / place | equal claim values | weak: shown as context on a link that exists for another reason, never a link on its own |

Common websites and link shorteners (`config/common_domains.txt`) are never matched. Equality is on the normalized value, so a
one-character look-alike does not match. Only **suspect-written** identifiers are indexed (label `written_by_them`):
values written by the AI persona, the officer or the victim never create a link. Complaints are read with
`include_sensitive=False`; victim name, phone and background have no field in an index entry or a link.

Runs: `engine.run_past(conversation_id=... | case_id=... | complaint_id=...)` (no argument: everything against everything) and
`engine.search_value("synvijay758@ybl")`; `engine.on_new_message(conv_meta, message)` and `engine.on_new_complaint(complaint)` for
live matching of just the new identifiers; `engine.run_web()` compares websites. `engine.links` is the status flow
(`decide`, `send_for_approval`, `approval`; `ALLOW_SELF_APPROVAL` for demos, audit-flagged) and
`engine.links.build_report_evidence(case_id)` returns the approved links with their evidence items and SHA-256.

The scam-pattern rule uses an `Embedder` interface (`OllamaEmbedder` for bge-m3, `FakeEmbedder` for tests). In
`config/correlation.yaml` it is `enabled: false, threshold: null`; switching it on without a threshold is an error. The
threshold comes only from `scripts/calibrate_scam_pattern.py` on person-judged pairs (built, **not run**; see TODO.md).
Index entries, links, patterns and audit entries are stored through the Store interface (`corr_index`, `links`, `corr_patterns`,
`audit`). Tests: `tests/test_correlation.py`, `tests/test_calibration.py`.

## Blind test history

The extraction rules were tuned on `data/synthetic/` (29 conversations). Two hold-out sets were written by a separate
sub-agent that had not seen the rules, the code or the tuning gold. Only the **first run** on each is a blind score. After a
first run the chats were opened and rules were fixed, so every later score on that set says "not blind (used for fixing)".
All numbers come from `scripts/eval_extraction.py --rules-only`; the model stage was never run.

| Set | Run | Recall | Precision | Notes |
|---|---|---|---|---|
| Tuning set (29) | after tuning | 100% | 100% | Not a quality measure: the rules were written while looking at it. |
| Hold-out 1 (15 chats) | **first run, blind** | **55.0%** | **84.6%** | 3 flagged secret leaks; see `docs/holdout_first_run.md`. |
| Hold-out 1 | after fixes (a)-(d) and the open-items round, **not blind** | 100% (119/119) | 100% | Loss detected 8/8. |
| Hold-out 2 (15 chats) | **first run, blind** | **89.0%** (121/136) | **100.0%** | 1 secret leak, loss amount right 6/9 with 2 false alarms; see `docs/holdout2_first_run.md`. |
| Hold-out 2 | after round 3, **not blind** | 100% (136/136) | 100% (138/138) | Loss amount 9/9; 1 false alarm left (a judgement case); 0 leaks. |

Read the not-blind rows as "the known failures are fixed", not as expected accuracy on new chats: the first runs say new
messy chats lost 11 to 45 points of recall. No third hold-out has been written yet; the next honest number needs one.
The public SMS sets (28,076 messages, no gold labels) are used only to look for new false matches after each change; the
per-round lists are in `docs/holdout_fix_log.md`.

## Running the models later

**Nothing below has been run.** The project owner decided not to pull or run any model for now (see `TODO.md`).
These are the exact steps for when that changes. This code never pulls a model by itself.

```bash
# 1. Install Ollama (https://ollama.com/download) and start it. It listens on http://localhost:11434.
ollama serve                       # skip if the Ollama app is already running

# 2. Pull the models yourself (about 5 GB + 1.2 GB). The default models are fixed in config/llm.yaml.
ollama pull qwen3:8b               # extraction meaning + summaries
ollama pull bge-m3                 # embeddings (scam-pattern similarity, later step)
ollama pull qwen2.5:3b             # optional fallback if qwen3:8b cannot be used

# 3. Check the machine (read-only: lists installed models and `ollama ps`; loads nothing)
python scripts/doctor.py

# 4. Switch the model stage on: edit config/llm.yaml and set   enabled: true
#    (another machine? set OLLAMA_HOST=host:11434 for one run; override the model with --model NAME)

# 5. Score the full pipeline against the gold answers; it prints seconds per conversation
python scripts/eval_extraction.py --full
python scripts/eval_extraction.py --full --only HCONV-0012 HCONV-0016   # try two conversations first
#    then look at `ollama ps` while it runs: the PROCESSOR column shows 100% GPU or CPU.
```

Settings in `config/llm.yaml`: `model` (`qwen3:8b`), `fallback_model` (`qwen2.5:3b`, used only if `model` is not
installed, and the result says so), `embedding_model` (`bge-m3`), `url`, `timeout_seconds` (900), `num_ctx` (8192),
`think` (false), `format` (json), `temperature` (0). To go back to safe mode set `enabled: false`.
