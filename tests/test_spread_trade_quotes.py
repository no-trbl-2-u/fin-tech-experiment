"""Tests for engine/spreadtrade/quotes.py (spec 43, chunk 43.6, A6), with fake clients."""
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from types import SimpleNamespace as NS

import pytest

from engine.spreadtrade import config as sc
from engine.spreadtrade import quotes as q

NOW = datetime(2026, 12, 17, 15, 0, tzinfo=timezone.utc)
CFG = sc.load()
C717, C722 = "SPY270115C00717000", "SPY270115C00722000"
P705, P700 = "SPY270115P00705000", "SPY270115P00700000"


@pytest.fixture(autouse=True)
def _forget_alpaca_py():
    """Other tests assert that alpaca-py is not loaded unless a client needs it: forget what a test here loaded."""
    before = set(sys.modules)
    yield
    for m in set(sys.modules) - before:     # alpaca-py only: numpy and other C extensions cannot be re-imported
        if m == "alpaca" or m.startswith("alpaca."):
            del sys.modules[m]


def lq(sym, bid, ask, age=0.0):
    at = NOW - timedelta(seconds=age)
    return q.LegQuote(sym, D(str(bid)), D(str(ask)), (D(str(bid)) + D(str(ask))) / 2, at, age)


def raw(bid, ask, age=0.0):
    return NS(bid_price=bid, ask_price=ask, timestamp=NOW - timedelta(seconds=age))


class FakeData:
    def __init__(self, res):
        self.res, self.requests = res, []

    def get_option_latest_quote(self, req):
        self.requests.append(req)
        return self.res


class FakeTrading:
    def __init__(self, c):
        self.c, self.asked = c, []

    def get_option_contract(self, s):
        self.asked.append(s)
        return self.c


def test_reader_sends_indicative_feed_both_legs_one_request():
    fd = FakeData({C717: raw(13.95, 14.05, 5), C722: raw(11.15, 11.30)})
    out = q.read_leg_quotes(fd, [C717, C722], NOW)
    assert len(fd.requests) == 1
    r = fd.requests[0]
    assert r.feed == "indicative" and r.feed.value == "indicative"
    assert list(r.symbol_or_symbols) == [C717, C722]
    assert out[C717].mid == D("14.00") and out[C717].age_s == 5 and out[C722].mid == D("11.225")


def test_reader_leaves_out_missing_and_unusable():
    out = q.read_leg_quotes(FakeData({C717: raw(1, 2), C722: NS(bid_price=None, ask_price=1, timestamp=NOW)}),
                            [C717, C722, P705], NOW)
    assert list(out) == [C717]


def test_open_interest_from_contract():
    ft = FakeTrading(NS(open_interest="1200", open_interest_date="2026-12-16"))
    assert q.read_open_interest(ft, C717) == (1200, "2026-12-16") and ft.asked == [C717]
    assert q.read_open_interest(FakeTrading(NS(open_interest=None, open_interest_date=None)), C717) == (None, None)


def test_net_debit_hand_worked():
    n = q.net_quote(lq(C717, 13.95, 14.05), lq(C722, 11.15, 11.30), 5, "debit")
    assert n.net_mid == D("2.775") and n.natural == D("2.90") and n.mark == D("2.775")


def test_net_credit_hand_worked():
    # bought 700 put, sold 705 put: buy back = 705 mid - 700 mid; natural = 705 ask - 700 bid
    n = q.net_quote(lq(P700, 8.15, 8.20), lq(P705, 9.65, 9.70), 5, "credit")
    assert n.net_mid == D("1.50") and n.natural == D("1.55") and n.mark == D("1.50")


def test_kind_is_checked():
    with pytest.raises(ValueError):
        q.net_quote(lq(C717, 1, 2), lq(C722, 1, 2), 5, "sell")


def test_mark_clamps():
    assert q.mark(-0.3, 1) == 0 and q.mark(100, 1) == 1 and q.mark("0.4", 1) == D("0.4")
    n = q.net_quote(lq(C717, 99, 101), lq(C722, 0, 0.02), 1, "debit")
    assert n.mark == 1 and n.net_mid > 1


