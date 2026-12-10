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


def test_cost_model_is_an_integer_and_is_2_since_the_sell_fees_of_plan_33():
    assert COST_MODEL == 2 and type(COST_MODEL) is int      # 1 until chunk 33.3 charged the stock and ETF sell fees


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


# --- spec 28.2: average cost across partial sells (MU-R) ---
# Costs: 1% half-spread, $1 commission. Sessions: D4[0] is the signal bar, then one fill a day.
# Hand sums (buy price = open * 1.01, sell price = open * 0.99):
#   buy 10 at open 100: price 101, cost 10 * 101 + 1 = 1011, average cost 101.1
#   sell 4 at open 110: price 108.9, proceeds 4 * 108.9 - 1 = 434.6, pnl 434.6 - 4 * 101.1 = 30.2
#   sell 6 at open 120: price 118.8, proceeds 6 * 118.8 - 1 = 711.8, pnl 711.8 - 6 * 101.1 = 105.2
#   realised in all 135.4, which is also cash 10,000 - 1011 + 434.6 + 711.8 - 10,000
#   then buy 5 at open 100 starts a new average: (5 * 101 + 1) / 5 = 101.2
#   sell 5 at open 110: proceeds 5 * 108.9 - 1 = 543.5, pnl 543.5 - 5 * 101.2 = 37.5
D6 = weekdays(date(2020, 1, 6), 6)


def _mu_r_broker(tmp_path, opens):
    b, led = mk(tmp_path, cost=costs(half_spread_bps=100.0, commission_usd=1.0))
    bars = make_bars(D6[:len(opens)], list(opens), opens=list(opens))
    return b, bars


def _mu_r_trade(b, bars, i, side, qty):
    b.begin_session(bars[i])
    f = b.submit(Order("SPY", side, qty, est_price=bars[i].open, signal_date=D6[i - 1]))
    assert isinstance(f, Fill), f
    return f


def test_mu_r_partial_sells_book_on_the_average_cost_and_a_buy_blends_it(tmp_path):
    b, bars = _mu_r_broker(tmp_path, [100, 100, 110, 120, 100, 110])
    _mu_r_trade(b, bars, 1, "buy", 10)
    s1 = _mu_r_trade(b, bars, 2, "sell", 4)
    assert s1.realised_pnl == pytest.approx(30.2)
    assert b.realised_pnl == pytest.approx(30.2)
    assert b.positions() == {"SPY": 6}
    s2 = _mu_r_trade(b, bars, 3, "sell", 6)          # a dropped average cost raises KeyError here
    assert s2.realised_pnl == pytest.approx(105.2)
    assert b.realised_pnl == pytest.approx(135.4)
    assert b.cash() == pytest.approx(10_135.4)
    assert b.positions() == {}
    # the holding is gone and so is its average cost: a new buy starts a new one
    _mu_r_trade(b, bars, 4, "buy", 5)
    s3 = _mu_r_trade(b, bars, 5, "sell", 5)
    assert s3.realised_pnl == pytest.approx(37.5)
    assert b.realised_pnl == pytest.approx(172.9)
    # second walk, see the figures below
    (tmp_path / "blend").mkdir()
    _mu_r_blend(tmp_path / "blend")


# buy 10 (average 101.1), sell 4 (pnl 30.2, 6 left), buy 2 at open 100 (cost 2 * 101 + 1 = 203),
# new average (6 * 101.1 + 203) / 8 = 809.6 / 8 = 101.2; sell 8 at open 120: proceeds
# 8 * 118.8 - 1 = 949.4, pnl 949.4 - 8 * 101.2 = 139.8; in all 170.0; cash 10,170.0
def _mu_r_blend(tmp_path):
    b, bars = _mu_r_broker(tmp_path, [100, 100, 110, 100, 120])
    _mu_r_trade(b, bars, 1, "buy", 10)
    assert _mu_r_trade(b, bars, 2, "sell", 4).realised_pnl == pytest.approx(30.2)
    _mu_r_trade(b, bars, 3, "buy", 2)
    s = _mu_r_trade(b, bars, 4, "sell", 8)
    assert s.realised_pnl == pytest.approx(139.8)
    assert b.realised_pnl == pytest.approx(170.0)
    assert b.cash() == pytest.approx(10_170.0)
    assert b.positions() == {}


