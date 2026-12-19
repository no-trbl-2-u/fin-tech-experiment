from datetime import date, datetime, timezone

import pytest

from engine.strategies import BuyAndHold, Context, TrendSMA, weights_to_orders
from synth import make_bars, monthly_dates

NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)


def ctx(month_end):
    return Context(NOW, month_end)


def bars_for(month_end_closes, mid=None, upto_mid_of_next=False):
    """Bars on the 15th and 28th of consecutive months from 2020-01. 28th = month-end close."""
    dates, closes = [], []
    for i, c in enumerate(month_end_closes):
        y, m = 2020 + i // 12, i % 12 + 1
        dates += [date(y, m, 15), date(y, m, 28)]
        closes += [mid if mid is not None else c, c]
    if upto_mid_of_next:
        i = len(month_end_closes)
        dates.append(date(2020 + i // 12, i % 12 + 1, 15))
        closes.append(mid)
    return make_bars(dates, closes)


def test_buy_and_hold_always_fully_invested():
    s = BuyAndHold("SPY")
    assert s.target_weights((), ctx(False)) == {"SPY": 1.0}
    assert s.target_weights(bars_for([10, 11]), ctx(True)) == {"SPY": 1.0}


def test_trend_holds_when_last_month_end_above_sma():
    s = TrendSMA("SPY", months=3)
    assert s.target_weights(bars_for([10, 12, 14]), ctx(True)) == {"SPY": 1.0}       # 14 > avg 12


def test_trend_cash_when_last_month_end_below_sma():
    s = TrendSMA("SPY", months=3)
    assert s.target_weights(bars_for([14, 12, 10]), ctx(True)) == {"SPY": 0.0}       # 10 < avg 12


def test_trend_equal_to_sma_is_cash():
    s = TrendSMA("SPY", months=3)
    assert s.target_weights(bars_for([10, 14, 12]), ctx(True)) == {"SPY": 0.0}       # 12 == avg 12, not above


def test_trend_cash_until_enough_month_ends():
    s = TrendSMA("SPY", months=10)
    assert s.target_weights(bars_for([1, 2, 3, 4, 5, 6, 7, 8, 9]), ctx(True)) == {"SPY": 0.0}
    assert s.target_weights(bars_for([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]), ctx(True)) == {"SPY": 1.0}


def test_trend_uses_month_end_closes_only_not_mid_month():
    s = TrendSMA("SPY", months=3)
    # month-end closes rising 10,12,14 but every mid-month close is 1000: SMA must ignore those
    assert s.target_weights(bars_for([10, 12, 14], mid=1000), ctx(True)) == {"SPY": 1.0}
    assert s.target_weights(bars_for([14, 12, 10], mid=1), ctx(True)) == {"SPY": 0.0}


def test_trend_running_month_does_not_count_until_it_ends():
    s = TrendSMA("SPY", months=3)
    # month-ends 10,12,14 -> hold. The 15th of next month crashes to 1: signal must not move.
    b = bars_for([10, 12, 14], mid=1, upto_mid_of_next=True)
    b2 = make_bars([x.date for x in b], [10, 10, 12, 12, 14, 14, 1])
    assert s.target_weights(b2, ctx(False)) == {"SPY": 1.0}
    # the same last bar flagged as a month-end would count: 1 < avg(12,14,1) -> cash
    assert s.target_weights(b2, ctx(True)) == {"SPY": 0.0}


def test_trend_ignores_other_symbols_and_validates_months():
    s = TrendSMA("SPY", months=3)
    other = make_bars([x.date for x in bars_for([1, 1, 1])], [1] * 6, symbol="QQQ")
    assert s.target_weights(other, ctx(True)) == {"SPY": 0.0}
    for bad in (0, -1, True, 2.5):
        with pytest.raises(ValueError):
            TrendSMA("SPY", months=bad)


def test_weights_to_orders_whole_shares_sells_first():
    o = weights_to_orders({"SPY": 1.0}, {}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6), fractional=False)
    assert len(o) == 1 and o[0].side == "buy" and o[0].qty == 9        # 1000/(100*1.005) = 9.95 -> 9
    assert o[0].signal_date == date(2020, 1, 6) and o[0].est_price == 100.0
    o = weights_to_orders({"SPY": 0.0}, {"SPY": 9}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6), fractional=False)
    assert [(x.side, x.qty) for x in o] == [("sell", 9)]
    o = weights_to_orders({"B": 1.0}, {"A": 5}, 1000.0, {"A": 100.0, "B": 50.0}, date(2020, 1, 6), fractional=False)
    assert [x.side for x in o] == ["sell", "buy"]


@pytest.mark.parametrize("w", [{"SPY": 1.5}, {"SPY": -0.1}, {"SPY": 0.6, "QQQ": 0.6}, {"SPY": float("nan")}])
def test_weights_to_orders_rejects_leverage_and_shorts(w):
    with pytest.raises(ValueError):
        weights_to_orders(w, {}, 1000.0, {"SPY": 100.0, "QQQ": 100.0}, date(2020, 1, 6))


def test_weights_to_orders_fractional_default_rounds_down_to_6_decimals():
    o = weights_to_orders({"SPY": 1.0}, {}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6))
    assert len(o) == 1 and o[0].qty == 9.950248            # 9.9502487... floored, not rounded up
    assert o[0].asset_class == "us_equity"


def test_weights_to_orders_fractional_delta_and_liquidation():
    # holding 5, want 9.950248 -> buy the difference; target 0 sells the exact held qty
    o = weights_to_orders({"SPY": 1.0}, {"SPY": 5}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6))
    assert [(x.side, x.qty) for x in o] == [("buy", 4.950248)]
    o = weights_to_orders({"SPY": 0.0}, {"SPY": 1.23456789}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6))
    assert [(x.side, x.qty) for x in o] == [("sell", 1.23456789)]


def test_weights_to_orders_skips_under_one_dollar_and_reports_it():
    skipped = []
    # already holding almost the target: a 0.005-share (about $0.50) top-up is skipped
    o = weights_to_orders({"SPY": 1.0}, {"SPY": 9.945248}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6),
                          on_skip=skipped.append)
    assert o == [] and len(skipped) == 1
    assert skipped[0]["symbol"] == "SPY" and skipped[0]["side"] == "buy" and skipped[0]["notional"] < 1
    # a $0.50 position cannot be sold either (under the $1 minimum)
    skipped.clear()
    o = weights_to_orders({"SPY": 0.0}, {"SPY": 0.005}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6),
                          on_skip=skipped.append)
    assert o == [] and len(skipped) == 1


