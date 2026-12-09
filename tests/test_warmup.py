"""engine/warmup.py (26.4, A10): the bars a rule needs before its first scored day. Made-up dates only."""
import inspect
import os
import sys
from datetime import date, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import regime, warmup  # noqa: E402
from engine.strategies import RegimeFilter, VolTarget  # noqa: E402

START = date(2026, 12, 3)       # a Thursday; November 2026 is the last completed month, ISO week 49 is running


def days(first, last):
    """Every weekday from `first` to `last`."""
    out, d = [], first
    while d <= last:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def rule(strategy, **kw):
    return {"symbol": "QQQ", "strategy": strategy, **kw}


def test_buy_and_hold_needs_nothing():
    assert warmup.gap(rule("buyhold"), [], START) is None
    assert warmup.gap(rule("buyhold"), [START], START) is None


@pytest.mark.parametrize("months,first_ok,first_short", [
    (10, date(2026, 2, 27), date(2026, 3, 2)),          # ten completed months: Feb to Nov 2026
    (24, date(2024, 12, 2), date(2025, 1, 2)),
    (1, date(2026, 11, 2), date(2026, 12, 1)),
])
def test_trend_needs_its_months_before_the_month_start_is_in(months, first_ok, first_short):
    assert warmup.gap(rule("trend", months=months), days(first_ok, START), START) is None
    g = warmup.gap(rule("trend", months=months), days(first_short, START), START)
    assert g and g.startswith("QQQ: bars too short") and f"{months} completed months" in g, g


def test_trend_default_is_ten_months_and_names_the_month_it_misses():
    g = warmup.gap(rule("trend"), days(date(2026, 3, 2), START), START)
    assert "10 completed months" in g and "2026-02" in g and "2026-03-02" in g, g


def test_momentum_needs_one_month_more_than_its_months():
    r = rule("tsmom", months=12)
    assert warmup.gap(r, days(date(2025, 10, 1), START), START) is None            # Oct 2025 to Nov 2026: 14 months
    assert warmup.gap(r, days(date(2025, 11, 3), START), START) is None            # Nov 2025 to Nov 2026: 13 months
    assert warmup.gap(r, days(date(2025, 12, 1), START), START) is not None        # only 12
    assert warmup.gap(rule("tsmom"), days(date(2025, 12, 1), START), START) is not None     # 12 is the default


def test_weekly_needs_its_weeks_before_the_week_start_is_in():
    r = rule("trend_weekly", weeks=4)
    assert warmup.gap(r, days(date(2026, 11, 2), START), START) is None            # weeks 45 to 48
    g = warmup.gap(r, days(date(2026, 11, 9), START), START)
    assert g and "4 completed weeks" in g and "2026-11-09" in g, g
    assert warmup.gap(rule("trend_weekly"), days(date(2026, 3, 2), START), START) is not None      # 40 weeks


def test_regime_needs_the_closes_behind_one_tag():
    assert RegimeFilter.NEED == max(regime.TREND_DAYS, regime.VOL_DAYS + 1)
    r = rule("regime", regimes=["up-calm"])
    ds = [d for d in days(date(2026, 9, 1), START) if d < START]
    assert warmup.gap(r, ds[-RegimeFilter.NEED:], START) is None
    g = warmup.gap(r, ds[-RegimeFilter.NEED + 1:], START)
    assert g and f"{RegimeFilter.NEED} closes" in g, g


def test_a_vol_target_needs_its_lookback_plus_one_closes_in_completed_weeks():
    assert warmup.VOL_LOOKBACK == inspect.signature(VolTarget).parameters["lookback"].default
    need = warmup.VOL_LOOKBACK + 1
    ds = [d for d in days(date(2026, 9, 1), START) if d < date(2026, 11, 30)]      # 11-30 is the Monday of the running week
    r = rule("buyhold", vol_target=0.15)
    assert warmup.gap(r, ds[-need:], START) is None
    g = warmup.gap(r, ds[-need + 1:], START)
    assert g and f"{need} closes" in g, g
    assert warmup.gap(r, ds[-need:] + [date(2026, 11, 30), date(2026, 12, 1)], START) is None   # running week adds none


def test_a_rule_with_both_reports_the_strategys_gap_first():
    r = rule("trend", months=10, vol_target=0.15)
    g = warmup.gap(r, days(date(2026, 3, 2), START), START)
    assert "completed months" in g


def test_no_bar_before_start_is_a_gap_for_a_rule_that_reads_history():
    g = warmup.gap(rule("trend", months=1), [START], START)
    assert g and "QQQ" in g


def test_a_pair_is_counted_the_same_way():
    r = {"symbol": "BTC/USD", "strategy": "trend_weekly", "weeks": 4}
    every_day = [date(2026, 11, 2) + timedelta(days=i) for i in range(32)]
    assert warmup.gap(r, [d for d in every_day if d < START], START) is None
    assert warmup.gap(r, [d for d in every_day if date(2026, 11, 9) <= d < START], START) is not None
