"""Spec 29, chunk 29.4 (A6, A7): the morning scan on made-up bars with a known answer, and its look-ahead guard."""
from dataclasses import replace
from datetime import date, datetime, time, timedelta

import pytest

from engine.fetch import Row
from engine.intraday import scan
from engine.intraday.intake import Bar
from engine.intraday.scan import ScanData, ScanError, scan_day

DAY = date(2024, 3, 12)


def sessions(n=25, end=DAY):
    """n weekday-agnostic prior dates ending the day before `end`."""
    return [end - timedelta(days=k) for k in range(n, 0, -1)]


def daily_rows(close=10.0, volume=1_000_000.0, n=25):
    return [Row(d, close, close, close, close, volume) for d in sessions(n)]


def first_bar(open_, volume, minute=30, day=DAY):
    return Bar(datetime(day.year, day.month, day.day, 9, minute), open_, open_ + 0.1, open_ - 0.1, open_, volume)


def build(spec, extra_bars=None):
    """spec: symbol -> dict(prior close, today open, opening-bar open, volume, avg daily volume). prior close 10."""
    daily, bars = {}, {}
    for sym, s in spec.items():
        rows = daily_rows(close=s.get("close", 10.0), volume=s.get("adv", 1_000_000.0))
        rows.append(Row(DAY, s["day_open"], s["day_open"] + 1, s["day_open"] - 1, s["day_open"] + 0.5, 9e9))
        daily[sym] = rows
        if s.get("bar") is not None:
            bars[sym] = [first_bar(s["bar"], s["vol"])] + (extra_bars or {}).get(sym, [])
    return ScanData(daily, bars)


def names(result):
    return [p.symbol for p in result]


# ---- A6: the known answer ---------------------------------------------------------------------------------

def known_spec():
    # prior close 10, adv 1,000,000 (one 78th = 12,820.5); relative volume = vol / that
    return {
        "AAA": dict(day_open=10.50, bar=10.50, vol=100_000),   # gap 5.0%, relvol 7.8
        "BBB": dict(day_open=10.40, bar=10.40, vol=400_000),   # gap 4.0%, relvol 31.2
        "CCC": dict(day_open=10.30, bar=10.30, vol=300_000),   # gap 3.0%, relvol 23.4
        "DDD": dict(day_open=10.20, bar=10.20, vol=500_000),   # gap 2.0%, relvol 39.0
        "EEE": dict(day_open=10.10, bar=10.10, vol=900_000),   # gap 1.0%, relvol 70.2
    }


def test_known_answer_rank_sum():
    # gap ranks A1 B2 C3 D4 E5; relvol ranks E1 D2 B3 C4 A5; sums A6 B5 C7 D6 E6
    # lowest sum B(5); then three at 6: A, D, E tie, larger gap first: A(5%), D(2%), E(1%) -> take 3 = B, A, D
    got = scan_day(DAY, ["AAA", "BBB", "CCC", "DDD", "EEE"], build(known_spec()), blocked=())
    assert names(got) == ["BBB", "AAA", "DDD"]
    assert [p.score for p in got] == [5, 6, 6]
    assert [p.gap_rank for p in got] == [2, 1, 4]
    assert [p.rel_volume_rank for p in got] == [3, 5, 2]
    assert got[0].gap == pytest.approx(0.04) and got[0].rel_volume == pytest.approx(400_000 / (1_000_000 / 78))


def test_same_inputs_same_list_in_any_input_order():
    spec = known_spec()
    a = scan_day(DAY, list(spec), build(spec), blocked=())
    b = scan_day(DAY, list(reversed(list(spec))), build(spec), blocked=())
    assert a == b == scan_day(DAY, list(spec), build(spec), blocked=())