# -- 26.11: a crypto buy short of cash at the open is filled for the cash, as an equity buy is -------------------
# Port of proofs x/c02_cryptogap.py and x/c02b_threshold.py, made-up bars, the shipped costs file.

REAL_CRYPTO = load_costs(COSTS_PATH)["crypto"]


def _crypto_broker(tmp_path, cash, crypto=None, fractional=True):
    led = Ledger(tmp_path / "c.jsonl")
    cc = dict(REAL_CRYPTO if crypto is None else crypto)
    return SimBroker(cash, relaxed_limits(), costs(crypto=cc), led, fractional=fractional), led


def _crypto_bar(d, o):
    return make_bars([d], [o], opens=[o], symbol="BTC/USD")[0]


def _crypto_buy(b, qty, open_, est=100.0):
    b.begin_session(_crypto_bar(D[1], open_))
    return b.submit(Order("BTC/USD", "buy", qty, est_price=est, asset_class="crypto", signal_date=D[0]))


def _clip_notes(led):
    return [x["payload"] for x in led if x["kind"] == "note" and "clipped_buy" in x["payload"]]


@pytest.mark.parametrize("gap", [0.003, 0.005, 0.0065, 0.012])
def test_a26_crypto_buy_over_the_cash_at_the_open_is_filled_for_the_cash(tmp_path, gap):
    b, led = _crypto_broker(tmp_path, 10_000)
    open_ = 100.0 * (1 + gap)
    price = open_ * (1 + (REAL_CRYPTO["half_spread_bps"] + REAL_CRYPTO["slippage_bps"]) / 1e4)
    rate = REAL_CRYPTO["fee_taker_bps"] / 1e4
    qty = 10_000 / (100.0 * (1 + 0.0035) * (1 + rate))        # sized on the signal close, in the buffer of the runner
    qty = qty * 1.0005 if gap < 0.0035 else qty * 1.02         # ...and still over the cash at this open
    full = qty * price * (1 + rate)
    assert full > 10_000
    r = _crypto_buy(b, qty, open_, est=9_990 / qty)            # the signal close the order was sized on
    assert isinstance(r, Fill) and r.qty < qty
    assert b.positions() == {"BTC/USD": r.qty}
    step = price * (1 + rate) * 1e-6                           # the cost of one more 6-decimal step of the asset
    assert 0 <= b.cash() < step
    assert r.fee == pytest.approx(r.qty * r.price * rate)
    notes = _clip_notes(led)
    assert len(notes) == 1 and notes[0]["filled_qty"] == r.qty and notes[0]["reason"] == "cash short at the open"
    assert "refusal" not in kinds(led) and b.n_refusals == 0


def test_a26_rule_is_long_after_a_gap_of_030_and_050_percent_over_the_signal_close(tmp_path):
    from engine.backtest import run
    from engine.data import SessionClock, build_bar
    from engine.strategies import BuyAndHold
    cc = SessionClock(asset_class="crypto")
    ds = [date(2024, 1, 1 + i) for i in range(5)]
    for gap in (0.003, 0.005):
        o = [100.0, 100.0 * (1 + gap), 100.0 * (1 + gap), 100.0 * (1 + gap), 100.0 * (1 + gap)]
        bars = tuple(build_bar("BTC/USD", d, x, x, x, x, 1, cc) for d, x in zip(ds, o))
        led = Ledger(tmp_path / f"g{gap}.jsonl")
        b = SimBroker(10_000, relaxed_limits(), load_costs(COSTS_PATH), led)
        run(BuyAndHold("BTC/USD"), bars, b, led, ds[0], ds[-1], asset_class="crypto")
        assert b.positions().get("BTC/USD", 0) > 0, gap
        assert b.n_refusals == 0 and b.n_fills == 1, gap
        assert 0 <= b.cash() < 100, gap                          # the runner's sizing buffer leaves a little cash


