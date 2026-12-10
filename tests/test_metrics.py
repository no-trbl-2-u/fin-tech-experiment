import math
from datetime import date, timedelta

import pytest

from engine.metrics import MetricsError, benchmark_curve, compare, compute, max_drawdown
from synth import make_bars


def curve(vals, start=date(2020, 1, 1)):
    return [(start + timedelta(days=i), v) for i, v in enumerate(vals)]


def test_max_drawdown_hand_computed():
    # peak 120 -> trough 90 is 25%; later peak 120 -> trough 80 is 1/3. Worst is 1/3.
    assert max_drawdown([100, 120, 90, 110, 80, 100]) == pytest.approx(1 / 3)
    assert max_drawdown([100, 50, 100]) == pytest.approx(0.5)
    assert max_drawdown([1, 2, 3, 4]) == 0.0
    assert max_drawdown([100, 90, 95, 99]) == pytest.approx(0.10)


def test_total_return_cagr_vol_hand_computed():
    m = compute([(date(2020, 1, 1), 100.0), (date(2021, 1, 1), 121.0)])    # 366 days
    assert m["total_return"] == pytest.approx(0.21)
    assert m["cagr"] == pytest.approx(1.21 ** (365.25 / 366) - 1)
    # returns +10% then -10%: sample sd = sqrt(0.02) ; annualised by sqrt(252)
    m = compute(curve([100, 110, 99]))
    assert m["volatility"] == pytest.approx(math.sqrt(0.02) * math.sqrt(252))
    assert m["max_drawdown"] == pytest.approx(0.10)


def test_compute_rejects_bad_curves():
    with pytest.raises(MetricsError):
        compute(curve([100]))
    with pytest.raises(MetricsError):
        compute(curve([100, 0, 5]))
    with pytest.raises(MetricsError):
        compute([(date(2020, 1, 2), 1.0), (date(2020, 1, 1), 1.0)])


def test_compare_over_identical_dates_gives_differences():
    s, b = curve([100, 110, 120]), curve([100, 90, 100])
    c = compare(s, b)
    assert c["strategy"]["total_return"] == pytest.approx(0.2)
    assert c["benchmark"]["total_return"] == pytest.approx(0.0)
    assert c["difference"]["total_return"] == pytest.approx(0.2)
    assert c["difference"]["max_drawdown"] == pytest.approx(0.0 - 0.1)


def test_compare_refuses_different_dates():
    with pytest.raises(MetricsError):
        compare(curve([100, 110, 120]), curve([100, 110, 120], start=date(2020, 1, 2)))
    with pytest.raises(MetricsError):
        compare(curve([100, 110, 120]), curve([100, 110]))


def test_benchmark_curve_is_scaled_buy_and_hold():
    dates = [date(2020, 1, 6), date(2020, 1, 7), date(2020, 1, 8)]
    bars = make_bars(dates, [50, 100, 75])
    assert benchmark_curve(bars, dates, 1000) == [(dates[0], 1000), (dates[1], 2000), (dates[2], 1500)]
    with pytest.raises(MetricsError):
        benchmark_curve(bars, [date(2020, 2, 1)], 1000)


def test_after_tax_return_taxes_realised_gains_only():
    from engine.metrics import after_tax_return
    assert after_tax_return(1000, 1200, 200, 0.24) == pytest.approx((1200 - 48) / 1000 - 1)
    assert after_tax_return(1000, 1200, 0, 0.24) == pytest.approx(0.2)      # buy-and-hold: nothing sold
    assert after_tax_return(1000, 900, -100, 0.24) == pytest.approx(-0.1)   # losses give no credit
    assert after_tax_return(1000, 1200, 200, 0.0) == pytest.approx(0.2)


def test_after_tax_return_rejects_bad_rate():
    from engine.metrics import MetricsError, after_tax_return
    with pytest.raises(MetricsError):
        after_tax_return(1000, 1200, 200, 1.5)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf"), 0.0, 0, -100.0])
