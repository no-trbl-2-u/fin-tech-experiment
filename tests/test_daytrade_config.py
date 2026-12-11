"""Spec 35, chunk 35.1 (A1): config/daytrade.yaml and its validator (ADR-0048, ADR-0049, round 9)."""
import copy
from datetime import time
from pathlib import Path

import pytest
import yaml

from engine import governor
from engine.daytrade import config as dt

ROOT = Path(__file__).resolve().parent.parent
YAML = ROOT / "config" / "daytrade.yaml"
LIMITS = ROOT / "config" / "limits.yaml"


def raw():
    return yaml.safe_load(YAML.read_text(encoding="utf-8"))


def write(tmp_path, data):
    p = tmp_path / "daytrade.yaml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    return p


def test_shipped_file_holds_the_owners_numbers():
    c = dt.load(YAML, LIMITS)
    assert c.pot_usd == 2000
    assert c.risk_per_trade_pct == 0.5
    assert c.max_trades_per_day is None  # ADR-0052: no cap
    assert c.max_position_usd == 1000  # ADR-0053: half the pot
    assert c.long_only is True and c.whole_shares is True
    assert c.entry_open == time(9, 35)
    assert c.broker == "alpaca_paper_dt"
    assert c.client_order_id_prefix == "dt-"
    assert c.ledger_branch == "daytrade-ledger"
    assert c.feed == "iex"
    assert c.risk_usd == 10


def test_drawdown_numbers_come_from_limits_yaml_not_the_new_file():
    assert not {"daily_loss_stop_pct", "derisk_drawdown_pct", "halt_drawdown_pct"} & set(raw())
    c = dt.load(YAML, LIMITS)
    lim = governor.load_limits(LIMITS)
    dd = governor.drawdown_limits(lim)
    assert c.daily_loss_stop_pct == lim["daily_loss_stop_pct"]
    assert c.derisk_drawdown_pct == dd["derisk_drawdown_pct"]
    assert c.halt_drawdown_pct == dd["halt_drawdown_pct"]
    assert c.drawdown == dd


def test_a_changed_limits_file_flows_through(tmp_path):
    lim = yaml.safe_load(LIMITS.read_text(encoding="utf-8"))
    lim["daily_loss_stop_pct"] = 2
    p = tmp_path / "limits.yaml"
    p.write_text(yaml.safe_dump(lim), encoding="utf-8")
    assert dt.load(YAML, p).daily_loss_stop_pct == 2


@pytest.mark.parametrize("key", sorted(raw()))
def test_missing_key_is_refused(tmp_path, key):
    d = raw()
    del d[key]
    with pytest.raises(dt.DayTradeConfigError, match="missing"):
        dt.load(write(tmp_path, d), LIMITS)


def test_unknown_key_is_refused(tmp_path):
    d = raw()
    d["max_trades_a_week"] = 5
    with pytest.raises(dt.DayTradeConfigError, match="unknown"):
        dt.load(write(tmp_path, d), LIMITS)


def test_drawdown_key_retyped_here_is_refused(tmp_path):
    d = raw()
    d["halt_drawdown_pct"] = 22
    with pytest.raises(dt.DayTradeConfigError, match="unknown"):
        dt.load(write(tmp_path, d), LIMITS)


def test_risk_above_the_charter_is_refused_and_equal_is_allowed(tmp_path):
    d = raw()
    d["risk_per_trade_pct"] = 0.51
    with pytest.raises(dt.DayTradeConfigError, match="risk_per_trade_pct"):
        dt.load(write(tmp_path, d), LIMITS)
    d["risk_per_trade_pct"] = 0.5
    dt.load(write(tmp_path, d), LIMITS)
    d["risk_per_trade_pct"] = 0.25
    assert dt.load(write(tmp_path, d), LIMITS).risk_usd == 5


@pytest.mark.parametrize("key,bad", [
    ("pot_usd", 0), ("pot_usd", -1), ("pot_usd", True), ("pot_usd", "2000"), ("pot_usd", float("nan")),
    ("risk_per_trade_pct", 0), ("risk_per_trade_pct", None),
    ("max_trades_per_day", 0), ("max_trades_per_day", 2.5), ("max_trades_per_day", True),
    ("max_position_usd", 0), ("max_position_usd", 2001),
    ("long_only", False), ("whole_shares", False), ("long_only", "yes"),
    ("entry_open", "9:35pm"), ("entry_open", 935), ("entry_open", "16:30"),
    ("flat_by", "25:00"), ("flat_by", "16:10"),
    ("flat_by_early_close_minutes_before_close", 0),
    ("entry_stops_minutes_before_flat", 0), ("entry_stops_minutes_before_flat", 600),
    ("broker", "alpaca_paper"), ("client_order_id_prefix", "x-"), ("ledger_branch", "paper-ledger"),
    ("feed", "sip"),
])
def test_bad_values_are_refused(tmp_path, key, bad):
    d = raw()
    d[key] = bad
    with pytest.raises(dt.DayTradeConfigError):
        dt.load(write(tmp_path, d), LIMITS)


def test_a_position_cap_over_the_pot_is_refused(tmp_path):
    d = raw()
    d["max_position_usd"] = d["pot_usd"] + 1
    with pytest.raises(dt.DayTradeConfigError, match="max_position_usd"):
        dt.load(write(tmp_path, d), LIMITS)


def test_the_window_on_a_normal_and_an_early_close_day():
    c = dt.load(YAML, LIMITS)
    assert c.flat_by_for(time(16, 0)) == time(15, 50)
    assert c.entry_window(time(16, 0)) == (time(9, 35), time(15, 20))
    assert c.flat_by_for(time(13, 0)) == time(12, 50)
    assert c.entry_window(time(13, 0)) == (time(9, 35), time(12, 20))
    with pytest.raises(dt.DayTradeConfigError):
        c.flat_by_for(time(14, 0))


def test_the_shipped_file_comments_every_number():
    lines = YAML.read_text(encoding="utf-8").splitlines()
    for key in raw():
        line = next(x for x in lines if x.startswith(key + ":"))
        assert "#" in line, f"{key} has no source comment"


def test_load_never_mutates_or_shares_state(tmp_path):
    d = raw()
    before = copy.deepcopy(d)
    dt.load(write(tmp_path, d), LIMITS)
    assert d == before


@pytest.mark.parametrize("content", ["", "- 1\n- 2\n", "pot_usd: [", "null"])
def test_a_file_that_is_not_a_mapping_is_refused(tmp_path, content):
    p = tmp_path / "x.yaml"
    p.write_text(content, encoding="utf-8")
    with pytest.raises(dt.DayTradeConfigError):
        dt.load(p, LIMITS)


def test_a_missing_file_is_refused(tmp_path):
    with pytest.raises(dt.DayTradeConfigError):
        dt.load(tmp_path / "nope.yaml", LIMITS)


def test_a_bad_limits_file_is_refused(tmp_path):
    p = tmp_path / "limits.yaml"
    p.write_text("mode: paper\n", encoding="utf-8")
    with pytest.raises(dt.DayTradeConfigError):
        dt.load(YAML, p)


def test_cap_may_be_null_or_a_positive_integer(tmp_path):
    d = raw()
    d["max_trades_per_day"] = None
    assert dt.load(write(tmp_path, d), LIMITS).max_trades_per_day is None
    d["max_trades_per_day"] = 5
    assert dt.load(write(tmp_path, d), LIMITS).max_trades_per_day == 5