def test_stage1_floors_drop_cheap_and_thin_names():
    spec = known_spec()
    spec["CHEAP"] = dict(close=4.99, day_open=5.50, bar=5.50, vol=900_000)           # prior close under $5
    spec["THIN"] = dict(adv=99_999.0, day_open=10.90, bar=10.90, vol=900_000)        # median $ vol 999,990 < 1,000,000
    spec["EDGE"] = dict(adv=100_000.0, close=10.0, day_open=10.60, bar=10.60, vol=900_000)   # exactly $1,000,000: kept
    got = scan.stage1(DAY, list(spec), build(spec), blocked=())
    assert "CHEAP" not in got.symbols and "THIN" not in got.symbols and "EDGE" in got.symbols
    assert got.dropped["price"] == 1 and got.dropped["dollar_volume"] == 1


def test_five_dollar_prior_close_is_kept():
    spec = {"FIVE": dict(close=5.0, adv=300_000.0, day_open=5.5, bar=5.5, vol=10_000)}
    assert scan.stage1(DAY, ["FIVE"], build(spec), blocked=()).symbols == ["FIVE"]


def test_median_not_mean_of_dollar_volume():
    # 20 prior sessions: ten days at $500k and ten at $50M -> median 25.25M mean is far above; use 11 low, 9 high: median low
    rows = [Row(d, 10, 10, 10, 10, 50_000.0 if i < 11 else 5_000_000.0) for i, d in enumerate(sessions(20))]
    rows.append(Row(DAY, 10.5, 11, 10, 10.5, 1))
    data = ScanData({"MED": rows}, {})
    assert scan.stage1(DAY, ["MED"], data, blocked=()).symbols == []   # median 500,000 < 1,000,000


def test_fewer_than_20_prior_bars_dropped():
    rows = daily_rows(n=19) + [Row(DAY, 10.5, 11, 10, 10.5, 1)]
    got = scan.stage1(DAY, ["SHORT"], ScanData({"SHORT": rows}, {}), blocked=())
    assert got.symbols == [] and got.dropped["history"] == 1


def test_only_the_last_20_prior_sessions_count():
    old = [Row(date(2023, 1, 1) + timedelta(days=i), 1.0, 1.0, 1.0, 1.0, 1.0) for i in range(30)]   # junk before
    rows = old + daily_rows(n=20) + [Row(DAY, 10.5, 11, 10, 10.5, 1)]
    assert scan.stage1(DAY, ["X"], ScanData({"X": rows}, {}), blocked=()).symbols == ["X"]


def test_gap_zero_or_negative_dropped():
    spec = {"FLAT": dict(day_open=10.0), "DOWN": dict(day_open=9.0), "UP": dict(day_open=10.01)}
    got = scan.stage1(DAY, list(spec), build(spec), blocked=())
    assert got.symbols == ["UP"] and got.dropped["gap"] == 2


def test_stage1_keeps_the_20_largest_gaps_ties_a_to_z():
    spec = {}
    for i in range(23):
        spec[f"S{i:02d}"] = dict(day_open=round(10.0 + 0.01 * (i + 1), 2))      # S22 the largest gap
    spec["TIE1"] = dict(day_open=10.05)                               # ties S04 (10.05)
    got = scan.stage1(DAY, list(spec), build(spec), blocked=())
    assert len(got.symbols) == 20
    # sorted by gap desc: S22..S05 are 18 names above 10.05, then S04 and TIE1 tie at the 19th and 20th place
    assert got.symbols[:18] == [f"S{i:02d}" for i in range(22, 4, -1)]
    assert got.symbols[18:] == ["S04", "TIE1"]
    assert "S03" not in got.symbols


def test_stage1_tie_at_the_cut_goes_a_to_z():
    spec = {}
    for i in range(19):
        spec[f"A{i:02d}"] = dict(day_open=round(11.0 + 0.01 * i, 2))
    spec["ZED"] = dict(day_open=10.5)
    spec["ABC"] = dict(day_open=10.5)       # same gap as ZED: only one fits; A to Z keeps ABC
    got = scan.stage1(DAY, list(spec), build(spec), blocked=())
    assert len(got.symbols) == 20 and "ABC" in got.symbols and "ZED" not in got.symbols


def test_stage2_drops_a_name_with_no_0930_bar_and_does_not_refill():
    spec = known_spec()
    spec["BBB"]["bar"] = None
    got = scan_day(DAY, list(spec), build(spec), blocked=())
    assert "BBB" not in names(got) and len(got) == 3