def test_leg_reasons_missing():
    assert q.leg_reasons(CFG, None, 10_000, NOW) == ["quote_missing"]


def test_leg_reasons_clear():
    assert q.leg_reasons(CFG, lq(C717, 13.95, 14.05), CFG.min_open_interest, NOW) == []


def test_stale_boundary():
    ok = lq(C717, 13.95, 14.05, age=CFG.max_quote_age_s)
    assert q.leg_reasons(CFG, ok, 9999, NOW) == []
    old = lq(C717, 13.95, 14.05, age=CFG.max_quote_age_s + 1)
    assert q.leg_reasons(CFG, old, 9999, NOW) == ["quote_stale"]


def test_crossed_cases():
    for bid, ask in ((2.0, 1.0), (-0.1, 1.0), (0.0, 0.0), (0.0, -1)):
        assert "quote_crossed" in q.leg_reasons(CFG, lq(C717, bid, ask), 9999, NOW)
    assert q.leg_reasons(CFG, lq(C717, 1.0, 1.0), 9999, NOW) == []     # locked, not crossed
    assert q.leg_reasons(CFG, lq(C717, 0.0, 0.05), 9999, NOW) == []   # zero bid, positive ask is fine


def test_width_boundary_frac_and_usd():
    # mid 14.00: 10% is 1.40 wide allowed
    assert q.leg_reasons(CFG, lq(C717, 13.30, 14.70), 9999, NOW) == []
    assert q.leg_reasons(CFG, lq(C717, 13.29, 14.71), 9999, NOW) == ["leg_too_wide"]
    # cheap leg: mid 0.50, 10% is 0.05 so the dollar floor 0.10 governs
    assert q.leg_reasons(CFG, lq(C717, 0.45, 0.55), 9999, NOW) == []
    assert q.leg_reasons(CFG, lq(C717, 0.44, 0.56), 9999, NOW) == ["leg_too_wide"]


def test_open_interest_boundary():
    g = lq(C717, 13.95, 14.05)
    assert q.leg_reasons(CFG, g, CFG.min_open_interest, NOW) == []
    assert q.leg_reasons(CFG, g, CFG.min_open_interest - 1, NOW) == ["open_interest_low"]
    assert q.leg_reasons(CFG, g, None, NOW) == ["open_interest_low"]


def test_net_out_of_bounds():
    w = 5
    ok = q.net_reasons(CFG, "debit", D("2.775"), lq(C717, 13.95, 14.05), lq(C722, 11.15, 11.30), w)
    assert ok == []
    # zero and the width are outside (strict)
    assert q.net_reasons(CFG, "debit", 0, lq(C717, 1, 1), lq(C722, 1, 1), w) == ["net_out_of_bounds"]
    assert "net_out_of_bounds" in q.net_reasons(CFG, "debit", 5, lq(C717, 6, 6), lq(C722, 1, 1), w)
    # the free feed's $100 for a $1-wide spread
    assert "net_out_of_bounds" in q.net_reasons(CFG, "debit", 0.5, lq(C717, 100, 100), lq(C722, 0, 0), 1)
    assert "net_out_of_bounds" in q.net_reasons(CFG, "credit", 0.5, lq(P700, 0, 0), lq(P705, 2, 2), 1)


def test_price_moved_debit_and_credit_boundary():
    w = 5                                     # room = 0.10 x 5 = 0.50
    lo, sh = lq(C717, 13.95, 14.05), lq(C722, 11.15, 11.30)       # net mid 2.775
    assert q.net_reasons(CFG, "debit", D("2.275"), lo, sh, w) == []        # exactly 0.50 above
    assert q.net_reasons(CFG, "debit", D("2.274"), lo, sh, w) == ["price_moved"]
    assert q.net_reasons(CFG, "debit", D("3.5"), lo, sh, w) == []          # moved in our favour
    bl, bs = lq(P700, 8.15, 8.20), lq(P705, 9.65, 9.70)           # buy back 1.50
    assert q.net_reasons(CFG, "credit", D("2.00"), bl, bs, w) == []        # exactly 0.50 below
    assert q.net_reasons(CFG, "credit", D("2.01"), bl, bs, w) == ["price_moved"]
    assert q.net_reasons(CFG, "credit", D("1.0"), bl, bs, w) == []


