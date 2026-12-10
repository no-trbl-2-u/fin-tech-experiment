from datetime import date, timedelta

import pytest

from engine.backtest import run
from engine.broker import SimBroker
from engine.data import ClockGate
from engine.governor import load_limits
from engine.ledger import Ledger
from engine.strategies import BuyAndHold, TrendSMA
from helpers import LIMITS_PATH, costs, relaxed_limits
from synth import make_bars, monthly_dates, weekdays

MD = monthly_dates(14)                                    # 15th and 28th of 14 months
CLOSES = []
for m in range(14):                                       # up for 6 months, then down
    c = round(100 + 0.2 * m if m < 6 else 101 - 0.6 * (m - 5), 2)
    CLOSES += [c, c]
OPENS = [round(c + 0.1, 2) for c in CLOSES]   # small gap: sizing buffer covers it
BARS = make_bars(MD, CLOSES, opens=OPENS)


def setup(tmp_path, limits=None, cost=None, cash=10_000):
    led = Ledger(tmp_path / "l.jsonl")
    return SimBroker(cash, limits or relaxed_limits(), cost or costs(), led), led


def fills(led):
    return [r["payload"] for r in led if r["kind"] == "fill"]


def test_buy_and_hold_fills_at_second_session_open_not_first(tmp_path):
    b, led = setup(tmp_path)
    curve = run(BuyAndHold("SPY"), BARS, b, led, MD[0], MD[-1])
    f = fills(led)
    assert len(f) == 1
    assert f[0]["date"] == MD[1].isoformat() and f[0]["signal_date"] == MD[0].isoformat()
    assert f[0]["price"] == OPENS[1] == f[0]["bar_open"]
    assert len(curve) == len(BARS) and curve[0].equity == 10_000
    assert led.verify() == (True, None)


def test_equity_curve_tracks_holdings(tmp_path):
    b, led = setup(tmp_path)
    curve = run(BuyAndHold("SPY"), BARS, b, led, MD[0], MD[-1])
    shares = fills(led)[0]["qty"]
    cash = 10_000 - shares * OPENS[1]
    assert curve[-1].equity == pytest.approx(cash + shares * CLOSES[-1])


def test_start_end_window_is_respected(tmp_path):
    b, led = setup(tmp_path)
    curve = run(BuyAndHold("SPY"), BARS, b, led, MD[4], MD[9])
    assert curve[0].date == MD[4] and curve[-1].date == MD[9] and len(curve) == 6
    with pytest.raises(ValueError):
        run(BuyAndHold("SPY"), BARS, b, led, date(2030, 1, 1), date(2030, 2, 1))


def test_trend_buys_next_open_after_third_month_end_and_only_after_month_ends(tmp_path):
    b, led = setup(tmp_path)
    run(TrendSMA("SPY", months=3), BARS, b, led, MD[0], MD[-1])
    f = fills(led)
    assert f[0]["side"] == "buy" and f[0]["signal_date"] == "2020-03-28"
    assert f[0]["date"] == "2020-04-15" and f[0]["price"] == OPENS[MD.index(date(2020, 4, 15))]
    assert len(f) >= 2 and f[-1]["side"] == "sell"        # downtrend takes it back to cash
    for x in f:                                           # signals only on month-end sessions
        assert x["signal_date"].endswith("-28") and x["date"].endswith("-15")
    assert b.positions() == {}


def test_strategy_only_sees_bars_known_at_the_simulated_time(tmp_path):
    seen = []

    class Spy:
        def target_weights(self, bars, ctx):
            seen.append((bars[-1].date, max(x.known_at for x in bars), ctx.now, len(bars)))
            return {"SPY": 0.0}

    b, led = setup(tmp_path)
    run(Spy(), BARS, b, led, MD[0], MD[-1])
    assert [s[0] for s in seen] == MD                     # on day k the newest bar it sees is day k
    assert all(newest <= now for _, newest, now, _ in seen)
    assert [s[3] for s in seen] == list(range(1, len(MD) + 1))


def test_month_end_flag_given_to_strategy(tmp_path):
    flags = {}

    class Spy:
        def target_weights(self, bars, ctx):
            flags[bars[-1].date] = ctx.is_month_end
            return {"SPY": 0.0}

    b, led = setup(tmp_path)
    run(Spy(), BARS, b, led, MD[0], MD[-1])
    assert flags[date(2020, 1, 28)] and not flags[date(2020, 1, 15)]
    assert not flags[MD[-1]]                              # last bar of data is never flagged