def test_stage2_gap_is_recomputed_from_the_0930_bar_open():
    # stage 1 gap of GAPPY is the daily open's 6%; the 09:30 bar opens at 10.01 (gap 0.1%), so it ranks low
    spec = known_spec()
    spec["GAPPY"] = dict(day_open=10.60, bar=10.01, vol=1_000_000)
    got = scan_day(DAY, list(spec), build(spec), blocked=())
    gappy = [p for p in scan.score_all(DAY, list(spec), build(spec), blocked=()) if p.symbol == "GAPPY"][0]
    assert gappy.gap == pytest.approx(0.001) and gappy.gap_rank == 6


def test_fewer_than_three_returns_those():
    spec = {"AAA": dict(day_open=10.5, bar=10.5, vol=1000), "BBB": dict(day_open=10.2, bar=10.2, vol=1000)}
    assert names(scan_day(DAY, list(spec), build(spec), blocked=())) == ["AAA", "BBB"]
    assert scan_day(DAY, [], ScanData({}, {}), blocked=()) == []


def test_full_tie_on_both_ranks_cannot_happen_so_gap_then_symbol_decides():
    # same gap and same volume: ranks are made ordinal by gap, then A to Z, so the list is still a strict order
    spec = {s: dict(day_open=10.5, bar=10.5, vol=1000) for s in ("DDD", "CCC", "BBB", "AAA")}
    assert names(scan_day(DAY, list(spec), build(spec), blocked=())) == ["AAA", "BBB", "CCC"]


def test_blocked_symbols_never_taken(monkeypatch):
    monkeypatch.setattr(scan.governor, "ALWAYS_BLOCKED", frozenset({"ZZZT"}))   # empty since ADR-0061; ZZZT is made up
    spec = known_spec()
    spec["ZZZT"] = dict(day_open=12.0, bar=12.0, vol=9_000_000)     # would win: huge gap and volume
    got = scan_day(DAY, list(spec), build(spec), blocked=())
    assert "ZZZT" not in names(got)                                   # ALWAYS_BLOCKED holds with an empty list
    got2 = scan_day(DAY, list(spec), build(spec), blocked=["bbb"])
    assert "BBB" not in names(got2)


def test_blocked_list_is_read_from_limits_yaml():
    from pathlib import Path
    limits = Path(scan.__file__).resolve().parent.parent.parent / "config" / "limits.yaml"
    assert scan.blocked_from_limits(limits) == []                     # ADR-0061: the real file blocks nothing


def test_blocked_list_is_read_from_a_limits_file_that_names_one(tmp_path):
    import yaml
    from pathlib import Path
    real = Path(scan.__file__).resolve().parent.parent.parent / "config" / "limits.yaml"
    d = yaml.safe_load(real.read_text(encoding="utf-8"))
    d["blocked_symbols"] = ["ZZZT"]
    p = tmp_path / "limits.yaml"
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert scan.blocked_from_limits(p) == ["ZZZT"]


def test_blocked_is_required():
    with pytest.raises(TypeError):
        scan_day(DAY, ["AAA"], build({"AAA": dict(day_open=10.5, bar=10.5, vol=1)}))


def test_bad_inputs_refused():
    with pytest.raises(ScanError):
        scan_day(date(2024, 12, 3), ["A"], ScanData({}, {}), blocked=())      # after the cutoff
    with pytest.raises(ScanError):
        scan_day(DAY, ["A"], ScanData({}, {}), blocked=(), top=0)


