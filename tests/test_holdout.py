"""The holdout is sealed by code (plan spec 18, chunk 18.5, acceptance A5; ADR-0039).

Made-up bars only: no test reads the real holdout bars or the sealed file.
"""
import json
import os
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import forward_sim as fs  # noqa: E402
import run_backtest as rb  # noqa: E402
import seal_holdout as sh  # noqa: E402

from engine import grid, holdout  # noqa: E402
from engine.data import DataError, load_bars_csv, load_tuning_bars  # noqa: E402
from helpers import COSTS_PATH, costs, relaxed_limits  # noqa: E402
from synth import weekdays, write_csv  # noqa: E402

CUT = date(2024, 12, 2)


def _series(tmp_path, name, start=date(2022, 1, 3), n=900):
    ds = weekdays(start, n)                       # runs well past 2024-12-02 into made-up "holdout" days
    write_csv(tmp_path / name, ds, [100 + i * 0.05 + (i % 40) * 0.2 for i in range(len(ds))])
    return ds


def test_constants_are_the_adrs():
    assert holdout.HOLDOUT_START == date(2024, 12, 3) and holdout.HOLDOUT_END == date(2026, 12, 2)
    assert holdout.TUNING_END == CUT and holdout.FORWARD_START == date(2026, 12, 3) == fs.FORWARD_START
    assert holdout.SEALED_FILE == ROOT / "data" / "sealed" / "holdout.csv"
    assert holdout.SEALED_READER == "scripts/run_holdout.py"


def test_tuning_loader_never_returns_a_bar_after_the_cut(tmp_path):
    ds = _series(tmp_path, "x.csv")
    assert ds[-1] > date(2025, 6, 1)
    full = load_bars_csv(str(tmp_path / "x.csv"))            # the forward path's loader is not clamped
    tuned = load_tuning_bars(str(tmp_path / "x.csv"))
    assert full[-1].date == ds[-1]
    assert tuned[-1].date == max(d for d in ds if d <= CUT) and all(b.date <= CUT for b in tuned)
    assert tuned == holdout.clamp(full)


def test_tuning_loader_refuses_forward_bars_and_everyone_refuses_the_sealed_file(tmp_path):
    for sub in (("data", "forward"), ("data", "sealed")):
        d = tmp_path.joinpath(*sub)
        d.mkdir(parents=True)
        _series(d, "SPY.csv", n=50)
    with pytest.raises(DataError, match="forward"):
        load_tuning_bars(str(tmp_path / "data" / "forward" / "SPY.csv"))
    for loader in (load_bars_csv, load_tuning_bars):
        with pytest.raises(DataError, match="sealed"):
            loader(str(tmp_path / "data" / "sealed" / "SPY.csv"))
    with pytest.raises(DataError, match="sealed"):
        load_bars_csv(str(holdout.SEALED_FILE))                 # refused before any read: the file need not exist


def test_tuning_loader_refuses_a_file_with_only_later_bars(tmp_path):
    _series(tmp_path, "late.csv", start=date(2025, 1, 2), n=40)
    with pytest.raises(DataError, match="no bar on or before"):
        load_tuning_bars(str(tmp_path / "late.csv"))


def _bt(tmp_path, end):
    return rb.main(["--csv", str(tmp_path / "x.csv"), "--strategy", "buyhold", "--start", "2023-01-03",
                    "--end", end, "--out", str(tmp_path / "res" / f"bt-{end}.json"),
                    "--limits", str(tmp_path / "lim.yaml"), "--costs", COSTS_PATH])


def test_backtest_refuses_an_end_inside_the_holdout_and_clamps_the_bars(tmp_path, capsys):
    _series(tmp_path, "x.csv")
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    assert _bt(tmp_path, "2024-12-03") == 2
    assert "sealed" in capsys.readouterr().err
    assert not (tmp_path / "res" / "bt-2024-12-03.json").exists()
    assert _bt(tmp_path, "2024-12-02") == 0
    r = json.loads((tmp_path / "res" / "bt-2024-12-02.json").read_text())
    assert r["metrics"]["strategy"]["end"] <= "2024-12-02"


