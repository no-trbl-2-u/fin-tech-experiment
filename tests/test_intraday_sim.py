"""Spec 29, chunk 29.5 (A8, A9): the replay's entry and exit cases on hand-made bars, each with its fill price.

Bars are made up. The 15-minute range is 09:30, 09:35, 09:40 (high 10.40, low 10.00, so stop 10.20); the
trigger is a bar closing above 10.40 at or after 09:45. R is entry minus stop.
"""
from datetime import time

import pytest

from engine.intraday import sim
from engine.intraday.sim import Bar, SimError

REGULAR = time(16, 0)
EARLY = time(13, 0)


def t(h, m):
    return time(h, m)


def flat_bar(price):
    return Bar(price, price, price, price)


def day(overrides=None, close=REGULAR, fill=10.30):
    """Every slot a quiet bar at `fill`, then the range and `overrides` (slot -> Bar or None to drop it)."""
    from engine.intraday import clock
    bars = {s: flat_bar(fill) for s in clock.slots(close)}
    bars[t(9, 30)] = Bar(10.10, 10.30, 10.00, 10.20)
    bars[t(9, 35)] = Bar(10.20, 10.40, 10.15, 10.30)
    bars[t(9, 40)] = Bar(10.30, 10.35, 10.10, 10.25)
    for slot, bar in (overrides or {}).items():
        if bar is None:
            bars.pop(slot, None)
        else:
            bars[slot] = bar
    return bars


# a trigger at 09:45 (closes 09:50) with the entry at the 09:50 bar's open of 10.50: stop 10.20, R 0.30
TRIGGER = {t(9, 45): Bar(10.35, 10.55, 10.30, 10.50)}
ENTRY_OPEN = 10.50


def run(overrides, target_r=2, close=REGULAR, range_minutes=15):
    o = {**TRIGGER, t(9, 50): Bar(ENTRY_OPEN, 10.52, 10.45, 10.50)}     # a quiet entry bar unless overridden
    o.update(overrides)
    return sim.simulate_day(day(o, close), close, range_minutes, target_r)


# ---- A8: entry ----

def test_entry_is_the_next_bars_open_after_the_trigger_closes():
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.60, 10.40, 10.55)})
    tr = r.trade
    assert r.skip is None
    assert (tr.entry_time, tr.entry) == (t(9, 50), 10.50)
    assert tr.stop == 10.20                       # midpoint of 10.00 and 10.40
    assert tr.target == pytest.approx(10.50 + 2 * 0.30)


def test_the_trigger_is_the_first_bar_to_close_above_the_range_high():
    # 09:45 closes at the high exactly (not above); 09:50 closes above: entry at the 09:55 open
    r = run({t(9, 45): Bar(10.30, 10.40, 10.30, 10.40), t(9, 50): Bar(10.40, 10.60, 10.40, 10.55),
             t(9, 55): Bar(10.56, 10.60, 10.50, 10.58), t(10, 0): Bar(10.9, 10.9, 10.9, 10.9)})
    assert r.trade.entry_time == t(9, 55) and r.trade.entry == 10.56


def test_a_breakout_that_closes_before_0945_is_not_a_trigger():
    # range 5 minutes: 09:35 closes 09:40 above the high (10.30): too early. 09:40 closes 09:45: counts.
    bars = day({t(9, 35): Bar(10.20, 10.60, 10.15, 10.55), t(9, 40): Bar(10.55, 10.70, 10.50, 10.65),
                t(9, 45): Bar(10.66, 10.70, 10.60, 10.62)})
    r = sim.simulate_day(bars, REGULAR, 5, 2)
    assert r.trade.entry_time == t(9, 45) and r.trade.entry == 10.66


def test_a_bar_closing_above_the_high_before_0945_does_not_count_but_a_later_one_may():
    bars = day({t(9, 35): Bar(10.20, 10.60, 10.15, 10.55),            # closes 09:40, inside the range bars
                t(9, 45): Bar(10.35, 10.55, 10.30, 10.50), t(9, 50): Bar(10.50, 10.52, 10.45, 10.50)})
    r = sim.simulate_day(bars, REGULAR, 5, 2)         # 5-minute range: only 09:30, high 10.30
    # 09:35 closes 09:40: before 09:45, so not a trigger; 09:40 (quiet, close 10.30) is not above; 09:45 is
    assert r.trade.entry_time == t(9, 50)


