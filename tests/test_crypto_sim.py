"""Spec 36, chunk 36.4 (A5): the replay of a range breakout on a UTC day, one test per entry and exit case on
made-up bars, each with its fill; and the stock replay unchanged by the day-shape extension.

The 60-minute range is 00:00 to 00:55: high 102, low 98, so the stop is 100.00. A trigger is a bar that closes above 102 and
closes at or before 23:30; the entry is the next bar's open. With an entry at 103 the risk R is 3.
"""
import hashlib
import random
from datetime import time

import pytest

from engine.intraday import clock, crypto_clock as cc, sim
from engine.intraday.sim import Bar, SimError

SHAPE60 = cc.day_shape(60)


def t(h, m):
    return time(h, m)


def flat_bar(p):
    return Bar(p, p, p, p)


def day(overrides=None, fill=101.0, range_bars=None):
    """Every slot a quiet bar at `fill`; the range bars hold 98 to 102; `overrides` (slot -> Bar or None to drop)."""
    bars = {s: flat_bar(fill) for s in cc.slots()}
    for s in cc.range_slots(240):                       # inside the 98 to 102 range, so a longer range keeps it
        bars[s] = flat_bar(100.5)
    bars[t(0, 0)] = Bar(100.0, 101.0, 99.0, 100.0)
    bars[t(0, 5)] = Bar(100.0, 102.0, 98.0, 101.0)
    for slot, bar in (range_bars or {}).items():
        bars[slot] = bar
    for slot, bar in (overrides or {}).items():
        if bar is None:
            bars.pop(slot, None)
        else:
            bars[slot] = bar
    return bars


TRIGGER = {t(10, 0): Bar(101.5, 103.5, 101.0, 103.0)}      # closes at 103, above 102
ENTRY = 103.0


def run(overrides=None, target_r=2, range_minutes=60, **kw):
    o = {**TRIGGER, t(10, 5): Bar(ENTRY, 103.2, 102.9, 103.0)}      # a quiet entry bar unless overridden
    o.update(overrides or {})
    return sim.simulate_day(day(o, **kw), None, range_minutes, target_r, day_shape=cc.day_shape(range_minutes))


# ---- entry ----

def test_entry_is_the_next_bars_open_after_the_trigger_closes():
    r = run({t(10, 5): Bar(ENTRY, 103.4, 102.9, 103.2)})
    tr = r.trade
    assert r.skip is None
    assert (tr.entry_time, tr.entry) == (t(10, 5), 103.0)
    assert tr.stop == 100.0                               # midpoint of 98 and 102
    assert tr.target == pytest.approx(103.0 + 2 * 3.0)


def test_the_range_is_the_first_l_minutes_of_the_utc_day():
    # a high at 01:00 is outside the 60-minute range: the range high stays 102
    r = run({t(1, 0): Bar(101.0, 120.0, 101.0, 101.0), t(10, 0): Bar(101.5, 103.5, 101.0, 103.0)})
    assert r.trade.entry_time == t(10, 5) and r.trade.stop == 100.0
    # the same bar inside a 120-minute range lifts the high: the stop moves to the new midpoint (98+120)/2 = 109
    r2 = run({t(1, 0): Bar(101.0, 120.0, 101.0, 101.0), t(12, 0): Bar(110.0, 125.0, 110.0, 121.0),
              t(12, 5): Bar(121.0, 121.5, 120.5, 121.0)}, range_minutes=120)
    assert r2.trade.stop == 109.0 and r2.trade.entry_time == t(12, 5)


def test_the_trigger_is_the_first_bar_to_close_above_the_range_high_not_at_it():
    r = run({t(10, 0): Bar(101.0, 102.0, 101.0, 102.0), t(10, 5): Bar(102.0, 104.0, 102.0, 103.5),
             t(10, 10): Bar(103.6, 103.8, 103.5, 103.7)})
    assert r.trade.entry_time == t(10, 10) and r.trade.entry == 103.6