def test_grid_never_runs_past_the_cut_whatever_the_window_says(tmp_path):
    _series(tmp_path, "spy.csv")
    lim = relaxed_limits()
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(lim))
    spec = grid.load_spec({"symbols": ["SPY"], "csv": str(tmp_path / "spy.csv"),
                           "window": {"start": "2022-01-03", "end": "2030-01-01"},   # minus 2 years: 2028
                           "strategies": [{"name": "buyhold"}], "limits": str(tmp_path / "lim.yaml"),
                           "costs": COSTS_PATH})
    res = grid.run_grid(spec)
    assert res["meta"]["tuning_end"]["SPY"] <= "2024-12-02"
    assert all(r["metrics"]["end"] <= "2024-12-02" for r in res["results"])
    dates = weekdays(date(2023, 1, 3), 40) + [date(2024, 11, 29), CUT, date(2024, 12, 3)]
    assert grid.tuning_end_for(spec, dates) == CUT


def test_seal_moves_rows_by_date_text_into_one_file(tmp_path):
    (tmp_path / "data" / "verified").mkdir(parents=True)
    (tmp_path / "data" / "long").mkdir(parents=True)
    a = tmp_path / "data" / "verified" / "aaa_daily.csv"
    ds = _series(a.parent, a.name, start=date(2024, 11, 20), n=20)
    (a.parent / "aaa_daily.meta.json").write_text(json.dumps({"symbol": "AAA", "last_date": ds[-1].isoformat()}))
    b = tmp_path / "data" / "long" / "rf_daily.csv"
    b.write_text("date,rf\n2024-12-01,0.0001\n2024-12-02,0.0001\n2024-12-03,0.0002\n2026-12-03,0.0003\n")
    sealed = tmp_path / "data" / "sealed" / "holdout.csv"
    assert sh.main(["--root", str(tmp_path), "--sealed", str(sealed)]) == 0
    kept = a.read_text().splitlines()
    assert kept[0] == "date,open,high,low,close,volume" and kept[-1].startswith("2024-12-02,")
    assert all(line[:10] <= "2024-12-02" for line in kept[1:])
    assert b.read_text() == "date,rf\n2024-12-01,0.0001\n2024-12-02,0.0001\n"
    rows = sealed.read_text().splitlines()
    assert rows[0] == holdout.SEALED_HEADER
    assert [r for r in rows if r.startswith("data/long/")] == ["data/long/rf_daily.csv,2024-12-03,0.0002",
                                                         "data/long/rf_daily.csv,2026-12-03,0.0003"]
    moved = [r for r in rows[1:] if r.startswith("data/verified/aaa_daily.csv,")]
    assert len(moved) == len([d for d in ds if d > CUT]) and len(kept) - 1 + len(moved) == len(ds)
    meta = json.loads((a.parent / "aaa_daily.meta.json").read_text())
    assert meta["last_date"] == ds[-1].isoformat()                        # the fetch's fields stay
    assert meta["holdout_split"]["rows_sealed"] == len(moved) and meta["holdout_split"]["last_date_kept"] == "2024-12-02"
    assert sh.main(["--root", str(tmp_path), "--sealed", str(sealed)]) == 0     # a second run moves nothing
    assert sealed.read_text().splitlines() == rows


def _mini(tmp_path):
    f = tmp_path / "data" / "verified" / "zzz_daily.csv"
    f.parent.mkdir(parents=True)
    f.write_text("date,open,high,low,close,volume\n2024-12-02,1,1,1,1,1\n2024-12-03,2,2,2,2,2\n2025-01-02,3,3,3,3,3\n")
    return f, tmp_path / "data" / "sealed" / "holdout.csv"


