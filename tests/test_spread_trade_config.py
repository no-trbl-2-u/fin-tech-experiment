"""Spec 43, chunk 43.2 (A2): the options pot's config file and loader; the other pots' configs are unchanged."""
import ast
import sys
from datetime import time
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.cryptotrade import config as cc  # noqa: E402
from engine.daytrade import config as dc  # noqa: E402
from engine.spreadtrade import config as sc  # noqa: E402

STOCK = {"prefix": "dt-", "broker": "alpaca_paper_dt", "ledger_branch": "daytrade-ledger"}
CRYPTO = {"prefix": "cdt-", "broker": "alpaca_paper_cdt", "ledger_branch": "crypto-ledger"}


def _write(tmp_path, **over):
    d = yaml.safe_load((ROOT / "config" / "options_spread.yaml").read_text())
    for k, v in over.items():
        if v is KeyError:
            d.pop(k)
        else:
            d[k] = v
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(d))
    return p


def test_the_file_holds_the_contract_values():
    c = sc.load()
    assert (c.pot_usd, c.spread_max_loss_pct, c.spread_open_risk_pct, c.daily_loss_stop_pct) == (2000.0, 5.0, 75.0, 10.0)
    assert (c.session_open, c.guard_from, c.session_close) == (time(10), time(15, 15), time(15, 30))
    assert (c.expiry_min_days, c.expiry_max_days, c.etfs) == (14, 42, ("SPY", "QQQ", "IWM"))
    assert (c.min_stock_dollar_volume, c.min_stock_price, c.min_open_interest) == (500000000.0, 20.0, 500)
    assert (c.max_leg_width_frac, c.max_leg_width_usd, c.max_quote_age_s, c.max_price_move_frac) == (0.10, 0.10, 60.0, 0.10)
    assert (c.prefix, c.broker, c.ledger_branch) == ("osp-", "alpaca_paper_osp", "spread-ledger")
    assert set(yaml.safe_load((ROOT / "config" / "options_spread.yaml").read_text())) == set(sc.KEYS)


def test_the_helpers():
    c = sc.load()
    assert c.max_loss_usd(2000) == 100.0 and c.open_risk_usd(2000) == 1500.0
    assert c.in_session(time(10)) and not c.in_session(time(15, 30)) and not c.in_session(time(9, 59))


def test_the_three_pots_differ():
    c = sc.load()
    for other in (STOCK, CRYPTO):
        assert (c.prefix, c.broker, c.ledger_branch) != (other["prefix"], other["broker"], other["ledger_branch"])
        assert c.prefix != other["prefix"] and c.broker != other["broker"] and c.ledger_branch != other["ledger_branch"]


@pytest.mark.parametrize("key", sc.KEYS)
def test_a_missing_key_is_refused(tmp_path, key):
    with pytest.raises(sc.SpreadConfigError, match="missing"):
        sc.load(_write(tmp_path, **{key: KeyError}))


def test_an_unknown_key_is_refused(tmp_path):
    with pytest.raises(sc.SpreadConfigError, match="unknown"):
        sc.load(_write(tmp_path, surprise=1))


def test_a_missing_or_broken_file_is_refused(tmp_path):
    with pytest.raises(sc.SpreadConfigError):
        sc.load(tmp_path / "nope.yaml")
    p = tmp_path / "list.yaml"
    p.write_text("- 1\n")
    with pytest.raises(sc.SpreadConfigError, match="mapping"):
        sc.load(p)


@pytest.mark.parametrize("over", [
    {"session_open": "15:15"}, {"session_open": "16:00"}, {"guard_from": "15:30"}, {"guard_from": "09:00"},
    {"session_close": "15:15"}, {"session_open": "10:00:00"}, {"session_close": 1530}, {"guard_from": "25:00"},
])
def test_times_must_parse_and_be_in_order(tmp_path, over):
    with pytest.raises(sc.SpreadConfigError):
        sc.load(_write(tmp_path, **over))


