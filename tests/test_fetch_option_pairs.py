"""Option bars for strike pairs of the 2024 expiries (plan 44.2): the fetch with a fake client, and the files."""
import csv
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from engine.fetch import FetchError
from engine.holdout import TUNING_END
from engine.options import parse_occ

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_option_bars as fob  # noqa: E402

PAIRS = ROOT / "data" / "options" / "pairs"


def ts(d):
    return datetime(d.year, d.month, d.day, 5, 0, tzinfo=timezone.utc)


def bar(d, c, v=10.0):
    return SimpleNamespace(timestamp=ts(d), open=c, high=c * 1.01, low=c * 0.99, close=c, volume=v)


def weekdays(a, b):
    out, d = [], a
    while d <= b:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


class FakePairs:
    def __init__(self, late=False, volume=10.0, empty=(), fail=None):
        self.calls, self.late, self.volume, self.empty, self.fail = [], late, volume, empty, fail

    def get_option_bars(self, req):
        syms, start, end = req
        self.calls.append(req)
        if self.fail:
            raise self.fail
        out = {}
        for s in syms:
            if any(s.startswith(p) for p in self.empty):
                continue
            rows = [bar(d, 2.0 + i * 0.01, self.volume) for i, d in enumerate(weekdays(start, end))]
            if self.late:
                rows.append(bar(TUNING_END + timedelta(days=1), 1.0))
            out[s] = rows
        return out


def req(symbols, start, end):
    return (symbols, start, end)


def raw_dir(tmp_path):
    d = tmp_path / "raw"
    d.mkdir(exist_ok=True)
    for u, px in (("spy", 470.4), ("qqq", 400.6), ("iwm", 200.2)):
        lines = ["date,open,high,low,close,volume"]
        for day in weekdays(date(2023, 12, 1), TUNING_END):
            lines.append(f"{day},{px},{px},{px},{px},1000")
        (d / f"{u}_daily.csv").write_text("\n".join(lines) + "\n")
    return d


def run(tmp_path, client=None, **kw):
    return fob.run_pairs(tmp_path / "pairs", raw_dir(tmp_path), client or FakePairs(), req,
                         now=datetime(2026, 12, 6, tzinfo=timezone.utc), sleep=lambda s: None, pause=0, **kw)


def test_the_strikes_are_the_atm_dollar_and_1_2_5_either_side():
    cons = fob.pair_contracts("SPY", date(2024, 3, 15), 491.0)
    assert len(cons) == 14
    assert sorted({k for _, r, k in cons if r == "C"}) == [486, 489, 490, 491, 492, 493, 496]
    assert cons[0][0] == "SPY240315C00486000"
    assert fob.atm_strike({date(2024, 1, 12): 490.6, date(2024, 1, 16): 999.0}, date(2024, 1, 15)) == 491.0


def test_run_writes_one_csv_per_group_and_meta_that_matches(tmp_path):
    meta = run(tmp_path)
    out = tmp_path / "pairs"
    t = meta["totals"]
    assert t["contracts_asked"] == 420
    # February's window starts 2023-12-18, so the fake serves it too; every group has data here
    assert len([p for p in out.glob("*.csv")]) == 30 and t["contracts_with_data"] == 420
    assert meta["last_allowed_date"] == "2024-12-02" and meta["fetched_at_utc"] == "2026-12-06T00:00:00Z"
    rec = meta["underlyings"]["SPY"]["2024-03-15"]
    assert rec["atm_strike"] == 470.0 and rec["start"] == "2024-01-15" and rec["end"] == "2024-02-14"
    assert len(rec["pairs"]) == 38 and {p["width"] for p in rec["pairs"].values()} == set(fob.PAIR_WIDTHS)
    days = len(weekdays(date(2024, 1, 15), date(2024, 2, 14)))
    assert rec["pairs"]["C:465-470"]["days"] == days
    assert t["pair_days"] == sum(v["pair_days"] for v in t["by_underlying"].values()) == sum(t["pair_days_by_width"].values())
    assert json.loads((out / "meta.json").read_text()) == meta
    with pytest.raises(FetchError):
        run(tmp_path)                                    # refuses to overwrite


def test_a_pair_day_needs_volume_on_both_legs():
    cons = fob.pair_contracts("SPY", date(2024, 3, 15), 491.0)
    d1, d2 = date(2024, 2, 1), date(2024, 2, 2)
    rows = {cons[3][0]: [fob.Row(d1, 1, 1, 1, 1, 5), fob.Row(d2, 1, 1, 1, 1, 5)],         # call 491
            cons[4][0]: [fob.Row(d1, 1, 1, 1, 1, 5), fob.Row(d2, 1, 1, 1, 1, 0)]}         # call 492, no volume d2
    assert fob.pair_days(rows, cons)[("C", 491.0, 492.0)] == 1


