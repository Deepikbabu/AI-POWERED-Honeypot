"""Export JSON schemas for the contracts to contracts/schemas/ (for the conversation-bot teammate)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from contracts import correlation, extraction, models  # noqa: E402

NAMES = ["Officer", "RelatedRef", "CaseRecord", "SuspectLead", "EngagementPlan", "AuditEntry",
         "ComplaintRecord", "ChatRecord", "IntakeMatch", "LeadCheckResult", "IntakeCheck", "IntakeDecision"]

if __name__ == "__main__":
    out = ROOT / "contracts" / "schemas"
    out.mkdir(parents=True, exist_ok=True)
    for n in NAMES:
        (out / f"{n}.schema.json").write_text(json.dumps(getattr(models, n).model_json_schema(), indent=2) + "\n", encoding="utf-8")
    (out / "ExtractionResult.schema.json").write_text(
        json.dumps(extraction.ExtractionResult.model_json_schema(), indent=2) + "\n", encoding="utf-8")
    for n in ("LinkSuggestion", "IndexEntry", "ReportEvidence"):
        (out / f"{n}.schema.json").write_text(json.dumps(getattr(correlation, n).model_json_schema(), indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(NAMES) + 4} schemas to {out}")
