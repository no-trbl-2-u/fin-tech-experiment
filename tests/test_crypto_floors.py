"""Spec 36, chunk 36.3 (A4): the floors. Eligibility each UTC day from earlier data only. Made-up bars: no network."""
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.intraday import crypto_floors as fl  # noqa: E402
from engine.intraday import crypto_intake as intake  # noqa: E402

DAY = date(2024, 6, 30)
FIRST = DAY - timedelta(days=30)          # the first day of a coin's 30-day window
SLOT_DOLLARS = 300.0                      # 288 bars x 300 = $86,400 a day; so volume below is set per test


def bars_for(days, per_bar_dollars=1000.0, slots=288, skip=()):
    """Bars of the given dates: `slots` bars a day, close 1.0 so volume equals dollars; 288 x 1000 = $288,000 a day."""
    out = []
    for d in days:
        for i in range(slots):
            if i in skip:
                continue
            dt = datetime(d.year, d.month, d.day) + timedelta(minutes=5 * i)
            out.append(NS(dt=dt, close=1.0, volume=per_bar_dollars))
    return out


def window(n=30, end=DAY):
    return [end - timedelta(days=k) for k in range(n, 0, -1)]


def summ(bars):
    return fl.day_summaries(bars)


def test_the_floors_are_the_specs_numbers():
    assert (fl.WARMUP_DAYS, fl.MIN_MEDIAN_DOLLAR_VOLUME, fl.MIN_COVERAGE, fl.SLOTS_PER_DAY, fl.MIN_MEDIAN_ELIGIBLE) == \
        (30, 250_000.0, 0.95, 288, 3)
    assert fl.WARMUP_DAYS * fl.SLOTS_PER_DAY == 8640


def test_day_summaries_sum_close_times_volume_and_count_bars():
    s = summ([NS(dt=datetime(2024, 1, 1, 0, 0), close=2.0, volume=10.0), NS(dt=datetime(2024, 1, 1, 0, 5), close=3.0, volume=5.0),
              NS(dt=datetime(2024, 1, 2, 0, 0), close=1.0, volume=1.0)])
    assert s == {date(2024, 1, 1): (35.0, 2), date(2024, 1, 2): (1.0, 1)}


def test_a_coin_that_clears_every_floor_is_eligible():
    r = fl.check_day(summ(bars_for(window())), DAY)
    assert r["eligible"] and r["reasons"] == [] and r["median_dollar_volume"] == 288_000.0 and r["coverage"] == 1.0


def test_warm_up_needs_thirty_full_prior_days():
    assert not fl.check_day(summ(bars_for(window(29, DAY))), DAY)["eligible"]          # one day short
    r = fl.check_day(summ(bars_for(window(29, DAY))), DAY)
    assert r["reasons"] == ["warm_up"]            # 29 of 30 days is 96.7% of the slots: only the warm-up fails
    assert fl.check_day(summ(bars_for(window(30))), DAY)["warm"]
    assert not fl.check_day(summ(bars_for(window(30))), DAY - timedelta(days=1))["warm"]   # a day earlier: 29 days of history


def test_the_dollar_volume_floor_is_the_median_not_the_mean():
    ok, thin = 1000.0, 100.0                                     # $288,000 and $28,800 a day
    days = window()
    mixed = bars_for(days[:14], thin) + bars_for(days[14:], ok)  # 14 thin days, 16 rich: median rich
    assert fl.check_day(summ(mixed), DAY)["median_dollar_volume"] == 288_000.0
    mixed = bars_for(days[:16], thin) + bars_for(days[16:], ok)  # 16 thin, 14 rich: median thin
    r = fl.check_day(summ(mixed), DAY)
    assert r["median_dollar_volume"] == 28_800.0 and "dollar_volume" in r["reasons"] and not r["eligible"]
    just_under = 250_000.0 / 288 - 0.01
    assert "dollar_volume" in fl.check_day(summ(bars_for(days, just_under)), DAY)["reasons"]
    just_over = 250_000.0 / 288 + 0.01
    assert fl.check_day(summ(bars_for(days, just_over)), DAY)["eligible"]


def test_a_missing_day_counts_as_zero_dollars_in_the_median():
    days = window()
    s = summ(bars_for(days[15:]) + bars_for(days[:1]))        # the last 15 days and the first have bars; 14 days have none
    r = fl.check_day(s, DAY)
    assert r["median_dollar_volume"] == statistics.median([288_000.0] + [0.0] * 14 + [288_000.0] * 15) == 288_000.0
    s = summ(bars_for(days[15:]))                             # 15 days of bars, 15 with none: the median is the mean of the two middle days
    assert fl.check_day(s, DAY)["median_dollar_volume"] == 144_000.0


def test_coverage_is_95_percent_of_the_8640_slots():
    days = window()
    one_short = 8640 - round(0.95 * 8640)                      # 432 slots may be missing
    s = {d: (288_000.0, 288) for d in days}
    s[days[0]] = (288_000.0, 288 - one_short)
    assert fl.check_day(s, DAY)["coverage"] == 0.95 and fl.check_day(s, DAY)["eligible"]
    s[days[0]] = (288_000.0, 288 - one_short - 1)
    r = fl.check_day(s, DAY)
    assert "coverage" in r["reasons"] and not r["eligible"]


def test_a_coin_that_trades_in_bursts_is_not_eligible():
    r = fl.check_day(summ(bars_for(window(), 100000.0, slots=100)), DAY)
    assert r["median_dollar_volume"] >= 250_000.0 and r["coverage"] < 0.95 and r["reasons"] == ["coverage"]


