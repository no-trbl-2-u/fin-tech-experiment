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
    {**BASE, "symbol": "BTC/USD"}, {**BASE, "symbol": "qqq"}, {**BASE, "strategy": "yolo"},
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
    rec = list(t.Ledger(tmp_path / "p" / "ledger.jsonl"))[0]["payload"]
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
