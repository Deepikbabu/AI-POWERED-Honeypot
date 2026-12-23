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
