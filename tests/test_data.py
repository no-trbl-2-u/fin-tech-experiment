from datetime import date, datetime, timedelta, timezone

import pytest

from engine.data import (Bar, ClockGate, DataError, LookaheadError, SessionClock, load_bars_csv,
                         validate_bars)
from synth import CLOCK, make_bars, weekdays, write_csv

D = weekdays(date(2020, 1, 6), 5)           # Mon..Fri
UTC = timezone.utc


def test_load_valid_csv(tmp_path):
    p = tmp_path / "x.csv"
    write_csv(p, D, [100, 101, 102, 103, 104])
    bars = load_bars_csv(p, clock=CLOCK)
    assert len(bars) == 5 and bars[0].symbol == "SPY" and bars[0].close == 100.0


@pytest.mark.parametrize("body", [
    "date,open,high,low,close,volume\n2020-01-07,1,2,1,1,1\n2020-01-06,1,2,1,1,1\n",   # descending
    "date,open,high,low,close,volume\n2020-01-06,1,2,1,1,1\n2020-01-06,1,2,1,1,1\n",   # duplicate
    "date,open,high,low,close,volume\n2020-01-06,0,2,1,1,1\n",                          # zero price
    "date,open,high,low,close,volume\n2020-01-06,-1,2,1,1,1\n",                         # negative
    "date,open,high,low,close,volume\n2020-01-06,nan,2,1,1,1\n",                        # nan
    "date,open,high,low,close,volume\n2020-01-06,1,2,1,1,-5\n",                         # volume
    "date,open,high,low,close,volume\nnot-a-date,1,2,1,1,1\n",                          # bad date
    "date,open,high,low,close\n2020-01-06,1,2,1,1\n",                                   # header
    "date,open,high,low,close,volume\n",                                                # empty
])
def test_load_rejects_bad_csv(tmp_path, body):
    p = tmp_path / "bad.csv"
    p.write_text(body)
    with pytest.raises(DataError):
        load_bars_csv(p, clock=CLOCK)


def test_missing_file():
    with pytest.raises(DataError):
        load_bars_csv("/nonexistent/none.csv", clock=CLOCK)


def test_known_at_is_1600_new_york():
    winter = CLOCK.close(date(2020, 1, 15))     # EST, UTC-5
    summer = CLOCK.close(date(2020, 7, 15))     # EDT, UTC-4
    assert winter == datetime(2020, 1, 15, 21, 0, tzinfo=UTC)
    assert summer == datetime(2020, 7, 15, 20, 0, tzinfo=UTC)


def test_gate_hides_bar_until_close():
    bars = make_bars(D, [10, 11, 12, 13, 14])
    gate = ClockGate(bars)
    before = bars[2].known_at - timedelta(seconds=1)
    assert [b.date for b in gate.visible(before)] == D[:2]
    assert [b.date for b in gate.visible(bars[2].known_at)] == D[:3]
    assert gate.latest(before).date == D[1]
    assert gate.visible(bars[0].known_at - timedelta(days=1)) == ()


def test_lookahead_read_of_future_bar_raises():
    bars = make_bars(D, [10, 11, 12, 13, 14])
    gate = ClockGate(bars)
    now = bars[1].known_at                      # end of day 2
    assert gate.bar_on(D[1], now).close == 11
    with pytest.raises(LookaheadError):
        gate.bar_on(D[2], now)                  # tomorrow's bar
    with pytest.raises(LookaheadError):
        gate.bar_on(D[4], now)


def test_gate_visible_never_contains_future_bar():
    bars = make_bars(D, [10, 11, 12, 13, 14])
    gate = ClockGate(bars)
    for b in bars:
        assert all(v.known_at <= b.known_at for v in gate.visible(b.known_at))


def test_gate_refuses_naive_now():
    gate = ClockGate(make_bars(D, [10, 11, 12, 13, 14]))
    with pytest.raises(DataError):
        gate.visible(datetime(2020, 1, 8, 12, 0))


def test_gate_does_not_expose_mutable_series():
    bars = make_bars(D, [10, 11, 12, 13, 14])
    gate = ClockGate(bars)
    assert isinstance(gate.visible(bars[-1].known_at), tuple)


def test_validate_bars_rejects_unsorted():
    bars = make_bars(D, [10, 11, 12, 13, 14])
    with pytest.raises(DataError):
        validate_bars(list(reversed(bars)))


def test_early_close_with_exchange_calendars():
    pytest.importorskip("exchange_calendars")
    clock = SessionClock(date(2020, 11, 1), date(2020, 12, 31))
    assert clock.uses_calendar
    assert clock.close(date(2020, 11, 27)) == datetime(2020, 11, 27, 18, 0, tzinfo=UTC)   # 13:00 EST early close
    assert clock.close(date(2020, 11, 25)) == datetime(2020, 11, 25, 21, 0, tzinfo=UTC)
    with pytest.raises(DataError):
        clock.close(date(2020, 11, 26))         # Thanksgiving, not a session


def test_a20_loader_refuses_high_below_low_naming_date_and_line(tmp_path):
    p = tmp_path / "hl.csv"
    p.write_text("date,open,high,low,close,volume\n2020-01-06,100,101,99,100,5\n"
                 "2020-01-07,100,90,110,100,5\n")
    with pytest.raises(DataError) as ei:
        load_bars_csv(p, clock=CLOCK)
    assert "2020-01-07" in str(ei.value) and "high" in str(ei.value) and "line 3" in str(ei.value)


def test_a20_validate_bars_refuses_high_below_low_but_allows_flat():
    bars = make_bars(D, [10, 11, 12, 13, 14])
    flat = Bar(bars[0].symbol, bars[0].date, 10.0, 10.0, 10.0, 10.0, 1.0, bars[0].known_at)
    assert validate_bars([flat])
    bad = Bar(bars[0].symbol, bars[0].date, 10.0, 9.0, 11.0, 10.0, 1.0, bars[0].known_at)
    with pytest.raises(DataError) as ei:
        validate_bars([bad])
    assert str(bars[0].date) in str(ei.value)


@pytest.mark.parametrize("head", [
    "Date,open,high,low,close,volume", "date,Open,high,low,close,volume", "DATE,OPEN,HIGH,LOW,CLOSE,VOLUME",
])
def test_load_refuses_a_header_in_another_letter_case_with_its_own_message(tmp_path, head):
    p = tmp_path / "case.csv"
    p.write_text(head + "\n2020-01-06,1,2,1,1,1\n")
    with pytest.raises(DataError, match="lower case"):
        load_bars_csv(p, clock=CLOCK)


def test_load_wrong_names_keep_the_exact_header_message(tmp_path):
    p = tmp_path / "names.csv"
    p.write_text("date,open,high,low,close\n2020-01-06,1,2,1,1\n")
    with pytest.raises(DataError, match="header must be exactly") as e:
        load_bars_csv(p, clock=CLOCK)
    assert "lower case" not in str(e.value)
