# CLAUDE.md – AI-Powered Honeypot (TN Police Cyber Crime Wing hackathon)

Read this first in every session. These rules apply to all work in this repo.

## What we are building

An officer console and backend for **agentic AI-powered interactive honeypots** that help identify and profile cybercrime suspects:
1. **Case creation and suspect lead input:** officers register a case, enter suspect identifiers, and send an engagement plan for approval.
2. **Conversation bot** (built by a teammate): chats with suspects only on approved accounts, within the approved plan.
3. **Information Extraction Agent:** finds identifiers (phone, UPI, bank account + IFSC, wallet, email, URL/domain, handles, amounts), claims and tactics in chats and complaints.
4. **Intelligence Correlation Agent:** suggests links between chats, complaints and cases that share identifiers, websites, files or scam patterns. Officers confirm, the Inspector approves.
5. **Reports:** approved findings with their evidence and SHA-256 fingerprints, as PDF, Word or CSV.

Languages: mostly English and Tamil, some Tanglish.

## Repo layout

```
web/            React + Vite officer console (see web/README.md). Demo data for now; it calls /api.
api/            FastAPI app (routes under /api)
contracts/      Pydantic models + exported JSON schemas (contracts/schemas/)
config/         platform_capabilities.yaml, common_domains.txt, fraud categories, districts, prohibited actions
extraction/     rules (regex + validators + normalizers), LLM stage, output checks, pipeline
correlation/    index, match rules, link suggestions, intake check, report evidence
store/          Store interface (JSONL now, database later)
data/synthetic/ synthetic chats, complaints, cases (scenarios S1–S10)
data/eval/gold/ hand-written expected answers for evaluation
scripts/        converters, eval, seed data
tests/          pytest
docs/           specs and task files (case-intake-spec.md, EXTRACTION_CORRELATION_TASK.md)
```

There must be **one** copy of the validators and normalizers (in `extraction/`), used by extraction, case leads and correlation alike.

## Hard rules

1. **Local AI only.** Models run in Ollama on this machine. Never send chat, complaint or case text to a cloud API. No telemetry.
2. **Synthetic data only.** Phone `+91 90000 xxxxx`, UPI IDs start with `syn`, websites and emails end in `.example`, IFSC starts with `SYNR`, Telegram/Instagram handles start with `syn_`. Every synthetic value carries `synthetic: true`. Never use a value that could belong to a real person or bank.
3. **Never say "same person" or "same suspect"** in code, output, logs or UI text. Say "shares identifier" or "possible match". A link is a lead, not proof.
4. **Nothing is linked or contacted automatically.** The system suggests, the officer confirms, the supervisor (Inspector) approves. The bot may contact only accounts in an approved, unexpired engagement plan.
5. **Original records never change.** Chats, complaints and evidence files are append-only and read-only. Edits create new versions. Every message and file keeps its SHA-256.
6. **Complainant data is sensitive.** Victim name, phone and case background are never logged at INFO level, never sent to the bot, and never appear in correlation results.
7. **No secrets in output.** OTPs, passwords, PINs, CVVs and card numbers are stored only as a redacted type.
8. **The AI never:** asks for or gives OTPs, passwords, PINs, card, Aadhaar or PAN numbers; sends money; sends harmful links or files; pretends to be a real person or official; contacts accounts outside the plan; gets past CAPTCHAs, logins or rate limits.
9. **Labels for every extracted item:** `written_by_them` (in a suspect message, exactly as written), `they_claim` (a statement not checked), `ai_guess` (the model's opinion). The UI shows these as "Written by them", "They claim", "AI's guess".
10. **Do not commit** model files, datasets bigger than a few MB, `.venv/`, `.uv-cache/`, `node_modules/`, `dist/`, `.env`, or tokens. Never print or paste the Hugging Face token.
11. **Do not push** to GitHub until the user says so. Commit in small, clear commits at each checkpoint.

## Stack and models

- Python 3.11+, FastAPI, Pydantic v2, pytest. Keep dependencies few; pin them in `pyproject.toml`.
- Ollama: **`qwen3:8b`** for extraction meaning and summaries (call with `"think": false`, `"format": "json"`, `temperature: 0`); **`bge-m3`** for embeddings (scam-pattern similarity). Tamil NER (IndicNER) is optional and added later.
- GPU: RTX 5060 Ti, 8 GB. Report timings and say whether the model ran on GPU or CPU.
- Frontend: React + Vite in `web/`. Do not add Jinja/HTMX pages.

## Synthetic scenarios (used by tests)

- **S1:** UPI `synvijay758@ybl` appears in 4 complaints (Coimbatore, Madurai, Salem, Vellore; ₹3.2 lakh total) and 1 Telegram chat (`@syn_apex_work94`, CASE-2026-000142). A lead check on it must return 4 complaints + 1 chat.
- **S9:** decoys that look like S1 but must not match, e.g. `synvijay785@ybl`, `+91 90000 53138`, and `syn-workzen.example` vs `synworkzen.example`.
- A lead on `amazon.in` must return nothing (common domain).

## Working style

- Read the relevant task file in `docs/` before starting. Stop at every ⏸ checkpoint, report, and wait.
- Prefer rules and validators for identifiers. Use the LLM for meaning, and check its output in code.
- Plain-language error messages. UI text follows the officer console's wording.