def test_weights_to_orders_asset_class_is_stamped():
    o = weights_to_orders({"BTC/USD": 0.5}, {}, 1000.0, {"BTC/USD": 50000.0}, date(2020, 1, 6),
                          asset_class="crypto")
    assert o[0].asset_class == "crypto" and o[0].qty == 0.009950


# --- weekly trend (ADR-0028 "weekly signals") ---
from engine.strategies import TrendSMAWeekly  # noqa: E402


def weekly_bars(week_end_closes, mid=100.0):
    """Mon (mid) and Fri (close) bars of consecutive ISO weeks from 2024-01-01 (a Monday)."""
    from datetime import timedelta
    dates, closes = [], []
    for i, c in enumerate(week_end_closes):
        mon = date(2024, 1, 1) + timedelta(weeks=i)
        dates += [mon, mon + timedelta(days=4)]
        closes += [mid, c]
    return make_bars(dates, closes)


def test_weekly_trend_holds_above_and_cash_below():
    s = TrendSMAWeekly("SPY", weeks=3)
    assert s.target_weights(weekly_bars([10, 12, 14]), Context(NOW, False, True)) == {"SPY": 1.0}
    assert s.target_weights(weekly_bars([14, 12, 10]), Context(NOW, False, True)) == {"SPY": 0.0}


def test_weekly_trend_ignores_running_week():
    s = TrendSMAWeekly("SPY", weeks=3)
    # not week-end: the last week (close 30) is still running, so only [14, 12] are complete -> cash
    assert s.target_weights(weekly_bars([14, 12, 30]), Context(NOW, False, False)) == {"SPY": 0.0}
    assert s.target_weights(weekly_bars([14, 12, 30]), Context(NOW, False, True)) == {"SPY": 1.0}


def test_weekly_trend_rejects_bad_weeks():
    for w in (0, -1, 2.5, True):
        with pytest.raises(ValueError):
            TrendSMAWeekly("SPY", weeks=w)


def test_context_week_end_defaults_false():
    assert Context(NOW, True).is_week_end is False


# --- TSMOM and VolTarget (check-in 3 rule changes) ---
from engine.strategies import TSMOM, VolTarget  # noqa: E402


def test_tsmom_compares_with_n_month_ends_ago():
    s = TSMOM("SPY", months=3)
    assert s.target_weights(bars_for([10, 11, 12]), ctx(True)) == {"SPY": 0.0}        # needs 4 month-ends
    assert s.target_weights(bars_for([10, 11, 12, 13]), ctx(True)) == {"SPY": 1.0}    # 13 > 10
    assert s.target_weights(bars_for([13, 14, 15, 12]), ctx(True)) == {"SPY": 0.0}    # 12 < 13


def daily(closes, start=date(2024, 1, 1)):
    from synth import weekdays
    return make_bars(weekdays(start, len(closes)), closes)


def test_vol_target_scales_down_in_volatile_markets_and_rounds_down():
    calm = [100 * (1.0005 ** i) for i in range(60)]                       # ~0 vol
    wild = [100 * (1.03 if i % 2 else 0.97) ** 1 * (1 + 0.0001 * i) for i in range(60)]   # ~48% vol
    v = VolTarget(BuyAndHold("SPY"), target=0.15, lookback=21, step=0.25)
    assert v.target_weights(daily(calm), Context(NOW, False, True)) == {"SPY": 1.0}
    w = v.target_weights(daily(wild), Context(NOW, False, True))["SPY"]
    assert w in (0.0, 0.25) and w < 1.0
    assert v.target_weights(daily(calm[:10]), Context(NOW, False, True)) == {"SPY": 0.0}   # not enough history


def _vol_target_series_and_vol():
    """30 daily closes with returns of about +-1.2% and the annualised sample sd of the last 21, by hand."""
    import math
    import statistics
    closes = [100.0]
    for i in range(29):
        closes.append(closes[-1] * (1 + (0.012 if i % 3 else -0.012) + 0.0002 * (i % 5)))
    rets = [closes[i] / closes[i - 1] - 1 for i in range(len(closes) - 21, len(closes))]
    return closes, statistics.stdev(rets) * math.sqrt(252)


@pytest.mark.parametrize("times,weight", [(0.7, 0.5), (0.99, 0.75), (0.75, 0.75), (1.5, 1.0)])
def test_a47_vol_target_rounds_down_to_its_step(times, weight):
    # 26.20 (PL-B, plant 8: round to nearest): raw weight 0.7 -> 0.5, 0.99 -> 0.75, exactly 0.75 -> 0.75, over 1 -> 1.0
    closes, vol = _vol_target_series_and_vol()
    v = VolTarget(BuyAndHold("SPY"), target=vol * times, lookback=21, step=0.25)
    assert v.scale(daily(closes), Context(NOW, False, True)) == pytest.approx(weight)


def test_vol_target_uses_last_completed_week_only():
    calm = [100 * (1.0005 ** i) for i in range(60)]
    bars = daily(calm)
    v = VolTarget(BuyAndHold("SPY"))
    mid = v.scale(bars, Context(NOW, False, False))
    cut = [b for b in bars if b.date.isocalendar()[:2] != bars[-1].date.isocalendar()[:2]]
    assert mid == v.scale(cut, Context(NOW, False, True))


def test_vol_target_rejects_bad_params():
    for kw in ({"target": 0}, {"target": 3}, {"lookback": 2}, {"step": 0}):
        with pytest.raises(ValueError):
            VolTarget(BuyAndHold("SPY"), **kw)


# --- DualMomentum (plan 15, baseline; rules and sources in docs/specs/strategies.md) ---
def dm_bars(closes_by_symbol, mid=None, upto_mid_of_next=False):
    """Month-end closes per symbol -> one tuple of bars, ordered as run_multi orders them."""
    out = []
    for sym, closes in closes_by_symbol.items():
        b = bars_for(closes, mid=mid, upto_mid_of_next=upto_mid_of_next)
        out += make_bars([x.date for x in b], [x.close for x in b], symbol=sym)
    return tuple(sorted(out, key=lambda b: (b.date, b.symbol)))