def test_governor_refusals_in_a_run_are_logged_and_no_trade_happens(tmp_path):
    limits = dict(load_limits(LIMITS_PATH))
    limits.pop("max_order_pct", None)
    limits["max_order_usd"] = 200                         # small dollar cap refuses the full-weight buy
    b, led = setup(tmp_path, limits=limits)
    curve = run(BuyAndHold("SPY"), BARS, b, led, MD[0], MD[-1])
    kinds = [r["kind"] for r in led]
    assert "refusal" in kinds and "fill" not in kinds
    assert b.n_refusals == 1 and b.n_fills == 0
    assert curve[-1].equity == 10_000 == b.cash()


def test_costs_reduce_ending_equity(tmp_path):
    (tmp_path / "a").mkdir()
    b0, l0 = setup(tmp_path / "a")
    c0 = run(BuyAndHold("SPY"), BARS, b0, l0, MD[0], MD[-1])
    (tmp_path / "b").mkdir()
    b1, l1 = setup(tmp_path / "b", cost=costs(half_spread_bps=25, slippage_bps=25))
    c1 = run(BuyAndHold("SPY"), BARS, b1, l1, MD[0], MD[-1])
    assert c1[-1].equity < c0[-1].equity


def test_pending_orders_after_last_session_are_noted_not_filled(tmp_path):
    b, led = setup(tmp_path)
    run(BuyAndHold("SPY"), BARS, b, led, MD[0], MD[0])    # single session: signal, no next open
    kinds = [r["kind"] for r in led]
    assert kinds == ["decision", "note"] and b.positions() == {}


# --- run_multi + Rotate (ADR-0028 "bonds when out") ---
from engine.backtest import run_multi  # noqa: E402
from engine.data import DataError  # noqa: E402
from engine.strategies import Rotate  # noqa: E402

IEF = make_bars(MD, [50.0] * len(MD), symbol="IEF")


def test_rotate_holds_alt_when_rule_says_cash(tmp_path):
    b, led = setup(tmp_path)
    curve = run_multi(Rotate(TrendSMA("SPY", 3), "IEF"), {"SPY": BARS, "IEF": IEF}, b, led, MD[0], MD[-1])
    f = fills(led)
    syms = [(x["symbol"], x["side"]) for x in f]
    assert ("IEF", "buy") in syms and ("SPY", "buy") in syms and ("SPY", "sell") in syms
    assert all(x["date"] > x["signal_date"] for x in f)                   # never fills on its own bar
    assert len(curve) == len(MD)
    pos = b.positions()
    assert pos.get("IEF", 0) > 0 and pos.get("SPY", 0) == 0               # ends in the down leg: bonds
    assert led.verify() == (True, None)


def test_run_multi_refuses_missing_bar(tmp_path):
    b, led = setup(tmp_path)
    with pytest.raises(DataError):
        run_multi(BuyAndHold("SPY"), {"SPY": BARS, "IEF": IEF[:-3]}, b, led, MD[0], MD[-1])


def test_27_12_a22_run_multi_refuses_feeds_on_different_clocks_before_any_order(tmp_path):
    from dataclasses import replace
    from datetime import timedelta
    late = tuple(replace(x, known_at=x.known_at + timedelta(hours=7)) if x.date == MD[2] else x for x in IEF)
    b, led = setup(tmp_path)
    with pytest.raises(DataError) as e:
        run_multi(BuyAndHold("SPY"), {"SPY": BARS, "IEF": late}, b, led, MD[0], MD[-1])
    assert "IEF" in str(e.value) and MD[2].isoformat() in str(e.value) and "known_at" in str(e.value)
    assert list(led) == []                                              # no decision, no order, no fill


def test_27_12_a22_feeds_on_one_clock_still_run(tmp_path):
    b, led = setup(tmp_path)
    run_multi(BuyAndHold("SPY"), {"SPY": BARS, "IEF": IEF}, b, led, MD[0], MD[-1])
    assert fills(led)


def test_rotate_rejects_same_symbol():
    with pytest.raises(ValueError):
        Rotate(TrendSMA("SPY", 3), "SPY")


