"""Spec 36, chunk 36.5 (A6, A7, D?cdt-costs, D?cdt-sizing): crypto costs at 1x, 2x and 4x, fractional sizing from the stop,
the governor with the coin exemption emptied in memory, and a pot whose daily loss stop resets at 00:00 UTC.

All prices are made up. config/costs.yaml and config/limits.yaml are read through their loaders and never written.
"""
import copy
import hashlib
import random
import subprocess
import sys
from datetime import date, time
from decimal import Decimal
from pathlib import Path

import pytest

from engine import governor
from engine.intraday import crypto_sim as cs
from engine.intraday import sim
from engine.intraday.sim import SimError

ROOT = Path(__file__).resolve().parent.parent
LIMITS_PATH = ROOT / "config" / "limits.yaml"
COSTS_PATH = ROOT / "config" / "costs.yaml"
LIMITS = governor.load_limits(LIMITS_PATH)
sys.path.insert(0, str(ROOT / "scripts"))


def costs(mult=1):
    return cs.load_costs(COSTS_PATH, mult)


def settings(risk=0.5, mult=1, account=2000):
    return cs.run_settings(account, risk, mult)


def plan(entry, stop, risk=0.5, mult=1, cash=2000.0, equity=2000.0, orders_today=0, limits=LIMITS, symbol="SOL/USD",
         extra=None, **kw):
    return cs.plan_order(symbol, entry, stop, settings(risk, mult), costs(mult), equity, cash, orders_today, extra or {},
                         limits, **kw)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---- costs ----

def test_1x_costs_are_the_files_crypto_section():
    c = costs(1)
    assert (c.fee_bps, c.half_spread_bps, c.slippage_bps, c.multiplier) == (25, 5, 5, 1)


def test_2x_doubles_spread_and_slippage_and_leaves_the_fee_alone():
    c = costs(2)
    assert (c.fee_bps, c.half_spread_bps, c.slippage_bps, c.multiplier) == (25, 10, 10, 2)


def test_4x_is_four_times_spread_and_slippage_with_the_fee_alone():
    c = costs(4)
    assert (c.fee_bps, c.half_spread_bps, c.slippage_bps) == (25, 20, 20)


@pytest.mark.parametrize("bad", [0, 3, 8, 1.0, True, "2", None, -1])
def test_other_multipliers_are_refused(bad):
    with pytest.raises(SimError):
        cs.load_costs(COSTS_PATH, bad)