def dm(months=3):
    from engine.strategies import DualMomentum
    return DualMomentum(("SPY", "QQQ", "IWM"), "IEF", months=months)


FLAT = [50, 50, 50, 50]
ALL_OUT = {"SPY": 0.0, "QQQ": 0.0, "IWM": 0.0, "IEF": 1.0}
ALL_CASH = {"SPY": 0.0, "QQQ": 0.0, "IWM": 0.0, "IEF": 0.0}


def test_dual_momentum_default_look_back_is_twelve_months():
    from engine.strategies import DualMomentum
    s = DualMomentum(("SPY", "QQQ", "IWM"), "IEF")
    assert s.months == 12 and s.risky == ("SPY", "QQQ", "IWM") and s.out == "IEF"


def test_dual_momentum_holds_the_strongest_risky_symbol():
    # returns over 3 months: SPY +10%, QQQ +30%, IWM +20%
    b = dm_bars({"SPY": [100, 1, 1, 110], "QQQ": [100, 1, 1, 130], "IWM": [100, 1, 1, 120], "IEF": FLAT})
    assert dm().target_weights(b, ctx(True)) == {"SPY": 0.0, "QQQ": 1.0, "IWM": 0.0, "IEF": 0.0}


def test_dual_momentum_ranks_on_return_not_on_price_level():
    # IWM has the highest price but the lowest return
    b = dm_bars({"SPY": [10, 1, 1, 12], "QQQ": [100, 1, 1, 105], "IWM": [900, 1, 1, 901], "IEF": FLAT})
    assert dm().target_weights(b, ctx(True))["SPY"] == 1.0


def test_dual_momentum_goes_to_the_out_symbol_when_the_winner_does_not_pass():
    # the best of the three still lost money: -5%, -10%, -20%
    b = dm_bars({"SPY": [100, 1, 1, 95], "QQQ": [100, 1, 1, 90], "IWM": [100, 1, 1, 80], "IEF": FLAT})
    assert dm().target_weights(b, ctx(True)) == ALL_OUT
    # a return of exactly zero does not pass either (strictly above)
    b = dm_bars({"SPY": [100, 1, 1, 100], "QQQ": [100, 1, 1, 90], "IWM": [100, 1, 1, 80], "IEF": FLAT})
    assert dm().target_weights(b, ctx(True)) == ALL_OUT


def test_dual_momentum_out_symbol_return_plays_no_part():
    # IEF beat every risky symbol, but the winner's return is above zero: the winner is held
    b = dm_bars({"SPY": [100, 1, 1, 101], "QQQ": [100, 1, 1, 90], "IWM": [100, 1, 1, 80], "IEF": [50, 50, 50, 99]})
    assert dm().target_weights(b, ctx(True))["SPY"] == 1.0


def test_dual_momentum_tie_goes_to_the_symbol_listed_first():
    from engine.strategies import DualMomentum
    b = dm_bars({"SPY": [100, 1, 1, 120], "QQQ": [50, 1, 1, 60], "IWM": [100, 1, 1, 110], "IEF": FLAT})
    assert dm().target_weights(b, ctx(True))["SPY"] == 1.0
    w = DualMomentum(("QQQ", "SPY", "IWM"), "IEF", months=3).target_weights(b, ctx(True))
    assert w == {"QQQ": 1.0, "SPY": 0.0, "IWM": 0.0, "IEF": 0.0}


def test_dual_momentum_too_little_history_is_cash():
    # 3 completed month-ends: a 3-month return needs 4
    b = dm_bars({"SPY": [100, 110, 120], "QQQ": [100, 110, 130], "IWM": [100, 110, 115], "IEF": FLAT[:3]})
    assert dm().target_weights(b, ctx(True)) == ALL_CASH
    assert dm().target_weights((), ctx(False)) == ALL_CASH


def test_dual_momentum_running_month_does_not_move_the_signal():
    # month-ends say QQQ. On the 15th of the next month QQQ crashes to 1 and IWM jumps to 1000.
    ends = {"SPY": [100, 1, 1, 110], "QQQ": [100, 1, 1, 130], "IWM": [100, 1, 1, 120], "IEF": FLAT}
    b = list(dm_bars(ends, upto_mid_of_next=True, mid=1))
    last = b[-1].date
    crash = {"SPY": 110, "QQQ": 1, "IWM": 1000, "IEF": 50}
    b = [x for x in b if x.date != last]
    for sym, c in crash.items():
        b += make_bars([last], [c], symbol=sym)
    b = tuple(b)
    assert dm().target_weights(b, ctx(False))["QQQ"] == 1.0
    # the same bars flagged as a month-end do count: IWM is then the winner
    assert dm().target_weights(b, ctx(True))["IWM"] == 1.0


def test_dual_momentum_uses_month_end_closes_not_mid_month_ones():
    ends = {"SPY": [100, 1, 1, 110], "QQQ": [100, 1, 1, 130], "IWM": [100, 1, 1, 120], "IEF": FLAT}
    assert dm().target_weights(dm_bars(ends, mid=5000), ctx(True))["QQQ"] == 1.0


def test_dual_momentum_missing_symbol_is_cash_never_a_ranking_of_the_rest():
    full = {"SPY": [100, 1, 1, 110], "QQQ": [100, 1, 1, 130], "IWM": [100, 1, 1, 120], "IEF": FLAT}
    # a risky symbol with no bars at all
    assert dm().target_weights(dm_bars({k: v for k, v in full.items() if k != "QQQ"}), ctx(True)) == ALL_CASH
    # no bars for the out symbol: cash, even though a winner passes
    assert dm().target_weights(dm_bars({k: v for k, v in full.items() if k != "IEF"}), ctx(True)) == ALL_CASH
    # one risky symbol has no bar in the latest completed month
    b = tuple(x for x in dm_bars(full) if not (x.symbol == "IWM" and (x.date.year, x.date.month) == (2020, 4)))
    assert dm().target_weights(b, ctx(True)) == ALL_CASH
    # one risky symbol has no bar in the month the look-back starts from
    b = tuple(x for x in dm_bars(full) if not (x.symbol == "SPY" and (x.date.year, x.date.month) == (2020, 1)))
    assert dm().target_weights(b, ctx(True)) == ALL_CASH
    # a gap in the middle of the look-back does not matter: only its two ends are read
    b = tuple(x for x in dm_bars(full) if not (x.symbol == "SPY" and (x.date.year, x.date.month) == (2020, 2)))
    assert dm().target_weights(b, ctx(True))["QQQ"] == 1.0