def test_switch_buy_not_refused_after_gap_down(tmp_path):
    # SPY rises then falls; on every session open SPY gaps 5% below the prior close.
    closes = [c for c in CLOSES]
    opens = [round(c * 0.95, 2) for c in closes]
    spy = make_bars(MD, closes, opens=opens)
    lim = dict(relaxed_limits())
    lim["max_position_pct"] = 25
    lim["index_etf_symbols"] = ["SPY", "IEF"]
    b, led = setup(tmp_path, limits=lim)
    run_multi(Rotate(TrendSMA("SPY", 3), "IEF"), {"SPY": spy, "IEF": IEF}, b, led, MD[0], MD[-1])
    assert not [r for r in led if r["kind"] == "refusal"]
    assert b.positions().get("IEF", 0) > 0


# --- DualMomentum through run_multi (plan 15.2) ---
from engine.strategies import DualMomentum  # noqa: E402

DM_SYMS = ("SPY", "QQQ", "IWM")


def dm_feeds(after=None):
    """14 months of made-up bars. Month-end closes: QQQ leads for 8 months, then all three fall.
    `after`: (date, {symbol: factor}) multiplies closes on later dates (to prove they are not read)."""
    path = {"SPY": lambda m: 100 + 1.0 * m if m < 8 else 108 - 6.0 * (m - 7),
            "QQQ": lambda m: 100 + 3.0 * m if m < 8 else 124 - 9.0 * (m - 7),
            "IWM": lambda m: 100 + 0.5 * m if m < 8 else 104 - 5.0 * (m - 7),
            "IEF": lambda m: 50.0}
    feeds = {}
    for sym, f in path.items():
        closes = []
        for m in range(14):
            closes += [round(f(m), 2)] * 2
        if after:
            cut, k = after
            closes = [c * k.get(sym, 1) if d > cut else c for d, c in zip(MD, closes)]
        feeds[sym] = make_bars(MD, closes, symbol=sym)
    return feeds


def decisions(led):
    return [(r["payload"]["sim_date"], r["payload"]["targets"]) for r in led if r["kind"] == "decision"]


def test_dual_momentum_runs_through_run_multi_like_any_rule(tmp_path):
    b, led = setup(tmp_path)
    curve = run_multi(DualMomentum(DM_SYMS, "IEF", months=3), dm_feeds(), b, led, MD[0], MD[-1])
    f = fills(led)
    assert [(x["symbol"], x["side"]) for x in f] == [("QQQ", "buy"), ("QQQ", "sell"), ("IEF", "buy")]
    assert f[0]["signal_date"] == "2020-04-28" and f[0]["date"] == "2020-05-15"     # 4th month-end, next open
    for x in f:                                                                    # month-end signals only
        assert x["signal_date"].endswith("-28") and x["date"] > x["signal_date"]
    assert b.positions().keys() == {"IEF"} and len(curve) == len(MD)
    assert decisions(led)[0] == ("2020-01-15", {"SPY": 0.0, "QQQ": 0.0, "IWM": 0.0, "IEF": 0.0})
    assert led.verify() == (True, None)


def test_dual_momentum_orders_meet_the_governor_like_any_rule(tmp_path):
    # the real limits file's 25% position cap, with only SPY exempt: the full-weight QQQ buy is refused
    lim = relaxed_limits(max_position_pct=25, index_etf_symbols=["SPY"])
    b, led = setup(tmp_path, limits=lim)
    curve = run_multi(DualMomentum(DM_SYMS, "IEF", months=3), dm_feeds(), b, led, MD[0], MD[-1])
    assert b.n_refusals >= 1 and b.n_fills == 0 and curve[-1].equity == 10_000
    ref = [r["payload"] for r in led if r["kind"] == "refusal"]
    assert [(x["source"], x["order"]["symbol"]) for x in ref] == [("governor", "QQQ"), ("governor", "IEF")]
    assert all("max_position_pct" in x["reasons"][0] for x in ref)


def test_dual_momentum_decision_ignores_bars_after_the_decision_time(tmp_path):
    cut = date(2020, 8, 28)
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    ba, la = setup(tmp_path / "a")
    run_multi(DualMomentum(DM_SYMS, "IEF", months=3), dm_feeds(), ba, la, MD[0], MD[-1])
    bb, lb = setup(tmp_path / "b")
    # after the cut QQQ collapses and IWM soars: nothing decided up to the cut may change
    run_multi(DualMomentum(DM_SYMS, "IEF", months=3),
              dm_feeds(after=(cut, {"QQQ": 0.1, "IWM": 10})), bb, lb, MD[0], MD[-1])
    upto = lambda led: [x for x in decisions(led) if x[0] <= cut.isoformat()]  # noqa: E731
    assert upto(la) == upto(lb) and len(upto(la)) >= 2
    assert decisions(la) != decisions(lb)                                    # the later bars do matter later


