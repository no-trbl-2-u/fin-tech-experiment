import json
import os
import sys
from datetime import date, datetime, timezone
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import fetch_bars as cli  # noqa: E402

from engine.data import load_bars_csv
from engine.fetch import FetchError, compare_csv, fetch_daily_bars, write_bars

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UTC = timezone.utc


def bar(ts, o=100.0, h=101.0, l=99.0, c=100.5, v=1000):
    return NS(timestamp=ts, open=o, high=h, low=l, close=c, volume=v)


class FakeData:
    def __init__(self, bars, boom=None):
        self.bars, self.boom, self.requests = bars, boom, []

    def get_stock_bars(self, req):
        self.requests.append(req)
        if self.boom:
            raise self.boom
        return NS(data={"SPY": self.bars})


def rb(symbol, start, end, feed, adj):
    return (symbol, start, end, feed, adj)


SAMPLE = [bar(datetime(2024, 1, 3, 5, tzinfo=UTC), c=101.0), bar(datetime(2024, 7, 1, 4, tzinfo=UTC), c=102.5, v=2500)]


def fetch(client, **kw):
    return fetch_daily_bars("SPY", date(2024, 1, 1), date(2024, 12, 31), client=client, request_builder=rb, **kw)


def test_defaults_iex_and_adjustment_all_reach_the_request():
    c = FakeData(SAMPLE)
    fetch(c)
    assert c.requests == [("SPY", date(2024, 1, 1), date(2024, 12, 31), "iex", "all")]
    c2 = FakeData(SAMPLE)
    fetch(c2, feed="sip")
    assert c2.requests[0][3] == "sip"


def test_timestamps_become_new_york_dates_winter_and_summer():
    rows = fetch(FakeData(SAMPLE))
    assert [r.date for r in rows] == [date(2024, 1, 3), date(2024, 7, 1)]
    assert rows[1].volume == 2500.0


def test_sorted_and_validated():
    rows = fetch(FakeData(list(reversed(SAMPLE))))
    assert rows[0].date < rows[1].date
    with pytest.raises(FetchError):
        fetch(FakeData([bar(datetime(2024, 1, 3, 5, tzinfo=UTC)), bar(datetime(2024, 1, 3, 6, tzinfo=UTC))]))
    with pytest.raises(FetchError):
        fetch(FakeData([bar(datetime(2024, 1, 3, 5, tzinfo=UTC), c=0.0)]))
    with pytest.raises(FetchError):
        fetch(FakeData([bar(datetime(2024, 1, 3, 5))]))  # naive timestamp


def test_empty_bad_args_and_client_errors_name_only_the_type():
    with pytest.raises(FetchError):
        fetch(FakeData([]))
    with pytest.raises(FetchError):
        fetch(FakeData(SAMPLE), feed="nope")
    with pytest.raises(FetchError):
        fetch_daily_bars("SPY", date(2024, 2, 1), date(2024, 1, 1), client=FakeData(SAMPLE), request_builder=rb)
    with pytest.raises(FetchError) as ei:
        fetch(FakeData(SAMPLE, boom=RuntimeError("key=SECRET123")))
    assert "SECRET123" not in str(ei.value) and "RuntimeError" in str(ei.value)


def test_missing_keys_refused_without_client():
    with pytest.raises(FetchError):
        fetch_daily_bars("SPY", date(2024, 1, 1), date(2024, 2, 1), env={})


def test_csv_format_matches_existing_file_and_meta(tmp_path):
    rows = fetch(FakeData(SAMPLE))
    p = tmp_path / "out" / "x.csv"
    meta = write_bars(rows, p, "SPY", "iex", "all", now=datetime(2026, 12, 3, 1, 2, 3, tzinfo=UTC))
    lines = p.read_text().splitlines()
    assert lines[0] == "date,open,high,low,close,volume"
    assert lines[1] == "2024-01-03,100,101,99,101,1000"
    assert len(load_bars_csv(p)) == 2           # loads through the engine's own loader
    m = json.loads((tmp_path / "out" / "x.meta.json").read_text())
    assert m == meta
    assert (m["source"].startswith("alpaca-py"), m["feed"], m["adjustment"], m["row_count"],
            m["fetched_at_utc"]) == (True, "iex", "all", 2, "2026-12-03T01:02:03Z")
    with pytest.raises(FetchError):
        write_bars(rows, p, "SPY", "iex", "all")      # no overwrite
    write_bars(rows, p, "SPY", "iex", "all", overwrite=True)