def test_seal_after_a_failure_between_its_two_writes_keeps_each_sealed_row_once(tmp_path, monkeypatch):
    f, sealed = _mini(tmp_path)
    before = f.read_text()
    real_replace = os.replace

    def boom(src, dst, *a, **k):
        if Path(dst) == f:
            raise OSError("disk full (simulated)")
        return real_replace(src, dst, *a, **k)

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        holdout.seal_file(f, sealed, source="zzz")
    monkeypatch.setattr(os, "replace", real_replace)
    assert f.read_text() == before                              # the tuning file is whole, never half written
    assert [p.name for p in f.parent.iterdir()] == [f.name]     # no temporary file left behind
    assert holdout.seal_file(f, sealed, source="zzz") == 2      # the re-run finishes the move
    assert sealed.read_text().splitlines() == [holdout.SEALED_HEADER, "zzz,2024-12-03,2,2,2,2,2",
                                               "zzz,2025-01-02,3,3,3,3,3"]
    assert f.read_text().splitlines()[-1].startswith("2024-12-02,")


def test_sealing_the_same_file_twice_leaves_each_sealed_row_once(tmp_path):
    f, sealed = _mini(tmp_path)
    keep = f.read_text()
    holdout.seal_file(f, sealed, source="zzz")
    f.write_text(keep)                                          # the same rows turn up again
    holdout.seal_file(f, sealed, source="zzz")
    assert sealed.read_text().splitlines().count("zzz,2025-01-02,3,3,3,3,3") == 1
    assert len(sealed.read_text().splitlines()) == 3


def test_seal_from_rev_twice_leaves_each_sealed_row_once(tmp_path):
    env = dict(os.environ, GIT_AUTHOR_NAME="a", GIT_AUTHOR_EMAIL="a@a", GIT_COMMITTER_NAME="a", GIT_COMMITTER_EMAIL="a@a")
    run = lambda *c: subprocess.run(c, cwd=tmp_path, env=env, check=True, capture_output=True)  # noqa: E731
    run("git", "init", "-q")
    (tmp_path / "data" / "verified").mkdir(parents=True)
    (tmp_path / "data" / "verified" / "y.csv").write_text("date,open\n2024-12-02,1\n2024-12-04,1\n")
    run("git", "add", "-A")
    run("git", "commit", "-qm", "x")
    sealed = tmp_path / "sealed.csv"
    sh.seal_from_rev("HEAD", ["data/verified/y.csv"], sealed, tmp_path)
    sh.seal_from_rev("HEAD", ["data/verified/y.csv"], sealed, tmp_path)
    assert sealed.read_text().splitlines() == [holdout.SEALED_HEADER, "data/verified/y.csv,2024-12-04,1"]


def test_split_rows_refuses_a_file_without_dates():
    with pytest.raises(holdout.HoldoutError):
        holdout.split_rows(["symbol,close", "SPY,1"])
    with pytest.raises(holdout.HoldoutError):
        holdout.split_rows(["date,close", "12/03/2024,1"])


def test_forward_sim_scores_no_day_before_forward_start_and_reads_holdout_days_as_lookback(tmp_path):
    ds = weekdays(date(2025, 1, 2), 520)                     # made-up bars, mostly holdout-dated
    assert ds[0] < holdout.FORWARD_START < ds[-1]
    for sym, k in (("SPY", 1.0), ("QQQ", 1.4)):
        write_csv(tmp_path / f"{sym}.csv", ds, [100 + k * i * 0.1 for i in range(len(ds))])
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}]))
    (tmp_path / "r.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n")
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs()))
    assert fs.main(["--now", f"{(ds[-1] + timedelta(days=1)).isoformat()}T00:10:00", "--bars-dir", str(tmp_path), "--out", str(tmp_path / "o.json"),
                    "--candidates", str(tmp_path / "c.yaml"), "--rules", str(tmp_path / "r.yaml"),
                    "--limits", str(tmp_path / "lim.yaml"), "--costs", str(tmp_path / "cost.yaml")]) == 0
    r = json.loads((tmp_path / "o.json").read_text())
    days = [d for d, _ in r["benchmark_curve"]]
    for x in r["results"]:
        days += [d for d, _ in x["curve"]]
    for b in r["baselines"]:
        days += [d for d, _ in b.get("curve", [])]
    days += [d for rows in r["opens"].values() for d, _ in rows]
    assert days and min(days) >= "2026-12-03"
    trend = next(x for x in r["results"] if x["label"] == "QQQ weekly 26")
    assert trend["fills"] >= 1           # a 26-week signal on day one: only holdout-dated look-back can give it