def test_dual_momentum_look_back_is_calendar_months_across_a_year_end():
    # 14 month-ends from 2020-01; months=12 compares 2021-02 with 2020-02
    spy = [100, 100] + [1] * 11 + [150]          # +50% from 2020-02
    qqq = [10, 100] + [1] * 11 + [120]           # +20% from 2020-02 (but x12 from 2020-01)
    iwm = [100, 100] + [1] * 11 + [90]
    b = dm_bars({"SPY": spy, "QQQ": qqq, "IWM": iwm, "IEF": [50] * 14})
    assert dm(months=12).target_weights(b, ctx(True))["SPY"] == 1.0


def test_dual_momentum_weights_are_zero_or_one_and_sum_to_at_most_one_and_repeat():
    cases = [{"SPY": [100, 1, 1, 110], "QQQ": [100, 1, 1, 130], "IWM": [100, 1, 1, 120], "IEF": FLAT},
             {"SPY": [100, 1, 1, 95], "QQQ": [100, 1, 1, 90], "IWM": [100, 1, 1, 80], "IEF": FLAT},
             {"SPY": [100, 110], "QQQ": [100, 130], "IWM": [100, 120], "IEF": FLAT[:2]}]
    for c in cases:
        b = dm_bars(c)
        w = dm().target_weights(b, ctx(True))
        assert list(w) == ["SPY", "QQQ", "IWM", "IEF"]
        assert set(w.values()) <= {0.0, 1.0} and sum(w.values()) <= 1.0
        assert dm().target_weights(tuple(reversed(b)), ctx(True)) == w      # bar order does not matter
        assert dm().target_weights(b, ctx(True)) == w                       # same bars, same answer


def test_dual_momentum_rejects_bad_arguments():
    from engine.strategies import DualMomentum
    for bad in (0, -1, True, 2.5):
        with pytest.raises(ValueError):
            DualMomentum(("SPY", "QQQ"), "IEF", months=bad)
    for risky, out in (((), "IEF"), (("SPY", "SPY"), "IEF"), (("SPY", "IEF"), "IEF"), ("SPY", "IEF")):
        with pytest.raises(ValueError):
            DualMomentum(risky, out)


def test_dual_momentum_is_not_a_rule_the_daily_loop_can_select():
    import engine.paper_rules as pr
    src = open(pr.__file__, encoding="utf-8").read()
    assert "DualMomentum" not in src and "dual" not in src.lower()


# --- TrendSMADaily (plan 15, the btc-trend baseline; rules and source in docs/specs/strategies.md) ---
def every_day(closes, symbol="BTC/USD", first=date(2026, 1, 1)):
    """One bar on every calendar day from `first`, weekends included, as crypto bars are."""
    from datetime import timedelta
    return make_bars([first + timedelta(days=i) for i in range(len(closes))], closes, symbol=symbol)


def tsd(days=3):
    from engine.strategies import TrendSMADaily
    return TrendSMADaily("BTC/USD", days=days)


def test_daily_trend_default_is_200_days():
    from engine.strategies import TrendSMADaily
    s = TrendSMADaily("BTC/USD")
    assert (s.symbol, s.days) == ("BTC/USD", 200)


def test_daily_trend_holds_when_the_latest_close_is_above_the_average_and_cash_below():
    assert tsd().target_weights(every_day([10, 10, 13]), ctx(False)) == {"BTC/USD": 1.0}      # 13 > 11
    assert tsd().target_weights(every_day([10, 13, 10]), ctx(False)) == {"BTC/USD": 0.0}      # 10 < 11


def test_daily_trend_equal_to_the_average_is_cash():
    assert tsd().target_weights(every_day([10, 10, 10]), ctx(False)) == {"BTC/USD": 0.0}


def test_daily_trend_the_latest_close_is_one_of_the_closes_averaged():
    # the last three closes are 1, 11 and 12.5: average 8.17, so 12.5 is above it. Were the latest left
    # out, the average would be (30 + 1 + 11) / 3 = 14 and the answer cash.
    assert tsd().target_weights(every_day([30, 1, 11, 12.5]), ctx(False)) == {"BTC/USD": 1.0}
    assert tsd(days=1).target_weights(every_day([5, 9]), ctx(False)) == {"BTC/USD": 0.0}            # 9 is its own average


def test_daily_trend_is_cash_until_there_are_enough_closes():
    rising = [100 + i for i in range(200)]
    assert tsd(days=200).target_weights(every_day(rising[:199]), ctx(False)) == {"BTC/USD": 0.0}
    assert tsd(days=200).target_weights(every_day(rising), ctx(False)) == {"BTC/USD": 1.0}
    assert tsd().target_weights((), ctx(False)) == {"BTC/USD": 0.0}


def test_daily_trend_reads_every_daily_close_weekends_included_and_only_the_last_days():
    bars = every_day([500, 10, 10, 13])                 # the old 500 is outside the last three closes
    assert {b.date.weekday() for b in every_day([1] * 7)} == set(range(7))
    assert tsd().target_weights(bars, ctx(False)) == {"BTC/USD": 1.0}
    assert tsd(days=4).target_weights(bars, ctx(False)) == {"BTC/USD": 0.0}


def test_daily_trend_does_not_wait_for_a_month_end_or_a_week_end():
    bars = every_day([10, 10, 13])
    answers = {str(tsd().target_weights(bars, Context(NOW, m, w))) for m in (False, True) for w in (False, True)}
    assert answers == {"{'BTC/USD': 1.0}"}