def test_existing_file_roundtrips_through_the_writer(tmp_path):
    # data/raw/ is gitignored, so build a hand-copied-style file here (mixed "197" / "197.0" spellings)
    from engine.fetch import Row, read_csv_rows
    src = tmp_path / "hand.csv"
    src.write_text("date,open,high,low,close,volume\n"
                   "2019-01-02,245.98,251.21,245.95,250.18,126925200\n"
                   "2019-01-03,248.23,248.57,243.67,244.21,144140700\n"
                   "2019-01-04,247.59,253.11,247.17,252.39,142628800\n"
                   "2019-01-07,252.69,255.95,251.69,254.38,103139100\n"
                   "2019-01-08,256.82,257.31,254,256.77,102512600\n"
                   "2019-01-09,257.56,258.91,256.19,257.97,95006600\n"
                   "2019-01-10,256.26,259.16,255.5,258.88,96823900\n"
                   "2019-01-11,257.68,259.01,257.03,258.98,73858100\n"
                   "2019-01-14,256.86,258.3,256.41,256.92,65553300\n"
                   "2019-01-15,257.82,260.94,257.21,260.35,85209000\n")
    old = read_csv_rows(src)
    rows = [Row(d, *v) for d, v in sorted(old.items())]
    p = tmp_path / "copy.csv"
    write_bars(rows, p, "SPY", "sip", "all")
    # text may differ in number spelling ("197" vs "197.0" in the hand-copied file); values must not
    assert compare_csv(p, src)["ok"]
    assert p.read_text().splitlines()[0] == "date,open,high,low,close,volume"


def two_csvs(tmp_path, b_lines):
    head = "date,open,high,low,close,volume\n"
    a = tmp_path / "a.csv"
    a.write_text(head + "2024-01-02,10,11,9,10.5,100\n2024-01-03,10,11,9,10.5,100\n")
    b = tmp_path / "b.csv"
    b.write_text(head + b_lines)
    return a, b


def test_compare_reports_mismatch_and_missing_rows(tmp_path):
    a, b = two_csvs(tmp_path, "2024-01-03,10,11,9,10.6,100\n2024-01-04,10,11,9,10.5,100\n")
    r = compare_csv(a, b)
    assert not r["ok"]
    assert r["mismatches"] == [("2024-01-03", "close", 10.5, 10.6)]
    assert r["only_in_a"] == ["2024-01-02"] and r["only_in_b"] == ["2024-01-04"]


def test_compare_tolerance_and_ignore_volume(tmp_path):
    a, b = two_csvs(tmp_path, "2024-01-02,10,11,9,10.504,100\n2024-01-03,10,11,9,10.5,90\n")
    assert [m[1] for m in compare_csv(a, b)["mismatches"]] == ["volume"]
    assert compare_csv(a, b, ignore_volume=True)["ok"]


def test_cli_fetch_and_compare_exit_codes(tmp_path, capsys):
    out = tmp_path / "f.csv"
    argv = ["--symbol", "SPY", "--start", "2024-01-01", "--end", "2024-12-31", "--out", str(out)]
    assert cli.main(argv, client=FakeData(SAMPLE), request_builder=rb) == 0
    assert cli.main(argv, client=FakeData(SAMPLE), request_builder=rb) == 2      # no overwrite
    assert "REFUSED" in capsys.readouterr().err
    other = tmp_path / "o.csv"
    other.write_text("date,open,high,low,close,volume\n2024-01-03,100,101,99,101,1000\n")
    assert cli.main(["--compare-only", str(out), str(other)]) == 1
    out2 = tmp_path / "g.csv"
    assert cli.main(["--symbol", "SPY", "--start", "2024-01-01", "--end", "2024-12-31", "--out", str(out2),
                     "--compare", str(out)], client=FakeData(SAMPLE), request_builder=rb) == 0
    assert "MATCH" in capsys.readouterr().out