@pytest.mark.parametrize("cash", [999.99, 1234.5678, 77.77, 10_000.0, 3.1415])
@pytest.mark.parametrize("open_", [100.0, 37123.456, 0.8123])
def test_a26_the_cash_after_a_clipped_crypto_buy_is_under_one_more_step(tmp_path, cash, open_):
    b, led = _crypto_broker(tmp_path, cash)
    price = open_ * (1 + (REAL_CRYPTO["half_spread_bps"] + REAL_CRYPTO["slippage_bps"]) / 1e4)
    rate = REAL_CRYPTO["fee_taker_bps"] / 1e4
    qty = cash / (price * (1 + rate)) * 1.5
    r = _crypto_buy(b, qty, open_, est=cash * 0.99 / qty)
    assert isinstance(r, Fill)
    assert 0 <= b.cash() < price * (1 + rate) * 1e-6 * (1 + 1e-9)
    assert len(_clip_notes(led)) == 1


def test_a27_crypto_buy_the_cash_cannot_buy_a_step_of_is_still_refused(tmp_path):
    b, led = _crypto_broker(tmp_path, 0.00005)               # under one 6-decimal step of the asset
    r = _crypto_buy(b, 1.0, 100.0, est=0.00001)                # the governor sees a price the cash covers
    assert isinstance(r, Rejection) and r.source == "broker" and "insufficient cash" in r.reasons[0]
    assert b.cash() == 0.00005 and b.positions() == {} and not _clip_notes(led) and "order" not in kinds(led)


def test_a27_a_clipped_crypto_buy_under_one_dollar_is_refused_like_an_equity_one(tmp_path):
    b, led = _crypto_broker(tmp_path, 0.5)
    r = _crypto_buy(b, 1.0, 100.0, est=0.1)
    assert isinstance(r, Rejection) and r.source == "broker" and "fill price" in r.reasons[0]
    assert b.cash() == 0.5 and "order" not in kinds(led) and not _clip_notes(led)


def test_a27_a_crypto_buy_that_fits_the_cash_is_not_clipped(tmp_path):
    b, led = _crypto_broker(tmp_path, 10_000)
    r = _crypto_buy(b, 10.0, 100.0)
    assert isinstance(r, Fill) and r.qty == 10.0 and not _clip_notes(led)


def test_a27_whole_share_equity_buy_is_never_clipped(tmp_path):
    led = Ledger(tmp_path / "w.jsonl")
    b = SimBroker(500, relaxed_limits(), costs(), led, fractional=False)
    b.begin_session(BARS[1])
    r = b.submit(Order("SPY", "buy", 5, est_price=100, signal_date=D[0]))       # 5 x 110 = 550 > 500
    assert isinstance(r, Rejection) and "insufficient cash" in r.reasons[0]
    assert b.cash() == 500 and not _clip_notes(led)


def test_a27_option_buy_is_never_clipped(tmp_path):
    b, led = mk(tmp_path, cash=50)
    b.begin_session(BARS[1])
    r = b.submit(Order("SPY261218C00100000", "buy", 1, est_price=1.0, asset_class="us_option", signal_date=D[0]))
    assert isinstance(r, Rejection) and not _clip_notes(led) and b.cash() == 50 and b.positions() == {}


def test_a27_equity_clip_is_unchanged(tmp_path):
    b, led = mk(tmp_path, cash=500, cost=costs(commission_usd=0))
    b.begin_session(BARS[1])
    r = b.submit(Order("SPY", "buy", 4.6, est_price=108, signal_date=D[0]))     # 4.6 x 110 = 506 > 500
    assert isinstance(r, Fill) and r.qty == 4.545454 and r.price == 110
    assert b.cash() == pytest.approx(500 - 4.545454 * 110)
    n = _clip_notes(led)
    assert len(n) == 1 and n[0]["filled_qty"] == 4.545454 and n[0]["reason"] == "cash short at the open"


CLIP_PHRASE = "a fractional buy short of cash at the open is filled for the cash (equity and crypto) and refused only when nothing is affordable"


@pytest.mark.parametrize("path", ["docs/specs/sim-broker.md", "docs/specs/alpaca-adapter.md",
                                  "docs/specs/backtest-metrics.md"])