def test_daily_trend_ignores_other_symbols_and_validates_days():
    from engine.strategies import TrendSMADaily
    mixed = tuple(sorted(every_day([10, 10, 13]) + every_day([99, 99, 1], symbol="ETH/USD"), key=lambda b: (b.date, b.symbol)))
    assert tsd().target_weights(mixed, ctx(False)) == {"BTC/USD": 1.0}
    assert tsd().target_weights(every_day([10, 10, 13], symbol="ETH/USD"), ctx(False)) == {"BTC/USD": 0.0}
    for bad in (0, -1, 2.5, True, "200", None):
        with pytest.raises(ValueError):
            TrendSMADaily("BTC/USD", days=bad)


def test_daily_trend_through_the_backtest_buys_at_the_next_bar_after_the_signal():
    """As crypto: the close of day 3 is above the average, and the fill is at day 4's open."""
    from datetime import timedelta
    from engine.backtest import run
    from engine.broker import SimBroker
    from engine.data import SessionClock, build_bar
    from engine.ledger import Ledger
    from helpers import costs, relaxed_limits
    import os
    import tempfile
    clock = SessionClock(asset_class="crypto")
    closes = [10, 10, 9, 13, 14, 15, 5, 5]
    days = [date(2026, 1, 1) + timedelta(days=i) for i in range(len(closes))]
    opens = closes[:1] + closes[:-1]                # a crypto bar opens where the one before closed
    bars = tuple(build_bar("BTC/USD", d, o, max(o, c) + 1, min(o, c) - 1, c, 1000, clock)
                 for d, o, c in zip(days, opens, closes))
    crypto = {"fee_taker_bps": 0, "fee_maker_bps": 0, "half_spread_bps": 0, "slippage_bps": 0}
    with tempfile.TemporaryDirectory() as tmp:
        led = Ledger(os.path.join(tmp, "l.jsonl"))
        curve = run(tsd(), bars, SimBroker(2000.0, relaxed_limits(), costs(crypto=crypto), led), led, days[0],
                    days[-1], asset_class="crypto")
        fills = [r for r in led if r["kind"] == "fill"]
    assert [p.date for p in curve] == days
    assert [(f["payload"]["side"], f["payload"]["date"]) for f in fills] == [
        ("buy", days[4].isoformat()), ("sell", days[7].isoformat())]
    assert curve[3].equity == 2000.0 and curve[5].equity > 2000.0


def test_daily_trend_is_not_a_rule_the_daily_loop_can_select():
    import inspect
    from engine import paper_rules
    assert "TrendSMADaily" not in inspect.getsource(paper_rules)
    assert not {"trend_daily", "btc-trend", "daily"} & set(paper_rules.STRATEGIES)


