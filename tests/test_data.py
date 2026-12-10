from datetime import date, datetime, timedelta, timezone

import pytest

from engine.data import (Bar, ClockGate, DataError, LookaheadError, SessionClock, bars_adjustment,
                         check_one_adjustment, load_bars_csv, load_rate_csv, validate_bars)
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


# ---- 26.19: a file's adjustment is read from its sibling meta; a run mixing two known ones is refused ----

def bars_file(tmp_path, name, adjustment="absent"):
    p = tmp_path / f"{name}.csv"
    write_csv(p, D, [100, 101, 102, 103, 104])
    if adjustment != "absent":
        import json
        (tmp_path / f"{name}.meta.json").write_text(json.dumps({"symbol": name, "adjustment": adjustment}))
    return p


@pytest.mark.parametrize("adjustment", ["raw", "split", "dividend", "all"])
def test_a43_a_files_adjustment_is_read_from_its_meta(tmp_path, adjustment):
    assert bars_adjustment(bars_file(tmp_path, "a", adjustment)) == adjustment


@pytest.mark.parametrize("meta", [None, "{not json", "[1]", "{}", '{"adjustment": null}', '{"adjustment": ""}',
                                  '{"adjustment": "adjusted"}', '{"adjustment": 3}', '{"adjustment": "ALL"}'])
def test_a43_no_meta_or_an_unreadable_one_reads_as_unknown(tmp_path, meta):
    p = bars_file(tmp_path, "a")
    if meta is not None:
        (tmp_path / "a.meta.json").write_text(meta)
    assert bars_adjustment(p) is None
    assert bars_adjustment(tmp_path / "missing.csv") is None
    assert len(load_bars_csv(p, clock=CLOCK)) == 5                      # unknown loads, as before


def test_a43_two_known_different_adjustments_are_refused_naming_the_files(tmp_path):
    a, b = bars_file(tmp_path, "spy", "all"), bars_file(tmp_path, "qqq", "raw")
    with pytest.raises(DataError) as e:
        check_one_adjustment([a, b])
    msg = str(e.value)
    assert str(a) in msg and str(b) in msg and "'all'" in msg and "'raw'" in msg


def test_a43_a_mix_of_a_known_adjustment_and_unknown_files_loads(tmp_path):
    a, b, c = bars_file(tmp_path, "a", "all"), bars_file(tmp_path, "b"), bars_file(tmp_path, "c", "all")
    assert check_one_adjustment([a, b, c]) == "all"
    assert check_one_adjustment([b]) is None and check_one_adjustment([]) is None
    assert check_one_adjustment([a, a]) == "all"                         # one file named twice is one file


def test_a43_split_and_all_are_different_adjustments(tmp_path):
    with pytest.raises(DataError):
        check_one_adjustment([bars_file(tmp_path, "a", "split"), bars_file(tmp_path, "b", "all")])


def test_a43_a_crypto_files_adjustment_is_unknown_because_the_crypto_client_takes_none(tmp_path):
    p = bars_file(tmp_path, "btc")
    (tmp_path / "btc.meta.json").write_text('{"asset_class": "crypto", "adjustment": "all"}')
    assert bars_adjustment(p) is None
    assert check_one_adjustment([p, bars_file(tmp_path, "spy", "raw")]) == "raw"


def test_the_two_lists_of_adjustments_are_one():
    from engine.data import BAR_ADJUSTMENTS
    from engine.fetch import ADJUSTMENTS
    assert ADJUSTMENTS == BAR_ADJUSTMENTS == ("raw", "split", "dividend", "all")


# ---- 32.7 (A8): the severity 3 survivors of 32.6's run in engine/data.py ------------------------------------
# Rows are those of docs/experiments/analysis-mutation-new-modules-2026-12-09/classify.tsv; #44, #76 and #124
# are taken at severity 3 on the review of PR 180 (plot-review-priority). Each test is red under its row's change.

def test_mu3_data_24_53_105_143_153_a_crypto_clock_expects_every_calendar_day():
    # Fri 2024-01-05 to Mon 2024-01-08: four days, the weekend included. #24 (branch removed) gives the weekday
    # fallback [Jan 5, Jan 8]; #53 gives []; #105 walks back from Jan 5; #143 and #153 drop the last day.
    clock = SessionClock(asset_class="crypto")
    assert clock.sessions(date(2024, 1, 5), date(2024, 1, 8)) == [
        date(2024, 1, 5), date(2024, 1, 6), date(2024, 1, 7), date(2024, 1, 8)]
    # one day in, one day out (#143 gives [], #153 gives [])
    assert clock.sessions(date(2024, 1, 6), date(2024, 1, 6)) == [date(2024, 1, 6)]


def test_mu3_data_47_the_gate_refuses_a_date_with_no_bar():
    # D is Mon 2020-01-06 to Fri 2020-01-10; Sat 2020-01-11 has no bar. #47 (raise -> pass) returns None.
    bars = make_bars(D, [10, 11, 12, 13, 14])
    gate = ClockGate(bars)
    with pytest.raises(DataError, match="no bar for 2020-01-11"):
        gate.bar_on(date(2020, 1, 11), bars[-1].known_at)


def _bar_known(d, known_at):
    return Bar("SPY", d, 10.0, 11.0, 9.0, 10.0, 1000.0, known_at)


@pytest.mark.parametrize("second_known", [
    datetime(2020, 1, 6, 21, 0, tzinfo=UTC),            # the same instant as the first bar's (#124: > for >=)
    datetime(2020, 1, 6, 20, 0, tzinfo=UTC),            # an hour before the first bar's (#44, #76)
])
def test_mu3_data_44_76_124_the_gate_refuses_known_at_that_is_not_strictly_ascending(second_known):
    # Dates ascend (validate_bars passes); only known_at is out of order. Under #44 or #76 the gate is built and
    # a bar becomes visible before the bar dated earlier, a look-ahead door; #124 lets an equal instant through.
    bars = [_bar_known(date(2020, 1, 6), datetime(2020, 1, 6, 21, 0, tzinfo=UTC)),
            _bar_known(date(2020, 1, 7), second_known)]
    validate_bars(bars)
    with pytest.raises(DataError, match="known_at must be strictly ascending"):
        ClockGate(bars)


def test_mu3_data_72_the_rate_loader_refuses_the_sealed_holdout_even_when_the_file_reads(tmp_path):
    # A well-formed rate file (made-up rates, dates before the tuning end) placed in a data/sealed folder. #72
    # swallows the HoldoutError and the file is read: {2024-01-02: 0.0001, 2024-01-03: 0.0001} comes back.
    sealed = tmp_path / "data" / "sealed"
    sealed.mkdir(parents=True)
    p = sealed / "rf_daily.csv"
    p.write_text("date,rf\n2024-01-02,0.0001\n2024-01-03,0.0001\n")
    with pytest.raises(DataError, match="sealed holdout"):
        load_rate_csv(p)
    # the same file outside the sealed folder loads, so the refusal is the folder's
    q = tmp_path / "rf_daily.csv"
    q.write_text(p.read_text())
    assert load_rate_csv(q) == {date(2024, 1, 2): 0.0001, date(2024, 1, 3): 0.0001}