def test_repo_tuning_files_hold_no_bar_after_the_cut():
    """Reads the first column of the last line only, never a price."""
    files = sorted(p for g in sh.DEFAULT_GLOBS for p in ROOT.glob(g))
    assert files
    for p in files:
        last = p.read_text(encoding="utf-8").rstrip("\n").splitlines()[-1]
        assert last.split(",", 1)[0] <= "2024-12-02", p.name


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_sealed_folder_is_ignored_by_git():
    r = subprocess.run(["git", "check-ignore", "-q", "data/sealed/holdout.csv"], cwd=ROOT, capture_output=True)
    assert r.returncode == 0


# ---- the "used once" guard (chunk 24.17, A33): made-up record files in tmp_path, never the sealed file ----------

def test_the_used_once_guard_records_the_first_use_and_refuses_the_second(tmp_path):
    rec = tmp_path / "used.json"
    assert holdout.first_use(rec) is None
    first = holdout.use_once(rec, by="owner", when="2026-12-10T09:00:00", note="first look")
    assert first == {"by": "owner", "when": "2026-12-10T09:00:00", "note": "first look"}
    assert holdout.first_use(rec) == first
    with pytest.raises(holdout.HoldoutError) as e:
        holdout.use_once(rec, by="someone-else", when="2026-12-11T09:00:00")
    assert "owner" in str(e.value) and "2026-12-10T09:00:00" in str(e.value)
    assert holdout.first_use(rec) == first                    # the record is untouched by the refusal


def test_the_used_once_guard_fails_closed_on_an_unreadable_record(tmp_path):
    rec = tmp_path / "used.json"
    rec.write_text("", encoding="utf-8")                      # a record cut short is still a record
    with pytest.raises(holdout.HoldoutError):
        holdout.use_once(rec, by="owner", when="2026-12-10")
    rec.write_text("{not json", encoding="utf-8")
    with pytest.raises(holdout.HoldoutError):
        holdout.first_use(rec)


def test_the_used_once_guard_needs_who_and_when(tmp_path):
    for by, when in [("", "2026-12-10"), ("owner", ""), (None, "2026-12-10"), ("owner", None), ("  ", "x")]:
        with pytest.raises(holdout.HoldoutError):
            holdout.use_once(tmp_path / "u.json", by=by, when=when)
    assert not (tmp_path / "u.json").exists()


def _bad_record(kind, tmp_path):
    rec = tmp_path / "u.json"
    if kind == "dangling":
        os.symlink(tmp_path / "nowhere", rec)
    elif kind == "dir":
        rec.mkdir()
    else:
        rec.write_bytes(b"\xff\xfe\x00{")
    return rec


@pytest.mark.parametrize("kind", ["dangling", "dir", "bytes"])
def test_the_used_once_guard_fails_closed_on_anything_unreadable_at_the_path(tmp_path, kind):
    rec = _bad_record(kind, tmp_path)
    with pytest.raises(holdout.HoldoutError):
        holdout.first_use(rec)
    with pytest.raises(holdout.HoldoutError):
        holdout.use_once(rec, by="a", when="b")