def test_dual_momentum_run_is_deterministic(tmp_path):
    out = []
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        b, led = setup(tmp_path / name)
        curve = run_multi(DualMomentum(DM_SYMS, "IEF", months=3), dm_feeds(), b, led, MD[0], MD[-1])
        out.append(([p.equity for p in curve], decisions(led), [(x["symbol"], x["qty"]) for x in fills(led)]))
    assert out[0] == out[1]


def test_dual_momentum_missing_bar_for_one_symbol_stops_the_run(tmp_path):
    feeds = dm_feeds()
    feeds["IWM"] = feeds["IWM"][:-3]
    b, led = setup(tmp_path)
    with pytest.raises(DataError):
        run_multi(DualMomentum(DM_SYMS, "IEF", months=3), feeds, b, led, MD[0], MD[-1])


# -- 24.18: whole-share backtests buy after a gap up and after a switch (A34, A35) ------------------

def _setup_whole(tmp_path, cash=10_000):
    led = Ledger(tmp_path / "w.jsonl")
    return SimBroker(cash, relaxed_limits(), costs(), led, fractional=False), led


def _setup_frac(tmp_path, cash=10_000):
    led = Ledger(tmp_path / "f.jsonl")
    return SimBroker(cash, relaxed_limits(), costs(), led, fractional=True), led


def test_whole_share_buy_and_hold_buys_after_gap_up_a35(tmp_path):
    ds = weekdays(date(2021, 1, 4), 10)
    closes = [100.0 + i for i in range(10)]
    opens = list(closes)
    opens[1] = 102.0                                  # +2% over the signal close, past the 0.5% allowance
    bars = make_bars(ds, closes, opens=opens)
    b, led = _setup_whole(tmp_path)
    curve = run(BuyAndHold("SPY"), bars, b, led, ds[0], ds[-1], fractional=False)
    f = fills(led)
    assert len(f) == 1 and f[0]["date"] == ds[1].isoformat() and f[0]["qty"] == int(f[0]["qty"])
    assert f[0]["qty"] == 98 and f[0]["qty"] * f[0]["price"] <= 10_000   # floor(10000 / 102 after costs)
    assert not [r for r in led if r["kind"] == "refusal"]
    assert curve[-1].equity > 10_000 * 0.98 * 109 / 102


def test_fractional_backtest_unchanged_by_gap_a35(tmp_path):
    ds = weekdays(date(2021, 1, 4), 10)
    closes = [100.0 + i for i in range(10)]
    opens = list(closes)
    opens[1] = 102.0
    bars = make_bars(ds, closes, opens=opens)
    b, led = _setup_frac(tmp_path)
    curve = run(BuyAndHold("SPY"), bars, b, led, ds[0], ds[-1])
    f = fills(led)
    assert len(f) == 1
    # the pre-existing fractional path: one clipped buy, no whole-share note
    assert not [r for r in led if r["kind"] == "note" and r["payload"].get("msg") == "whole-share buy cut to cash at the open"]
    assert f[0]["qty"] * f[0]["price"] <= 10_000
    assert curve[-1].equity == pytest.approx(b.cash() + f[0]["qty"] * closes[-1])


class _Switch:
    def target_weights(self, bars, ctx):
        n = len({x.date for x in bars})
        return {"A": 1.0, "B": 0.0} if n < 3 else {"A": 0.0, "B": 1.0}


def test_whole_share_switch_buy_cut_to_whole_shares_a34(tmp_path):
    from engine.backtest import run_multi
    ds = weekdays(date(2021, 1, 4), 6)
    a = make_bars(ds, [100, 100, 100, 90, 90, 90], opens=[100, 100, 100, 90, 90, 90], symbol="A")
    bb = make_bars(ds, [33] * 6, symbol="B")
    b, led = _setup_whole(tmp_path)
    run_multi(_Switch(), {"A": a, "B": bb}, b, led, ds[0], ds[-1], fractional=False)
    assert not [r for r in led if r["kind"] == "refusal"]
    fl = fills(led)
    buys_b = [x for x in fl if x["symbol"] == "B" and x["side"] == "buy"]
    assert len(buys_b) == 1 and buys_b[0]["qty"] == int(buys_b[0]["qty"]) and buys_b[0]["qty"] > 0
    assert buys_b[0]["qty"] == 273                    # cash 9010 after the sells, 33 a share
    assert b.positions() == {"B": 273}
    notes = [r["payload"] for r in led if r["kind"] == "note"]
    assert any(n.get("msg") == "whole-share buy cut to cash at the open" for n in notes)


