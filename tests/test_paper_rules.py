import datetime as dt
import os
import sys

import pytest
import yaml

from engine import paper_rules as pr
from engine.strategies import TSMOM, BuyAndHold, TrendSMAWeekly, VolTarget

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

BASE = {"symbol": "QQQ", "strategy": "buyhold", "set_on": dt.date(2026, 12, 4), "reason": "x"}


def test_repo_rules_file_is_valid():
    r = pr.load(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "paper_rules.yaml"))
    assert isinstance(pr.build(r), (BuyAndHold, VolTarget))


def test_build_each_strategy():
    assert isinstance(pr.build(BASE), BuyAndHold)
    assert isinstance(pr.build({**BASE, "strategy": "trend_weekly", "weeks": 26}), TrendSMAWeekly)
    assert isinstance(pr.build({**BASE, "strategy": "tsmom", "months": 12}), TSMOM)
    v = pr.build({**BASE, "vol_target": 0.15})
    assert isinstance(v, VolTarget) and v.symbol == "QQQ"
    assert pr.label({**BASE, "vol_target": 0.15}) == "QQQ hold + vol target 15%"


@pytest.mark.parametrize("bad", [
    {**BASE, "symbol": "BTC/usd"}, {**BASE, "symbol": "btc/USD"}, {**BASE, "symbol": "BTC/EUR"}, {**BASE, "symbol": "BTCUSD/USD"},
    {**BASE, "symbol": "/USD"}, {**BASE, "symbol": "BTC/USD/USD"}, {**BASE, "symbol": "qqq"}, {**BASE, "strategy": "yolo"},
    {**BASE, "weeks": 0}, {**BASE, "months": True}, {**BASE, "vol_target": 3}, {**BASE, "out": "IEF"},
    {k: v for k, v in BASE.items() if k != "reason"}, {**BASE, "set_on": "today"}, [1]])
def test_bad_rules_refused(bad):
    with pytest.raises(pr.RulesError):
        pr.check(bad)


def test_paper_run_uses_rules_file(tmp_path, capsys):
    import test_daily_paper_run as t
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(t.relaxed_limits()))
    (tmp_path / "exp").mkdir()
    (tmp_path / "exp" / "0001-x.md").write_text("- status: counts\n")
    rules = tmp_path / "rules.yaml"
    rules.write_text(yaml.safe_dump({**BASE, "symbol": "SPY", "strategy": "trend_weekly", "weeks": 4}))
    assert t.go(tmp_path, "--rules", str(rules)) == 0
    out = capsys.readouterr().out
    assert "TrendSMAWeekly on SPY" in out
    rec = t.records(tmp_path)[0]["payload"]
    assert rec["rules"] == "SPY weekly 4"
    rules.write_text("symbol: SPY\n")
    assert t.go(tmp_path, "--rules", str(rules)) == 2


# ---- 15.1: a baseline is fixed in engine/baselines.py and is never a paper rule -----------------

@pytest.mark.parametrize("value", [True, False, "spy-trend", None])
def test_a_baseline_key_is_refused_in_a_rule_and_in_a_rules_file(tmp_path, value):
    with pytest.raises(pr.RulesError, match="baseline"):
        pr.check({**BASE, "baseline": value})
    f = tmp_path / "rules.yaml"
    f.write_text(yaml.safe_dump({**BASE, "symbol": "SPY", "strategy": "trend", "months": 10, "baseline": value}))
    with pytest.raises(pr.RulesError, match="baseline"):
        pr.load(f)
    assert "baseline" not in pr.KEYS


@pytest.mark.parametrize("text, key", [
    ("strategy: trend\nweeks: 26\n", "weeks"), ("strategy: trend_weekly\nmonths: 6\n", "months"),
    ("strategy: buyhold\nmonths: 10\n", "months"), ("strategy: trend\nmonth: 6\n", "month"),
    ("strategy: buyhold\nvol_target: 0.15\nmonths: 3\n", "months")])
def test_a6_ported_proof_cases_s4_opus_t4_and_s4_sonnet_t3_are_refused_by_load(tmp_path, text, key):
    p = tmp_path / "r.yaml"
    p.write_text("set_on: 2026-12-04\nreason: x\nsymbol: QQQ\n" + text)
    with pytest.raises(pr.RulesError, match=key):
        pr.load(p)