# --- 24.15: a missing month, a 365-day year, a flat series (A29, A30, A31) ---
def _month_end_bars(closes_by_month, skip=()):
    """One bar on the 28th of consecutive months from 2020-01, leaving out the months in `skip` (index)."""
    dates, closes = [], []
    for i, c in enumerate(closes_by_month):
        if i in skip:
            continue
        dates.append(date(2020 + i // 12, i % 12 + 1, 28))
        closes.append(c)
    return make_bars(dates, closes)


def test_tsmom_holds_cash_when_a_month_in_the_lookback_has_no_bar():
    closes = [200.0, 130.0] + [100.0] * 13 + [120.0]            # 16 months; latest 120 beats 100
    full = _month_end_bars(closes)
    assert TSMOM("SPY", 12).target_weights(full, ctx(True)) == {"SPY": 1.0}      # no gap: unchanged
    gap = _month_end_bars(closes, skip={5})                                       # June 2020 has no bar
    assert TSMOM("SPY", 12).target_weights(gap, ctx(True)) == {"SPY": 0.0}


def test_trend_holds_cash_when_a_month_in_the_window_has_no_bar():
    closes = [10, 10, 10, 10, 10, 30]
    s = TrendSMA("SPY", months=3)
    assert s.target_weights(_month_end_bars(closes), ctx(True)) == {"SPY": 1.0}
    assert s.target_weights(_month_end_bars(closes, skip={4}), ctx(True)) == {"SPY": 0.0}
    # a gap older than the window does not matter
    assert s.target_weights(_month_end_bars(closes, skip={0}), ctx(True)) == {"SPY": 1.0}


def test_vol_target_periods_per_year_for_a_365_day_series():
    from synth import make_bars as mb
    from datetime import timedelta
    ds = [date(2021, 1, 4) + timedelta(days=i) for i in range(40)]
    c = [100.0]
    for i in range(39):
        c.append(c[-1] * (1 + (0.02 if i % 2 else -0.02)))
    bs = mb(ds, c, symbol="BTC/USD")
    cx = Context(NOW, False, True)
    k252 = VolTarget(BuyAndHold("BTC/USD"), target=0.30, step=0.01).scale(bs, cx)
    k365 = VolTarget(BuyAndHold("BTC/USD"), target=0.30, step=0.01, periods=365).scale(bs, cx)
    assert k252 == pytest.approx(0.92)
    assert k365 == pytest.approx(0.76)
    for bad in (0, -1, 1.5, True):
        with pytest.raises(ValueError):
            VolTarget(BuyAndHold("BTC/USD"), periods=bad)


def test_periods_per_year_by_symbol():
    from engine.strategies import periods_per_year
    assert periods_per_year("SPY") == 252
    assert periods_per_year("BTC/USD") == 365


def test_vol_target_of_equal_closes_is_zero_weight():
    flat = daily([100.0] * 40)
    v = VolTarget(BuyAndHold("SPY"))
    assert v.scale(flat, Context(NOW, False, True)) == 0.0
    assert v.target_weights(flat, Context(NOW, False, True)) == {"SPY": 0.0}


# --- VolTarget rebalance frequency (22.1) ---
def _vt_series(n=90):
    # alternating returns whose size grows, so the vol (and the scale) moves from day to day
    out, c = [], 100.0
    for i in range(n):
        c *= 1 + (0.002 + 0.0006 * i) * (1 if i % 2 else -1)
        out.append(c)
    return out


def _vt_scales(v, bars, monthly_ctx):
    """Scale seen at each bar, the context built the way the engine builds it."""
    res = []
    for i in range(len(bars)):
        seen = bars[: i + 1]
        d = seen[-1].date
        nxt = bars[i + 1].date if i + 1 < len(bars) else None
        week_end = nxt is None or nxt.isocalendar()[:2] != d.isocalendar()[:2]
        month_end = nxt is None or (nxt.year, nxt.month) != (d.year, d.month)
        res.append(v.scale(seen, Context(NOW, month_end, week_end)))
    return res


def test_vol_target_monthly_changes_scale_only_on_a_months_last_session():
    bars = daily(_vt_series())
    v = VolTarget(BuyAndHold("SPY"), step=0.01, rebalance="monthly")
    sc = _vt_scales(v, bars, True)
    month_end_idx = [i for i in range(len(bars))
                     if i + 1 == len(bars) or (bars[i + 1].date.year, bars[i + 1].date.month) != (bars[i].date.year, bars[i].date.month)]
    changes = [i for i in range(1, len(bars)) if sc[i] != sc[i - 1]]
    assert changes, "made-up bars must move the scale"
    # the scale changes only ON a month's last session, and is constant from there until the next one
    assert set(changes) <= set(month_end_idx)
    for a, b in zip(month_end_idx, month_end_idx[1:]):
        assert len({sc[j] for j in range(a, b)}) == 1
    # on a month's last session the scale reads that month's closes too
    wk = VolTarget(BuyAndHold("SPY"), step=0.01)
    assert len(set(_vt_scales(wk, bars, False))) > len(set(sc))


def test_vol_target_monthly_drops_the_unfinished_months_closes():
    bars = daily(_vt_series())
    v = VolTarget(BuyAndHold("SPY"), step=0.01, rebalance="monthly")
    last = bars[-1].date
    cut = [b for b in bars if (b.date.year, b.date.month) != (last.year, last.month)]
    assert v.scale(bars, Context(NOW, False, False)) == v.scale(cut, Context(NOW, True, True))


def test_vol_target_weekly_default_is_unchanged():
    bars = daily(_vt_series())
    explicit = VolTarget(BuyAndHold("SPY"), step=0.01, rebalance="weekly")
    default = VolTarget(BuyAndHold("SPY"), step=0.01)
    a, b = _vt_scales(explicit, bars, False), _vt_scales(default, bars, False)
    assert a == b
    # pinned to the pre-change formula: last completed week only, then the volatility rule
    import math
    ref = []
    for i in range(len(bars)):
        seen, d = bars[: i + 1], bars[i].date
        nxt = bars[i + 1].date if i + 1 < len(bars) else None
        we = nxt is None or nxt.isocalendar()[:2] != d.isocalendar()[:2]
        end = len(seen)
        if not we:
            wk = d.isocalendar()[:2]
            while end > 0 and seen[end - 1].date.isocalendar()[:2] == wk:
                end -= 1
        cl = [x.close for x in seen[max(0, end - 22):end]]
        if len(cl) < 22:
            ref.append(0.0)
            continue
        r = [cl[j] / cl[j - 1] - 1 for j in range(1, len(cl))]
        m = sum(r) / len(r)
        vol = math.sqrt(sum((x - m) ** 2 for x in r) / (len(r) - 1) * 252)
        ref.append(math.floor(min(1.0, 0.15 / vol) / 0.01 + 1e-9) * 0.01)
    assert a == ref


def test_vol_target_rejects_bad_rebalance():
    for bad in ("daily", "Monthly", None, True, 1):
        with pytest.raises(ValueError, match="rebalance"):
            VolTarget(BuyAndHold("SPY"), rebalance=bad)


# --- spec 28.1: vol target arithmetic and last-completed-week rule (MU-P, MU-T) ---
def _mu_days(n, start=date(2024, 1, 1)):
    """n consecutive weekdays from a Monday; no exchange calendar (bare containers)."""
    from datetime import timedelta
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def _mu_alt(n, start=100.0):
    """n closes: start, then alternately x1.01 and x0.99 (n - 1 returns, +1% first)."""
    out = [start]
    for i in range(n - 1):
        out.append(out[-1] * (1.01 if i % 2 == 0 else 0.99))
    return out


def _mu_scale(closes, target, week_end=True, **kw):
    v = VolTarget(BuyAndHold("SPY"), target=target, **kw)
    return v.scale(make_bars(_mu_days(len(closes)), closes), Context(NOW, False, week_end))


# Hand working for A1. 22 closes, 21 returns: 11 of +0.01 and 10 of -0.01.
#   sum = 0.01, mean = 0.01/21 = 0.00047619
#   sum of squared deviations = 21 * 0.0001 - 21 * mean^2 = 0.0021 - 0.00000476 = 0.00209524
#   sample variance = 0.00209524 / 20 = 0.000104762, sd = 0.0102353
#   volatility = sd * sqrt(252) = 0.0102353 * 15.8745 = 0.162481
#   raw weight = min(1, target / 0.162481): 0.1625 -> 1.00012 -> 1.0; 0.162 -> 0.99704 and
#   0.16 -> 0.98474, both floor to 0.75 on the 0.25 step.
# Mutant figures: 365 days gives 0.19555 (0.1625 -> 0.83 -> 0.75); divisor n gives 0.158566 and
#   n + 1 less (0.16 -> 1.0); r + mean gives 0.16322 (0.1625 -> 0.75); a shorter or longer window
#   moves the sd (see the prefix test).
@pytest.mark.parametrize("target, want", [(0.1625, 1.0), (0.162, 0.75), (0.16, 0.75)])
def test_mu_p_vol_target_scale_on_moving_prices(target, want):
    assert _mu_scale(_mu_alt(22), target) == want


def test_mu_p_vol_target_needs_lookback_plus_one_closes_and_windows_the_last_lookback_returns():
    assert _mu_scale(_mu_alt(21), 0.1625) == 0.0
    assert _mu_scale(_mu_alt(22), 0.1625) == 1.0
    # Two earlier closes (50, then 100) sit before the 22 alternating closes. The window is
    # the last 22 closes (21 returns), so the +100% jump is outside it: same figures as above.
    closes = [50.0] + _mu_alt(22)
    assert _mu_scale(closes, 0.1625) == 1.0
    # one return fewer (20 returns, 10 up 10 down, mean 0): sd = sqrt(0.002 / 19) = 0.010260,
    # vol 0.162875, 0.1625 / 0.162875 = 0.9977 -> 0.75. A window one bar short gives that.
    assert _mu_scale(_mu_alt(21), 0.1625, lookback=20) == 0.75


def test_mu_p_vol_target_365_periods_is_a_different_scale():
    # vol at 365 days = 0.0102353 * sqrt(365) = 0.19555; 0.1625 / 0.19555 = 0.831 -> 0.75
    assert _mu_scale(_mu_alt(22), 0.1625, periods=365) == 0.75


def _mu_mid_week_bars():
    """33 weekdays (Mon 2024-01-01 to Wed of week 7): calm +-0.1% for 30 bars, then a running
    week of big moves on every one of its three days."""
    calm = [100.0]
    for i in range(29):
        calm.append(calm[-1] * (1.001 if i % 2 == 0 else 0.999))
    last = calm[-1]
    closes = calm + [last * 1.2, last * 1.2 * 0.8, last * 1.2 * 0.8 * 1.25]
    return make_bars(_mu_days(33), closes)


def test_mu_p_vol_target_mid_week_uses_the_last_completed_week_and_only_a_running_week_is_cash():
    bars = _mu_mid_week_bars()
    v = VolTarget(BuyAndHold("SPY"))
    cut = [b for b in bars if b.date.isocalendar()[:2] != bars[-1].date.isocalendar()[:2]]
    assert len(cut) == 30
    # calm bars only: vol ~ 0.001 * sqrt(252) = 0.016, target 0.15 -> full weight
    assert v.scale(cut, Context(NOW, False, True)) == 1.0
    assert v.scale(bars, Context(NOW, False, False)) == 1.0       # mid-week: the running week is out
    # on a week-end the running week counts: three +-20% moves give a volatility far over 0.15
    assert v.scale(bars, Context(NOW, False, True)) == 0.0
    # only bars of the running week (Mon to Wed, one week), mid-week: nothing completed, cash
    one_week = make_bars(_mu_days(3), [100.0, 101.0, 100.0])
    assert v.scale(one_week, Context(NOW, False, False)) == 0.0


def test_mu_t_weekly_trend_mid_week_uses_the_last_completed_weeks():
    s = TrendSMAWeekly("SPY", weeks=3)
    bars = weekly_bars([10, 12, 14, 30])
    # mid-week: the fourth week (30) is still running; [10, 12, 14] -> 14 > 12 -> 1.0
    assert s.week_end_closes(bars, Context(NOW, False, False)) == [10, 12, 14]
    assert s.target_weights(bars, Context(NOW, False, False)) == {"SPY": 1.0}
    # on a week-end all four count: window [12, 14, 30], 30 > 18.67 -> 1.0
    assert s.week_end_closes(bars, Context(NOW, False, True)) == [10, 12, 14, 30]
    assert s.target_weights(bars, Context(NOW, False, True)) == {"SPY": 1.0}


# --- spec 28.2: a holding trimmed in parts is sized as a sell (MU-Q) ---
def test_mu_q_a_partial_trim_is_one_sell_of_exact_size():
    d = date(2024, 1, 2)
    # target 0.5 * 1000 / 100 = 5 shares wanted, 9 held: sell exactly 4
    orders = weights_to_orders({"SPY": 0.5}, {"SPY": 9}, 1000.0, {"SPY": 100.0}, d, buffer=0)
    assert [(o.symbol, o.side, o.qty) for o in orders] == [("SPY", "sell", 4)]
    # the same distance the other way is still one buy of 4: 5 wanted, 1 held
    orders = weights_to_orders({"SPY": 0.5}, {"SPY": 1}, 1000.0, {"SPY": 100.0}, d, buffer=0)
    assert [(o.symbol, o.side, o.qty) for o in orders] == [("SPY", "buy", 4)]


# ---- 26.22 (MU-J): how far back TSMOM looks --------------------------------------------------------------------

def test_mu_j_tsmom_compares_the_last_close_with_the_one_exactly_months_back():
    s = TSMOM("SPY", months=3)
    # eight month-ends; the close 3 back from the last is 150 (above the last, 40); its neighbours are below it
    assert s.target_weights(bars_for([5, 5, 5, 5, 150, 20, 30, 40]), ctx(True)) == {"SPY": 0.0}
    # the same with the close 3 back at 10 (below the last, 40) and its neighbours above it
    assert s.target_weights(bars_for([500, 500, 500, 150, 10, 150, 150, 40]), ctx(True)) == {"SPY": 1.0}
    assert TSMOM("SPY", months=1).target_weights(bars_for([5, 5, 5, 90, 80]), ctx(True)) == {"SPY": 0.0}   # 1 back: 90
    assert TSMOM("SPY", months=1).target_weights(bars_for([500, 500, 500, 70, 80]), ctx(True)) == {"SPY": 1.0}
    # a close exactly equal to the one `months` back is not above it: cash
    assert s.target_weights(bars_for([5, 5, 5, 50, 20, 30, 50]), ctx(True)) == {"SPY": 0.0}
    assert s.target_weights(bars_for([5, 5, 5, 50, 20, 30, 51]), ctx(True)) == {"SPY": 1.0}


# ---- 32.4 (A4): VolTarget's default look-back --------------------------------------------------------------------

def test_mu3_strategies_110_vol_target_built_without_a_lookback_looks_back_21_returns():
    from engine.strategies import periods_per_year
    v = VolTarget(BuyAndHold("SPY"), target=0.15, periods=periods_per_year("SPY"))     # as paper_rules.build builds it
    assert v.lookback == 21
    calm = [100 * (1.0005 ** i) for i in range(30)]
    wk = Context(NOW, False, True)
    assert v.scale(daily(calm[:22]), wk) == 1.0            # 22 closes: 21 returns, enough
    assert v.scale(daily(calm[:21]), wk) == 0.0            # 21 closes: 20 returns, one short


def test_25_32_a_floor_above_the_order_skips_it_and_a_liquidation_is_not_blocked_by_it():
    skipped = []
    # a $2.80 sell (the 2026-12-09 shape) under a $5 floor is skipped and reported
    q = 0.0280
    o = weights_to_orders({"SPY": 1.0}, {"SPY": 9.950248 + q}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6),
                          min_notional=5.0, on_skip=skipped.append)
    assert o == [] and skipped[0]["side"] == "sell" and 2.7 < skipped[0]["notional"] < 2.9
    # the same order under the $1 floor is sent
    o = weights_to_orders({"SPY": 1.0}, {"SPY": 9.950248 + q}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6),
                          min_notional=1.0)
    assert [x.side for x in o] == ["sell"]
    # closing a whole position of $2.80 (target 0) is sent under a $5 floor: skipping it would leave the exit undone
    skipped.clear()
    o = weights_to_orders({"SPY": 0.0}, {"SPY": q}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6),
                          min_notional=5.0, on_skip=skipped.append)
    assert [(x.side, x.qty) for x in o] == [("sell", q)] and skipped == []