def test_whole_share_buy_subtracts_flat_commission_a35(tmp_path):
    ds = weekdays(date(2021, 1, 4), 6)
    closes = [100.0] * 6
    opens = list(closes)
    opens[1] = 101.00999897979901
    bars = make_bars(ds, closes, opens=opens)
    led = Ledger(tmp_path / "c.jsonl")
    b = SimBroker(10_000, relaxed_limits(), costs(commission_usd=1.0), led, fractional=False)
    run(BuyAndHold("SPY"), bars, b, led, ds[0], ds[-1], fractional=False)
    f = fills(led)
    assert len(f) == 1 and f[0]["side"] == "buy" and f[0]["qty"] == 98
    assert b.cash() >= 0
    assert not [r for r in led if r["kind"] == "refusal"]


def test_whole_share_buy_with_costs_and_gap_up_keeps_cash_non_negative_a35(tmp_path):
    ds = weekdays(date(2021, 1, 4), 6)
    closes = [100.0] * 6
    opens = list(closes)
    opens[1] = 103.0                                  # gap up past the allowance
    bars = make_bars(ds, closes, opens=opens)
    led = Ledger(tmp_path / "k.jsonl")
    cost = costs(half_spread_bps=5.0, slippage_bps=5.0, commission_usd=2.0)
    b = SimBroker(10_000, relaxed_limits(), cost, led, fractional=False)
    run(BuyAndHold("SPY"), bars, b, led, ds[0], ds[-1], fractional=False)
    f = fills(led)
    assert len(f) == 1 and f[0]["side"] == "buy" and f[0]["qty"] > 0
    assert b.cash() >= 0
    assert not [r for r in led if r["kind"] == "refusal"]


def test_broker_commission_accessor():
    b = SimBroker(1000, relaxed_limits(), costs(commission_usd=1.5), None)
    assert b.commission() == 1.5 and b.commission("crypto") == 0.0


# ---- 26.22 (MU-G): the week-end flag inside the simulator ----------------------------------------------------