@pytest.mark.parametrize("strategy, key, value", [
    ("trend", "weeks", 26), ("trend_weekly", "months", 6), ("buyhold", "months", 10), ("buyhold", "weeks", 10),
    ("tsmom", "weeks", 26), ("trend", "regimes", ["up-calm"]), ("trend_weekly", "regimes", ["up-calm"]),
    ("tsmom", "regimes", ["up-calm"]), ("buyhold", "regimes", ["up-calm"])])
def test_a6_a_key_the_strategy_does_not_read_is_refused_naming_key_and_strategy(strategy, key, value):
    with pytest.raises(pr.RulesError) as e:
        pr.check({**BASE, "strategy": strategy, key: value})
    assert key in str(e.value) and strategy in str(e.value)


def test_a6_the_keys_a_strategy_reads_are_still_taken():
    for strategy, extra in (("trend", {"months": 6}), ("tsmom", {"months": 6}), ("trend_weekly", {"weeks": 26}),
                            ("regime", {"regimes": ["up-calm"]}), ("buyhold", {})):
        assert pr.check({**BASE, "strategy": strategy, **extra, "vol_target": 0.15})["strategy"] == strategy


# ---- 24.4: one strict reader (A9). Ported from the audit proofs s4-opus/t4_rules.py and s4-sonnet/t3.py ------

HEAD = "symbol: QQQ\nset_on: 2026-12-04\nreason: x\n"


def test_a_repeated_key_is_refused_naming_the_key_and_the_line(tmp_path):
    p = tmp_path / "r.yaml"
    p.write_text(HEAD + "strategy: trend\nmonths: 6\nstrategy: buyhold\n", encoding="utf-8")
    with pytest.raises(pr.RulesError, match=r"r\.yaml:6: strategy: key repeated"):
        pr.load(p)
    p.write_text(HEAD + "strategy: trend\nmonths: 6\nmonths: 7\n", encoding="utf-8")
    with pytest.raises(pr.RulesError, match="months"):
        pr.load(p)


def test_a_repeated_key_in_a_flow_mapping_or_a_list_entry_is_refused():
    with pytest.raises(pr.RulesError, match="months"):
        pr.parse("- {symbol: QQQ, strategy: trend, months: 6, months: 7}\n", "c.yaml")
    with pytest.raises(pr.RulesError, match="c.yaml:3: symbol"):
        pr.parse("- strategy: buyhold\n  symbol: QQQ\n  symbol: SPY\n", "c.yaml")


def test_the_same_key_in_two_entries_is_not_a_repeat():
    assert pr.parse("- {symbol: QQQ}\n- {symbol: SPY}\n") == [{"symbol": "QQQ"}, {"symbol": "SPY"}]


@pytest.mark.parametrize("text", ["months: 010", "months: 06", "months: +07", "vol_target: 00.5", "weeks: -010"])
def test_a_number_with_a_leading_zero_is_refused_naming_it(text):
    with pytest.raises(pr.RulesError, match=r"x\.yaml:1: .*leading zero"):
        pr.parse(text + "\n", "x.yaml")


def test_010_in_a_rules_file_is_refused_not_read_as_octal_8(tmp_path):
    p = tmp_path / "r.yaml"
    p.write_text(HEAD + "strategy: trend\nmonths: 010\n", encoding="utf-8")
    with pytest.raises(pr.RulesError, match="010"):
        pr.load(p)


@pytest.mark.parametrize("text", ["months: 10", "months: 0", "vol_target: 0.15", "vol_target: 0", "weeks: 26"])
def test_numbers_without_a_leading_zero_still_read(text):
    assert pr.parse(text + "\n")


def test_strings_that_start_with_a_zero_are_not_numbers():
    assert pr.parse("reason: '010'\nsymbol: QQQ\n") == {"reason": "010", "symbol": "QQQ"}


def test_a_merge_key_override_is_not_a_repeated_key():
    doc = pr.parse("a: &a {x: 1, m: 1}\ny: {<<: *a, m: 2}\n")
    assert doc["y"] == {"x": 1, "m": 2}
    with pytest.raises(pr.RulesError, match="m"):
        pr.parse("a: &a {x: 1}\ny: {<<: *a, m: 1, m: 2}\n")