def test_25_32_a_floor_under_the_brokers_one_dollar_minimum_is_clamped_to_it():
    """A $0.75 order is never formed: a min_notional below $1 is raised to $1 (the adapter would refuse the order)."""
    for floor in (0.5, 0.0, -3.0):
        skipped = []
        o = weights_to_orders({"SPY": 0.0}, {"SPY": 0.0015}, 2000.0, {"SPY": 500.0}, date(2020, 1, 6),
                              min_notional=floor, on_skip=skipped.append)
        assert o == [] and len(skipped) == 1 and abs(skipped[0]["notional"] - 0.75) < 1e-9
        o = weights_to_orders({"SPY": 0.5}, {"SPY": 0.0}, 2000.0, {"SPY": 500.0}, date(2020, 1, 6), min_notional=floor)
        assert o and o[0].qty * 500.0 >= 1.0


# --- 42.5 (A5): the numbers a weight was made from, from the same helpers as the weight ---
from engine.strategies import DualMomentum, RegimeFilter, Rotate, TrendSMADaily, TrendSMAWeekly  # noqa: E402


def _sum_weight(entries):
    return entries[-1]["weight"]


def test_42_5_buy_and_hold_inputs():
    e = BuyAndHold("SPY").inputs(bars_for([10, 11]), ctx(True))
    assert len(e) == 1 and e[0]["rule"] == "buy_and_hold" and e[0]["weight"] == 1.0 and e[0]["measured"] == {}


