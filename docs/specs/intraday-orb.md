# Spec: intraday opening-range test on past data

Code: `engine/intraday/`. Status: draft, for owner review. Authority: spec (below ADRs and the charter). Plan spec 29 (`plan/29-intraday-orb-test.md`); ADR-0047; experiment entry `docs/experiments/intraday-orb-test-2026-12-08.md` (I-0001). Past data only: nothing dated after 2024-12-02.

## Clock (chunk 29.2)

Code: `engine/intraday/clock.py`. Tests: `tests/test_intraday_clock.py`.

- Times are New York wall-clock `datetime.time` values. A 5-minute bar is named by its start; its close is the start plus 5 minutes.
- `slots(close)` lists the session's bar starts: 09:30 to 15:55 (78 slots) on a 4:00 pm close, 09:30 to 12:55 (42) on a 1:00 pm close. `slot_index(t, close)` is a bar's position from 0; a time off the 5-minute grid, before 09:30 or at or after the close is refused, so a 13:00 or later bar on a 1:00 pm close is not a slot. `close` is 16:00 or 13:00 only.
- `entry_window(close)` is the earliest and latest close time of a trigger bar: 09:45 to 15:30, with the latest moved earlier by the gap to the close (12:30 on a 1:00 pm close; entry-table row 6). `trigger_allowed(bar_start, close)` judges the bar's close, both ends inclusive: the bar starting 09:40 may trigger, the one starting 15:30 may not.
- `flat_time(close)` is the bar whose open ends every trade: 15:55, or 12:55 on a 1:00 pm close.
- `range_slots(minutes)` gives the opening-range bar starts for 5, 15 or 30 minutes; any other length is refused.
- `day_clock(day, close=None)` bundles slots, window and flat time for one session; the close comes from the calendar when not given.
- Calendar (D127): `session_close(day)`, `early_closes(first, last)` and `require_calendar()` use `exchange_calendars` (XNYS), imported only inside those functions. A non-session day is refused. Without the package they raise `ClockError`, and the run calls `require_calendar()` first, so it refuses to start without it. Slot arithmetic needs no calendar; the calendar tests use `pytest.importorskip`.