def test_which_adjustments_count_dividends_in():
    from engine.fetch import ADJUSTMENTS, includes_dividends
    assert {a: includes_dividends(a) for a in ADJUSTMENTS} == {"raw": False, "split": False,
                                                               "dividend": True, "all": True}
    for other in ("unknown", "ALL", "", None, ["all"], True):
        assert includes_dividends(other) is None            # unknown is never true


# --- 24.11: high below low, trim to the dates asked, forming bar, gaps (A20, A21, A22) ---

def test_a20_fetch_refuses_high_below_low_and_names_the_date():
    bad = bar(datetime(2024, 3, 8, 5, tzinfo=UTC), o=100.0, h=1.0, l=50.0, c=60.0)
    with pytest.raises(FetchError) as ei:
        fetch(FakeData([bad]))
    assert "2024-03-08" in str(ei.value) and "high" in str(ei.value)
    from engine.fetch import Row, validate_rows
    with pytest.raises(FetchError):
        validate_rows([Row(date(2024, 3, 8), 10.0, 9.0, 10.0, 10.0, 1.0)])
    # equal high and low is a flat bar, not a refusal
    assert validate_rows([Row(date(2024, 3, 8), 10.0, 10.0, 10.0, 10.0, 1.0)])


def test_a21_rows_outside_the_dates_asked_are_trimmed_and_said():
    from engine.fetch import fetch_daily_bars_report
    c = FakeData([bar(datetime(2024, 11, 29, 5, tzinfo=UTC)), bar(datetime(2024, 12, 2, 5, tzinfo=UTC)),
                  bar(datetime(2024, 12, 3, 5, tzinfo=UTC))])
    res = fetch_daily_bars_report("SPY", date(2024, 12, 1), date(2024, 12, 2), client=c, request_builder=rb)
    assert [r.date for r in res.rows] == [date(2024, 12, 2)]
    assert any("2024-11-29" in n and "outside" in n for n in res.notes)
    assert any("2024-12-03" in n for n in res.notes)
    assert res.outside == (date(2024, 11, 29), date(2024, 12, 3))
    rows = fetch_daily_bars("SPY", date(2024, 12, 1), date(2024, 12, 2), client=c, request_builder=rb)
    assert [r.date for r in rows] == [date(2024, 12, 2)]


def test_a21_a_bar_whose_session_has_not_ended_is_dropped_and_said():
    from engine.fetch import fetch_daily_bars_report
    c = FakeData([bar(datetime(2026, 12, 7, 5, tzinfo=UTC)), bar(datetime(2026, 12, 8, 5, tzinfo=UTC), c=100.1)])
    kw = dict(client=c, request_builder=rb)
    during = datetime(2026, 12, 8, 15, tzinfo=UTC)          # 10:00 New York, session open
    res = fetch_daily_bars_report("SPY", date(2026, 12, 7), date(2026, 12, 8), now=during, **kw)
    assert [r.date for r in res.rows] == [date(2026, 12, 7)]
    assert any("2026-12-08" in n and "not ended" in n for n in res.notes)
    after = datetime(2026, 12, 8, 22, tzinfo=UTC)           # 17:00 New York, closed
    res = fetch_daily_bars_report("SPY", date(2026, 12, 7), date(2026, 12, 8), now=after, **kw)
    assert [r.date for r in res.rows] == [date(2026, 12, 7), date(2026, 12, 8)]
    assert not res.notes


def test_a21_a_crypto_bar_for_today_is_dropped_until_the_utc_day_ends():
    from engine.fetch import fetch_daily_bars_report
    c = FakeData([bar(datetime(2026, 12, 7, 0, tzinfo=UTC)), bar(datetime(2026, 12, 8, 0, tzinfo=UTC))])
    c.get_crypto_bars = lambda req: NS(data={"BTC/USD": c.bars})
    res = fetch_daily_bars_report("BTC/USD", date(2026, 12, 7), date(2026, 12, 8), client=c, request_builder=rb,
                                  asset_class="crypto", now=datetime(2026, 12, 8, 12, tzinfo=UTC))
    assert [r.date for r in res.rows] == [date(2026, 12, 7)]