@pytest.mark.parametrize("over", [
    {"spread_max_loss_pct": 0}, {"spread_max_loss_pct": -1}, {"spread_max_loss_pct": 101},
    {"spread_open_risk_pct": 0}, {"spread_open_risk_pct": 100.5}, {"daily_loss_stop_pct": 0}, {"daily_loss_stop_pct": 150},
    {"spread_max_loss_pct": 80}, {"spread_max_loss_pct": True}, {"daily_loss_stop_pct": "10"},
    {"max_leg_width_frac": 0}, {"max_leg_width_frac": 1.5}, {"max_price_move_frac": 0}, {"max_price_move_frac": 2},
])
def test_percentages_and_fractions_must_be_in_range(tmp_path, over):
    with pytest.raises(sc.SpreadConfigError):
        sc.load(_write(tmp_path, **over))


@pytest.mark.parametrize("over", [
    {"pot_usd": 0}, {"pot_usd": -5}, {"pot_usd": "2000"}, {"pot_usd": float("nan")}, {"pot_usd": True},
    {"min_stock_dollar_volume": 0}, {"min_stock_price": -1}, {"max_leg_width_usd": 0}, {"max_quote_age_s": 0},
    {"min_open_interest": 0}, {"min_open_interest": 1.5}, {"expiry_min_days": 0}, {"expiry_max_days": 14},
    {"expiry_min_days": 50}, {"expiry_max_days": 10.5},
])
def test_numbers_must_be_positive_and_expiry_in_order(tmp_path, over):
    with pytest.raises(sc.SpreadConfigError):
        sc.load(_write(tmp_path, **over))


@pytest.mark.parametrize("etfs", [[], "SPY", ["spy"], ["SPY", 5], ["SPY QQQ"], None, ["TOOLONGTICKER"]])
def test_etfs_must_be_a_non_empty_upper_case_list(tmp_path, etfs):
    with pytest.raises(sc.SpreadConfigError):
        sc.load(_write(tmp_path, etfs=etfs))


@pytest.mark.parametrize("over", [
    {"prefix": "osp"}, {"prefix": ""}, {"prefix": STOCK["prefix"]}, {"prefix": CRYPTO["prefix"]},
    {"broker": STOCK["broker"]}, {"broker": CRYPTO["broker"]}, {"broker": ""},
    {"ledger_branch": STOCK["ledger_branch"]}, {"ledger_branch": CRYPTO["ledger_branch"]}, {"ledger_branch": 5},
])
def test_prefix_broker_and_branch_must_be_this_pots_own(tmp_path, over):
    with pytest.raises(sc.SpreadConfigError):
        sc.load(_write(tmp_path, **over))


def test_the_other_pots_configs_still_load_with_their_values():
    s, c = dc.load(), cc.load()
    assert (s.broker, s.client_order_id_prefix, s.ledger_branch) == (STOCK["broker"], STOCK["prefix"], STOCK["ledger_branch"])
    assert (c.broker, c.client_order_id_prefix, c.ledger_branch) == (CRYPTO["broker"], CRYPTO["prefix"], CRYPTO["ledger_branch"])
    assert c.pot_usd == 2000.0 and c.risk_per_trade_pct == 0.5
    lim = yaml.safe_load((ROOT / "config" / "limits.yaml").read_text())
    assert lim["daily_loss_stop_pct"] == 3


def test_the_loader_writes_nothing_and_imports_no_other_pot():
    src = (ROOT / "engine" / "spreadtrade" / "config.py").read_text()
    tree = ast.parse(src)
    mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    mods |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not [m for m in mods if m and (m.startswith("engine.") or m == "engine")]
    for banned in ("write_text", "write_bytes", ".write(", "open(", "unlink", "rename", "mkdir"):
        assert banned not in src, banned


def test_loading_leaves_the_config_files_untouched():
    names = ("limits.yaml", "daytrade.yaml", "crypto_daytrade.yaml", "options_spread.yaml")
    before = {n: (ROOT / "config" / n).read_bytes() for n in names}
    sc.load(), dc.load(), cc.load()
    assert before == {n: (ROOT / "config" / n).read_bytes() for n in names}