def test_42_5_trend_inputs_hold_the_close_and_the_sma_the_weight_used():
    s = TrendSMA("SPY", months=3)
    for closes in ([10, 12, 14], [14, 12, 10], [10, 14, 12], [1, 2]):
        bs = bars_for(closes)
        (e,) = s.inputs(bs, ctx(True))
        assert e["weight"] == s.target_weights(bs, ctx(True))["SPY"]
        assert e["window"] == 3 and e["rule"] == "trend_sma_3m" and e["as_of"] == "2020-%02d-28" % len(closes)
    (e,) = s.inputs(bars_for([10, 12, 14]), ctx(True))
    assert e["measured"] == {"last_close": 14, "sma": 12.0}
    assert e["steps"] == [{"name": "last_close_above_sma", "value": 1.0}]
    (e,) = s.inputs(bars_for([1, 2]), ctx(True))
    assert e["measured"] == {"month_ends_seen": 2} and e["weight"] == 0.0


def test_42_5_every_rule_inputs_weight_equals_its_target_weight():
    bs = weekly_bars([float(10 + i % 7) for i in range(60)])
    for strat in (TrendSMAWeekly("SPY", 4), TrendSMAWeekly("SPY", 100), TrendSMADaily("SPY", 5), TSMOM("SPY", 3),
                  RegimeFilter("SPY", ["up-calm", "up-volatile"]), BuyAndHold("SPY")):
        cx = Context(NOW, True, True)
        entries = strat.inputs(bs, cx)
        assert entries[-1]["weight"] == strat.target_weights(bs, cx)["SPY"]
        assert all(set(e) == {"rule", "as_of", "window", "measured", "steps", "weight"} for e in entries)


def test_42_5_dual_momentum_inputs():
    d = DualMomentum(["SPY", "QQQ"], "BIL", months=1)
    assert d.inputs((), ctx(True))[0]["weight"] == 0.0 and d.inputs((), ctx(True))[0]["measured"] == {}


def test_42_5_vol_target_inputs_say_the_measure_the_cut_and_the_inner_weight():
    closes, vol = _vol_target_series_and_vol()
    v = VolTarget(BuyAndHold("SPY"), target=vol * 0.7, lookback=21, step=0.25)
    cx = Context(NOW, False, True)
    entries = v.inputs(daily(closes), cx)
    assert [e["rule"] for e in entries] == ["buy_and_hold", f"vol_target_{vol * 0.7:g}"]
    e = entries[-1]
    assert e["measured"]["realised_vol"] == pytest.approx(vol)
    assert e["measured"]["target"] == pytest.approx(vol * 0.7)
    assert [s["name"] for s in e["steps"]] == ["raw_scale", "step", "scale_after_step", "inner_weight"]
    assert e["steps"][0]["value"] == pytest.approx(0.7) and e["steps"][2]["value"] == pytest.approx(0.5)
    assert e["weight"] == pytest.approx(0.5) == pytest.approx(v.target_weights(daily(closes), cx)["SPY"])
    assert e["window"] == 21


def test_42_5_vol_target_without_history_has_no_measure_and_zero_weight():
    v = VolTarget(BuyAndHold("SPY"))
    cx = Context(NOW, False, True)
    e = v.inputs(daily([100.0] * 5), cx)[-1]
    assert e["weight"] == 0.0 and "realised_vol" not in e["measured"] and v.scale(daily([100.0] * 5), cx) == 0.0
    assert v.inputs((), cx)[-1]["weight"] == 0.0


def test_42_5_scale_is_the_cut_of_the_measure_for_both_rebalances():
    closes, _ = _vol_target_series_and_vol()
    for reb in ("weekly", "monthly"):
        v = VolTarget(BuyAndHold("SPY"), step=0.01, rebalance=reb)
        for cx in (Context(NOW, False, True), Context(NOW, True, False), Context(NOW, False, False)):
            m = v.measure(daily(closes), cx)
            assert v.scale(daily(closes), cx) == (0.0 if m is None else v.cut(m["raw"]))


def test_42_5_rotate_reports_the_rules_inputs():
    r = Rotate(TrendSMA("SPY", 3), "BIL")
    assert r.inputs(bars_for([10, 12, 14]), ctx(True)) == TrendSMA("SPY", 3).inputs(bars_for([10, 12, 14]), ctx(True))
