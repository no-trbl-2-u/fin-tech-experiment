from datetime import date

import pytest
import yaml

from engine.broker import (COST_MODEL, BrokerError, Fill, Order, Rejection, SimBroker, load_costs, scale_costs,
                           validate_costs)
from engine.ledger import Ledger
from helpers import COSTS_PATH, costs, relaxed_limits
from synth import make_bars, weekdays

D = weekdays(date(2020, 1, 6), 3)
# day1 close 100, day2 open 110 close 120
BARS = make_bars(D, closes=[100, 120, 130], opens=[99, 110, 125])


def mk(tmp_path, cost=None, limits=None, cash=10_000):
    led = Ledger(tmp_path / "l.jsonl")
    return SimBroker(cash, limits or relaxed_limits(), cost or costs(), led), led


def kinds(led):
    return [r["kind"] for r in led]


def test_fill_at_next_bar_open_not_signal_bar_close(tmp_path):
    b, led = mk(tmp_path)
    b.begin_session(BARS[0]); b.mark_close(BARS[0])           # signal bar (day 1, close 100)
    b.begin_session(BARS[1])
    f = b.submit(Order("SPY", "buy", 10, est_price=100, signal_date=D[0]))
    assert isinstance(f, Fill)
    assert f.price == 110 and f.date == D[1]                  # day 2 OPEN, not 100 and not 120
    assert b.cash() == 10_000 - 1100 and b.positions() == {"SPY": 10}


def test_order_cannot_fill_on_its_own_signal_bar(tmp_path):
    b, led = mk(tmp_path)
    b.begin_session(BARS[0])
    r = b.submit(Order("SPY", "buy", 1, est_price=100, signal_date=D[0]))
    assert isinstance(r, Rejection) and r.source == "broker"
    assert b.positions() == {} and b.cash() == 10_000
    assert "refusal" in kinds(led)
    r2 = b.submit(Order("SPY", "buy", 1, est_price=100))      # no signal_date at all
    assert isinstance(r2, Rejection)


def test_costs_are_deducted_both_ways(tmp_path):
    c = costs(half_spread_bps=10, slippage_bps=5, commission_usd=1.0)
    b, led = mk(tmp_path, cost=c)
    b.begin_session(BARS[1])
    buy = b.submit(Order("SPY", "buy", 10, est_price=110, signal_date=D[0]))
    assert buy.price == pytest.approx(110 * 1.0015)
    assert b.cash() == pytest.approx(10_000 - 10 * 110 * 1.0015 - 1.0)
    b.begin_session(BARS[2])
    sell = b.submit(Order("SPY", "sell", 10, est_price=125, signal_date=D[1]))
    assert sell.price == pytest.approx(125 * 0.9985)
    assert b.cash() == pytest.approx(10_000 - 10 * 110 * 1.0015 - 1 + 10 * 125 * 0.9985 - 1)
    # realised P&L is net of both fees and both spreads, average-cost basis
    expected = (10 * 125 * 0.9985 - 1) - (10 * 110 * 1.0015 + 1)
    assert b.realised_pnl == pytest.approx(expected)
    assert sell.realised_pnl == pytest.approx(expected)


def test_tax_is_reporting_only_not_cash(tmp_path):
    b, _ = mk(tmp_path, cost=costs(short_term_tax_rate=0.25))
    b.begin_session(BARS[1]); b.submit(Order("SPY", "buy", 10, est_price=110, signal_date=D[0]))
    b.begin_session(BARS[2]); b.submit(Order("SPY", "sell", 10, est_price=125, signal_date=D[1]))
    assert b.cash() == 10_000 + 10 * (125 - 110)              # cash untouched by tax
    t = b.tax_report()
    assert t["realised_pnl"] == 150 and t["estimated_tax"] == 37.5 and t["realised_pnl_after_tax"] == 112.5


def test_tax_zero_on_net_loss(tmp_path):
    b, _ = mk(tmp_path, cost=costs(short_term_tax_rate=0.25))
    b.begin_session(BARS[1]); b.submit(Order("SPY", "buy", 10, est_price=110, signal_date=D[0]))
    b.begin_session(make_bars([D[2]], [90], opens=[100])[0])
    b.submit(Order("SPY", "sell", 10, est_price=100, signal_date=D[1]))
    assert b.tax_report()["estimated_tax"] == 0 and b.realised_pnl == -100