def test_a_bar_just_after_the_range_may_trigger():
    r = run({t(1, 0): Bar(101.0, 103.5, 101.0, 103.0), t(1, 5): Bar(103.0, 103.2, 102.9, 103.0), t(10, 0): None})
    assert r.trade.entry_time == t(1, 5)


def test_a_bar_that_closes_above_the_high_inside_the_range_does_not_trigger():
    # 00:55 is a range bar of the 60-minute range, so it only lifts the range; the first bar after it is 01:00
    r = run({t(0, 55): Bar(101.0, 105.0, 101.0, 104.0), t(10, 0): None}, range_minutes=60)
    assert r.skip == sim.NO_TRIGGER and r.trade is None


def test_the_last_trigger_bar_is_the_2325_bar_which_closes_at_2330():
    last = {t(23, 25): Bar(101.5, 103.5, 101.0, 103.0), t(23, 30): Bar(103.0, 103.2, 102.9, 103.1), t(10, 0): None,
            t(10, 5): None}
    r = run(last)
    assert r.trade.entry_time == t(23, 30) and r.trade.entry == 103.0
    late = {t(23, 30): Bar(101.5, 103.5, 101.0, 103.0), t(23, 35): Bar(103.0, 103.2, 102.9, 103.1), t(10, 0): None,
            t(10, 5): None}
    r2 = run(late)
    assert r2.trade is None and r2.skip == sim.NO_TRIGGER


def test_no_trigger_is_counted():
    r = run({t(10, 0): None, t(10, 5): None})
    assert (r.trade, r.skip) == (None, sim.NO_TRIGGER)


def test_a_missing_entry_bar_ends_the_day_with_no_trade():
    r = run({t(10, 5): None, t(11, 0): Bar(101.0, 105.0, 101.0, 104.0)})     # a later breakout is not taken
    assert (r.trade, r.skip) == (None, sim.ENTRY_BAR_MISSING)


def test_entry_at_or_below_the_stop_is_no_trade_and_ends_the_day():
    r = run({t(10, 5): Bar(100.0, 103.2, 99.0, 103.0), t(11, 0): Bar(101.0, 105.0, 101.0, 104.0)})
    assert (r.trade, r.skip) == (None, sim.ENTRY_AT_OR_BELOW_STOP)


def test_a_stop_under_005_percent_of_the_entry_is_no_trade():
    # entry 100.03, stop 100.00: 0.03% of the price
    r = run({t(10, 0): Bar(101.0, 103.0, 100.0, 102.5), t(10, 5): Bar(100.03, 100.5, 100.01, 100.2)})
    assert (r.trade, r.skip) == (None, sim.STOP_TOO_TIGHT)


def test_a_missing_range_bar_or_00_bar_is_counted_and_not_refilled():
    assert run(range_bars=None, overrides={t(0, 30): None}).skip == sim.RANGE_BAR_MISSING
    assert run(overrides={t(0, 0): None}).skip == sim.NO_OPEN_BAR
    # a 240-minute range needs bars to 03:55
    assert run({t(3, 55): None}, range_minutes=240).skip == sim.RANGE_BAR_MISSING
    assert run({t(3, 55): None}, range_minutes=60).skip is None


def test_stop_is_rounded_down_to_the_cent_for_a_coin_over_a_dollar():
    bars = day({t(0, 5): Bar(100.0, 102.337, 98.115, 101.0), t(10, 0): Bar(101.5, 103.5, 101.0, 103.0),
                t(10, 5): Bar(103.0, 103.2, 102.9, 103.0)})
    r = sim.simulate_day(bars, None, 60, 2, day_shape=SHAPE60)
    assert r.trade.stop == 100.22                      # (102.337 + 98.115) / 2 = 100.226, floored to the cent