def test_a_trigger_closing_at_1530_is_allowed_and_after_1530_is_not():
    late = {t(15, 25): Bar(10.35, 10.55, 10.30, 10.50), t(15, 30): Bar(10.52, 10.60, 10.45, 10.55)}
    ok = sim.simulate_day(day(late), REGULAR, 15, 2)             # 15:25 closes 15:30
    assert ok.trade.entry_time == t(15, 30) and ok.trade.entry == 10.52
    too_late = {t(15, 30): Bar(10.35, 10.55, 10.30, 10.50), t(15, 35): Bar(10.50, 10.60, 10.45, 10.55)}
    r = sim.simulate_day(day(too_late), REGULAR, 15, 2)          # 15:30 closes 15:35
    assert r.trade is None and r.skip == sim.NO_TRIGGER


def test_the_entry_window_moves_earlier_on_a_1pm_close():
    ok = {t(12, 25): Bar(10.35, 10.55, 10.30, 10.50), t(12, 30): Bar(10.52, 10.60, 10.45, 10.55)}
    assert sim.simulate_day(day(ok, EARLY), EARLY, 15, 2).trade.entry_time == t(12, 30)
    late = {t(12, 30): Bar(10.35, 10.55, 10.30, 10.50), t(12, 35): Bar(10.50, 10.60, 10.45, 10.55)}
    assert sim.simulate_day(day(late, EARLY), EARLY, 15, 2).skip == sim.NO_TRIGGER


def test_one_trade_per_stock_per_day():
    # after the first trade exits at its stop, a second breakout the same day is not traded
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.52, 10.10, 10.15),                    # stops out at 10.20
             t(10, 0): Bar(10.30, 10.40, 10.28, 10.35), t(10, 5): Bar(10.60, 10.90, 10.55, 10.80),
             t(10, 10): Bar(10.80, 10.90, 10.70, 10.85)})
    assert r.trade.outcome == sim.STOP and r.trade.exit_time == t(9, 50)
    assert isinstance(r.trade, sim.Trade)             # one trade, not a list


def test_no_trade_when_the_entry_open_is_at_or_below_the_stop():
    for entry_open in (10.20, 10.10):
        r = run({t(9, 50): Bar(entry_open, 10.60, 10.00, 10.50)})
        assert r.trade is None and r.skip == sim.ENTRY_AT_OR_BELOW_STOP


def test_a_skipped_trigger_is_not_retried_on_a_later_breakout():
    r = run({t(9, 50): Bar(10.10, 10.60, 10.00, 10.50), t(10, 0): Bar(10.60, 10.90, 10.55, 10.80)})
    assert r.trade is None and r.skip == sim.ENTRY_AT_OR_BELOW_STOP


def test_no_trade_when_the_stop_is_under_005_percent_of_the_price():
    # entry 10.2040 vs stop 10.20: gap 0.004 = 0.039% of the price (under 0.05%)
    r = run({t(9, 50): Bar(10.204, 10.30, 10.20, 10.25)})
    assert r.trade is None and r.skip == sim.STOP_TOO_TIGHT
    # entry 10.21 vs stop 10.20: 0.098%: trades
    assert run({t(9, 50): Bar(10.21, 10.30, 10.21, 10.25)}).trade is not None


def test_the_stop_is_the_range_midpoint_rounded_down_to_the_cent():
    bars = day({t(9, 30): Bar(10.10, 10.30, 10.00, 10.20), t(9, 35): Bar(10.20, 10.41, 10.15, 10.30),
                t(9, 45): Bar(10.35, 10.55, 10.30, 10.50), t(9, 50): Bar(10.50, 10.60, 10.40, 10.55)})
    # high 10.41, low 10.00: midpoint 10.205 -> 10.20
    assert sim.simulate_day(bars, REGULAR, 15, 2).trade.stop == 10.20


def test_a_missing_range_bar_means_no_trade_and_is_counted():
    bars = day({**TRIGGER, t(9, 35): None})
    r = sim.simulate_day(bars, REGULAR, 15, 2)
    assert r.trade is None and r.skip == sim.RANGE_BAR_MISSING


def test_no_open_bar_is_counted_apart_from_a_missing_range_bar():
    bars = day({**TRIGGER, t(9, 30): None})
    assert sim.simulate_day(bars, REGULAR, 15, 2).skip == sim.NO_OPEN_BAR