def test_the_used_once_guard_makes_its_folder_and_keeps_to_one_record(tmp_path):
    rec = tmp_path / "deep" / "er" / "used.json"
    holdout.use_once(rec, by="owner", when="2026-12-10")
    assert rec.exists() and not list(rec.parent.glob("*.tmp"))
    assert not rec.read_bytes().endswith(b"\r\n")


def test_nothing_calls_the_used_once_guard_yet():
    """Arming the holdout stays the owner's (Question 4): no module but the guard's own refers to it."""
    for p in list((ROOT / "engine").glob("*.py")) + list((ROOT / "scripts").glob("*.py")):
        if p.name != "holdout.py":
            assert "use_once" not in p.read_text(encoding="utf-8"), p.name
    assert holdout.USED_FILE.name == "holdout-used.json" and not holdout.is_sealed_path(holdout.USED_FILE)


def test_an_append_after_a_cut_last_line_starts_on_a_new_line(tmp_path):
    sealed = tmp_path / "data" / "sealed" / "holdout.csv"
    sealed.parent.mkdir(parents=True)
    sealed.write_text(holdout.SEALED_HEADER + "\nz,2025-01-02,3,3,3,3,3")   # no newline: a write cut short
    assert holdout.append_sealed(sealed, "z", ["2025-01-03,4,4,4,4,4"]) == 1
    assert sealed.read_text().splitlines() == [holdout.SEALED_HEADER, "z,2025-01-02,3,3,3,3,3",
                                               "z,2025-01-03,4,4,4,4,4"]


# ---- 32.2 (table 32.2: holdout#56, holdout#8) -----------------------------------------------------------------

def test_mu3_holdout_56_the_seal_writes_one_header_once_into_a_new_empty_or_filled_file(tmp_path):
    sealed = tmp_path / "sealed" / "holdout.csv"
    assert holdout.append_sealed(sealed, "a.csv", ["2024-12-03,1", "2024-12-04,2"]) == 2        # no file: header first
    assert sealed.read_text().splitlines() == [holdout.SEALED_HEADER, "a.csv,2024-12-03,1", "a.csv,2024-12-04,2"]
    assert holdout.append_sealed(sealed, "b.csv", ["2024-12-03,9"]) == 1                      # a filled file: no 2nd header
    assert sealed.read_text().splitlines() == [holdout.SEALED_HEADER, "a.csv,2024-12-03,1", "a.csv,2024-12-04,2",
                                               "b.csv,2024-12-03,9"]
    assert holdout.append_sealed(sealed, "b.csv", ["2024-12-03,9"]) == 0                      # the same row again: nothing
    assert sealed.read_text().count(holdout.SEALED_HEADER) == 1
    empty = tmp_path / "sealed" / "empty.csv"
    empty.write_text("")                                                                       # an empty file gets the header
    assert holdout.append_sealed(empty, "a.csv", ["2024-12-03,1"]) == 1
    assert empty.read_text().splitlines() == [holdout.SEALED_HEADER, "a.csv,2024-12-03,1"]
    assert holdout.append_sealed(empty, "a.csv", []) == 0 and empty.read_text().count(holdout.SEALED_HEADER) == 1


def test_mu3_holdout_8_the_window_list_starts_at_its_first_item():
    # the list's items are also read one by one as dates ("window[i]: dated ..."); only the start and span lines matter here
    first = holdout.holdout_hits({"window": ["2025-01-01", "2020-01-01", "2020-06-01"]})
    assert "/: starts 2025-01-01" in first                 # the first item is the start; the second (2020) is not
    span = holdout.holdout_hits({"window": ["2020-01-01", "2027-01-05"]})     # from before the holdout to after it
    assert "/: spans 2020-01-01..2027-01-05" in span
    third = holdout.holdout_hits({"window": ["2020-01-01", "2025-01-01", "2020-06-01"]})   # first and last before the cut
    assert not [h for h in third if "starts" in h or "ends" in h or "spans" in h]
