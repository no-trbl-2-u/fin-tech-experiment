"""Spec 29, chunk 29.6 (A10, D119, D121): intraday costs at 1x or 2x, sizing from the stop, the governor.

All prices are made up. config/limits.yaml is read through the governor's loader and never written.
"""
import hashlib
import inspect
import os
from decimal import Decimal

import pytest
import yaml

from engine import trials
from engine.governor import load_limits
from engine.intraday import sim
from engine.intraday.sim import SimError

ROOT = os.path.join(os.path.dirname(__file__), "..")
LIMITS_PATH = os.path.join(ROOT, "config", "limits.yaml")
COSTS_PATH = os.path.join(ROOT, "config", "costs.yaml")
INTRADAY_PATH = os.path.join(ROOT, "config", "intraday_costs.yaml")
LIMITS = load_limits(LIMITS_PATH)


def costs(mult=1):
    return sim.load_costs(COSTS_PATH, INTRADAY_PATH, mult)


def settings(risk=0.5, mult=1, account=2000):
    return sim.run_settings(account, risk, mult)


def plan(entry, stop, risk=0.5, mult=1, cash=2000.0, equity=2000.0, orders_today=0, limits=LIMITS, symbol="XYZ",
         extra=None):
    return sim.plan_order(symbol, entry, stop, settings(risk, mult), costs(mult), equity, cash, orders_today,
                          extra or {}, limits)


# --- costs: the larger of the two files, at 1x or 2x ---------------------------------------------------------

def test_intraday_file_marks_every_number_an_assumption():
    text = open(INTRADAY_PATH, encoding="utf-8").read()
    data = yaml.safe_load(text)
    assert set(data) == {"half_spread_bps", "slippage_bps", "commission_usd"}
    lines = [ln for ln in text.splitlines() if ln.split(":")[0] in data]
    assert len(lines) == 3 and all("ASSUMPTION" in ln for ln in lines)


def test_costs_take_the_larger_of_the_two_files_per_key():
    c = costs(1)
    base = yaml.safe_load(open(COSTS_PATH))
    own = yaml.safe_load(open(INTRADAY_PATH))
    assert c.half_spread_bps == Decimal(repr(max(base["half_spread_bps"], own["half_spread_bps"])))
    assert c.slippage_bps == Decimal(repr(max(base["slippage_bps"], own["slippage_bps"])))
    assert c.half_spread_bps == 10 and c.slippage_bps == 5       # the intraday file wins on a SPY-measured base


def test_costs_larger_of_when_the_base_is_bigger(tmp_path):
    big = tmp_path / "big.yaml"
    big.write_text("half_spread_bps: 30\nslippage_bps: 1\ncommission_usd: 0\nshort_term_tax_rate: 0.24\n")
    c = sim.load_costs(str(big), INTRADAY_PATH, 1)
    assert c.half_spread_bps == 30 and c.slippage_bps == 5


def test_fill_at_2x_pays_twice_the_spread():
    p1 = sim.fill_price("buy", 20.0, costs(1))
    p2 = sim.fill_price("buy", 20.0, costs(2))
    assert p1 == Decimal("20.03")                               # 20 x (1 + 15 bps)
    assert p2 - Decimal(20) == 2 * (p1 - Decimal(20))           # exactly twice
    s1, s2 = sim.fill_price("sell", 20.0, costs(1)), sim.fill_price("sell", 20.0, costs(2))
    assert s1 == Decimal("19.97") and Decimal(20) - s2 == 2 * (Decimal(20) - s1)


@pytest.mark.parametrize("bad", [0, 3, 1.5, True, None, "1"])
def test_multiplier_must_be_one_or_two(bad):
    with pytest.raises(SimError):
        sim.load_costs(COSTS_PATH, INTRADAY_PATH, bad)


def test_missing_intraday_file_refuses(tmp_path):
    with pytest.raises(SimError):
        sim.load_costs(COSTS_PATH, str(tmp_path / "nope.yaml"), 1)


def test_fill_commission_is_flat_per_fill(tmp_path):
    own = tmp_path / "own.yaml"
    own.write_text("half_spread_bps: 10\nslippage_bps: 5\ncommission_usd: 1.5\n")
    c = sim.load_costs(COSTS_PATH, str(own), 2)
    assert c.commission_usd == Decimal("3.0")


# --- sizing: whole shares, stop distance, cap, cash ----------------------------------------------------------

@pytest.mark.parametrize("risk", [0.5, 0.25])
def test_stop_19_80_gives_25_shares_at_both_settings(risk):
    assert plan(20.00, 19.80, risk).shares == 25                # the $500 cap sets it


def test_stop_19_50_gives_20_at_half_a_percent_and_10_at_a_quarter():
    assert plan(20.00, 19.50, 0.5).shares == 20
    assert plan(20.00, 19.50, 0.25).shares == 10


def test_price_of_600_buys_zero_and_is_counted():
    r = plan(600.00, 590.00)
    assert r.shares == 0 and r.order is None and r.skip == sim.ZERO_SHARES


def test_shares_are_cut_to_cash():
    r = plan(20.00, 19.50, 0.5, cash=150.0)                     # 20 by risk, 7 by cash
    assert r.shares == 7


def test_cash_cut_counts_the_buy_cost():
    # 20 shares at 20.00 cost 20.03 each with 1x costs: 400.6; cash of 400.2 buys 19
    r = plan(20.00, 19.50, 0.5, cash=400.2)
    assert r.shares == 19
    assert plan(20.00, 19.50, 0.5, cash=400.6).shares == 20