def test_governor_refusal_is_written_to_ledger_as_refusal(tmp_path):
    b, led = mk(tmp_path, limits=relaxed_limits(blocked_symbols=["SPY"]))
    b.begin_session(BARS[1])
    r = b.submit(Order("SPY", "buy", 1, est_price=110, signal_date=D[0]))
    assert isinstance(r, Rejection) and r.source == "governor"
    recs = list(led)
    assert [x["kind"] for x in recs] == ["refusal"]
    assert recs[0]["payload"]["source"] == "governor" and any("blocked" in s for s in recs[0]["payload"]["reasons"])
    assert b.cash() == 10_000 and b.n_refusals == 1 and b.n_fills == 0


def test_governor_position_cap_applies(tmp_path):
    b, led = mk(tmp_path, limits=relaxed_limits(max_position_pct=10))
    b.begin_session(BARS[1])
    r = b.submit(Order("SPY", "buy", 100, est_price=110, signal_date=D[0]))   # 11,000 > 10% of 10,000
    assert isinstance(r, Rejection) and r.source == "governor"
    assert kinds(led) == ["refusal"]


def test_permanent_stop_after_losses_refuses_buys_allows_reducing_sell(tmp_path):
    b, led = mk(tmp_path, limits=relaxed_limits(permanent_stop_usd=100), cash=10_000)
    b.begin_session(BARS[1]); b.submit(Order("SPY", "buy", 90, est_price=110, signal_date=D[0]))
    crash = make_bars([D[2]], [80], opens=[80])[0]
    b.begin_session(crash); b.mark_close(crash)               # equity 10_000 - 90*30 = 7_300: lost 2,700
    assert isinstance(b.submit(Order("SPY", "buy", 1, est_price=80, signal_date=D[1])), Rejection)
    assert isinstance(b.submit(Order("SPY", "sell", 50, est_price=80, signal_date=D[1])), Fill)


def test_accepted_order_and_fill_are_logged(tmp_path):
    b, led = mk(tmp_path)
    b.begin_session(BARS[1]); b.submit(Order("SPY", "buy", 1, est_price=110, signal_date=D[0]))
    assert kinds(led) == ["order", "fill"] and led.verify() == (True, None)