def test_stop_of_a_coin_under_a_dollar_keeps_eight_significant_digits():
    bars = {s: flat_bar(0.0123) for s in cc.slots()}
    for slot in cc.range_slots(60):
        bars[slot] = flat_bar(0.0105)
    bars[t(0, 0)] = Bar(0.0100, 0.0110, 0.0100, 0.0105)
    bars[t(0, 5)] = Bar(0.0105, 0.0112345678, 0.0098765432, 0.0105)
    bars[t(10, 0)] = Bar(0.0115, 0.0125, 0.0113, 0.0120)
    bars[t(10, 5)] = Bar(0.0121, 0.0122, 0.0120, 0.0121)
    r = sim.simulate_day(bars, None, 60, 2, day_shape=SHAPE60)
    assert r.trade.stop == 0.010555555             # (0.0112345678 + 0.0098765432) / 2 = 0.010555555500, floored
    assert (r.trade.entry_time, r.trade.entry) == (t(1, 5), 0.0123)    # the quiet 0.0123 bars close above the range high


# ---- exits ----

def test_target_one_r_fills_at_the_target():
    r = run({t(10, 10): Bar(103.0, 106.5, 102.9, 106.0)}, target_r=1)
    tr = r.trade
    assert (tr.exit_time, tr.exit, tr.outcome) == (t(10, 10), 106.0, sim.TARGET)


def test_target_two_r_is_twice_the_risk_away():
    r = run({t(10, 10): Bar(103.0, 109.5, 102.9, 109.0)}, target_r=2)
    assert (r.trade.exit, r.trade.outcome) == (109.0, sim.TARGET)


def test_the_stop_fills_at_the_stop():
    r = run({t(10, 10): Bar(103.0, 103.5, 99.5, 100.5)})
    tr = r.trade
    assert (tr.exit_time, tr.exit, tr.outcome) == (t(10, 10), 100.0, sim.STOP)


def test_a_bar_that_touches_both_stop_and_target_takes_the_stop():
    r = run({t(10, 10): Bar(103.0, 112.0, 99.0, 105.0)})
    assert (r.trade.exit, r.trade.outcome) == (100.0, sim.STOP)


def test_an_open_below_the_stop_fills_at_the_open():
    r = run({t(10, 10): Bar(98.5, 103.0, 97.0, 99.0)})
    assert (r.trade.exit, r.trade.outcome) == (98.5, sim.GAP_STOP)


def test_an_open_at_or_above_the_target_fills_at_the_target():
    r = run({t(10, 10): Bar(112.0, 113.0, 99.0, 100.0)}, target_r=2)          # the low is under the stop: open first
    assert (r.trade.exit, r.trade.outcome) == (109.0, sim.TARGET)


def test_the_entry_bars_own_high_and_low_count():
    r = run({t(10, 5): Bar(ENTRY, 104.0, 99.0, 100.5)})
    assert (r.trade.exit_time, r.trade.exit, r.trade.outcome) == (t(10, 5), 100.0, sim.STOP)


def test_nothing_is_held_past_the_2355_bar_which_fills_at_its_open():
    r = run({t(23, 55): Bar(103.7, 104.0, 100.5, 101.0)})
    tr = r.trade
    assert (tr.exit_time, tr.exit, tr.outcome) == (t(23, 55), 103.7, sim.FLAT)


def test_the_flat_bar_at_the_stop_or_through_it_stops_out_there():
    r = run({t(23, 55): Bar(100.0, 104.0, 100.0, 101.0)})
    assert (r.trade.exit, r.trade.outcome) == (100.0, sim.STOP)
    r2 = run({t(23, 55): Bar(99.0, 104.0, 99.0, 101.0)})
    assert (r2.trade.exit, r2.trade.outcome) == (99.0, sim.GAP_STOP)


def test_the_flat_bar_at_or_over_the_target_fills_at_the_target():
    r = run({t(23, 55): Bar(110.0, 111.0, 109.0, 110.0)}, target_r=2)
    assert (r.trade.exit, r.trade.outcome) == (109.0, sim.TARGET)


def test_a_missing_flat_bar_exits_at_the_last_close_seen():
    r = run({t(23, 55): None, t(23, 50): Bar(103.5, 103.9, 103.4, 103.8)})
    tr = r.trade
    assert (tr.exit_time, tr.exit, tr.outcome) == (t(23, 50), 103.8, sim.FLAT_MISSING_BAR)