# ---- A4: nothing of the day itself or later changes anything ------------------------------------------------

def test_a_bar_dated_the_day_itself_changes_nothing_in_that_days_eligibility():
    base = bars_for(window())
    without = fl.check_day(summ(base), DAY)
    for extra in (bars_for([DAY], 10**9), bars_for([DAY], 0.0, slots=1), bars_for([DAY], 1.0, slots=288)):
        assert fl.check_day(summ(base + extra), DAY) == without
    # and a coin whose first bar is the day itself is not warm
    assert not fl.check_day(summ(bars_for([DAY], 10**9)), DAY)["eligible"]


def test_bars_of_any_later_day_change_nothing_either():
    base = bars_for(window())
    without = fl.check_day(summ(base), DAY)
    later = bars_for([DAY + timedelta(days=k) for k in range(0, 40)], 10**9)
    assert fl.check_day(summ(base + later), DAY) == without
    assert fl.eligible_coins({"A/USD": summ(base + later)}, DAY) == fl.eligible_coins({"A/USD": summ(base)}, DAY) == ["A/USD"]


def test_a_thin_coin_cannot_be_made_eligible_by_a_later_boom():
    thin = bars_for(window(), 1.0)
    boom = bars_for([DAY + timedelta(days=k) for k in range(40)], 10**9)
    assert fl.eligible_coins({"A/USD": summ(thin + boom)}, DAY) == []
    assert fl.eligible_coins({"A/USD": summ(thin + boom)}, DAY + timedelta(days=31)) == ["A/USD"]    # the boom is now earlier data


def test_eligibility_is_decided_without_rank_or_size_today():
    s = {"A/USD": summ(bars_for(window())), "B/USD": summ(bars_for(window(), 5000.0))}
    for d in (DAY, DAY):
        assert set(fl.eligible_coins(s, d)) == {"A/USD", "B/USD"}


# ---- order, counts and the stop -----------------------------------------------------------------------------

def test_eligible_coins_come_in_sizing_order_larger_median_first_then_a_to_z():
    s = {"ZED/USD": summ(bars_for(window(), 1000.0)), "ABC/USD": summ(bars_for(window(), 1000.0)),
         "BIG/USD": summ(bars_for(window(), 9000.0)), "THIN/USD": summ(bars_for(window(), 1.0))}
    assert fl.eligible_coins(s, DAY) == ["BIG/USD", "ABC/USD", "ZED/USD"]


def test_eligibility_is_worked_out_every_day_and_the_count_is_recorded():
    days = [DAY + timedelta(days=k) for k in range(3)]
    s = {"A/USD": summ(bars_for([FIRST + timedelta(days=k) for k in range(33)])),                                  # DAY-30 .. DAY+2: eligible all three days
         "B/USD": summ(bars_for(window(30)))}                                  # DAY-30 .. DAY-1: its coverage fades after DAY
    by_day = fl.eligibility_by_day(s, days)
    assert set(by_day) == set(days)
    counts = fl.eligible_counts(by_day)
    assert list(counts) == ["2024-06-30", "2024-07-01", "2024-07-02"] and all(isinstance(v, int) for v in counts.values())
    assert counts == {"2024-06-30": 2, "2024-07-01": 2, "2024-07-02": 1}


def test_a_median_under_three_stops_the_run_and_three_does_not():
    ds = [DAY + timedelta(days=k) for k in range(5)]
    two = {d: ["A/USD", "B/USD"] for d in ds}
    three = {d: ["A/USD", "B/USD", "C/USD"] for d in ds}
    with pytest.raises(fl.FloorsError, match="median"):
        fl.check_median(two)
    assert fl.check_median(three) == 3
    mixed = {ds[0]: [], ds[1]: ["A/USD"], ds[2]: ["A/USD"] * 3, ds[3]: ["A/USD"] * 4, ds[4]: ["A/USD"] * 5}
    assert fl.median_eligible(mixed) == 3 and fl.check_median(mixed) == 3
    with pytest.raises(fl.FloorsError):
        fl.median_eligible({})


def test_coins_ever_eligible_and_now_inactive_are_counted():
    ds = [DAY, DAY + timedelta(days=1)]
    by_day = {ds[0]: ["A/USD", "OLD/USD"], ds[1]: ["A/USD"]}
    assert fl.inactive_ever_eligible(by_day, ["OLD/USD", "NEVER/USD"]) == (["OLD/USD"], 1)
    assert fl.inactive_ever_eligible(by_day, []) == ([], 0)


def test_summaries_load_through_the_validating_loader(tmp_path):
    from engine.fetch import _write_pair  # noqa: F401  (the intake writes with it)
    rows = [intake.Bar(datetime(2024, 11, 25, 0, 0) + timedelta(minutes=5 * i), 1.0, 2.0, 1.0, 1.5, 10.0) for i in range(288)]
    folder = intake.folder_of(tmp_path)
    folder.mkdir(parents=True)
    intake._write_5min(rows, intake.path_of("BTC/USD", folder), "BTC/USD", [], None)
    got = fl.summaries_from_folder(["BTC/USD", "NOPE/USD"], folder)
    assert list(got) == ["BTC/USD"] and got["BTC/USD"] == {date(2024, 11, 25): (288 * 15.0, 288)}
    p = intake.path_of("BTC/USD", folder)
    p.write_bytes(p.read_bytes() + b"x")
    with pytest.raises(intake.IntakeError):
        fl.summaries_from_folder(["BTC/USD"], folder)