def test_insufficient_cash_and_no_short(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    b = SimBroker(500, relaxed_limits(), costs(commission_usd=100), led, fractional=False)
    b.begin_session(BARS[1])
    r = b.submit(Order("SPY", "buy", 4, est_price=110, signal_date=D[0]))     # 440 + 100 fee > 500
    assert isinstance(r, Rejection) and r.source == "broker" and "cash" in r.reasons[0]
    r = b.submit(Order("SPY", "sell", 1, est_price=110, signal_date=D[0]))
    assert isinstance(r, Rejection)                           # governor: would short
    assert b.positions() == {} and b.cash() == 500


def test_equity_marks_to_close(tmp_path):
    b, _ = mk(tmp_path)
    b.begin_session(BARS[1]); b.submit(Order("SPY", "buy", 10, est_price=110, signal_date=D[0]))
    assert b.equity() == 10_000                               # marked at open 110
    b.mark_close(BARS[1])
    assert b.equity() == 10_000 + 10 * 10                     # close 120


def test_orders_today_resets_each_session(tmp_path):
    b, _ = mk(tmp_path, limits=relaxed_limits(max_orders_per_day=1))
    b.begin_session(BARS[1])
    assert isinstance(b.submit(Order("SPY", "buy", 1, est_price=110, signal_date=D[0])), Fill)
    assert isinstance(b.submit(Order("SPY", "buy", 1, est_price=110, signal_date=D[0])), Rejection)
    b.begin_session(BARS[2])
    assert isinstance(b.submit(Order("SPY", "buy", 1, est_price=125, signal_date=D[1])), Fill)


def test_costs_file_loads_and_every_cost_states_its_source():
    c = load_costs(COSTS_PATH)
    assert c["short_term_tax_rate"] >= 0
    for line in open(COSTS_PATH).read().splitlines():
        key = line.split("#")[0].strip()
        if key.split(":")[0].strip() in ("half_spread_bps", "slippage_bps", "commission_usd",
                                          "fee_taker_bps", "fee_maker_bps"):
            assert "#" in line, f"unlabelled cost: {line}"
            note = line.split("#", 1)[1]
            assert any(w in note for w in ("SOURCE", "ASSUMPTION")), f"cost without source: {line}"
            assert "TBD" not in note, f"cost still TBD: {line}"


@pytest.mark.parametrize("bad", [{}, {"half_spread_bps": -1, "slippage_bps": 0, "commission_usd": 0, "short_term_tax_rate": 0},
                                 {"half_spread_bps": 0, "slippage_bps": 0, "commission_usd": 0, "short_term_tax_rate": 2},
                                 {"half_spread_bps": "1", "slippage_bps": 0, "commission_usd": 0, "short_term_tax_rate": 0}])
def test_bad_costs_rejected(bad):
    with pytest.raises(BrokerError):
        validate_costs(bad)


def test_load_costs_missing_file():
    with pytest.raises(BrokerError):
        load_costs("/nonexistent/costs.yaml")


def test_fractional_buy_short_of_cash_fills_what_cash_buys(tmp_path):
    # Sized at the signal close; the open is higher, so the full qty is unaffordable.
    b, led = mk(tmp_path, cash=500, cost=costs(commission_usd=0))
    b.begin_session(BARS[1])
    price = BARS[1].open
    r = b.submit(Order("SPY", "buy", 500 / price * 1.02, est_price=price * 0.98, signal_date=D[0]))
    assert isinstance(r, Fill) and r.qty <= 500 / price and r.qty > 500 / price - 1e-5
    assert b.cash() >= 0 and b.cash() < 0.01
    notes = [x for x in led if x["kind"] == "note" and "clipped_buy" in x["payload"]]
    assert len(notes) == 1 and notes[0]["payload"]["filled_qty"] == r.qty


def test_buy_with_no_affordable_qty_still_rejected(tmp_path):
    b, _ = mk(tmp_path, cash=50, cost=costs(commission_usd=100))
    b.begin_session(BARS[1])
    r = b.submit(Order("SPY", "buy", 0.4, est_price=BARS[1].open, signal_date=D[0]))   # fee alone > cash
    assert isinstance(r, Rejection) and "cash" in r.reasons[0]


# ---- 14.3: scale_costs and COST_MODEL (plan/14, acceptance A2) ------------------------------------

CRYPTO = {"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 5, "slippage_bps": 5}


def test_scale_costs_doubles_every_cost_and_leaves_the_tax_rate():
    base = costs(half_spread_bps=0.5, slippage_bps=1.0, commission_usd=0.25, short_term_tax_rate=0.24,
                 crypto=dict(CRYPTO))
    assert scale_costs(base, 2) == {
        "half_spread_bps": 1.0, "slippage_bps": 2.0, "commission_usd": 0.5, "short_term_tax_rate": 0.24,
        "crypto": {"fee_taker_bps": 50, "fee_maker_bps": 30, "half_spread_bps": 10, "slippage_bps": 10}}
    assert validate_costs(scale_costs(base, 2))


def test_scale_costs_returns_a_copy_and_never_alters_its_input():
    base = costs(half_spread_bps=0.5, slippage_bps=1.0, commission_usd=0.25, crypto=dict(CRYPTO), note="kept")
    before = yaml.safe_dump(base)
    out = scale_costs(base, 4)
    assert yaml.safe_dump(base) == before and base["crypto"] == CRYPTO
    assert out is not base and out["crypto"] is not base["crypto"]
    assert out["note"] == "kept"                              # a key it does not know is carried over as it is
    same = scale_costs(base, 1)
    assert same == base and same is not base and same["crypto"] is not base["crypto"]


def test_scale_costs_without_a_crypto_section_adds_none():
    out = scale_costs(costs(half_spread_bps=2.0, slippage_bps=3.0, commission_usd=1.0), 2)
    assert out == costs(half_spread_bps=4.0, slippage_bps=6.0, commission_usd=2.0) and "crypto" not in out


def test_scale_costs_on_the_repo_costs_file_scales_what_the_broker_charges(tmp_path):
    base = load_costs(COSTS_PATH)
    twice = scale_costs(base, 2)
    assert twice["short_term_tax_rate"] == base["short_term_tax_rate"]
    for k in ("half_spread_bps", "slippage_bps", "commission_usd"):
        assert twice[k] == 2 * base[k]
    for k in CRYPTO:
        assert twice["crypto"][k] == 2 * base["crypto"][k]
    b, _ = mk(tmp_path, cost=scale_costs(costs(half_spread_bps=10.0, slippage_bps=5.0, commission_usd=1.0), 2))
    b.begin_session(BARS[1])
    f = b.submit(Order("SPY", "buy", 10, est_price=100, signal_date=D[0]))
    assert f.price == pytest.approx(110 * (1 + 30 / 10_000)) and f.fee == 2.0


@pytest.mark.parametrize("bad", [-1, True, "2", None, float("nan"), float("inf")])
def test_scale_costs_refuses_a_multiplier_that_is_not_a_number_0_or_more(bad):
    with pytest.raises(BrokerError):
        scale_costs(costs(), bad)


def test_scale_costs_refuses_costs_it_cannot_read():
    for bad in ({}, [], {"half_spread_bps": 1}):
        with pytest.raises(BrokerError):
            scale_costs(bad, 2)


def test_cost_model_is_an_integer_starting_at_1():
    assert COST_MODEL == 1 and type(COST_MODEL) is int


# ---- 14.4: the doubled-cost multiplier and the fragile mark, shared with the grid and the backtest ----

def test_stress_multiplier_is_2_and_the_forward_simulation_uses_the_same_number():
    import os
    import sys
    from engine.broker import STRESS_MULTIPLIER
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
    import forward_sim
    assert STRESS_MULTIPLIER == 2 and type(STRESS_MULTIPLIER) is int
    assert forward_sim.STRESS_MULTIPLIER == STRESS_MULTIPLIER


def test_stress_mark_is_fragile_only_when_the_lead_is_lost_at_doubled_costs():
    from engine.broker import stress_mark
    stressed, fragile = stress_mark(0.10, 0.09, 0.08, 0.2, 0.09)          # leads at base, not at doubled
    assert fragile is True
    assert stressed == {"cost_multiplier": 2, "total_return": 0.08, "max_drawdown": 0.2,
                        "benchmark_return": 0.09, "beats_return": False}
    assert list(stressed) == ["cost_multiplier", "total_return", "max_drawdown", "benchmark_return", "beats_return"]
    stressed, fragile = stress_mark(0.10, 0.09, 0.095, 0.2, 0.09)         # leads at both
    assert fragile is False and stressed["beats_return"] is True
    stressed, fragile = stress_mark(0.05, 0.09, 0.04, 0.2, 0.09)          # behind at base: no mark
    assert fragile is None and stressed["beats_return"] is False
    stressed, fragile = stress_mark(0.05, 0.09, 0.10, 0.2, 0.09)          # behind at base stays no mark
    assert fragile is None and stressed["beats_return"] is True


def test_stress_mark_counts_a_tie_as_a_beat_at_both_cost_levels():
    from engine.broker import stress_mark
    stressed, fragile = stress_mark(0.09, 0.09, 0.09, 0.0, 0.09)
    assert fragile is False and stressed["beats_return"] is True
    assert stress_mark(0.09, 0.09, 0.0899, 0.0, 0.09)[1] is True
    assert stress_mark(0.1, 0.09, 0.2, 0.1, 0.3, multiplier=7)[0]["cost_multiplier"] == 7


# -- 24.19: fill price and the $1 minimum checked at the fill; an order row only for a tried order ----

def _one_bar(sym, d, o, c=None):
    c = o if c is None else c
    return make_bars([d], [c], opens=[o], symbol=sym)[0]


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), 0.0, -5.0])
def test_a36_refuses_a_fill_whose_open_is_not_positive_finite(tmp_path, bad):
    b, led = mk(tmp_path)
    b.begin_session(BARS[0]); b.mark_close(BARS[0])
    b.begin_session(_one_bar("SPY", D[1], bad, c=100.0))
    r = b.submit(Order("SPY", "buy", 1, est_price=100, signal_date=D[0]))
    assert isinstance(r, Rejection) and r.source in ("broker", "governor")
    assert b.cash() == 10_000 and b.positions() == {} and b.n_fills == 0
    assert "fill" not in kinds(led) and "order" not in kinds(led)