def test_a_missing_bar_fills_nothing():
    r = run({t(10, 10): None, t(10, 15): Bar(103.0, 103.5, 99.5, 100.5)})
    assert (r.trade.exit_time, r.trade.outcome) == (t(10, 15), sim.STOP)


def test_one_trade_a_day_a_second_breakout_is_not_taken():
    r = run({t(10, 10): Bar(103.0, 103.5, 99.5, 100.5), t(11, 0): Bar(101.0, 105.0, 101.0, 104.0),
             t(11, 5): Bar(104.0, 104.5, 103.5, 104.0)})
    assert r.trade.exit_time == t(10, 10)


def test_the_day_ends_flat_whatever_happens():
    for fill in (103.1, 130.0, 60.0):             # breakouts at 01:00 that hold, run away or fall back to the stop
        r = run({t(10, 5): Bar(ENTRY, 103.2, 102.9, 103.0)}, fill=fill)
        assert r.trade is not None and r.trade.exit_time <= t(23, 55)


# ---- refusals ----

def test_a_bar_off_the_grid_or_of_the_new_york_only_day_is_refused():
    bars = day()
    bars[t(10, 3)] = flat_bar(101.0)
    with pytest.raises(SimError):
        sim.simulate_day(bars, None, 60, 2, day_shape=SHAPE60)


def test_a_bad_bar_is_refused():
    bars = day({t(10, 0): Bar(101.0, 100.0, 102.0, 101.0)})
    with pytest.raises(SimError):
        sim.simulate_day(bars, None, 60, 2, day_shape=SHAPE60)


def test_target_and_range_must_match_the_shape():
    with pytest.raises(SimError):
        sim.simulate_day(day(), None, 60, 3, day_shape=SHAPE60)
    with pytest.raises(SimError):
        sim.simulate_day(day(), None, 120, 2, day_shape=SHAPE60)


def test_the_midnight_bars_have_no_new_york_session_in_the_default_replay():
    # without a day shape the stock rules apply: a 00:00 bar is not a slot of a New York day
    with pytest.raises(SimError):
        sim.simulate_day({t(0, 0): flat_bar(10.0)}, time(16, 0), 15, 2)


# ---- the stock replay is unchanged by the extension ----

def _stock_day(seed, close):
    rng = random.Random(seed)
    price, bars = round(rng.uniform(5, 80), 2), {}
    for s in clock.slots(close):
        if rng.random() < 0.03:
            continue
        o = price
        c = round(max(0.5, o * (1 + rng.gauss(0, 0.004))), 2)
        hi = round(max(o, c) * (1 + abs(rng.gauss(0, 0.002))), 2)
        lo = round(min(o, c) * (1 - abs(rng.gauss(0, 0.002))), 2)
        bars[s] = Bar(o, hi, lo, c)
        price = c
    return bars


def test_stock_results_on_a_fixed_set_of_made_up_bars_are_byte_for_byte_unchanged():
    """1,800 results (300 made-up days, a seventh of them 1:00 pm closes, the six stock versions) as they were before the
    day shape existed: their reprs hash to the value taken from the unextended code."""
    out = []
    for seed in range(300):
        close = time(13, 0) if seed % 7 == 0 else time(16, 0)
        bars = _stock_day(seed, close)
        for rm in (5, 15, 30):
            for tr in (1, 2):
                out.append(repr(sim.simulate_day(bars, close, rm, tr)))
    assert len(out) == 1800
    assert sum(1 for x in out if x.startswith("DayResult(trade=Trade")) == 1306
    assert hashlib.sha256("\n".join(out).encode()).hexdigest() == \
        "915e6df7f1d183edcceb4dc0b969adcfe6225a94c30995fce9776f6cadd32cbe"


def test_the_new_york_shape_is_the_default_and_equal_to_passing_it():
    bars = _stock_day(5, time(16, 0))
    for rm in (5, 15, 30):
        a = sim.simulate_day(bars, time(16, 0), rm, 2)
        b = sim.simulate_day(bars, time(16, 0), rm, 2, day_shape=sim.ny_shape(time(16, 0), rm))
        assert a == b
