"""Spec 29, chunk 29.2 (A3): the intraday clock. Slot tests need no calendar; calendar tests skip without it."""
import sys
from datetime import date, time

import pytest

from engine.intraday import clock
from engine.intraday.clock import ClockError

REGULAR = time(16, 0)
EARLY = time(13, 0)


def test_slot_of_1255_bar_on_a_1pm_close_is_the_last_slot():
    assert clock.slot_index(time(12, 55), EARLY) == 41
    assert clock.slots(EARLY)[-1] == time(12, 55)
    assert len(clock.slots(EARLY)) == 42


def test_a_bar_at_or_after_the_early_close_is_not_a_slot():
    for t in (time(13, 0), time(13, 5), time(15, 55)):
        with pytest.raises(ClockError):
            clock.slot_index(t, EARLY)


def test_regular_day_has_78_slots_from_0930_to_1555():
    s = clock.slots(REGULAR)
    assert len(s) == 78 and s[0] == time(9, 30) and s[-1] == time(15, 55)
    assert clock.slot_index(time(9, 30), REGULAR) == 0
    assert clock.slot_index(time(15, 55), REGULAR) == 77
    assert clock.slot_index(time(12, 55), REGULAR) == 41


@pytest.mark.parametrize("t", [time(9, 25), time(9, 32), time(9, 30, 1), time(16, 0), time(16, 5)])
def test_a_time_off_the_grid_or_outside_hours_is_refused(t):
    with pytest.raises(ClockError):
        clock.slot_index(t, REGULAR)


def test_close_must_be_1600_or_1300():
    for bad in (time(14, 0), time(15, 55), time(13, 5)):
        with pytest.raises(ClockError):
            clock.slots(bad)


def test_flat_time_is_the_last_bar():
    assert clock.flat_time(REGULAR) == time(15, 55)
    assert clock.flat_time(EARLY) == time(12, 55)


def test_entry_window_moves_earlier_by_the_early_close():
    assert clock.entry_window(REGULAR) == (time(9, 45), time(15, 30))
    assert clock.entry_window(EARLY) == (time(9, 45), time(12, 30))


def test_trigger_is_judged_on_the_bar_close_not_its_start():
    # a 5-minute bar starting 09:40 closes 09:45: allowed; starting 09:35 closes 09:40: not
    assert clock.trigger_allowed(time(9, 40), REGULAR)
    assert not clock.trigger_allowed(time(9, 35), REGULAR)
    assert clock.trigger_allowed(time(15, 25), REGULAR)      # closes 15:30
    assert not clock.trigger_allowed(time(15, 30), REGULAR)  # closes 15:35
    assert clock.trigger_allowed(time(12, 25), EARLY)        # closes 12:30
    assert not clock.trigger_allowed(time(12, 30), EARLY)
    with pytest.raises(ClockError):
        clock.trigger_allowed(time(13, 5), EARLY)            # not a slot at all


def test_range_slots_for_each_range_length():
    assert clock.range_slots(5) == [time(9, 30)]
    assert clock.range_slots(15) == [time(9, 30), time(9, 35), time(9, 40)]
    assert len(clock.range_slots(30)) == 6 and clock.range_slots(30)[-1] == time(9, 55)
    for bad in (0, 10, 7):
        with pytest.raises(ClockError):
            clock.range_slots(bad)


def test_day_clock_bundles_the_answers():
    d = clock.day_clock(date(2020, 11, 27), EARLY)
    assert (d.close, d.flat, d.window) == (EARLY, time(12, 55), (time(9, 45), time(12, 30)))
    assert len(d.slots) == 42 and d.early


def test_slot_arithmetic_runs_without_the_calendar_package(monkeypatch):
    monkeypatch.setitem(sys.modules, "exchange_calendars", None)
    assert clock.slot_index(time(12, 55), EARLY) == 41
    assert clock.entry_window(EARLY) == (time(9, 45), time(12, 30))
    assert clock.day_clock(date(2020, 11, 27), EARLY).flat == time(12, 55)


def test_require_calendar_refuses_without_the_package(monkeypatch):
    monkeypatch.setitem(sys.modules, "exchange_calendars", None)
    with pytest.raises(ClockError, match="exchange_calendars"):
        clock.require_calendar()
    with pytest.raises(ClockError, match="exchange_calendars"):
        clock.session_close(date(2020, 11, 27))


def test_calendar_early_closes_and_regular_days():
    pytest.importorskip("exchange_calendars")
    assert clock.session_close(date(2020, 11, 27)) == EARLY      # day after Thanksgiving
    assert clock.session_close(date(2020, 11, 25)) == REGULAR
    assert clock.session_close(date(2019, 12, 24)) == EARLY      # Christmas Eve
    assert clock.session_close(date(2019, 7, 3)) == EARLY        # day before July 4
    assert clock.day_clock(date(2020, 11, 27)).early
    assert not clock.day_clock(date(2020, 11, 25)).early


def test_calendar_refuses_a_non_session():
    pytest.importorskip("exchange_calendars")
    for d in (date(2020, 11, 26), date(2020, 11, 28)):           # Thanksgiving, a Saturday
        with pytest.raises(ClockError):
            clock.session_close(d)


def test_calendar_early_close_list_over_a_year(monkeypatch):
    pytest.importorskip("exchange_calendars")
    # early_closes() asks clock._calendar for a fresh XNYS calendar once per session (~250 builds); build the one
    # calendar that covers the whole year and hand it back every time. Same XNYS data, same early_closes/session_close code.
    real = clock._calendar
    cal, pd = real(date(2019, 1, 1), date(2019, 12, 31))
    monkeypatch.setattr(clock, "_calendar", lambda first, last: (cal, pd))
    got = clock.early_closes(date(2019, 1, 1), date(2019, 12, 31))
    assert got == [date(2019, 7, 3), date(2019, 11, 29), date(2019, 12, 24)]


def test_require_calendar_passes_when_installed():
    pytest.importorskip("exchange_calendars")
    clock.require_calendar()
