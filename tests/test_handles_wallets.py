"""Handle stop list (config/handle_stoplist.txt) and the Ethereum-style wallet convention."""
import pytest

from extraction import rules
from extraction.rules import extract_message, handle_stoplist
from scripts import eval_extraction as ev

ETH_MIXED = "0x9fA3c1D27b8E40aB5c6d7E8f9012aB34cD56eF78"


def handles(text):
    m = {"message_id": "H-M001", "index": 1, "role": "suspect", "text": text}
    return [h.raw for h in extract_message(m)[0] if h.type == "handle"]


def wallets(text):
    m = {"message_id": "H-M001", "index": 1, "role": "suspect", "text": text}
    return [h for h in extract_message(m)[0] if h.type == "crypto_wallet"]


# ---- handles ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("word", sorted(handle_stoplist()))
def test_every_word_in_the_stop_list_is_not_a_handle(word):
    assert handles(f"contact @{word} now") == []
    assert handles(f"contact @{word.upper()}.") == []


def test_the_stop_list_is_read_from_the_config_file_not_the_code():
    assert {"admin", "support", "help", "team", "user", "everyone"} <= handle_stoplist()


@pytest.mark.parametrize("text,expected", [
    ("telegram @syn_apex_work94 sir", ["@syn_apex_work94"]), ("@syn_support_desk will help", ["@syn_support_desk"]),
    ("ping @admin_syn_01", ["@admin_syn_01"]), ("@helpdesk_syn", ["@helpdesk_syn"]), ("@syn_team", ["@syn_team"]),
    ("write to @administrator2026", ["@administrator2026"]),
    ("@admin and @syn_cash_loan", ["@syn_cash_loan"]),
])
def test_a_real_handle_that_only_contains_a_stop_word_is_kept(text, expected):
    assert handles(text) == expected


def test_a_custom_stop_list_file_changes_the_result(tmp_path, monkeypatch):
    f = tmp_path / "stop.txt"
    f.write_text("# comment\nfoobar\n@Zed\n", encoding="utf-8")
    monkeypatch.setattr(rules, "_HANDLE_STOPLIST_FILE", f)
    handle_stoplist.cache_clear()
    try:
        assert handles("@foobar and @zed and @admin") == ["@admin"]
    finally:
        monkeypatch.undo()
        handle_stoplist.cache_clear()
    assert handles("@admin") == []


# ---- wallets ---------------------------------------------------------------------------------------------------------
def test_a_mixed_case_ethereum_style_address_keeps_raw_and_normalizes_to_lower_case():
    (h,) = wallets(f"send to {ETH_MIXED} now")
    assert h.raw == ETH_MIXED
    assert h.normalized == ETH_MIXED.lower()


def test_the_scorer_matches_wallets_on_the_normalized_value():
    assert ev._key("crypto_wallet", ETH_MIXED) == ev._key("crypto_wallet", ETH_MIXED.lower())
    assert ev._key("crypto_wallet", ETH_MIXED) != ev._key("crypto_wallet", "0x" + "1" * 40)


def test_case_matters_for_base58_wallets_so_the_scorer_keeps_them_apart():
    tron = "TQ8m7F2pNorthStarDemoWallet19"
    assert ev._key("crypto_wallet", tron) != ev._key("crypto_wallet", tron.lower())


def test_only_wallets_are_folded_other_types_are_compared_as_written():
    assert ev._key("upi", "A@ybl") != ev._key("upi", "a@ybl")