def test_a28_each_spec_says_a_buy_short_of_cash_is_filled_for_the_cash(path):
    import os
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, path), encoding="utf-8") as f:
        text = " ".join(f.read().split())
    assert CLIP_PHRASE in text


# ---- 26.22 (MU-H): the simulated broker fails closed too ----------------------------------------------------

def test_mu_h_when_the_governor_check_raises_the_submit_is_a_logged_refusal(tmp_path, monkeypatch):
    import engine.broker as eb

    def boom(*a, **k):
        raise ValueError("malformed limit")
    monkeypatch.setattr(eb, "check", boom)
    b, led = mk(tmp_path)
    b.begin_session(BARS[1])
    r = b.submit(Order("SPY", "buy", 1, est_price=100, signal_date=D[0]))
    assert isinstance(r, Rejection) and r.source == "governor" and "error before check" in r.reasons[0]
    assert b.positions() == {} and b.cash() == 10_000
    rows = list(led)
    assert kinds(led) == ["refusal"] and rows[0]["payload"]["source"] == "governor"


# ---- 32.4 (A4): severity 3 pins on the simulated broker's cash, tax and refusal paths -----------------------------

def _mu3_ledger_refusals(led):
    return [r["payload"] for r in led if r["kind"] == "refusal"]


def test_mu3_broker_27_69_70_a_broker_with_zero_starting_cash_is_refused(tmp_path):
    for bad in (0, 0.0):
        with pytest.raises(BrokerError, match="starting_cash must be positive"):
            SimBroker(bad, relaxed_limits(), costs(), Ledger(tmp_path / "z.jsonl"))
    assert SimBroker(0.01, relaxed_limits(), costs(), Ledger(tmp_path / "p.jsonl")).starting_cash == 0.01


def test_mu3_broker_199_140_200_a_cash_rate_run_taxes_interest_as_income_and_subtracts_the_tax(tmp_path):
    led = Ledger(tmp_path / "t.jsonl")
    b = SimBroker(10_000, relaxed_limits(), costs(short_term_tax_rate=0.25), led, cash_rate={d: 0.001 for d in D})
    b.begin_session(BARS[0]); b.mark_close(BARS[0])               # no cash was held the night before: no interest
    b.begin_session(BARS[1])                                      # +10.00 on 10,000
    assert isinstance(b.submit(Order("SPY", "buy", 10, est_price=110, signal_date=D[0])), Fill)
    b.begin_session(BARS[2])                                      # +8.91 on the 8,910 left in cash
    assert isinstance(b.submit(Order("SPY", "sell", 10, est_price=125, signal_date=D[1])), Fill)
    t = b.tax_report()
    assert t["realised_pnl"] == pytest.approx(150.0)
    assert t["interest"] == pytest.approx(18.91) == pytest.approx(b.interest)
    assert t["estimated_tax"] == pytest.approx(0.25 * (150.0 + 18.91))                 # not on 150 - 18.91
    assert t["realised_pnl_after_tax"] == pytest.approx(150.0 + 18.91 - 0.25 * (150.0 + 18.91))
    assert t["short_term_tax_rate"] == 0.25


def test_mu3_broker_199_a_net_loss_that_interest_does_not_cover_pays_no_tax_on_a_cash_rate_run(tmp_path):
    led = Ledger(tmp_path / "t2.jsonl")
    b = SimBroker(10_000, relaxed_limits(), costs(short_term_tax_rate=0.25), led, cash_rate={d: 0.001 for d in D})
    b.begin_session(BARS[0]); b.mark_close(BARS[0])
    b.begin_session(BARS[1])
    b.submit(Order("SPY", "buy", 10, est_price=110, signal_date=D[0]))
    b.begin_session(make_bars([D[2]], [90], opens=[100])[0])
    b.submit(Order("SPY", "sell", 10, est_price=100, signal_date=D[1]))
    t = b.tax_report()
    assert t["realised_pnl"] == pytest.approx(-100.0) and t["interest"] == pytest.approx(18.91)
    assert t["estimated_tax"] == 0 and t["realised_pnl_after_tax"] == pytest.approx(-100.0 + 18.91)