def bars(n, close, vol):
    return [{"close": close, "volume": vol} for _ in range(n)]


def test_stock_floor():
    assert q.stock_floor_reasons(CFG, "SPY", []) == []                    # ETF: no bars needed
    assert q.stock_floor_reasons(CFG, "AAPL", bars(19, 200, 10**9)) == ["bars_short"]
    assert q.stock_floor_reasons(CFG, "AAPL", bars(20, 200, 10**9)) == []
    ok_vol = int(CFG.min_stock_dollar_volume / 100)
    assert q.stock_floor_reasons(CFG, "XYZ", bars(20, 100, ok_vol)) == []             # exactly at the floor
    assert q.stock_floor_reasons(CFG, "XYZ", bars(20, 100, ok_vol - 1)) == ["stock_volume_low"]
    low = bars(19, 100, 10**9) + [{"close": CFG.min_stock_price - 0.01, "volume": 10**9}]
    assert q.stock_floor_reasons(CFG, "XYZ", low) == ["stock_price_low"]
    at = bars(19, 100, 10**9) + [{"close": CFG.min_stock_price, "volume": 10**9}]
    assert q.stock_floor_reasons(CFG, "XYZ", at) == []


def test_stock_floor_uses_median_and_last_20():
    spike = bars(9, 100, 10**9) + bars(11, 100, 1)        # a few huge days do not lift the median
    assert "stock_volume_low" in q.stock_floor_reasons(CFG, "XYZ", spike)
    old_low = bars(5, 1, 1) + bars(20, 100, 10**9)        # older bars are ignored
    assert q.stock_floor_reasons(CFG, "XYZ", old_low) == []


def test_read_daily_bars_fake():
    class FS:
        def get_stock_bars(self, req):
            self.req = req
            return {"AAPL": [NS(close=1.0, volume=5)]}
    fs = FS()
    assert q.read_daily_bars(fs, "AAPL", NOW) == [{"close": 1.0, "volume": 5}]
    # the whole market's bars, and an end the free plan serves: with no feed and end=now AMZN was refused (2026-12-22)
    assert fs.req.feed.value == "sip"
    end = fs.req.end if fs.req.end.tzinfo else fs.req.end.replace(tzinfo=NOW.tzinfo)
    assert NOW - end >= timedelta(minutes=15)
    with pytest.raises(q.QuoteError):
        q.read_daily_bars(NS(get_stock_bars=lambda r: {}), "AAPL", NOW)


def test_marks_units_quote_stale_and_clamp():
    key_d, key_c, key_x = "SPY|2027-01-15|call|717|722", "SPY|2027-01-15|put|700|705", "SPY|2027-01-15|call|1|2"
    units = {key_d: ("debit", C717, C722, 5), key_c: ("credit", P700, P705, 5), key_x: ("debit", C717, C722, 5)}
    quotes = {C717: lq(C717, 13.95, 14.05), C722: lq(C722, 11.15, 11.30),
              P700: lq(P700, 8.15, 8.20), P705: lq(P705, 9.65, 9.70, age=CFG.max_quote_age_s + 1)}
    prev = {key_c: {"value": 1.4, "long_mid": 8.1, "short_mid": 9.5, "basis": "quote"}}
    m = q.marks_units(CFG, units, quotes, NOW, prev)
    assert m[key_d] == {"value": 2.775, "long_mid": 14.0, "short_mid": 11.225, "basis": "quote"}
    assert m[key_c] == {"value": 1.4, "long_mid": 8.1, "short_mid": 9.5, "basis": "stale"}     # stale: previous kept
    assert m[key_x]["basis"] == "quote"                                                       # same legs, fresh
    # no quote at all and no previous
    m2 = q.marks_units(CFG, {key_c: units[key_c]}, {}, NOW, None)
    assert m2[key_c] == {"value": None, "long_mid": None, "short_mid": None, "basis": "stale"}
    # a wild net is clamped to the width
    wild = q.marks_units(CFG, {key_d: ("debit", C717, C722, 1)},
                         {C717: lq(C717, 100, 100), C722: lq(C722, 0, 0.01)}, NOW)
    assert wild[key_d]["value"] == 1.0