def test_an_empty_underlying_is_recorded_and_the_run_goes_on(tmp_path):
    meta = run(tmp_path, FakePairs(empty=("QQQ",)))
    assert meta["totals"]["by_underlying"]["QQQ"]["contracts_with_data"] == 0
    assert all(g["empty"] for g in meta["underlyings"]["QQQ"].values())
    assert not list((tmp_path / "pairs").glob("qqq_*.csv")) and list((tmp_path / "pairs").glob("spy_*.csv"))


def test_no_request_asks_past_the_cut_and_a_late_bar_writes_nothing(tmp_path):
    c = FakePairs()
    run(tmp_path, c)
    assert c.calls and all(end <= TUNING_END for _, _, end in c.calls)
    assert all(len(syms) == 14 for syms, _, _ in c.calls)
    with pytest.raises(FetchError):
        fob.fetch_batch_rows(c, ["SPY241220C00600000"], date(2024, 11, 1), date(2024, 12, 3), req)
    with pytest.raises(FetchError, match="holdout"):
        fob.run_pairs(tmp_path / "late", raw_dir(tmp_path), FakePairs(late=True), req, sleep=lambda s: None, pause=0)
    assert not (tmp_path / "late").exists()


def test_main_returns_non_zero_on_a_late_bar(tmp_path):
    rc = fob.main(["--pairs", "--pairs-out", str(tmp_path / "o"), "--raw-dir", str(raw_dir(tmp_path))],
                  option_client=FakePairs(late=True), option_request=req)
    assert rc == 2 and not (tmp_path / "o").exists()


def test_a_rate_limit_answer_is_retried_then_a_hard_failure_stops(tmp_path):
    class Limited(FakePairs):
        n = 0

        def get_option_bars(self, r):
            Limited.n += 1
            if Limited.n <= 2:
                e = RuntimeError("slow down")
                e.status_code = 429
                raise e
            return super().get_option_bars(r)
    naps = []
    got = fob.fetch_batch_rows(Limited(), ["SPY240315C00491000"], date(2024, 1, 15), date(2024, 2, 14), req, naps.append)
    assert len(naps) == 2 and got["SPY240315C00491000"]
    with pytest.raises(FetchError, match="every request failed"):
        run(tmp_path, FakePairs(fail=RuntimeError("secret-bearing message")))
    assert not (tmp_path / "pairs").exists()


# ---- the committed files ----------------------------------------------------------------------------------------
COMMITTED = (PAIRS / "meta.json").exists()


@pytest.mark.skipif(not COMMITTED, reason="no pairs data committed")
def test_committed_files_match_the_rules_and_the_meta():
    meta = json.loads((PAIRS / "meta.json").read_text())
    assert meta["last_allowed_date"] == "2024-12-02"
    csvs = sorted(p.name for p in PAIRS.glob("*.csv"))
    assert len(csvs) < 40 and sum(p.stat().st_size for p in PAIRS.iterdir()) < 3_000_000
    seen_files, per_contract = set(), {}
    for u, groups in meta["underlyings"].items():
        for exp, rec in groups.items():
            start, end = date.fromisoformat(rec["start"]), date.fromisoformat(rec["end"])
            assert end <= TUNING_END
            name = f"{u.lower()}_{exp}.csv"
            path = PAIRS / name
            if rec["empty"]:
                assert not path.exists()
                assert all(c["rows"] == 0 for c in rec["contracts"].values())
                continue
            seen_files.add(name)
            keys = set()
            for row in csv.DictReader(open(path, encoding="utf-8")):
                d = date.fromisoformat(row["date"])
                assert start <= d <= end and d <= TUNING_END
                c = parse_occ(row["symbol"])
                assert c.right == row["right"] and c.strike == float(row["strike"])
                assert c.root == u and c.expiry.isoformat() == exp
                assert (row["date"], row["symbol"]) not in keys
                keys.add((row["date"], row["symbol"]))
                per_contract.setdefault(row["symbol"], {})[d] = float(row["volume"])
            assert set(rec["contracts"]) == {s for s in rec["contracts"]}
            for sym, c in rec["contracts"].items():
                assert len(per_contract.get(sym, {})) == c["rows"]
            for key, p in rec["pairs"].items():
                right, ks = key.split(":")
                lo, hi = (float(x) for x in ks.split("-"))
                a = per_contract.get(fob.occ_symbol(u, date.fromisoformat(exp), right, lo), {})
                b = per_contract.get(fob.occ_symbol(u, date.fromisoformat(exp), right, hi), {})
                both = sum(1 for d, v in a.items() if v > 0 and b.get(d, 0) > 0)
                assert p["days"] == both and p["width"] == hi - lo
            assert rec["pair_days"] == sum(p["days"] for p in rec["pairs"].values())
    assert seen_files == set(csvs)
    t = meta["totals"]
    assert t["contracts_asked"] == 420
    assert t["contracts_with_data"] == sum(1 for g in meta["underlyings"].values() for r in g.values()
                                           for c in r["contracts"].values() if c["rows"])
    assert t["pair_days"] == sum(r["pair_days"] for g in meta["underlyings"].values() for r in g.values())
