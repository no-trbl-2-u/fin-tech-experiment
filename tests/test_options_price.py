"""The model price for calls and puts (plan 05.2, acceptance A3)."""
import math
from datetime import date, timedelta

import pytest

from engine.governor import _OCC, _key
from engine.options import (Contract, OptionsError, annual_rate, bs_price, intrinsic, model_price, parse_occ,
                            premium_vol, realised_vol, years_to_expiry)
from synth import make_bars, weekdays


# -- the symbol --------------------------------------------------------------------------------------------------
def test_parse_occ_compact_and_padded_are_one_contract():
    a = parse_occ("SPY240315C00500000")
    b = parse_occ("SPY   240315C00500000")
    assert a == b == Contract("SPY", date(2024, 3, 15), "C", 500.0)
    assert parse_occ("spy240315p00512500") == Contract("SPY", date(2024, 3, 15), "P", 512.5)


@pytest.mark.parametrize("sym", ["SPY", "SPY240315X00500000", "SPY241315C00500000", "SPY240315C00000000",
                                 "TOOLONGX240315C00500000", "", None, 123])
def test_parse_occ_refuses_what_is_not_a_contract(sym):
    with pytest.raises(OptionsError):
        parse_occ(sym)


def test_parse_occ_agrees_with_the_governor_pattern():
    for s in ("SPY240315C00500000", "BRK.B240621P00400000", "QQQ   241115C00450000"):
        assert _OCC.match(_key(s))
        parse_occ(s)


# -- Black-Scholes against published values ----------------------------------------------------------------------
def test_hull_example_call_and_put():
    # Hull, Options, Futures and Other Derivatives: S=42, K=40, r=10%, vol=20%, T=0.5 -> c=4.76, p=0.81
    assert bs_price("C", 42, 40, 0.5, 0.10, 0.20) == pytest.approx(4.7594, abs=1e-4)
    assert bs_price("P", 42, 40, 0.5, 0.10, 0.20) == pytest.approx(0.8086, abs=1e-4)


def test_at_the_money_one_year_textbook_values():
    # S=K=100, r=5%, vol=20%, T=1: c=10.4506, p=5.5735 (standard textbook figures)
    assert bs_price("C", 100, 100, 1.0, 0.05, 0.20) == pytest.approx(10.4506, abs=1e-4)
    assert bs_price("P", 100, 100, 1.0, 0.05, 0.20) == pytest.approx(5.5735, abs=1e-4)


@pytest.mark.parametrize("s,k,t,r,v", [(42, 40, 0.5, 0.1, 0.2), (100, 120, 0.1, 0.0, 0.5), (500, 480, 45 / 365, 0.05, 0.13),
                                       (10, 11, 2.0, 0.03, 0.9)])
def test_put_call_parity(s, k, t, r, v):
    c, p = bs_price("C", s, k, t, r, v), bs_price("P", s, k, t, r, v)
    assert c - p == pytest.approx(s - k * math.exp(-r * t), abs=1e-9)


@pytest.mark.parametrize("s,k", [(110, 100), (100, 100), (90, 100)])
def test_zero_days_is_the_intrinsic_value(s, k):
    assert bs_price("C", s, k, 0.0, 0.05, 0.3) == max(s - k, 0)
    assert bs_price("P", s, k, 0.0, 0.05, 0.3) == max(k - s, 0)
    c = Contract("SPY", date(2024, 3, 15), "C", k)
    assert model_price(c, s, date(2024, 3, 15), [], 0.05, 20) == max(s - k, 0)    # expiry day: no volatility needed


def test_zero_volatility_is_the_discounted_intrinsic_value():
    assert bs_price("C", 100, 95, 1.0, 0.05, 0.0) == pytest.approx(100 - 95 * math.exp(-0.05))
    assert bs_price("P", 100, 95, 1.0, 0.05, 0.0) == 0.0


@pytest.mark.parametrize("args", [("X", 100, 100, 1, 0, 0.2), ("C", 0, 100, 1, 0, 0.2), ("C", 100, -1, 1, 0, 0.2),
                                  ("C", 100, 100, float("nan"), 0, 0.2), ("C", 100, 100, 1, 0, -0.1),
                                  ("C", True, 100, 1, 0, 0.2)])
def test_bad_inputs_are_refused(args):
    with pytest.raises(OptionsError):
        bs_price(*args)


# -- volatility and rate -----------------------------------------------------------------------------------------
def test_realised_vol_of_alternating_returns():
    a = 0.01
    closes = [100.0]
    for i in range(20):
        closes.append(closes[-1] * math.exp(a if i % 2 == 0 else -a))
    want = a * math.sqrt(20 / 19 * 252)          # mean 0, sample variance 20 a^2 / 19
    assert realised_vol(closes, 20) == pytest.approx(want)
    assert realised_vol([1.0, 50.0] + closes, 20) == pytest.approx(want)     # only the last 21 closes count