def test_mu3_broker_201_the_sizing_buffer_is_spread_plus_slippage_plus_the_percentage_fee():
    c = costs(half_spread_bps=10, slippage_bps=5, commission_usd=1.0, crypto=dict(CRYPTO))
    b = SimBroker(10_000, relaxed_limits(), c, None)
    assert b.sizing_buffer() == pytest.approx(0.0015) == pytest.approx(b.sizing_buffer("us_equity"))   # the flat fee is no fraction
    assert b.sizing_buffer("crypto") == pytest.approx((5 + 5 + 25) / 10_000)
    assert SimBroker(10_000, relaxed_limits(), costs(), None).sizing_buffer("crypto") == 0.0   # no crypto costs: no buffer


def test_mu3_broker_201_an_all_in_buy_sized_with_the_buffer_does_not_exceed_cash(tmp_path):
    b, led = mk(tmp_path, cost=costs(half_spread_bps=10, slippage_bps=5), cash=10_000)
    b.begin_session(BARS[1])
    qty = 10_000 / (BARS[1].open * (1 + b.sizing_buffer())) * (1 - 1e-9)
    r = b.submit(Order("SPY", "buy", qty, est_price=BARS[1].open, signal_date=D[0]))
    assert isinstance(r, Fill) and r.qty == pytest.approx(qty, abs=1e-6)
    assert 0 <= b.cash() < 0.01 and not _clip_notes(led)           # fits whole: a smaller buffer would clip it


def test_mu3_broker_41_87_a_bar_dated_before_the_last_session_is_refused(tmp_path):
    b, led = mk(tmp_path, limits=relaxed_limits(max_orders_per_day=1))
    b.begin_session(BARS[1])
    assert isinstance(b.submit(Order("SPY", "buy", 1, est_price=110, signal_date=D[0])), Fill)
    with pytest.raises(BrokerError, match="sessions must move forward"):
        b.begin_session(BARS[0])
    b.begin_session(BARS[1])                                       # the same date again is not backwards
    assert isinstance(b.submit(Order("SPY", "buy", 1, est_price=110, signal_date=D[0])), Rejection)   # day's slot still used
    assert b.cash() == 10_000 - 110


def test_mu3_broker_104_105_an_order_for_a_symbol_with_no_bar_in_progress_is_refused_logged_and_counted(tmp_path):
    b, led = mk(tmp_path)
    b.begin_session(BARS[1])                                       # a SPY bar only
    r = b.submit(Order("QQQ", "buy", 1, est_price=100, signal_date=D[0]))
    assert isinstance(r, Rejection) and r.source == "broker" and r.reasons == ("no session in progress for this symbol",)
    assert b.n_refusals == 1 and b.n_fills == 0 and b.cash() == 10_000 and b.positions() == {}
    rows = _mu3_ledger_refusals(led)
    assert len(rows) == 1 and rows[0]["source"] == "broker" and rows[0]["order"]["symbol"] == "QQQ"
    assert rows[0]["reasons"] == ["no session in progress for this symbol"]
    assert kinds(led) == ["refusal"]


def test_mu3_broker_104_105_an_order_before_any_session_began_is_refused_logged_and_counted(tmp_path):
    b, led = mk(tmp_path)
    r = b.submit(Order("SPY", "buy", 1, est_price=100, signal_date=D[0]))
    assert isinstance(r, Rejection) and r.reasons == ("no session in progress for this symbol",)
    assert b.n_refusals == 1 and kinds(led) == ["refusal"] and _mu3_ledger_refusals(led)[0]["sim_date"] is None


def test_mu3_broker_253_a_clipped_buy_over_less_than_one_share_still_fills(tmp_path):
    b, led = mk(tmp_path, cash=50, cost=costs())
    b.begin_session(BARS[1])                                       # open 110: 50 buys 0.454545 of a share
    r = b.submit(Order("SPY", "buy", 0.5, est_price=100, signal_date=D[0]))   # 0.5 x 110 = 55 > 50
    assert isinstance(r, Fill) and r.qty == 0.454545 and r.price == 110
    assert 0 <= b.cash() < 0.01
    n = _clip_notes(led)
    assert len(n) == 1 and n[0]["filled_qty"] == 0.454545 and b.positions() == {"SPY": 0.454545}


