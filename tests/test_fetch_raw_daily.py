"""Raw daily bars of SPY, QQQ, IWM to 2024-12-02 (plan 44.1): the fetch with a fake client, and the committed files."""
import json
import os
import shutil
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from engine.data import DataError, check_one_adjustment, load_tuning_bars
from engine.fetch import FetchError
from engine.holdout import TUNING_END
from engine.options import require_unadjusted

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_raw_daily as frd  # noqa: E402

NOW = datetime(2026, 12, 17, tzinfo=timezone.utc)
RAW = ROOT / "data" / "options" / "raw"


def bar(d, c):
    return SimpleNamespace(timestamp=datetime(d.year, d.month, d.day, 5, 0, tzinfo=timezone.utc),
                           open=c, high=c * 1.01, low=c * 0.99, close=c, volume=100.0)


def days(a, b):
    d, out = a, []
    while d <= b:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


DAYS = days(date(2016, 1, 4), TUNING_END)


class FakeStock:
    def __init__(self, late=False):
        self.late, self.calls = late, []

    def get_stock_bars(self, req):
        self.calls.append(req)
        sym = req[0]
        rows = [bar(d, 100.0 + i * 0.01) for i, d in enumerate(DAYS)]
        if self.late:
            rows.append(bar(TUNING_END + timedelta(days=1), 500.0))
        return {sym: rows}


class FakeCorp:
    def __init__(self, splits=None, fail=False):
        self.splits, self.fail, self.calls = splits or [], fail, []

    def get_corporate_actions(self, req):
        self.calls.append(req)
        if self.fail:
            raise RuntimeError("secret-bearing message")
        return SimpleNamespace(data={"forward_splits": [SimpleNamespace(symbol=s, ex_date=d) for s, d in self.splits]})


def stock_req(symbol, start, end, feed, adjustment):
    assert adjustment == "raw" and feed == "sip" and end <= TUNING_END
    return (symbol, start, end)


def corp_req(symbols, start, end):
    return (symbols, start, end)


def fetch(tmp_path, stock=None, corp=None):
    return frd.run_fetch(tmp_path / "raw", stock or FakeStock(), corp or FakeCorp(), stock_req, corp_req, now=NOW)


def test_fetch_writes_three_raw_files_and_a_meta(tmp_path):
    meta = fetch(tmp_path)
    out = tmp_path / "raw"
    assert set(meta["symbols"]) == {"SPY", "QQQ", "IWM"} and meta["last_allowed_date"] == "2024-12-02"
    assert meta["splits"]["in_window"] is False and meta["splits"]["source"] and meta["splits"]["read_at_utc"]
    for sym, m in meta["symbols"].items():
        assert m["adjustment"] == "raw" and m["feed"] == "sip" and m["rows"] == len(DAYS)
        assert (out / frd.csv_name(sym)).read_text().splitlines()[0] == "date,open,high,low,close,volume"
        assert json.loads((out / frd.csv_name(sym).replace(".csv", ".meta.json")).read_text())["adjustment"] == "raw"
    assert json.loads((out / "meta.json").read_text()) == meta
    with pytest.raises(FetchError):
        fetch(tmp_path)                                  # refuses to overwrite


def test_a_bar_after_the_cut_stops_the_run_and_writes_nothing(tmp_path):
    with pytest.raises(FetchError, match="holdout"):
        fetch(tmp_path, stock=FakeStock(late=True))
    assert not (tmp_path / "raw").exists()


def test_main_exits_non_zero_on_a_late_bar(tmp_path):
    rc = frd.main(["--out", str(tmp_path / "raw")], stock_client=FakeStock(late=True), corp_client=FakeCorp(),
                  stock_request=stock_req, split_request=corp_req)
    assert rc != 0 and not (tmp_path / "raw").exists()


def test_no_request_reaches_past_the_cut(tmp_path):
    s, c = FakeStock(), FakeCorp()
    fetch(tmp_path, s, c)
    assert all(end <= TUNING_END for _, _, end in s.calls) and all(end <= TUNING_END for _, _, end in c.calls)
    with pytest.raises(FetchError):
        frd.find_splits(c, frd.SYMBOLS, date(2016, 1, 4), date(2024, 12, 3), corp_req)


def test_a_split_in_the_window_stops_the_run_and_writes_nothing(tmp_path):
    with pytest.raises(FetchError, match="split"):
        fetch(tmp_path, corp=FakeCorp(splits=[("IWM", "2020-01-02")]))
    assert not (tmp_path / "raw").exists()


def test_a_failed_corporate_actions_call_names_the_error_type_only(tmp_path):
    with pytest.raises(FetchError) as e:
        fetch(tmp_path, corp=FakeCorp(fail=True))
    assert "RuntimeError" in str(e.value) and "secret" not in str(e.value)


def test_the_loader_refuses_a_raw_adjusted_mix(tmp_path):
    fetch(tmp_path)
    raw = tmp_path / "raw" / "spy_daily.csv"
    adjusted = tmp_path / "adj.csv"
    shutil.copy(raw, adjusted)
    adjusted.with_name("adj.meta.json").write_text(json.dumps({"adjustment": "all", "asset_class": "us_equity"}))
    assert check_one_adjustment([raw, tmp_path / "raw" / "qqq_daily.csv"]) == "raw"
    with pytest.raises(DataError, match="adjustment"):
        check_one_adjustment([raw, adjusted])
    with pytest.raises(DataError, match="adjustment"):
        check_one_adjustment([adjusted, raw])


@pytest.mark.skipif(not (RAW / "meta.json").exists(), reason="raw bars not fetched")
class TestCommittedFiles:
    def rows(self, sym):
        lines = (RAW / frd.csv_name(sym)).read_text().splitlines()
        assert lines[0] == "date,open,high,low,close,volume"
        return [l.split(",") for l in lines[1:]]

    @pytest.mark.parametrize("sym", frd.SYMBOLS)
    def test_shape(self, sym):
        rows = self.rows(sym)
        dates = [r[0] for r in rows]
        assert 2200 <= len(rows) <= 2290 and abs(len(rows) - 2244) <= 5
        assert dates[0] == "2016-01-04" and dates[-1] == "2024-12-02"
        assert len(set(dates)) == len(dates) and dates == sorted(dates)
        assert all(float(x) > 0 for r in rows for x in r[1:5])
        meta = json.loads((RAW / "meta.json").read_text())
        assert meta["symbols"][sym]["rows"] == len(rows) and meta["symbols"][sym]["adjustment"] == "raw"
        require_unadjusted(json.loads((RAW / frd.csv_name(sym).replace(".csv", ".meta.json")).read_text()))
        assert load_tuning_bars(RAW / frd.csv_name(sym), symbol=sym)[-1].date == TUNING_END

    def test_meta_records_no_split_with_its_source(self):
        meta = json.loads((RAW / "meta.json").read_text())
        assert meta["last_allowed_date"] == "2024-12-02" and meta["adjustment"] == "raw"
        assert meta["splits"]["in_window"] is False and meta["splits"]["found"] == []
        assert meta["splits"]["source"] and meta["splits"]["read_at_utc"]

    def test_spy_close_agrees_with_the_older_iex_file(self):
        last = lambda p: float((ROOT / p).read_text().splitlines()[-1].split(",")[4])  # noqa: E731
        new, old = last("data/options/raw/spy_daily.csv"), last("data/options/spy_raw_daily.csv")
        assert abs(new / old - 1) < 0.01

    def test_all_three_share_one_adjustment(self):
        assert check_one_adjustment([RAW / frd.csv_name(s) for s in frd.SYMBOLS]) == "raw"