@pytest.mark.parametrize("text", ["months: 0_1", "months: 0_10", "vol_target: 0_1.5"])
def test_a_leading_zero_hidden_by_an_underscore_is_refused(text):
    with pytest.raises(pr.RulesError, match="leading zero"):
        pr.parse(text + "\n", "x.yaml")


# ---- plan/20, chunk 20.5 (A7, A8): a crypto pair is a valid rule, and cannot reach the paper rules ----------------

PAIR = {**BASE, "symbol": "BTC/USD", "strategy": "trend_weekly", "weeks": 26}


def test_a7_check_accepts_an_equity_ticker_or_a_pair():
    assert pr.check(BASE)["symbol"] == "QQQ"
    assert pr.check(PAIR)["symbol"] == "BTC/USD"
    assert pr.check({**BASE, "symbol": "ETH/USD"})["symbol"] == "ETH/USD"


def test_a7_a_pair_gets_a_label_and_builds():
    assert pr.label(PAIR) == "BTC/USD weekly 26"
    assert isinstance(pr.build(PAIR), TrendSMAWeekly)
    assert pr.label({**BASE, "symbol": "BTC/USD"}) == "BTC/USD hold"


@pytest.mark.parametrize("strict", [True, False])
def test_a7_vol_target_is_refused_on_a_pair(strict):
    with pytest.raises(pr.RulesError, match="vol_target"):
        pr.check({**PAIR, "vol_target": 0.15}, strict=strict)


def test_a7_is_crypto_tells_a_pair_from_a_ticker():
    assert pr.is_crypto("BTC/USD") and not pr.is_crypto("QQQ")


def test_a8_the_loader_refuses_a_crypto_symbol_and_says_it_is_simulate_only(tmp_path):
    f = tmp_path / "paper_rules.yaml"
    f.write_text("symbol: BTC/USD\nstrategy: trend_weekly\nweeks: 26\nset_on: 2026-12-04\nreason: x\n")
    with pytest.raises(pr.RulesError, match="crypto is simulate only"):
        pr.load(f)
    assert pr.check(pr.read(f))["symbol"] == "BTC/USD"      # candidates, the log and the scorecard still read it


@pytest.mark.parametrize("sym", ["BTC/USDT", "BTC/USDC", "ETH/BTC", "btc/usd", "BTC-USD", "BTC/USD"])
def test_20_5_refuse_crypto_refuses_any_slash_and_any_non_ticker_shape(sym):
    with pytest.raises(pr.RulesError):
        pr.refuse_crypto(sym)


def test_20_5_refuse_crypto_takes_a_plain_ticker():
    pr.refuse_crypto("QQQ")
    pr.refuse_crypto("SPY")


@pytest.mark.parametrize("sym", ["ВТС", "СРУ"])   # Cyrillic look-alikes of BTC and SPY
def test_a_non_ascii_look_alike_ticker_is_not_a_ticker(sym):
    assert not pr.is_equity_ticker(sym)
    with pytest.raises(pr.RulesError):
        pr.refuse_crypto(sym)


# ---- 32.2 (table 32.2: paper_rules#57) -------------------------------------------------------------------------

def test_mu3_paper_rules_57_a_trend_rule_with_no_months_builds_and_labels_ten_months():
    rule = {"symbol": "SPY", "strategy": "trend"}                  # docs/specs/strategies.md: months 10 when not given
    assert pr.build(rule).months == 10
    assert pr.label(rule) == "SPY trend 10m"
    assert pr.build({**rule, "months": 3}).months == 3             # and a given months is read


@pytest.mark.parametrize("floor", [0.75, 0.99, 0, 0.0, -1, 100.5, True, float("nan"), "1"])
def test_25_32_a_min_order_usd_outside_one_to_one_hundred_is_refused(floor):
    with pytest.raises(pr.RulesError, match="min_order_usd"):
        pr.check({**BASE, "min_order_usd": floor})


@pytest.mark.parametrize("floor", [1, 1.0, 2.5, 100])
def test_25_32_a_min_order_usd_from_one_to_one_hundred_is_accepted(floor):
    assert pr.check({**BASE, "min_order_usd": floor})["min_order_usd"] == floor
