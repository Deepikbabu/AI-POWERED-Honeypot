"""Check that this machine is ready for the model stage. Read-only: it never pulls, loads or runs a model.

  python scripts/doctor.py                  full check, including a read-only look at the local Ollama server
  python scripts/doctor.py --skip-ollama    Python + packages + config only (no connection to Ollama at all)

What it asks Ollama: GET /api/tags (which models are installed) and `ollama ps` / GET /api/ps (which models
are loaded right now, and on GPU or CPU). Neither loads a model.
"""
from __future__ import annotations

import argparse
import importlib
import json
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from extraction.llm import LLMSettings, _has_model, load_llm_settings  # noqa: E402

REQUIRED_PACKAGES = [("fastapi", "fastapi"), ("uvicorn", "uvicorn"), ("pydantic", "pydantic"), ("yaml", "PyYAML"),
                     ("pytest", "pytest"), ("httpx", "httpx")]

OK, FAIL, SKIP, INFO = "PASS", "FAIL", "skip", "info"


def http_get(url: str, timeout: float = 5.0) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as r:          # noqa: S310 - the local Ollama server
        return json.loads(r.read().decode("utf-8"))


def run_ollama_ps() -> str | None:
    exe = shutil.which("ollama")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "ps"], capture_output=True, text=True, timeout=15)
        return (out.stdout or out.stderr).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def check_python() -> list[tuple[str, str, str]]:
    v = sys.version_info
    return [(OK if v >= (3, 11) else FAIL, "Python", f"{v.major}.{v.minor}.{v.micro} (needs 3.11 or newer)")]


def check_packages() -> list[tuple[str, str, str]]:
    rows = []
    for mod, pretty in REQUIRED_PACKAGES:
        try:
            m = importlib.import_module(mod)
            rows.append((OK, f"package {pretty}", getattr(m, "__version__", "installed")))
        except ImportError:
            rows.append((FAIL, f"package {pretty}", f"missing: pip install -e .[dev]"))
    return rows


def check_config(settings: LLMSettings) -> list[tuple[str, str, str]]:
    return [(INFO, "config/llm.yaml", f"enabled={settings.enabled}, model={settings.model}, fallback={settings.fallback_model}, "
                                       f"embeddings={settings.embedding_model}, url={settings.url}"),
            (INFO if not settings.enabled else OK, "model stage switch",
             "off (enabled: false): the pipeline will not call any model" if not settings.enabled else "on")]


def check_ollama(settings: LLMSettings, get=http_get, ps=run_ollama_ps) -> list[tuple[str, str, str]]:
    base = settings.url.rstrip("/")
    try:
        tags = get(base + "/api/tags")
    except (urllib.error.URLError, OSError, ValueError) as e:
        return [(FAIL, "Ollama reachable", f"could not reach {base}: {e}. Start it with `ollama serve` (or the Ollama app).")]
    installed = [m["name"] for m in tags.get("models", [])]
    rows = [(OK, "Ollama reachable", f"{base} - {len(installed)} model(s) installed")]
    for label, name in (("extraction model", settings.model), ("embedding model", settings.embedding_model)):
        if _has_model(installed, name):
            rows.append((OK, label, f"{name} is installed"))
        elif label == "extraction model" and settings.fallback_model and _has_model(installed, settings.fallback_model):
            rows.append((INFO, label, f"{name} is NOT installed; fallback {settings.fallback_model} is, and would be used (the result says so)"))
        else:
            rows.append((FAIL, label, f"{name} is not installed. Install it yourself: ollama pull {name}  (this script never pulls)"))
    text = ps()
    if text is None:
        try:
            running = get(base + "/api/ps").get("models", [])
            text = "\n".join(f"{m.get('name')}  size_vram={m.get('size_vram')} size={m.get('size')}" for m in running) or "(no model loaded)"
        except (urllib.error.URLError, OSError, ValueError):
            text = "(could not read the list of loaded models)"
    rows.append((INFO, "ollama ps (models loaded now)", text.replace("\n", "\n      ")))
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip-ollama", action="store_true", help="do not connect to Ollama at all")
    args = ap.parse_args(argv)
    settings = load_llm_settings()
    rows = check_python() + check_packages() + check_config(settings)
    if args.skip_ollama:
        rows.append((SKIP, "Ollama", "skipped (--skip-ollama); no connection was made"))
    else:
        rows += check_ollama(settings)
    for status, name, detail in rows:
        print(f"[{status:>4}] {name}: {detail}")
    bad = [r for r in rows if r[0] == FAIL]
    print("\n" + ("Ready." if not bad else f"{len(bad)} problem(s) above. Nothing was pulled, loaded or run."))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