def test_after_tax_return_refuses_a_bad_start_equity(bad):
    from engine.metrics import after_tax_return
    with pytest.raises(MetricsError, match="start_equity"):
        after_tax_return(bad, 110.0, 10.0, 0.2)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), 0.0, -5.0])
def test_a_curve_or_benchmark_with_a_bad_start_equity_is_refused_by_name(bad):
    d0 = date(2020, 1, 6)
    curve = [(d0, bad), (d0 + timedelta(days=1), 100.0)]
    with pytest.raises(MetricsError, match="start equity"):
        compute(curve)
    with pytest.raises(MetricsError, match="start equity"):
        compare(curve, [(d0, 100.0), (d0 + timedelta(days=1), 100.0)])
    bars = make_bars([d0 + timedelta(days=i) for i in range(3)], [100.0, 101.0, 102.0])
    with pytest.raises(MetricsError, match="start equity"):
        benchmark_curve(bars, [b.date for b in bars], bad)


# ---- 26.22 (MU-K): volatility is the sample sd about the mean, whatever the mean ------------------------------

def test_mu_k_volatility_is_the_sample_sd_of_daily_returns_when_their_mean_is_not_zero():
    import statistics
    vals = [100.0, 103.0, 101.0, 106.0, 109.0, 107.0, 112.0]            # returns with a mean near +1.9% a day
    rets = [vals[i + 1] / vals[i] - 1 for i in range(len(vals) - 1)]
    assert abs(statistics.fmean(rets)) > 0.01
    assert compute(curve(vals))["volatility"] == pytest.approx(statistics.stdev(rets) * math.sqrt(252), abs=1e-12)
    assert compute(curve(vals), periods_per_year=365)["volatility"] == pytest.approx(
        statistics.stdev(rets) * math.sqrt(365), abs=1e-12)
    falling = [100.0 * 0.99 ** i * (1.004 if i % 2 else 1.0) for i in range(8)]       # a negative mean
    r2 = [falling[i + 1] / falling[i] - 1 for i in range(len(falling) - 1)]
    assert compute(curve(falling))["volatility"] == pytest.approx(statistics.stdev(r2) * math.sqrt(252), abs=1e-12)
    # two points make one return: no spread to measure, so exactly 0.0 (not 1)
    assert compute(curve([100.0, 110.0]))["volatility"] == 0.0


# ---- 32.1 (table 32.1, rows metrics#137 and metrics#62) --------------------------------------------------------

def test_mu3_metrics_137_two_points_on_one_date_are_refused():
    d = date(2020, 1, 1)
    with pytest.raises(MetricsError, match="strictly ascending"):
        compute([(d, 100.0), (d, 110.0)])
    with pytest.raises(MetricsError, match="strictly ascending"):
        compute([(d, 100.0), (d + timedelta(days=1), 105.0), (d + timedelta(days=1), 110.0)])
    with pytest.raises(MetricsError, match="strictly ascending"):      # and going back is refused as before
        compute([(d + timedelta(days=1), 100.0), (d, 110.0)])


def test_mu3_metrics_62_the_mean_of_the_returns_is_their_sum_over_their_count_on_a_drifting_curve():
    # 100 -> 110 -> 126.5: returns 0.10 and 0.15 (126.5 / 110 = 1.15), mean 0.125.
    # Sample variance = ((0.10 - 0.125)^2 + (0.15 - 0.125)^2) / (2 - 1) = 2 * 0.000625 = 0.00125.
    # Volatility = sqrt(0.00125) * sqrt(252). Under sum * n the mean is 0.5 and the variance 0.2.
    got = compute(curve([100.0, 110.0, 126.5]))["volatility"]
    assert got == pytest.approx(0.0353553390593274 * math.sqrt(252), abs=1e-12)     # sqrt(0.00125) = 0.0353553390593274
    assert got == pytest.approx(0.5612486080160912, abs=1e-12)