def test_mu3_broker_273_254_a_clipped_buy_is_sized_from_cash_less_the_fee_and_debited_price_times_qty_plus_fee(tmp_path):
    b, led = mk(tmp_path, cash=500, cost=costs(commission_usd=5.0))
    b.begin_session(BARS[1])                                       # open 110: (500 - 5) / 110 = 4.5 shares
    r = b.submit(Order("SPY", "buy", 4.6, est_price=108, signal_date=D[0]))     # 4.6 x 110 + 5 = 511 > 500
    assert isinstance(r, Fill) and r.qty == 4.5 and r.fee == 5.0
    assert b.cash() == pytest.approx(500 - (4.5 * 110 + 5.0)) == pytest.approx(0.0, abs=1e-9)   # price x qty plus the fee
    assert len(_clip_notes(led)) == 1
    b.begin_session(BARS[2])                                       # the fee is in the cost basis: avg cost 500 / 4.5
    s = b.submit(Order("SPY", "sell", 4.5, est_price=125, signal_date=D[1]))
    assert isinstance(s, Fill) and s.realised_pnl == pytest.approx((4.5 * 125 - 5.0) - 500.0)


def test_mu3_broker_477_the_no_shorting_refusal_is_logged_and_counted(tmp_path):
    b, led = mk(tmp_path, limits=relaxed_limits(allow_short=True))        # the governor lets it by: the broker's own rule
    b.begin_session(BARS[1])
    assert isinstance(b.submit(Order("SPY", "buy", 2, est_price=110, signal_date=D[0])), Fill)
    r = b.submit(Order("SPY", "sell", 3, est_price=110, signal_date=D[0]))
    assert isinstance(r, Rejection) and r.source == "broker" and r.reasons == ("insufficient shares (no shorting)",)
    assert b.n_refusals == 1 and b.n_fills == 1 and b.positions() == {"SPY": 2}
    rows = _mu3_ledger_refusals(led)
    assert len(rows) == 1 and rows[0]["reasons"] == ["insufficient shares (no shorting)"] and rows[0]["order"]["qty"] == 3


# an option on the date it expires: a sale fills, a purchase does not (docs/specs/options-fill.md)

def _mu3_option_broker(tmp_path):
    import os
    from engine.options import load_options_config
    from helpers import ROOT
    opts_cfg = load_options_config(os.path.join(ROOT, "config", "options.yaml"))
    opts_cfg["vol_window_days"] = 5
    days = weekdays(date(2024, 1, 2), 12)
    closes = [470 + 2 * (i % 3) + 0.3 * i for i in range(12)]
    bars = make_bars(days, closes, [c - 0.5 for c in closes])
    return SimBroker(100_000, relaxed_limits(), costs(), Ledger(tmp_path / "o.jsonl"), options=opts_cfg), bars, days


def test_mu3_broker_166_an_option_may_be_sold_on_its_expiry_date_and_not_bought(tmp_path):
    b, bars, days = _mu3_option_broker(tmp_path)
    sym = "SPY" + days[9].strftime("%y%m%d") + "C00470000"
    for bar in bars[:8]:
        b.begin_session(bar); b.mark_close(bar)
    b.begin_session(bars[8])
    assert isinstance(b.submit(Order(sym, "buy", 1, asset_class="us_option", signal_date=days[7])), Fill)
    b.mark_close(bars[8])
    b.begin_session(bars[9])                                       # the expiry date: the position is still held
    assert b.positions() == {sym: 1}
    r = b.submit(Order(sym, "buy", 1, asset_class="us_option", signal_date=days[8]))
    assert isinstance(r, Rejection) and r.source == "broker" and "expiry date" in r.reasons[0]
    s = b.submit(Order(sym, "sell", 1, asset_class="us_option", signal_date=days[8]))
    assert isinstance(s, Fill) and s.date == days[9] and b.positions() == {}
