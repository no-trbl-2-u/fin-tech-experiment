"""scripts/spread_test_run.py (plan 44, chunk 44.10): refused before anything is read while the cost numbers or the entry
are absent, and one run, once, on made-up bars in a temp repo root. The real repo's files are never the root here."""
import importlib.util
import os
import shutil
from datetime import date
from pathlib import Path

import pytest
import yaml

from helpers import ROOT
from spreadtest_helpers import DAYS, SPREAD, series, write_raw
from synth import write_csv

spec = importlib.util.spec_from_file_location("spread_test_run", os.path.join(ROOT, "scripts", "spread_test_run.py"))
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)


def fake_root(tmp_path, spread=SPREAD, entry=True, bars=True):
    root = tmp_path / "repo"
    (root / "config").mkdir(parents=True)
    for n in ("limits.yaml", "options_spread.yaml", "options.yaml"):
        shutil.copy(Path(ROOT) / "config" / n, root / "config" / n)
    cfg = yaml.safe_load((root / "config" / "options.yaml").read_text())
    cfg.pop("spread", None)
    if spread is not None:
        cfg["spread"] = dict(spread)
    (root / "config" / "options.yaml").write_text(yaml.safe_dump(cfg))
    if entry:
        (root / "docs" / "experiments").mkdir(parents=True)
        (root / "docs" / "experiments" / "options-spread-test-2026-12-20.md").write_text(
            "# Options spread experiment O-0001\n\n- id: O-0001 (a made-up entry for a test)\n")
    if bars:
        write_raw(root / "data" / "options" / "raw")
        (root / "data" / "verified").mkdir(parents=True)
        write_csv(root / "data" / "verified" / "spy_daily.csv", DAYS, series()["SPY"])
    return root


def run(root, capsys, *argv):
    rc = script.main(list(argv), root=root, today=date(2026, 12, 20))
    out = capsys.readouterr()
    return rc, out.out, out.err


def test_refused_when_the_measured_cost_numbers_are_absent(tmp_path, capsys):
    root = fake_root(tmp_path, spread=None)
    rc, out, err = run(root, capsys)
    assert rc == 2 and "REFUSED" in err and "spread" in err and out == ""
    assert not (root / "results").exists()


def test_refused_when_one_cost_number_is_absent(tmp_path, capsys):
    root = fake_root(tmp_path, spread={"leg_half_width_usd": 0.02})
    rc, _, err = run(root, capsys)
    assert rc == 2 and "leg_half_width_frac" in err and not (root / "results").exists()


def test_refused_when_the_experiment_entry_does_not_exist(tmp_path, capsys):
    root = fake_root(tmp_path, entry=False)
    rc, _, err = run(root, capsys)
    assert rc == 2 and "O-0001" in err and not (root / "results").exists()
    (root / "docs" / "experiments").mkdir(parents=True)
    (root / "docs" / "experiments" / "other.md").write_text("- id: O-0002\n")       # another entry is not this one
    rc, _, err = run(root, capsys)
    assert rc == 2 and "O-0001" in err and not (root / "results").exists()


def test_the_repo_as_it_stands_is_refused_before_any_data_is_opened(tmp_path, capsys, monkeypatch):
    """The checked-in config has no measured costs: the script stops at that line, whatever else exists. Bars are replaced by
    a loader that fails the test if anything asks for a price file."""
    from engine import data, options
    cfg = options.load_options_config(os.path.join(ROOT, "config", "options.yaml"))
    if isinstance(cfg.get("spread"), dict):
        pytest.skip("the measured costs have been written: the script is armed; this guard has done its job")
    monkeypatch.setattr(data, "load_tuning_bars", lambda *a, **k: pytest.fail("a price file was opened"))
    monkeypatch.setattr(data, "load_bars_csv", lambda *a, **k: pytest.fail("a price file was opened"))
    root = fake_root(tmp_path, spread=None, entry=False)
    shutil.copy(Path(ROOT) / "config" / "options.yaml", root / "config" / "options.yaml")
    rc, _, err = run(root, capsys)
    assert rc == 2 and "REFUSED" in err and not (root / "results").exists()


def test_the_guard_is_checked_before_a_price_file_is_opened(tmp_path, capsys):
    root = fake_root(tmp_path, bars=False)               # no bars at all: the refusal must be about the guard, not the bars
    (root / "results" / "spreadtest").mkdir(parents=True)
    (root / "results" / "spreadtest" / "run-O-0001.done").write_text("x")
    rc, _, err = run(root, capsys)
    assert rc == 2 and "run once" in err and "meta" not in err


def test_one_run_on_made_up_bars_then_a_second_is_refused(tmp_path, capsys):
    root = fake_root(tmp_path)
    tree = {p.relative_to(root) for p in root.rglob("*")}
    rc, out, err = run(root, capsys)
    assert rc == 0, err
    assert {p for p in {p.relative_to(root) for p in root.rglob("*")} - tree if p.parts[0] != "results"} == set()   # only results/ grew
    assert "O-0001: attempts counted 2" in out and "version C" in out and "version D" in out and "limits table: 14 rows" in out
    results = root / "results" / "spreadtest"
    names = sorted(p.name for p in results.iterdir() if p.is_file())
    assert names == ["attempts.jsonl", "limits-table-O-0001.json", "report-O-0001.json", "run-O-0001.done"]
    before = (results / "attempts.jsonl").read_bytes()
    rc, out, err = run(root, capsys)
    assert rc == 2 and "run once" in err and out == ""
    assert (results / "attempts.jsonl").read_bytes() == before


def test_the_model_priced_label_flag_makes_every_version_fail(tmp_path, capsys):
    root = fake_root(tmp_path)
    rc, out, err = run(root, capsys, "--label", "model-priced, not evidence")
    assert rc == 0, err
    assert "fails" in out and "experiment fails" in out


def test_bars_after_the_last_tuning_day_are_cut_and_never_enter_the_window(tmp_path, capsys):
    import json
    from synth import weekdays
    root = fake_root(tmp_path, bars=False)
    late = weekdays(date(2023, 12, 1), 400)
    assert late[-1] > date(2024, 12, 2)
    ser = {s: [100 + 0.1 * i + 3 * __import__("math").sin(i / 3) for i in range(len(late))] for s in ("SPY", "QQQ", "IWM")}
    write_raw(root / "data" / "options" / "raw", days=late, ser=ser, last_date=date(2024, 12, 2))      # a meta that understates
    (root / "data" / "verified").mkdir(parents=True)
    write_csv(root / "data" / "verified" / "spy_daily.csv", late, ser["SPY"])
    rc, out, err = run(root, capsys)
    assert rc == 0, err
    results = root / "results" / "spreadtest"
    ends = {json.loads(x)["window"]["end"] for x in (results / "attempts.jsonl").read_text().splitlines()}
    assert ends == {"2024-12-02"}
    assert json.loads((results / "report-O-0001.json").read_text())["window"]["end"] == "2024-12-02"
