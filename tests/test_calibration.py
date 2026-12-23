"""The calibration script and the embedder interface (no model is ever called)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import calibrate_scam_pattern as cal  # noqa: E402
from correlation.embedder import FakeEmbedder, OllamaEmbedder, cosine  # noqa: E402
from correlation.engine import load_correlation_config  # noqa: E402
from extraction.llm import LLMDisabledError, LLMSettings  # noqa: E402


def test_default_config_has_the_rule_off_and_no_threshold():
    cfg = load_correlation_config()
    assert cfg["enabled"] is False and cfg["threshold"] is None and cfg["require_same_fraud_type"] is True


def test_threshold_is_the_lowest_score_that_reaches_the_precision():
    pos = [0.80 + i * 0.005 for i in range(20)]           # 0.80 .. 0.895
    neg = [0.50 + i * 0.01 for i in range(20)]            # 0.50 .. 0.69
    r = cal.choose_threshold(pos + neg, [True] * 20 + [False] * 20, min_precision=1.0)
    assert r["ok"] and r["threshold"] == 0.8 and r["precision"] == 1.0 and r["recall"] == 1.0
    # at 0.95 the lowest score that still reaches the target may include one wrong pair (20 of 21 = 0.952)
    r95 = cal.choose_threshold(pos + neg, [True] * 20 + [False] * 20, min_precision=0.95)
    assert r95["ok"] and r95["precision"] >= 0.95 and r95["threshold"] <= r["threshold"]


def test_overlapping_scores_push_the_threshold_up_and_cost_recall():
    pos = [0.60 + i * 0.015 for i in range(20)]           # 0.60 .. 0.885
    neg = [0.50 + i * 0.01 for i in range(19)] + [0.70]   # one negative at 0.70
    r = cal.choose_threshold(pos + neg, [True] * 20 + [False] * 20, min_precision=1.0)
    assert r["ok"] and r["threshold"] > 0.70 and r["recall"] < 1.0


def test_no_threshold_when_the_scores_do_not_separate():
    scores = [0.5] * 40
    r = cal.choose_threshold(scores, [True] * 20 + [False] * 20)
    assert not r["ok"] and r["threshold"] is None and "precision" in r["reason"]


@pytest.mark.parametrize("n_pos,n_neg", [(19, 20), (20, 19), (1, 4), (0, 30)])
def test_too_few_pairs_is_refused(n_pos, n_neg):
    r = cal.choose_threshold([0.9] * n_pos + [0.1] * n_neg, [True] * n_pos + [False] * n_neg)
    assert not r["ok"] and "at least 20" in r["reason"]


def test_the_script_does_nothing_while_the_model_is_off(capsys):
    assert cal.main(["--embedder", "ollama"]) == 2
    assert "switched off" in capsys.readouterr().out


def test_the_fake_embedder_never_writes_a_threshold(tmp_path, monkeypatch, capsys):
    cfg = tmp_path / "correlation.yaml"
    cfg.write_text("scam_pattern:\n  enabled: false\n  threshold: null\n  calibrated_on: null\n", encoding="utf-8")
    monkeypatch.setattr(cal, "CONFIG", cfg)
    # 20 + 20 pairs built from the one pair of conversations: enough pairs, but the fake embedder must still not write
    pairs = [{"a": "HCONV-0026", "b": "HCONV-0027", "same_script": True}] * 20 + [{"a": "HCONV-0026", "b": "HCONV-0029", "same_script": False}] * 20
    pf = tmp_path / "pairs.json"
    pf.write_text(json.dumps({"pairs": pairs}), encoding="utf-8")
    code = cal.main(["--pairs", str(pf), "--embedder", "fake", "--write-config", "--min-precision", "0.5"])
    assert code == 1 and "threshold: null" in cfg.read_text(encoding="utf-8")
    assert "fake embedder" in capsys.readouterr().out.lower()


def test_write_config_sets_the_threshold_but_never_turns_the_rule_on(tmp_path):
    cfg = tmp_path / "correlation.yaml"
    cfg.write_text((ROOT / "config" / "correlation.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    cal.write_config({"threshold": 0.8123, "n_pos": 25, "n_neg": 30, "precision": 0.97, "recall": 0.6}, "pairs.json", "bge-m3", path=cfg)
    text = cfg.read_text(encoding="utf-8")
    assert "threshold: 0.8123" in text and "enabled: false" in text and "bge-m3" in text and "25 same-script / 30 different-script" in text
    assert load_correlation_config(cfg)["threshold"] == 0.8123 and load_correlation_config(cfg)["enabled"] is False


def test_the_starter_pairs_file_is_too_small_to_calibrate():
    pairs = json.loads((ROOT / "data" / "eval" / "pattern_pairs.json").read_text(encoding="utf-8"))["pairs"]
    assert sum(p["same_script"] for p in pairs) < 20          # nobody should mistake it for a calibration set
    for p in pairs:
        assert (ROOT / "data" / "synthetic" / "conversations" / f"{p['a']}.json").exists()
        assert (ROOT / "data" / "synthetic" / "conversations" / f"{p['b']}.json").exists()


# ---- the embedder interface ------------------------------------------------------------------------------------------------
def test_ollama_embedder_refuses_while_disabled_and_makes_no_request(monkeypatch):
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network used")))
    with pytest.raises(LLMDisabledError):
        OllamaEmbedder(LLMSettings(enabled=False)).embed(["x"])
    assert OllamaEmbedder(LLMSettings(enabled=False)).model == "bge-m3"


def test_fake_embedder_is_deterministic_normalised_and_script_sensitive():
    f = FakeEmbedder()
    a, b = f.embed(["earn 5000 a day rating hotels", "earn 5000 a day rating hotels"])
    assert a == b and abs(cosine(a, a) - 1.0) < 1e-9
    c = f.embed(["your parcel is held at customs, pay clearance fee"])[0]
    assert cosine(a, c) < 0.6
