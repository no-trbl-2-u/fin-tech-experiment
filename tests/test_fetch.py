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