def test_scale_crypto_costs_changes_nothing_it_is_given_and_scales_both_fees_not_at_all():
    crypto = {"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 5, "slippage_bps": 5}
    before = copy.deepcopy(crypto)
    out = cs.scale_crypto_costs(crypto, 2)
    assert crypto == before
    assert out == {"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 10, "slippage_bps": 10}


def test_a_costs_file_without_a_crypto_section_is_refused(tmp_path):
    p = tmp_path / "costs.yaml"
    p.write_text("half_spread_bps: 1\nslippage_bps: 1\ncommission_usd: 0\nshort_term_tax_rate: 0.24\n")
    with pytest.raises(SimError, match="crypto"):
        cs.load_costs(p, 1)
    with pytest.raises(SimError):
        cs.load_costs(tmp_path / "nope.yaml", 1)


def test_fills_move_against_the_order_by_spread_and_slippage():
    c = costs(1)
    assert cs.fill_price("buy", 100, c) == Decimal("100.1")
    assert cs.fill_price("sell", 100, c) == Decimal("99.9")
    assert cs.fill_price("buy", 100, costs(2)) == Decimal("100.2")
    with pytest.raises(SimError):
        cs.fill_price("hold", 100, c)
    with pytest.raises(SimError):
        cs.fill_price("buy", 0, c)


def _rec(qty, entry, exit_, stop=90.0):
    t = sim.Trade(time(10, 5), entry, stop, entry + 2 * (entry - stop), time(23, 55), exit_, "flat")
    return {"date": date(2024, 10, 29), "symbol": "SOL/USD", "shares": Decimal(str(qty)), "trade": t, "equity": 2000.0}


def test_a_500_dollar_round_trip_at_1x_costs_3_50():
    net, gross, cost, traded, r, fees = cs.trade_pnl(_rec(5, 100.0, 100.0), costs(1))
    assert gross == 0 and net == Decimal("-3.5") and cost == Decimal("3.5")
    assert fees == Decimal("2.5")                               # 25 bps on each fill's notional, 501 + ... = 1,000 in all
    assert traded == Decimal("1000")                            # 500.5 bought and 499.5 sold


def test_a_500_dollar_round_trip_at_2x_keeps_the_fee_and_doubles_the_rest():
    net, _, cost, _, _, fees = cs.trade_pnl(_rec(5, 100.0, 100.0), costs(2))
    assert fees == Decimal("2.5")                               # the fee does not double
    assert net == Decimal("-4.5") and cost == Decimal("4.5")    # 2.5 fee + 2.0 spread and slippage
    assert cs.trade_pnl(_rec(5, 100.0, 100.0), costs(4))[0] == Decimal("-6.5")   # 2.5 + 4.0


def test_the_fee_is_on_the_fill_notional_each_side():
    c = costs(1)
    assert cs.fee_usd(5, Decimal("100.1"), c) == Decimal("1.25125")
    assert cs.buy_fee(c, 5, Decimal("100.1")) == cs.sell_fee(c, 5, Decimal("100.1"))


def test_r_is_the_net_per_unit_over_the_stop_distance():
    net, _, _, _, r, _ = cs.trade_pnl(_rec(5, 100.0, 110.0, stop=90.0), costs(1))
    assert r == net / 5 / 10


def test_costs_files_are_not_written():
    before = (sha(COSTS_PATH), sha(LIMITS_PATH))
    costs(2)
    plan(100.0, 98.4)
    cs.load_limits(LIMITS_PATH)
    assert (sha(COSTS_PATH), sha(LIMITS_PATH)) == before


# ---- settings: no defaults ----

def test_account_and_risk_have_no_default():
    with pytest.raises(TypeError):
        cs.run_settings()
    with pytest.raises(TypeError):
        cs.run_settings(2000)
    with pytest.raises(TypeError):
        cs.run_settings(2000, 0.5)
    with pytest.raises(TypeError):
        plan_args = (100.0, 98.0)
        cs.plan_order("X/USD", *plan_args)


@pytest.mark.parametrize("acct,risk", [(0, 0.5), (-1, 0.5), (2000, 0), (2000, -0.5), (2000, 101), (None, 0.5), (2000, True)])
def test_bad_settings_are_refused(acct, risk):
    with pytest.raises(SimError):
        cs.run_settings(acct, risk, 1)


def test_only_the_half_percent_1x_run_is_an_attempt():
    assert settings(0.5, 1).result_header() == {"attempt": True, "risk_pct": 0.5, "cost_multiplier": 1}
    assert settings(0.5, 2).result_header()["attempt"] is False
    assert settings(0.5, 4).result_header()["attempt"] is False
    assert settings(0.25, 1).result_header()["attempt"] is False


# ---- sizing ----

def test_quantity_is_fractional_from_the_stop_distance():
    r = plan(100.0, 90.0)
    assert r.skip is None and r.shares == Decimal("1")          # 2000 x 0.5% = $10 over $10 a unit
    r = plan(100.0, 96.0)
    assert r.shares == Decimal("2.5")
    assert r.order["qty"] == 2.5 and r.order["asset_class"] == "crypto" and r.order["side"] == "buy"
    assert r.order["stop_price"] == 96.0 and r.order["est_price"] == 100.0 and r.order["symbol"] == "SOL/USD"


def test_a_600_dollar_order_on_a_2000_pot_is_cut_to_500():
    r = plan(100.0, 98.4)                                       # risk alone allows 6.25 units, $625
    assert r.skip is None and r.shares == Decimal("5") and r.order["qty"] * r.order["est_price"] == 500.0
    assert sim.OrderResult is cs.OrderResult


def test_quantity_is_floored_to_eight_decimals():
    r = plan(7.0, 6.9)                                          # the cap: 2000 x 25% / 7 = 71.428571428...
    assert r.shares == Decimal("71.42857142")
    assert cs.size_units(3, 1.7, 2000, 0.5, 2000, 100) == Decimal("7.69230769")     # 10 / 1.3 = 7.692307692...
    assert cs.size_units(10, 9, Decimal("2000"), Decimal("0.5"), 2000, 100) == Decimal("10")
    assert cs.size_units(7, 3, 2000, 0.5, 2000, 25) == Decimal("2.5")


def test_quantity_is_cut_to_the_cash_after_the_buys_costs():
    r = plan(100.0, 90.0, cash=50.0)
    ef = Decimal("100.1")
    unit = ef * Decimal("1.0025")
    assert r.shares * unit <= 50 < (r.shares + Decimal("1e-8")) * unit
    assert plan(100.0, 90.0, cash=0.0).skip == cs.ZERO_UNITS
    assert plan(100.0, 90.0, cash=-5.0).skip == cs.ZERO_UNITS


def test_an_order_under_the_minimum_notional_buys_nothing_and_is_counted():
    r = plan(100.0, 20.0, equity=1000.0, cash=1000.0)           # 1000 x 0.5% = $5 over $80 a unit: 0.0625 units, $6.25
    assert r.skip == cs.BELOW_MIN_NOTIONAL and r.order is None and r.shares == Decimal("0.0625")
    r2 = plan(100.0, 20.0, equity=1000.0, cash=1000.0, min_notional=5)
    assert r2.skip is None                                      # the minimum is an argument; $10 is the default
    assert cs.MIN_NOTIONAL_USD == 10
    assert plan(100.0, 90.0).skip is None                       # $100 at 1 unit is over


def test_no_unit_when_the_stop_is_at_or_over_the_entry_or_equity_is_gone():
    assert plan(100.0, 100.0).skip == cs.ZERO_UNITS
    assert plan(100.0, 101.0).skip == cs.ZERO_UNITS
    assert plan(100.0, 90.0, equity=0.0).skip == cs.ZERO_UNITS


def test_the_risk_argument_sets_the_size_and_the_governors_own_limit_still_applies():
    assert plan(100.0, 90.0, risk=0.25).shares == Decimal("0.5")
    r = plan(100.0, 90.0, risk=1)                               # sized 2 units, $20 at risk: over the limits file's 0.5%
    assert r.shares == Decimal("2") and r.skip == cs.GOVERNOR_REFUSED
    wide = dict(LIMITS, risk_per_trade_pct=1)
    assert plan(100.0, 90.0, risk=1, limits=wide).skip is None


# ---- the governor ----

def test_an_order_carries_its_stop_and_the_governor_passes_it():
    r = plan(100.0, 98.4)
    assert r.decision.allowed and r.decision.reasons == []
    assert "stop_price" in r.order


def test_the_coin_exemption_is_emptied_in_memory_only():
    assert LIMITS["crypto_exempt_symbols"] == ["BTC/USD", "ETH/USD"]
    snap = copy.deepcopy(LIMITS)
    pot = cs.pot_limits(LIMITS)
    assert pot["crypto_exempt_symbols"] == [] and LIMITS == snap
    assert {k: v for k, v in pot.items() if k != "crypto_exempt_symbols"} == \
        {k: v for k, v in LIMITS.items() if k != "crypto_exempt_symbols"}
    big = {"symbol": "BTC/USD", "asset_class": "crypto", "side": "buy", "qty": 0.01, "est_price": 60000.0,
           "order_type": "market", "stop_price": 59000.0}                   # $600, 30% of $2,000
    state = {"equity": 2000.0, "cash": 2000.0, "positions": {}, "cumulative_loss_usd": 0, "today_loss_usd": 0,
             "orders_today": 0}
    assert governor.check(big, state, LIMITS).allowed                        # the daily sleeve's exemption lifts the cap
    d = governor.check(big, state, pot)
    assert not d.allowed and any("max_position_pct" in x for x in d.reasons)
    assert cs.load_limits(LIMITS_PATH)["crypto_exempt_symbols"] == []


def test_btc_is_sized_to_the_25_percent_cap_like_every_coin():
    r = plan(60000.0, 59000.0, symbol="BTC/USD")
    assert r.skip is None and r.shares == Decimal("0.00833333")             # 25% of 2000 / 60000, floored
    assert r.order["qty"] * 60000.0 <= 500.0


def test_a_refusal_is_counted_with_its_reasons_and_never_retried():
    r = plan(100.0, 98.4, extra={"today_loss_usd": 60.0})                    # 3% of $2,000
    assert r.skip == cs.GOVERNOR_REFUSED and r.order is not None and r.shares == Decimal("5")
    assert any(x.startswith("daily loss stop") for x in r.decision.reasons)
    assert plan(100.0, 98.4, orders_today=50).skip == cs.GOVERNOR_REFUSED
    halted = plan(100.0, 98.4, extra={"halt_latched": True, "peak_equity": 2000.0})
    assert halted.skip == cs.GOVERNOR_REFUSED and any(x.startswith("drawdown halt") for x in halted.decision.reasons)
    assert cs.tally_orders([r, halted, plan(100.0, 98.4)]) == {"orders": 1, cs.ZERO_UNITS: 0, cs.BELOW_MIN_NOTIONAL: 0,
                                                              cs.GOVERNOR_REFUSED: 2}


def test_a_blocked_symbol_is_refused_by_the_governor():
    blocked = dict(LIMITS, blocked_symbols=["ZZZT"])             # ADR-0061: the real file blocks nothing; ZZZT is made up
    assert plan(100.0, 98.4, symbol="ZZZT/USD", limits=blocked).skip == cs.GOVERNOR_REFUSED


def test_a_derisked_pot_is_held_to_the_halved_cap():
    r = plan(100.0, 98.4, extra={"derisk": True})
    assert r.skip == cs.GOVERNOR_REFUSED and any("de-risk" in x for x in r.decision.reasons)


def test_float_noise_never_makes_the_governor_refuse_a_sized_order():
    rng = random.Random(36)
    for _ in range(400):
        entry = 10 ** rng.uniform(-6, 5)
        stop = entry * rng.uniform(0.5, 0.999)
        r = plan(entry, stop, equity=2000.0, cash=2000.0)
        assert r.skip in (None, cs.ZERO_UNITS, cs.BELOW_MIN_NOTIONAL), (entry, stop, r.skip, r.decision)
        if r.skip is None:
            assert Decimal(repr(float(r.shares))) * Decimal(repr(entry)) <= Decimal("500.0000001")


# ---- the account: crypto day, loss stop at 00:00 UTC ----

def _account(risk=0.5):
    import intraday_run as run
    acct = run.Account("CORB-060-2R", {"range_minutes": 60, "target_r": 2, "asset_class": "crypto"}, settings(risk, 1),
                       costs(1), cs.load_limits(LIMITS_PATH), date(2024, 10, 28), ops=cs.OPS)
    return acct, run


def _cand(sym, entry, stop, exit_, t0, t1, outcome="stop", rank=0):
    bars = {t0: sim.Bar(entry, entry, entry, entry), t1: sim.Bar(exit_, exit_, exit_, exit_)}
    return (rank, sym, bars, sim.Trade(t0, entry, stop, entry + 2 * (entry - stop), t1, exit_, outcome))


def test_an_account_sizes_a_crypto_trade_fractionally_and_pays_the_fee():
    acct, _ = _account()
    acct.day(date(2024, 10, 29), None, [_cand("SOL/USD", 100.0, 96.0, 100.0, time(10, 5), time(23, 55), "flat")])
    rec = acct.trades[0]
    assert rec["shares"] == Decimal("2.5") and acct.order_skips[cs.GOVERNOR_REFUSED] == 0
    # 2.5 units bought at 100.1 and sold at 99.9, a 25 bps fee on each fill
    net = Decimal("2.5") * (Decimal("99.9") - Decimal("100.1")) - Decimal("2.5") * Decimal("100.1") * Decimal("0.0025") \
        - Decimal("2.5") * Decimal("99.9") * Decimal("0.0025")
    assert acct.eq == acct.size + net
    assert acct.marks[0] == (date(2024, 10, 28), 2000.0) and acct.marks[-1][1] == float(acct.eq)
    assert set(acct.order_skips) == set(cs.ORDER_SKIPS)


def test_the_daily_loss_stop_resets_at_the_next_utc_day_not_at_new_york_midnight():
    acct, _ = _account()
    # seven stopped-out trades, each about $10 plus costs, from 17:00 to 18:00 UTC: 3% of $2,000 is $60 after six
    losers = [_cand("C%d/USD" % i, 100.0, 90.0, 90.0, time(17 + (10 * i) // 60, (10 * i) % 60), time(17 + (10 * i + 5) // 60, (10 * i + 5) % 60), rank=i) for i in range(7)]
    # a trade at 23:50 UTC the same day is 18:50 in New York: the stop is still on
    late = _cand("LATE/USD", 100.0, 90.0, 100.0, time(23, 30), time(23, 55), "flat", rank=9)
    acct.day(date(2024, 10, 29), None, losers + [late])
    assert len(acct.trades) == 6 and acct.order_skips[cs.GOVERNOR_REFUSED] == 2 and acct.counts["daily_stop"] == 2
    assert "LATE/USD" not in {t["symbol"] for t in acct.trades}
    # 00:05 UTC the next day (19:05 New York, the same New York day): the stop is reset
    acct.day(date(2024, 10, 30), None, [_cand("NEXT/USD", 100.0, 90.0, 100.0, time(0, 5), time(23, 55), "flat")])
    assert acct.trades[-1]["symbol"] == "NEXT/USD" and acct.counts["daily_stop"] == 2


def test_the_stock_account_is_unchanged_by_the_ops_argument():
    import intraday_run as run
    assert run.Account.__init__.__defaults__ == (run.STOCK_OPS,)
    assert set(run.STOCK_OPS.order_skips) == set(sim.ORDER_SKIPS)


def test_the_module_writes_no_file_and_imports_no_order_path_or_broker_client():
    text = Path(cs.__file__).read_text()
    for bad in ("alpaca_adapter", "ledger_branch", "open(", "write_text", "log/trials", "import alpaca"):
        assert bad not in text, bad
    # In a fresh interpreter: this process's sys.modules depends on which tests ran first (other tests import alpaca-py).
    probe = f"import sys; import {cs.__name__}; sys.exit('alpaca.trading' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", probe], cwd=ROOT).returncode == 0
