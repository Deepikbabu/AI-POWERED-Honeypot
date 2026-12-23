"""The evaluator itself, and the rules-only results on the 29 gold conversations."""
from __future__ import annotations

import json
import urllib.request

import pytest

from extraction.llm import FakeLLMClient
from extraction.pipeline import CONVERSATIONS, load_conversation, run_extraction
from scripts import eval_extraction as ev


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network used")))


def load(ids):
    convs = {i: load_conversation(CONVERSATIONS / f"{i}.json") for i in ids}
    golds = {i: json.loads((ev.GOLD_DIR / f"{i}.json").read_text(encoding="utf-8")) for i in ids}
    return convs, golds


ALL = sorted(p.stem for p in ev.GOLD_DIR.glob("HCONV-*.json"))


def test_rules_only_meets_every_target_on_the_gold_files():
    convs, golds = load(ALL)
    rep = ev.evaluate({i: run_extraction(c) for i, c in convs.items()}, convs, golds)
    assert len(ALL) == 29
    assert rep["overall"]["recall"] >= 0.95 and rep["overall"]["precision"] >= 0.90
    assert rep["decoys_extracted"] == [] and rep["evidence_failures"] == [] and rep["leaked_secrets"] == []
    assert rep["outcome"]["true_detected"] == rep["outcome"]["true_cases"] == 11 and rep["outcome"]["false_alarms"] == 0
    assert all(ok for _, ok, _ in ev._targets(rep, "rules_only"))


def test_the_evaluator_notices_a_missing_value():
    convs, golds = load(["HCONV-0016"])
    res = run_extraction(convs["HCONV-0016"])
    res.identifiers = [i for i in res.identifiers if i.type != "upi"]
    rep = ev.evaluate({"HCONV-0016": res}, convs, golds)
    assert rep["per_type"]["upi"]["found"] == 0 and any("upi" in m for m in rep["misses"])
    assert rep["overall"]["recall"] < 1


def test_the_evaluator_notices_an_extra_value_a_decoy_and_a_leak():
    convs, golds = load(["HCONV-0022", "HCONV-0018"])
    results = {i: run_extraction(c) for i, c in convs.items()}
    r22 = results["HCONV-0022"]
    d = next(i for i in r22.identifiers if i.normalized == "+919000000001")
    d.label = "written_by_them"                                          # wrongly promoted to a suspect identifier
    results["HCONV-0018"].corrections.append("the otp was 482913")        # a leak
    rep = ev.evaluate(results, convs, golds)
    assert len(rep["decoys_extracted"]) == 1 and len(rep["leaked_secrets"]) == 1
    assert any(not ok for _, ok, _ in ev._targets(rep, "rules_only"))


def test_full_mode_with_saved_fixtures_scores_only_conversations_that_have_one(capsys):
    f = FakeLLMClient()
    ids = [i for i in ALL if f.has(i)]
    convs, golds = load(ids)
    rep = ev.evaluate({i: run_extraction(c, f) for i, c in convs.items()}, convs, golds)
    assert rep["evidence_failures"] == [] and rep["leaked_secrets"] == [] and rep["decoys_extracted"] == []
    # HCONV-0018's fixture wrongly says money was lost; Stage C leaves it undecided, which is not the gold `false`,
    # so the strict outcome score must show it.
    assert rep["outcome"]["strict_right"] < rep["outcome"]["cases"]


def test_cli_rules_only_runs_and_reports(capsys, tmp_path):
    code = ev.main(["--rules-only", "--json", str(tmp_path / "m.json")])
    out = capsys.readouterr().out
    assert code == 0 and "OVERALL" in out and "[PASS] identifier recall >= 95%" in out
    assert json.loads((tmp_path / "m.json").read_text(encoding="utf-8"))["overall"]["gold"] == 122


def test_cli_full_stops_at_the_switch_and_sends_nothing(capsys):
    code = ev.main(["--full"])                      # real Ollama client, config says enabled: false
    err = capsys.readouterr().err
    assert code == 2 and "switched off" in err and "Nothing was sent" in err


def test_near_miss_decoys_are_scored_from_the_gold_without_touching_the_rules():
    """A gold file may list look-alikes that are NOT identifiers; the evaluator counts any that get extracted."""
    convs, golds = load(["HCONV-0016"])
    res = run_extraction(convs["HCONV-0016"])
    upi = next(i for i in res.identifiers if i.type == "upi")
    golds["HCONV-0016"]["near_miss_decoys"] = [{"type": "upi", "raw": upi.raw, "message_index": upi.index, "why": "test"}]
    rep = ev.evaluate({"HCONV-0016": res}, convs, golds)
    assert rep["near_miss"]["total"] == 1 and len(rep["near_miss"]["extracted"]) == 1
    golds["HCONV-0016"]["near_miss_decoys"] = [{"type": "upi", "raw": "zzz999@nowhere", "message_index": upi.index, "why": "test"}]
    rep = ev.evaluate({"HCONV-0016": res}, convs, golds)
    assert rep["near_miss"] == {"total": 1, "extracted": []}


def test_holdout_flag_refuses_to_score_an_empty_set(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ev, "HOLDOUT_DIR", tmp_path)
    assert ev.main(["--rules-only", "--holdout"]) == 2
    assert "No gold files" in capsys.readouterr().err