def _weekly_bars():
    """Five weeks of weekdays from Monday 2021-01-04, then the next Monday. Each week's last close is 10, 12, 14, 11, 15;
    on the other days of weeks 4 and 5 the close is 1, so a rule that reads the running week would flip mid-week."""
    ds = [date(2021, 1, 4) + timedelta(days=7 * (i // 5) + i % 5) for i in range(26)]      # Mon to Fri, no holidays
    weekend = {4: 10, 9: 12, 14: 14, 19: 11, 24: 15}               # session index -> that week's last close
    closes = [weekend.get(i, 1 if 15 <= i < 25 else 100) for i in range(26)]
    return ds, make_bars(ds, closes)


def _decision_dates(led):
    return [r["payload"]["sim_date"] for r in led if r["kind"] == "decision"]


def test_mu_g_run_moves_a_weekly_rule_only_on_the_last_session_of_a_week(tmp_path):
    from engine.strategies import TrendSMAWeekly
    ds, bars = _weekly_bars()
    b, led = setup(tmp_path)
    run(TrendSMAWeekly("SPY", weeks=2), bars, b, led, ds[0], ds[-1])
    # first session (no target yet), then only Fridays where the target moves: W2 [10,12] up, W4 [14,11] down, W5 [11,15] up
    assert _decision_dates(led) == [ds[0].isoformat(), ds[9].isoformat(), ds[19].isoformat(), ds[24].isoformat()]
    assert all(date.fromisoformat(d).weekday() == 4 for d in _decision_dates(led)[1:])


def test_mu_g_run_multi_moves_a_weekly_rule_only_on_the_last_session_of_a_week(tmp_path):
    from engine.backtest import run_multi
    from engine.strategies import TrendSMAWeekly
    ds, bars = _weekly_bars()
    b, led = setup(tmp_path)
    run_multi(TrendSMAWeekly("SPY", weeks=2), {"SPY": bars}, b, led, ds[0], ds[-1])
    assert _decision_dates(led) == [ds[0].isoformat(), ds[9].isoformat(), ds[19].isoformat(), ds[24].isoformat()]


# ---- 32.4 (A4): severity 3 pins on run_multi's guards and sizing buffer ------------------------------------------

class _Halves:
    """Half in A, half in B, from the first decision on: two buys and no sell."""
    def target_weights(self, bars, ctx):
        return {"A": 0.5, "B": 0.5}


def _mu3_costs():
    return costs(half_spread_bps=10, slippage_bps=5)             # the runner's sizing buffer is 0.0015 on top of 0.005


def test_mu3_backtest_13_22_run_multi_with_no_session_between_the_dates_raises(tmp_path):
    b, led = setup(tmp_path)
    with pytest.raises(ValueError, match="no sessions between start and end"):
        run_multi(BuyAndHold("SPY"), {"SPY": BARS, "IEF": IEF}, b, led, date(2030, 1, 1), date(2030, 2, 1))
    with pytest.raises(ValueError, match="no sessions between start and end"):
        run_multi(BuyAndHold("SPY"), {"SPY": BARS}, b, led, MD[5], MD[2])         # an end before the start
    assert list(led) == []


def test_mu3_backtest_26_run_multi_cuts_a_buy_to_cash_only_after_a_sell(tmp_path):
    ds = weekdays(date(2021, 1, 4), 5)
    a = make_bars(ds, [100.0] * 5, opens=[100.0, 103.0, 100.0, 100.0, 100.0], symbol="A")    # A gaps up 3% at the first fill
    bb = make_bars(ds, [50.0] * 5, symbol="B")
    b, led = setup(tmp_path, cost=_mu3_costs())
    run_multi(_Halves(), {"A": a, "B": bb}, b, led, ds[0], ds[-1])
    notes = [r["payload"] for r in led if r["kind"] == "note"]
    assert not [n for n in notes if n.get("msg") == "switch buy cut to cash after sells"]    # no sell came first
    assert [(f["symbol"], f["side"]) for f in fills(led)] == [("A", "buy"), ("B", "buy")]


def test_mu3_backtest_59_62_116_run_multi_cuts_a_buy_after_a_sell_to_cash_over_price_with_the_buffer_added(tmp_path):
    ds = weekdays(date(2021, 1, 4), 6)
    a = make_bars(ds, [100, 100, 100, 90, 90, 90], opens=[100, 100, 100, 90, 90, 90], symbol="A")   # A gaps down 10%
    bb = make_bars(ds, [33.0] * 6, symbol="B")
    b, led = setup(tmp_path, cost=_mu3_costs())
    run_multi(_Switch(), {"A": a, "B": bb}, b, led, ds[0], ds[-1])
    from engine.strategies import floor_qty
    fl = fills(led)
    a_buy, a_sell = [f for f in fl if f["symbol"] == "A" and f["side"] == "buy"][0], \
                    [f for f in fl if f["symbol"] == "A" and f["side"] == "sell"][0]
    cash_after_sell = 10_000 - a_buy["qty"] * a_buy["price"] + a_sell["qty"] * a_sell["price"]
    room = floor_qty(cash_after_sell / (33.0 * (1 + 0.005 + 0.0015)))       # est price, the 0.5% allowance and the cost margin
    cut = [r["payload"] for r in led if r["kind"] == "note" and r["payload"].get("msg") == "switch buy cut to cash after sells"]
    assert len(cut) == 1 and cut[0]["symbol"] == "B" and cut[0]["qty"] == room and cut[0]["sized_qty"] > room
    b_buy = [f for f in fl if f["symbol"] == "B" and f["side"] == "buy"]
    assert len(b_buy) == 1 and b_buy[0]["qty"] == room
    assert not [r for r in led if r["kind"] == "refusal"]


def test_mu3_backtest_52_143_run_multi_sizes_orders_with_the_cost_margin_added_to_the_allowance(tmp_path):
    ds = weekdays(date(2021, 1, 4), 5)
    spy = make_bars(ds, [100.0] * 5)
    b, led = setup(tmp_path, cost=_mu3_costs())
    run_multi(BuyAndHold("SPY"), {"SPY": spy, "IEF": make_bars(ds, [50.0] * 5, symbol="IEF")}, b, led, ds[0], ds[-1])
    from engine.strategies import floor_qty
    [f] = fills(led)
    assert f["qty"] == floor_qty(10_000 / (100.0 * (1 + 0.005 + 0.0015)))
