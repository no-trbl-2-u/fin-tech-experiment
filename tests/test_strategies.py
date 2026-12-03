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
    o = weights_to_orders({"SPY": 1.0}, {}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6))
    assert len(o) == 1 and o[0].side == "buy" and o[0].qty == 9        # 1000/(100*1.005) = 9.95 -> 9
    assert o[0].signal_date == date(2020, 1, 6) and o[0].est_price == 100.0
    o = weights_to_orders({"SPY": 0.0}, {"SPY": 9}, 1000.0, {"SPY": 100.0}, date(2020, 1, 6))
    assert [(x.side, x.qty) for x in o] == [("sell", 9)]
    o = weights_to_orders({"B": 1.0}, {"A": 5}, 1000.0, {"A": 100.0, "B": 50.0}, date(2020, 1, 6))
    assert [x.side for x in o] == ["sell", "buy"]


@pytest.mark.parametrize("w", [{"SPY": 1.5}, {"SPY": -0.1}, {"SPY": 0.6, "QQQ": 0.6}, {"SPY": float("nan")}])
def test_weights_to_orders_rejects_leverage_and_shorts(w):
    with pytest.raises(ValueError):
        weights_to_orders(w, {}, 1000.0, {"SPY": 100.0, "QQQ": 100.0}, date(2020, 1, 6))