def test_stage2_drops_a_name_whose_0930_open_is_at_or_below_the_prior_close_counts_it_and_does_not_refill():
    # a positive daily gap (stage 1) but the 09:30 bar opens below, at, or just above the prior close of 10
    spec = known_spec()
    spec["DOWN"] = dict(day_open=10.60, bar=9.90, vol=2_000_000)
    spec["ZERO"] = dict(day_open=10.60, bar=10.00, vol=2_000_000)
    spec["TINY"] = dict(day_open=10.60, bar=10.01, vol=1_000)
    syms = list(spec)
    data = build(spec)
    got = scan_day(DAY, syms, data, blocked=())
    assert "DOWN" not in names(got) and "ZERO" not in names(got) and len(got) == 3
    rows = scan.score_all(DAY, syms, data, blocked=())
    assert sorted(names(rows)) == sorted(["AAA", "BBB", "CCC", "DDD", "EEE", "TINY"])      # the slot is not refilled
    s2 = scan.stage2(DAY, syms, data, blocked=())
    assert s2.dropped == {"no_bar": 0, "gap": 2, "no_volume": 0}
    assert names(s2.picks) == names(rows)
    assert [p.gap_rank for p in s2.picks if p.symbol == "TINY"] == [6]       # ranks count the survivors only


def test_stage2_counts_a_name_with_no_0930_bar():
    spec = known_spec()
    spec["BBB"]["bar"] = None
    assert scan.stage2(DAY, list(spec), build(spec), blocked=()).dropped["no_bar"] == 1


def test_relative_volume_denominator_is_the_mean_daily_volume_of_the_last_20_sessions_over_78():
    # D?hd-relvol-denominator: one 78th of the 20-session mean daily volume, not the mean of prior 5-minute bars.
    # Daily volumes of 25 prior sessions: the oldest 5 are huge and must not count; the last 20 average 1,000,000.
    data = build({"AAA": dict(day_open=10.50, bar=10.50, vol=100_000)})
    rows = data.daily["AAA"]
    data.daily["AAA"] = [replace(r, volume=9e9) for r in rows[:5]] + \
        [replace(r, volume=500_000.0 if i % 2 else 1_500_000.0) for i, r in enumerate(rows[5:-1])] + rows[-1:]
    # prior 5-minute bars of earlier days exist but the scan never reads them
    data.bars5["AAA"] += [first_bar(10.0, 1.0, day=DAY - timedelta(days=1))]
    pick = scan_day(DAY, ["AAA"], data, blocked=())[0]
    assert pick.rel_volume == pytest.approx(100_000 / (1_000_000 / 78))


# ---- A7: no look-ahead --------------------------------------------------------------------------------------

class Recorder:
    """Wraps a data object and records every bar and daily row the scan is handed."""

    def __init__(self, inner):
        self.inner, self.bars, self.rows, self.opens = inner, [], [], []

    def daily_prior(self, symbol, day):
        out = self.inner.daily_prior(symbol, day)
        self.rows += out
        return out

    def day_open(self, symbol, day):
        v = self.inner.day_open(symbol, day)
        self.opens.append((symbol, day, v))
        return v

    def opening_bar(self, symbol, day):
        b = self.inner.opening_bar(symbol, day)
        if b is not None:
            self.bars.append(b)
        return b


ALL_MINUTES = tuple(m for m in range(5, 6 * 60 + 30, 5))      # 09:35 .. 15:55, every 5-minute start after the 09:30 bar


