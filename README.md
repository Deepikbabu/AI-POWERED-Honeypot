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