def test_a22_gaps_and_a_late_first_bar_are_listed_not_refused(tmp_path):
    from engine.fetch import fetch_daily_bars_report
    # asked Mon 2024-03-04..Fri 2024-03-08; the feed holds Wed and Fri only
    c = FakeData([bar(datetime(2024, 3, 6, 5, tzinfo=UTC)), bar(datetime(2024, 3, 8, 5, tzinfo=UTC))])
    res = fetch_daily_bars_report("SPY", date(2024, 3, 4), date(2024, 3, 8), client=c, request_builder=rb,
                                  now=datetime(2024, 3, 20, tzinfo=UTC))
    assert [r.date for r in res.rows] == [date(2024, 3, 6), date(2024, 3, 8)]     # rows still returned
    assert res.gaps == [date(2024, 3, 4), date(2024, 3, 5), date(2024, 3, 7)]
    assert any("first bar 2024-03-06" in n and "2024-03-04" in n for n in res.notes)
    p = tmp_path / "g.csv"
    meta = write_bars(res.rows, p, "SPY", "iex", "all", report=res)
    stored = json.loads((tmp_path / "g.meta.json").read_text())
    assert stored["gaps"] == ["2024-03-04", "2024-03-05", "2024-03-07"] == meta["gaps"]
    assert any("first bar" in n for n in stored["notes"])


def test_a22_no_gap_key_noise_when_complete(tmp_path):
    from engine.fetch import fetch_daily_bars_report
    c = FakeData([bar(datetime(2024, 3, 4, 5, tzinfo=UTC)), bar(datetime(2024, 3, 5, 5, tzinfo=UTC))])
    res = fetch_daily_bars_report("SPY", date(2024, 3, 4), date(2024, 3, 5), client=c, request_builder=rb,
                                  now=datetime(2024, 3, 20, tzinfo=UTC))
    assert res.gaps == [] and res.notes == []


def test_a22_cli_prints_gaps_and_the_dropped_note_and_still_exits_zero(tmp_path, capsys):
    out = tmp_path / "g.csv"
    c = FakeData([bar(datetime(2024, 3, 6, 5, tzinfo=UTC)), bar(datetime(2024, 3, 8, 5, tzinfo=UTC)),
                  bar(datetime(2024, 4, 2, 4, tzinfo=UTC))])
    argv = ["--symbol", "SPY", "--start", "2024-03-04", "--end", "2024-03-08", "--out", str(out)]
    assert cli.main(argv, client=c, request_builder=rb) == 0
    text = capsys.readouterr().out
    assert "wrote" in text and "WARNING" in text
    assert "2024-03-04" in text and "2024-03-05" in text and "2024-03-07" in text
    assert "2024-04-02" in text and "outside" in text
    assert "gaps" in json.loads((tmp_path / "g.meta.json").read_text())


def test_a20_cli_refuses_high_below_low(tmp_path, capsys):
    out = tmp_path / "h.csv"
    c = FakeData([bar(datetime(2024, 3, 8, 5, tzinfo=UTC), h=1.0, l=50.0)])
    assert cli.main(["--symbol", "SPY", "--start", "2024-03-01", "--end", "2024-03-31", "--out", str(out)],
                    client=c, request_builder=rb) == 2
    assert "2024-03-08" in capsys.readouterr().err and not out.exists()


def test_a23_a_repeated_date_in_a_stored_file_raises_naming_the_date_and_both_lines(tmp_path):
    from engine.fetch import read_csv_rows
    head = "date,open,high,low,close,volume\n"
    x = tmp_path / "x.csv"
    x.write_text(head + "2024-01-02,10,11,9,10.5,100\n2024-01-03,10.5,11,9,10,100\n")
    y = tmp_path / "y.csv"
    y.write_text(head + "2024-01-02,10,11,9,10.5,100\n2024-01-03,99,99,99,99,1\n2024-01-03,10.5,11,9,10,100\n")
    with pytest.raises(FetchError) as e:
        read_csv_rows(y)
    msg = str(e.value)
    assert "2024-01-03" in msg and "line 3" in msg and "line 4" in msg
    with pytest.raises(FetchError):          # the comparison can no longer report a match
        compare_csv(x, y)
    with pytest.raises(FetchError):
        compare_csv(y, x)