def test_whole_shares_floor_not_round():
    # $10 over $0.90 a share is 11.1
    assert plan(30.00, 29.10, 0.5).shares == 11               # 11.1 by risk, 16 by the cap


def test_decimal_boundary_does_not_flip():
    # risk $10 over $0.20 is exactly 50 shares; float 10 / 0.2000000000000007 would give 49
    assert sim.size_shares(10.0, 9.8, 2000, 0.5, 2000.0, 25) == 50


def test_size_is_zero_when_the_stop_is_not_below_the_entry():
    assert sim.size_shares(20.0, 20.0, 2000, 0.5, 2000.0, 25) == 0
    assert sim.size_shares(20.0, 21.0, 2000, 0.5, 2000.0, 25) == 0


# --- the governor ----------------------------------------------------------------------------------------------

def test_order_carries_its_stop_and_passes_the_governor():
    r = plan(20.00, 19.50, 0.5)
    assert r.skip is None and r.decision.allowed
    assert r.order == {"symbol": "XYZ", "asset_class": "us_equity", "side": "buy", "qty": 20,
                       "est_price": 20.0, "order_type": "market", "stop_price": 19.5}


def test_order_over_the_risk_limit_is_refused_and_counted():
    tight = dict(LIMITS, risk_per_trade_pct=0.25)              # a copy: the file is not touched
    r = plan(20.00, 19.50, 0.5, limits=tight)                   # 20 shares risk $10, the limit is $5
    assert r.order is not None and r.skip == sim.GOVERNOR_REFUSED
    assert not r.decision.allowed and any("risk_per_trade_pct" in x for x in r.decision.reasons)


def test_governor_refusal_is_counted_never_retried():
    done = dict(LIMITS, max_orders_per_day=1)
    r = plan(20.00, 19.50, 0.5, orders_today=1, limits=done)
    assert r.skip == sim.GOVERNOR_REFUSED and r.shares == 20    # one answer, no smaller second try


def test_latch_fields_reach_the_governor():
    r = plan(20.00, 19.50, extra={"today_loss_usd": 60.0})      # 3% of $2,000 is $60: the daily stop
    assert r.skip == sim.GOVERNOR_REFUSED and any("daily loss stop" in x for x in r.decision.reasons)


def test_blocked_symbol_is_refused():
    blocked = dict(LIMITS, blocked_symbols=["ZZZT"])             # ADR-0061: the real file blocks nothing; ZZZT is made up
    assert plan(20.00, 19.50, symbol="ZZZT", limits=blocked).skip == sim.GOVERNOR_REFUSED
    assert plan(20.00, 19.50, symbol="ANT").skip is None         # ANT is an ordinary stock now


def test_tally_counts_the_order_skips():
    rs = [plan(600.0, 590.0), plan(20.0, 19.5), plan(600.0, 590.0), plan(20.0, 19.5, orders_today=50)]
    assert sim.tally_orders(rs) == {"orders": 1, sim.ZERO_SHARES: 2, sim.GOVERNOR_REFUSED: 1}


def test_limits_file_is_read_and_never_written():
    before = hashlib.sha256(open(LIMITS_PATH, "rb").read()).hexdigest()
    plan(20.0, 19.5)
    plan(600.0, 590.0)
    assert hashlib.sha256(open(LIMITS_PATH, "rb").read()).hexdigest() == before
    assert "limits.yaml" not in inspect.getsource(sim).replace("config/limits.yaml", "")   # read via the caller


# --- the run's settings: no defaults ---------------------------------------------------------------------------

def test_account_and_risk_have_no_default_in_code():
    for fn in (sim.run_settings, sim.plan_order, sim.size_shares):
        assert all(p.default is inspect.Parameter.empty for p in inspect.signature(fn).parameters.values()), fn
    with pytest.raises(TypeError):
        sim.run_settings(2000)
    with pytest.raises(TypeError):
        sim.run_settings(risk_pct=0.5, cost_multiplier=1)


@pytest.mark.parametrize("account,risk,mult", [(None, 0.5, 1), (2000, None, 1), (0, 0.5, 1), (-5, 0.5, 1),
                                               (2000, 1.0, 1), (2000, 0.3, 1), (2000, True, 1), (2000, 0.5, 3),
                                               (float("nan"), 0.5, 1)])
def test_run_refuses_to_start_without_valid_settings(account, risk, mult):
    with pytest.raises(SimError):
        sim.run_settings(account, risk, mult)


def test_risk_dial_takes_exactly_two_settings():
    assert sim.RISK_SETTINGS == (Decimal("0.5"), Decimal("0.25"))
    assert settings(0.5).risk_pct == Decimal("0.5") and settings(0.25).risk_pct == Decimal("0.25")
    assert settings("0.25").risk_pct == Decimal("0.25")


# --- a 0.25% result is not an attempt ---------------------------------------------------------------------------

def test_quarter_percent_result_is_not_an_attempt_and_has_no_attempt_line_fields():
    r = settings(0.25, 2).result_header()
    assert r["attempt"] is False
    assert not set(r) & set(trials.FIELDS)
    assert r["risk_pct"] == 0.25 and r["cost_multiplier"] == 2


def test_half_percent_result_is_an_attempt():
    assert settings(0.5, 1).result_header()["attempt"] is True


def test_no_day_trade_cap_is_built():
    assert not [n for n in dir(sim) if "day_trade" in n.lower() or "pdt" in n.lower()]
    # many opening orders on one day are all sized; only the governor's own 50-a-day limit applies
    assert all(plan(20.0, 19.5, orders_today=n).skip is None for n in range(0, 49, 6))