def late_bars(day, minutes=ALL_MINUTES, bump=1.0):
    return [Bar(datetime(day.year, day.month, day.day, 9 + (30 + m) // 60, (30 + m) % 60), 99.0 * bump, 120.0, 1.0, 50.0 * bump, 7e6 * bump)
            for m in minutes]


def test_scan_is_never_handed_a_bar_at_or_after_0935_or_a_later_day():
    spec = known_spec()
    extra = {s: late_bars(DAY) + [first_bar(50.0, 1e9, day=DAY + timedelta(days=1))] for s in spec}
    inner = build(spec, extra)
    assert any(b.dt.time() >= time(9, 35) for b in inner.bars5["AAA"])          # the fixture does hold such bars
    rec = Recorder(inner)
    scan_day(DAY, list(spec), rec, blocked=())
    assert rec.bars, "the scan read nothing"
    assert all(b.dt == datetime(2024, 3, 12, 9, 30) for b in rec.bars)
    assert all(r.date < DAY for r in rec.rows)


def test_changing_bars_from_0935_and_later_days_never_changes_the_list():
    spec = known_spec()
    base_extra = {s: late_bars(DAY) + [first_bar(11.0, 5e5, day=DAY + timedelta(days=1))] for s in spec}
    wild_extra = {s: late_bars(DAY, bump=40.0) + [first_bar(1.0, 1.0, day=DAY + timedelta(days=1))] for s in spec}
    a, b = build(spec, base_extra), build(spec, wild_extra)
    # non-vacuous: every bar from 09:35 to 15:55 (78 - 1 of them) and the next day's bar is there and differs
    assert len(a.bars5["AAA"]) == len(b.bars5["AAA"]) == 1 + len(ALL_MINUTES) + 1 == 78 + 1
    assert all(x != y and x.dt == y.dt for x, y in zip(a.bars5["AAA"][1:], b.bars5["AAA"][1:]))
    la = scan_day(DAY, list(spec), a, blocked=())
    assert la == scan_day(DAY, list(spec), b, blocked=()) and len(la) == 3


def test_changing_the_days_own_high_low_close_volume_never_changes_the_list():
    spec = known_spec()
    a = build(spec)
    b = build(spec)
    for sym, rows in b.daily.items():
        today = rows[-1]
        rows[-1] = Row(today.date, today.open, 999.0, 0.01, 1.0, 1.0)
    assert a.daily["AAA"][-1] != b.daily["AAA"][-1] and a.daily["AAA"][-1].close != b.daily["AAA"][-1].close
    assert scan_day(DAY, list(spec), a, blocked=()) == scan_day(DAY, list(spec), b, blocked=())


def test_changing_later_daily_rows_never_changes_the_list():
    spec = known_spec()
    a, b = build(spec), build(spec)
    for d, mult in ((a, 1.0), (b, 77.0)):
        for rows in d.daily.values():
            rows.append(Row(DAY + timedelta(days=1), 3.0 * mult, 3.0 * mult, 3.0 * mult, 3.0 * mult, 1e9 * mult))
    assert a.daily["AAA"][-1] != b.daily["AAA"][-1]
    assert scan_day(DAY, list(spec), a, blocked=()) == scan_day(DAY, list(spec), b, blocked=())


def test_a_reader_that_hands_over_a_late_bar_is_refused():
    class Bad:
        def daily_prior(self, symbol, day):
            return daily_rows()

        def day_open(self, symbol, day):
            return 10.5

        def opening_bar(self, symbol, day):
            return first_bar(10.5, 1000, minute=35)

    with pytest.raises(ScanError, match="09:35"):
        scan_day(DAY, ["AAA"], Bad(), blocked=())


@pytest.mark.parametrize("which", ["next_day_bar", "future_daily_row", "same_day_daily_row"])
def test_a_reader_that_hands_over_future_data_is_refused(which):
    class Bad:
        def daily_prior(self, symbol, day):
            rows = daily_rows()
            if which == "future_daily_row":
                rows.append(Row(DAY + timedelta(days=1), 1, 1, 1, 1, 1))
            if which == "same_day_daily_row":
                rows.append(Row(DAY, 1, 1, 1, 1, 1))
            return rows

        def day_open(self, symbol, day):
            return 10.5

        def opening_bar(self, symbol, day):
            return first_bar(10.5, 1000, day=DAY + timedelta(days=1)) if which == "next_day_bar" else first_bar(10.5, 1000)

    with pytest.raises(ScanError):
        scan_day(DAY, ["AAA"], Bad(), blocked=())


def test_scandata_hands_over_only_the_opening_bar_and_prior_rows():
    d = build(known_spec(), {"AAA": late_bars(DAY)})
    assert d.opening_bar("AAA", DAY).dt == datetime(2024, 3, 12, 9, 30)
    assert all(r.date < DAY for r in d.daily_prior("AAA", DAY))
    assert d.day_open("AAA", DAY) == 10.50
    assert d.opening_bar("NOPE", DAY) is None and d.day_open("NOPE", DAY) is None
    assert d.daily_prior("NOPE", DAY) == []


def test_scan_module_reads_no_after_cutoff_day_and_imports_no_order_path():
    import inspect
    src = inspect.getsource(scan)
    for bad in ("alpaca_adapter", "ledger_branch", "data/sealed", "data/forward"):
        assert bad not in src
