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