def test_no_breakout_is_counted():
    assert sim.simulate_day(day(), REGULAR, 15, 2).skip == sim.NO_TRIGGER


def test_a_missing_entry_bar_fills_nothing_and_ends_the_day():
    r = run({t(9, 50): None, t(9, 55): Bar(10.60, 10.70, 10.50, 10.65)})
    assert r.trade is None and r.skip == sim.ENTRY_BAR_MISSING


def test_a_missing_bar_cannot_be_a_trigger():
    r = sim.simulate_day(day({t(9, 45): None}), REGULAR, 15, 2)
    assert r.skip == sim.NO_TRIGGER


# ---- A9: exits ----

def test_stop_fills_at_the_stop():
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.55, 10.15, 10.30)})
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.STOP, 10.20, t(9, 50))


def test_target_fills_at_the_target():
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.70, 10.45, 10.65), t(9, 55): Bar(10.65, 11.20, 10.60, 11.0)})
    assert r.trade.outcome == sim.TARGET and r.trade.exit == pytest.approx(11.10)
    assert r.trade.exit_time == t(9, 55)


def test_one_r_target():
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.85, 10.45, 10.80)}, target_r=1)
    assert r.trade.exit == pytest.approx(10.80) and r.trade.outcome == sim.TARGET


def test_stop_first_when_one_bar_holds_both():
    r = run({t(9, 50): Bar(ENTRY_OPEN, 11.50, 10.00, 10.50)})
    assert r.trade.outcome == sim.STOP and r.trade.exit == 10.20


def test_a_bar_opening_below_the_stop_fills_at_its_open():
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.55, 10.45, 10.50), t(9, 55): Bar(10.05, 10.10, 9.90, 10.00)})
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.GAP_STOP, 10.05, t(9, 55))


def test_a_bar_opening_above_the_target_fills_at_the_target():
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.55, 10.45, 10.50), t(9, 55): Bar(11.40, 11.50, 11.30, 11.45)})
    assert (r.trade.outcome, r.trade.exit_time) == (sim.TARGET, t(9, 55))
    assert r.trade.exit == pytest.approx(11.10)       # the target, not the 11.40 open


def test_a_bar_opening_above_the_target_fills_at_the_target_even_when_its_low_reaches_the_stop():
    # D?hd-exit-order: the open comes first; 11.40 is above the 11.10 target, the low 10.00 is under the 10.20 stop
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.55, 10.45, 10.50), t(9, 55): Bar(11.40, 11.60, 10.00, 11.45)})
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.TARGET, pytest.approx(11.10), t(9, 55))


def test_a_bar_opening_exactly_at_the_target_fills_at_the_target_even_when_its_low_reaches_the_stop():
    # literal cent prices: entry 10.50, stop 10.20, 2R target 11.10 (the float sum is 11.100000000000001)
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.55, 10.45, 10.50), t(9, 55): Bar(11.10, 11.60, 10.00, 11.45)})
    assert (r.trade.outcome, r.trade.exit) == (sim.TARGET, 11.10)


def test_a_bar_whose_high_touches_exactly_the_target_fills_at_the_target():
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.55, 10.45, 10.50), t(9, 55): Bar(10.60, 11.10, 10.40, 11.00)})
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.TARGET, 11.10, t(9, 55))


def test_a_bar_opening_below_the_stop_fills_at_its_open_even_when_its_high_reaches_the_target():
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.55, 10.45, 10.50), t(9, 55): Bar(10.05, 11.60, 9.90, 11.0)})
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.GAP_STOP, 10.05, t(9, 55))


def test_stop_first_applies_only_to_a_bar_that_opens_between_the_stop_and_the_target():
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.55, 10.45, 10.50), t(9, 55): Bar(10.60, 11.60, 10.00, 11.45)})
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.STOP, 10.20, t(9, 55))


def test_a_missing_bar_after_entry_fills_nothing_and_the_next_bar_is_checked():
    # 09:55 is missing; the price had been below the stop there. 10:00 opens below the stop: its open.
    r = run({t(9, 50): Bar(ENTRY_OPEN, 10.55, 10.45, 10.50), t(9, 55): None,
             t(10, 0): Bar(10.00, 10.10, 9.95, 10.05)})
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.GAP_STOP, 10.00, t(10, 0))