def test_a36_numpy_float32_open_is_accepted_and_bool_is_not(tmp_path):
    np = pytest.importorskip("numpy")
    b, led = mk(tmp_path)
    b.begin_session(BARS[0]); b.mark_close(BARS[0])
    b.begin_session(_one_bar("SPY", D[1], np.float32(100.0)))
    r = b.submit(Order("SPY", "buy", 1, est_price=100, signal_date=D[0]))
    assert not isinstance(r, Rejection) and b.n_fills == 1


def test_a37_min_notional_at_the_fill_price_not_the_estimate(tmp_path):
    b, led = mk(tmp_path)
    b.begin_session(_one_bar("X", D[0], 1.0)); b.mark_close(_one_bar("X", D[0], 1.0))
    b.begin_session(_one_bar("X", D[1], 0.5))                 # estimate says $1, the fill is $0.50
    r = b.submit(Order("X", "buy", 1.0, est_price=1.0, signal_date=D[0]))
    assert isinstance(r, Rejection) and "fill price" in r.reasons[0]
    assert b.cash() == 10_000 and "order" not in kinds(led) and "refusal" in kinds(led)


def test_a37_clipped_buy_under_one_dollar_is_refused(tmp_path):
    b, led = mk(tmp_path, cash=200.5)
    for sym in ("X", "Y"):
        b.begin_session(_one_bar(sym, D[0], 100.0)); b.mark_close(_one_bar(sym, D[0], 100.0))
    for sym in ("X", "Y"):
        b.begin_session(_one_bar(sym, D[1], 100.0))
    assert isinstance(b.submit(Order("X", "buy", 2.0, est_price=100.0, signal_date=D[0])), Fill)   # cash left $0.50
    n_before = len(list(led))
    r = b.submit(Order("Y", "buy", 0.01, est_price=100.0, signal_date=D[0]))   # $1 at the estimate, cash $0.50
    assert isinstance(r, Rejection) and r.source == "broker" and "fill price" in r.reasons[0]
    assert b.cash() == pytest.approx(0.5) and b.positions() == {"X": 2.0}
    assert [x["kind"] for x in list(led)[n_before:]] == ["refusal"]           # no order row, no clip note


