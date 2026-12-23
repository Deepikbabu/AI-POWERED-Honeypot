# Shortcuts. On Windows without `make`, run the command after each target directly.
PY ?= $(firstword $(wildcard .venv/Scripts/python.exe .venv/bin/python) python)

.PHONY: test eval-rules eval-full doctor

test:            ## all tests (no model, no network)
	$(PY) -m pytest -q

eval-rules:      ## extraction accuracy with rules only (no model)
	$(PY) scripts/eval_extraction.py --rules-only

eval-full:       ## extraction accuracy with the local model; stops unless config/llm.yaml has `enabled: true`
	$(PY) scripts/eval_extraction.py --full

doctor:          ## read-only check of Python, packages and the local Ollama (never pulls or loads a model)
	$(PY) scripts/doctor.py