def test_a_missing_bar_is_not_filled_at_a_price_that_is_not_there():
    # nothing touches stop or target; the missing bar changes nothing; exit flat at 15:55's open
    r = run({t(9, 55): None, t(15, 55): Bar(10.45, 10.50, 10.40, 10.42)})
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.FLAT, 10.45, t(15, 55))


def test_flat_at_the_1555_bars_open():
    r = run({t(15, 55): Bar(10.77, 10.95, 10.60, 10.80)}, )
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.FLAT, 10.77, t(15, 55))


def test_flat_at_the_1255_bars_open_on_a_1pm_close():
    o = {**TRIGGER, t(9, 50): Bar(10.50, 10.52, 10.45, 10.50), t(12, 55): Bar(10.77, 10.95, 10.60, 10.80)}
    r = sim.simulate_day(day(o, EARLY), EARLY, 15, 2)
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.FLAT, 10.77, t(12, 55))


def test_a_missing_1555_bar_exits_at_the_last_close_before_it():
    r = run({t(15, 50): Bar(10.40, 10.60, 10.35, 10.47), t(15, 55): None})
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.FLAT_MISSING_BAR, 10.47, t(15, 50))


def test_a_missing_1555_bar_with_missing_bars_just_before_uses_the_last_present_close():
    r = run({t(15, 50): None, t(15, 45): Bar(10.40, 10.60, 10.35, 10.44), t(15, 55): None})
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.FLAT_MISSING_BAR, 10.44, t(15, 45))


def test_a_missing_1255_bar_on_a_1pm_close_exits_at_the_last_close_before_it():
    o = {**TRIGGER, t(9, 50): Bar(10.50, 10.52, 10.45, 10.50), t(12, 50): Bar(10.40, 10.60, 10.35, 10.47),
         t(12, 55): None}
    r = sim.simulate_day(day(o, EARLY), EARLY, 15, 2)
    assert (r.trade.outcome, r.trade.exit, r.trade.exit_time) == (sim.FLAT_MISSING_BAR, 10.47, t(12, 50))


def test_a_gap_below_the_stop_on_the_flat_bar_fills_at_its_open():
    r = run({t(15, 55): Bar(10.05, 10.10, 9.90, 10.00)})
    assert (r.trade.outcome, r.trade.exit) == (sim.GAP_STOP, 10.05)


# ---- no look-ahead ----

def _every_slot_from(first, bar):
    from engine.intraday import clock
    return {s: bar for s in clock.slots(REGULAR) if s >= first}


def test_bars_after_the_exit_never_change_the_trade():
    base = {t(9, 50): Bar(ENTRY_OPEN, 10.55, 10.15, 10.30)}          # stops out at 09:50
    a = run(base)
    changed = {**base, **_every_slot_from(t(9, 55), Bar(1.0, 99.0, 0.5, 50.0))}     # every bar after the exit
    quiet = day({**TRIGGER, **base})
    assert all(day({**TRIGGER, **changed})[s] != quiet[s] for s in changed if s >= t(9, 55))    # differs at each one
    assert run(changed).trade == a.trade


def test_the_entry_depends_on_nothing_after_the_entry_bars_open():
    # every bar from the entry bar's high on changes; the entry bar's open is the cutoff
    a = run({t(9, 50): Bar(ENTRY_OPEN, 10.60, 10.45, 10.55), **_every_slot_from(t(9, 55), Bar(10.45, 10.50, 10.40, 10.42))})
    b = run({t(9, 50): Bar(ENTRY_OPEN, 10.65, 10.40, 10.45), **_every_slot_from(t(9, 55), Bar(10.9, 11.0, 10.8, 10.95))})
    assert a != b
    assert (a.trade.entry, a.trade.stop, a.trade.target) == (b.trade.entry, b.trade.stop, b.trade.target)


def test_bars_after_the_trigger_bar_cannot_move_the_trigger():
    # a later, different breakout bar must not replace the first trigger
    first = run({t(9, 50): Bar(ENTRY_OPEN, 10.60, 10.45, 10.55)})
    second = run({t(9, 50): Bar(ENTRY_OPEN, 10.60, 10.45, 10.55), t(9, 55): Bar(10.55, 12.0, 10.5, 11.9)})
    assert day({**TRIGGER, t(9, 55): Bar(10.55, 12.0, 10.5, 11.9)}) != day(TRIGGER)
    assert first.trade.entry_time == second.trade.entry_time == t(9, 50)