def test_realised_vol_needs_window_plus_one_closes():
    with pytest.raises(OptionsError):
        realised_vol([100.0] * 20, 20)
    assert realised_vol([100.0] * 21, 20) == 0.0
    with pytest.raises(OptionsError):
        realised_vol([100.0] * 20 + [0.0], 20)


def test_annual_rate_and_years():
    assert annual_rate(None) == 0.0
    assert annual_rate(0.0002) == pytest.approx(252 * math.log(1.0002))
    assert years_to_expiry(date(2024, 1, 1), date(2024, 1, 31)) == pytest.approx(30 / 365)
    assert years_to_expiry(date(2024, 2, 1), date(2024, 1, 31)) == 0.0


# -- a model price from the underlying's bars ---------------------------------------------------------------------
def test_model_price_from_bars_is_black_scholes_on_their_realised_vol():
    days = weekdays(date(2024, 1, 2), 22)
    closes = [470 + 3 * math.sin(i) for i in range(22)]
    bars = make_bars(days, closes)
    today = days[-1] + timedelta(days=1)
    hist = [b.close for b in bars if b.date < today]
    vol = realised_vol(hist, 20)
    assert 0 < vol < 1
    call = Contract("SPY", date(2024, 3, 15), "C", 470.0)
    put = Contract("SPY", date(2024, 3, 15), "P", 470.0)
    t = years_to_expiry(today, call.expiry)
    assert model_price(call, 471.0, today, hist, 0.05, 20) == pytest.approx(bs_price("C", 471, 470, t, 0.05, vol))
    assert model_price(put, 471.0, today, hist, 0.05, 20) == pytest.approx(bs_price("P", 471, 470, t, 0.05, vol))
    assert intrinsic("C", 471, 470) == 1 and intrinsic("P", 471, 470) == 0


# -- the volatility premium (plan 05.6) ---------------------------------------------------------------------------
def test_premium_vol_times_or_plus_points():
    assert premium_vol(0.15) == pytest.approx(0.15)                    # no premium: realised itself
    assert premium_vol(0.15, 0.2, "mult") == pytest.approx(0.18)
    assert premium_vol(0.15, 0.02, "add") == pytest.approx(0.17)       # two volatility points
    assert premium_vol(0.0, 0.02, "add") == pytest.approx(0.02)


@pytest.mark.parametrize("args", [(0.15, 0.1, "both"), (0.15, -0.01, "add"), (-0.1, 0.1, "mult"),
                                  (0.15, float("nan"), "mult"), (0.15, True, "add")])
def test_premium_vol_refuses_bad_inputs(args):
    with pytest.raises(OptionsError):
        premium_vol(*args)


@pytest.mark.parametrize("kind,premium", [("mult", 0.13), ("add", 0.01425)])
def test_model_price_prices_at_the_raised_volatility(kind, premium):
    days = weekdays(date(2024, 1, 2), 22)
    hist = [470 + 3 * math.sin(i) for i in range(22)]
    today = days[-1] + timedelta(days=1)
    vol = premium_vol(realised_vol(hist, 20), premium, kind)
    t = years_to_expiry(today, date(2024, 3, 15))
    for right in ("C", "P"):
        c = Contract("SPY", date(2024, 3, 15), right, 470.0)
        got = model_price(c, 471.0, today, hist, 0.05, 20, premium, kind)
        assert got == pytest.approx(bs_price(right, 471, 470, t, 0.05, vol))
        assert got > model_price(c, 471.0, today, hist, 0.05, 20)     # more volatility, dearer option


def test_compact_occ_is_the_one_key_of_a_contract():
    from engine.options import OptionsError, compact_occ
    for s in ("SPY240315C00500000", "SPY   240315C00500000", "spy 240315c00500000"):
        assert compact_occ(s) == "SPY240315C00500000"
    with pytest.raises(OptionsError):
        compact_occ("SPY")


# ---- 32.7 (A8): the severity 3 survivors of 32.6's run in engine/options.py ---------------------------------

def test_mu3_options_216_realised_vol_on_returns_that_do_not_average_zero():
    # closes 100, 102, 101, 104, 103: log returns 0.0198026273, -0.0098522964, 0.0292703823, -0.0096619109;
    # mean 0.0073897006; sample variance (n - 1 = 3) 0.000406962966; vol = sqrt(var * 252) = 0.3202415767.
    # #216 (r + mean) gives a larger figure (the mean is not zero).
    assert realised_vol([100, 102, 101, 104, 103], 4) == pytest.approx(0.3202415767, abs=1e-9)


@pytest.mark.parametrize("daily", [float("nan"), float("inf"), True, "0.0001", -1, -2.0])
def test_mu3_options_32_93_94_annual_rate_refuses_what_is_not_a_daily_rate(daily):
    # Taken on the review of PR 180 (plot-review-priority). A NaN would also be refused later by bs_price, but a
    # bool reads as 1 (a 100% day) and -1 crashes in log1p with ValueError: annual_rate must refuse each itself.
    with pytest.raises(OptionsError, match="daily rate"):
        annual_rate(daily)