def test_a37_exit_under_one_dollar_is_still_refused(tmp_path):
    b, led = mk(tmp_path)
    b.begin_session(_one_bar("X", D[0], 10.0)); b.mark_close(_one_bar("X", D[0], 10.0))
    b.begin_session(_one_bar("X", D[1], 10.0))
    assert isinstance(b.submit(Order("X", "buy", 1.0, est_price=10.0, signal_date=D[0])), Fill)
    b.mark_close(_one_bar("X", D[1], 0.5))
    b.begin_session(_one_bar("X", D[2], 0.5))
    r = b.submit(Order("X", "sell", 1.0, est_price=10.0, signal_date=D[1]))    # worth $0.50 at the fill
    assert isinstance(r, Rejection) and b.positions() == {"X": 1.0}


def test_a38_broker_refusal_leaves_a_refusal_row_and_no_order_row(tmp_path):
    b, led = mk(tmp_path)
    b.begin_session(BARS[0])
    r = b.submit(Order("SPY", "buy", 1, est_price=100, signal_date=D[0]))     # fills on its own signal bar
    assert isinstance(r, Rejection) and r.source == "broker"
    assert kinds(led) == ["refusal"]


def test_a38_insufficient_cash_leaves_no_order_row_and_uses_a_slot(tmp_path):
    b, led = mk(tmp_path, cash=100, limits=relaxed_limits(max_orders_per_day=1))
    b.begin_session(BARS[0]); b.mark_close(BARS[0])
    b.begin_session(BARS[1])
    r = b.submit(Order("SPY", "buy", 0.5, est_price=110, signal_date=D[1]))   # same-bar signal: broker refusal
    assert isinstance(r, Rejection) and r.source == "broker" and kinds(led) == ["refusal"]
    r2 = b.submit(Order("SPY", "buy", 0.5, est_price=110, signal_date=D[0]))  # slot already used (D32)
    assert isinstance(r2, Rejection) and r2.source == "governor"


def test_a38_a_tried_order_still_logs_order_then_fill(tmp_path):
    b, led = mk(tmp_path)
    b.begin_session(BARS[0]); b.mark_close(BARS[0]); b.begin_session(BARS[1])
    assert isinstance(b.submit(Order("SPY", "buy", 1, est_price=100, signal_date=D[0])), Fill)
    assert kinds(led) == ["order", "fill"]