# ---- input checks and tally ----

def test_bad_input_is_refused():
    with pytest.raises(SimError):
        sim.simulate_day(day({t(9, 50): Bar(10.5, 10.4, 10.6, 10.5)}), REGULAR, 15, 2)   # high below low
    with pytest.raises(SimError):
        sim.simulate_day(day({t(9, 50): Bar(float("nan"), 10.6, 10.4, 10.5)}), REGULAR, 15, 2)
    with pytest.raises(SimError):
        sim.simulate_day(day({t(9, 50): Bar(0, 10.6, 0, 10.5)}), REGULAR, 15, 2)
    with pytest.raises(SimError):
        sim.simulate_day(day(), REGULAR, 10, 2)                       # range not 5, 15 or 30
    with pytest.raises(SimError):
        sim.simulate_day(day(), REGULAR, 15, 3)                       # target not 1R or 2R
    bars = day()
    bars[t(9, 32)] = flat_bar(10.3)                                   # off the 5-minute grid
    with pytest.raises(SimError):
        sim.simulate_day(bars, REGULAR, 15, 2)


def test_tally_counts_every_skip_reason_with_zeros():
    results = [run({}), run({t(9, 50): Bar(10.10, 10.60, 10.00, 10.50)}),
               sim.simulate_day(day(), REGULAR, 15, 2), run({t(9, 50): Bar(ENTRY_OPEN, 10.6, 10.4, 10.5)})]
    c = sim.tally(results)
    assert set(c) == set(sim.SKIPS) | {"trades"}
    assert c["trades"] == 2 and c[sim.ENTRY_AT_OR_BELOW_STOP] == 1 and c[sim.NO_TRIGGER] == 1


# ---- the stop is the exact midpoint floored to the cent (no float drift) ----

def _exact_stop(high_cents, low_cents):
    return ((high_cents + low_cents) // 2) / 100       # floor of the exact midpoint, in integer cents


def _stop_for(high, low):
    """The stop the replay picks for a 5-minute range (09:30 bar) with this high and low."""
    from engine.intraday import clock
    bars = {s: flat_bar(high) for s in clock.slots(REGULAR)}
    bars[t(9, 30)] = Bar(low, high, low, high)
    bars[t(9, 35)] = Bar(high, high, high, high)
    bars[t(9, 45)] = Bar(high, high + 1, high, high + 1)         # trigger: closes above the range high
    bars[t(9, 50)] = Bar(high + 1, high + 1, high + 1, high + 1)  # entry far above the stop
    r = sim.simulate_day(bars, REGULAR, 5, 1)
    assert r.trade is not None, r.skip
    return r.trade.stop


@pytest.mark.parametrize("high,low,stop", [(10.99, 10.95, 10.97), (10.08, 10.04, 10.06),
                                           (10.12, 10.00, 10.06), (10.12, 10.04, 10.08)])
def test_stop_on_a_cent_midpoint_is_not_floored_below_it(high, low, stop):
    assert (high + low) / 2 < stop                      # the float midpoint really is below the cent
    assert _stop_for(high, low) == stop


def test_stop_matches_exact_cent_arithmetic_for_every_cent_pair():
    for h in range(1000, 1100):
        for l in range(1000, h + 1):
            assert _stop_for(h / 100, l / 100) == _exact_stop(h, l), (h, l)


def test_a_gap_of_exactly_005_percent_is_traded():
    # range high 100.00, low 99.90: stop 99.95; entry 100.00: gap 0.05 = exactly 0.05% of the price
    bars = day(fill=100.0)
    bars[t(9, 30)] = Bar(99.95, 100.00, 99.90, 99.95)
    bars[t(9, 35)] = Bar(99.95, 100.00, 99.95, 99.95)
    bars[t(9, 40)] = Bar(99.95, 100.00, 99.95, 99.95)
    bars[t(9, 45)] = Bar(100.00, 100.10, 100.00, 100.05)
    bars[t(9, 50)] = Bar(100.00, 100.02, 100.00, 100.00)
    r = sim.simulate_day(bars, REGULAR, 15, 1)
    assert r.skip is None and r.trade.stop == 99.95 and r.trade.entry == 100.00