def test_a24_meta_carries_the_sha256_of_the_data_file(tmp_path):
    import hashlib
    p = tmp_path / "x.csv"
    meta = write_bars(fetch(FakeData(SAMPLE)), p, "SPY", "iex", "all")
    assert meta["csv_sha256"] == hashlib.sha256(p.read_bytes()).hexdigest()
    assert json.loads((tmp_path / "x.meta.json").read_text())["csv_sha256"] == meta["csv_sha256"]
    assert sorted(os.listdir(tmp_path)) == ["x.csv", "x.meta.json"]      # no temporary file left


def test_a24_a_meta_failure_leaves_neither_file(tmp_path):
    rows = fetch(FakeData(SAMPLE))
    p = tmp_path / "z.csv"
    (tmp_path / "z.meta.json").mkdir()             # a directory where the meta file goes: the meta step fails
    with pytest.raises(Exception):
        write_bars(rows, p, "SPY", "iex", "all", overwrite=True)
    assert not p.exists()
    assert os.listdir(tmp_path) == ["z.meta.json"]   # only the pre-existing blocker, no temporary files


def test_a24_a_failed_overwrite_keeps_the_old_pair(tmp_path):
    rows = fetch(FakeData(SAMPLE))
    p = tmp_path / "z.csv"
    write_bars(rows, p, "SPY", "iex", "raw")
    old_csv, old_meta = p.read_bytes(), (tmp_path / "z.meta.json").read_bytes()
    bad = rows[:1] + [rows[0]]                       # not strictly ascending: refused before any write
    with pytest.raises(FetchError):
        write_bars(bad, p, "SPY", "iex", "all", overwrite=True)
    assert (p.read_bytes(), (tmp_path / "z.meta.json").read_bytes()) == (old_csv, old_meta)


# ---- 26.19: the comparison refuses `all` against `raw` (A44) ----------------------------------------------

def pair_with_adjustments(tmp_path, adj_a, adj_b):
    a, b = two_csvs(tmp_path, "2024-01-02,10,11,9,10.5,100\n2024-01-03,10,11,9,10.5,100\n")
    for p, adj in ((a, adj_a), (b, adj_b)):
        if adj is not None:
            p.with_suffix(".meta.json").write_text(json.dumps({"adjustment": adj}))
    return a, b


def test_a44_all_against_raw_is_refused_naming_both_files(tmp_path):
    a, b = pair_with_adjustments(tmp_path, "all", "raw")
    with pytest.raises(FetchError) as e:
        compare_csv(a, b)
    msg = str(e.value)
    assert str(a) in msg and str(b) in msg and "'all'" in msg and "'raw'" in msg


def test_a44_the_proof_5_pair_written_by_write_bars_is_refused(tmp_path):
    from engine.fetch import Row
    for name, adj in (("e_all", "all"), ("e_raw", "raw")):
        write_bars([Row(date(2024, 3, 1), 100.0, 101.0, 99.0, 100.0, 1.0)], tmp_path / f"{name}.csv", "SPY", "iex", adj)
    with pytest.raises(FetchError, match="all.*raw|raw.*all"):
        compare_csv(tmp_path / "e_all.csv", tmp_path / "e_raw.csv")


@pytest.mark.parametrize("adj_a, adj_b", [("all", "all"), ("raw", "raw"), ("all", None), (None, "raw"), (None, None)])
def test_a44_the_same_or_an_unknown_adjustment_still_compares(tmp_path, adj_a, adj_b):
    a, b = pair_with_adjustments(tmp_path, adj_a, adj_b)
    assert compare_csv(a, b)["ok"]


def test_a44_the_cli_exits_2_and_names_both_files(tmp_path, capsys):
    a, b = pair_with_adjustments(tmp_path, "all", "raw")
    assert cli.main(["--compare-only", str(a), str(b)]) == 2
    err = capsys.readouterr().err
    assert "REFUSED" in err and str(a) in err and str(b) in err
