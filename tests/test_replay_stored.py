"""Replay three stored result rows (TW-3, D89): one buy and hold, one trend, one vol target, each on its tuning
window, from the repo's own bar files. Every figure must equal the stored one to 1e-9. A change that moves one
must say so in tests/golden/moved.json (the row, the metric, the old and the new figure, and the experiment file
that explains it); an entry for a figure that did not move fails too.

Reads only data/verified/*.csv (clamped at the tuning end by engine.data.load_tuning_bars, so no holdout date is
loaded), config/ and results/. No network. Runs in `pytest -q tests`, so in `pnpm verify`."""
import json
import socket
import time
from pathlib import Path

import pytest
import yaml

from engine import grid, holdout, metrics

ROOT = Path(__file__).resolve().parents[1]
MOVED = ROOT / "tests" / "golden" / "moved.json"
TOL = 1e-9

# (row name, experiment, its registered spec, the one strategy to run, the stored combination)
ROWS = [
    ("0006 SPY buy and hold", "0006", "docs/checkins/2026-12-04d-grid.yaml", {"name": "buyhold"},
     {"symbol": "SPY", "strategy": "buyhold", "cost_multiplier": 1}),
    ("0006 SPY trend 10 months", "0006", "docs/checkins/2026-12-04d-grid.yaml", {"name": "trend", "months": [10]},
     {"symbol": "SPY", "strategy": "trend", "months": 10, "cost_multiplier": 1}),
    ("0026 QQQ hold vol target 0.2", "0026", "docs/checkins/2026-12-08a-grid.yaml",
     {"name": "buyhold", "vol_target": 0.20},
     {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.2, "cost_multiplier": 1}),
]


def stored(exp, combo):
    rows = json.loads((ROOT / "results" / f"grid-{exp}.json").read_text(encoding="utf-8"))["results"]
    found = [r for r in rows if r["combo"] == combo]
    assert len(found) == 1, f"{exp}: no stored row for {combo}"
    return found[0]["metrics"]


def replay(exp, spec_path, strategy, combo):
    raw = yaml.safe_load((ROOT / spec_path).read_text(encoding="utf-8"))
    raw.update(strategies=[strategy])
    raw.pop("montecarlo", None)                                  # a dashboard view, not a metric of the row
    raw["dials"] = {**raw["dials"], "cost_multiplier": [1]}
    got = grid.run_grid(grid.load_spec(raw, root=ROOT))["results"]
    assert [r["combo"] for r in got] == [combo]
    return got[0]["metrics"]


def same(old, new):
    if isinstance(old, bool) or isinstance(new, bool) or not isinstance(old, (int, float)):
        return old == new
    return isinstance(new, (int, float)) and abs(old - new) <= TOL


def moved_figures(rows=ROWS):
    """{(row, metric): (stored, replayed)} for every stored figure the replay no longer reproduces."""
    out = {}
    for name, exp, spec, strategy, combo in rows:
        old, new = stored(exp, combo), replay(exp, spec, strategy, combo)
        for k, v in old.items():
            if not same(v, new.get(k, "missing")):
                out[(name, k)] = (v, new.get(k, "missing"))
    return out


def problems(diffs, entries, root=ROOT):
    """What is wrong between the figures that moved and the moved.json entries; [] when they agree."""
    out, seen = [], set()
    for e in entries:
        key = (e.get("row"), e.get("metric"))
        miss = [f for f in ("row", "metric", "old", "new", "file") if f not in e]
        if miss:
            out.append(f"moved.json entry {e} lacks {miss}")
            continue
        seen.add(key)
        if not (root / e["file"]).is_file() or not str(e["file"]).startswith("docs/experiments/"):
            out.append(f"moved.json {key}: {e['file']} is not a file in docs/experiments/")
        if key not in diffs:
            out.append(f"moved.json {key} names a figure that did not move")
        elif not (same(e["old"], diffs[key][0]) and same(e["new"], diffs[key][1])):
            out.append(f"moved.json {key}: says {e['old']} -> {e['new']}, the replay has {diffs[key]}")
    for key, (old, new) in diffs.items():
        if key not in seen:
            out.append(f"{key[0]}: {key[1]} moved from {old} to {new}; add it to tests/golden/moved.json "
                       f"with the experiment file that says why")
    return out


@pytest.fixture(scope="module")
def replayed():
    """The replay once, with the time it took, the bar files it opened, and the network shut."""
    from engine import data
    opened, real_load, real_socket = [], data.load_bars_csv, socket.socket

    def spy(path, *a, **k):
        opened.append(Path(path))
        return real_load(path, *a, **k)

    def no_net(*a, **k):
        raise AssertionError("the replay opened a network socket")
    data.load_bars_csv, socket.socket = spy, no_net
    t = time.time()
    try:
        diffs = moved_figures()
    finally:
        data.load_bars_csv, socket.socket = real_load, real_socket
    return {"diffs": diffs, "seconds": time.time() - t, "opened": opened}


def test_three_stored_rows_replay_to_the_stored_figures(replayed):                               # A4, A5
    entries = json.loads(MOVED.read_text(encoding="utf-8"))
    assert problems(replayed["diffs"], entries) == []


def test_the_replay_reads_only_repo_bar_files_before_the_holdout_in_under_a_minute(replayed):  # A4
    assert replayed["seconds"] < 60
    assert replayed["opened"], "no bar file was read"
    for p in replayed["opened"]:
        rel = (p if p.is_absolute() else ROOT / p).resolve().relative_to(ROOT)
        assert rel.parts[:2] == ("data", "verified"), rel
    for name, exp, _, _, combo in ROWS:
        end = stored(exp, combo)["end"]
        assert end <= holdout.TUNING_END.isoformat(), (name, end)


def plant_floor(monkeypatch):
    real = metrics.cvar
    monkeypatch.setattr(metrics, "cvar", lambda *a, **k: max(real(*a, **k), 0.1))
    return moved_figures([ROWS[2]])


@pytest.fixture(scope="module")
def planted():
    """The replay of the third row with the CVaR floor planted, once (39.4): read-only, and the two tests that
    start from it still plant the floor again where they replay a second time."""
    with pytest.MonkeyPatch.context() as mp:
        return plant_floor(mp)


def test_a_planted_cvar_floor_makes_the_replay_fail(planted):                                    # A5
    diffs = planted
    assert any(k[1] in ("cvar95", "cvar_ratio") for k in diffs), diffs
    assert problems(diffs, [])                                       # its own empty list, not the shipped file


def test_a_valid_entry_for_a_moved_figure_is_accepted_while_the_replay_still_differs(planted, monkeypatch):   # A5
    diffs = planted
    assert diffs
    some = next(p for p in (ROOT / "docs" / "experiments").glob("*.md"))
    entries = [{"row": r, "metric": m, "old": old, "new": new, "file": f"docs/experiments/{some.name}"}
               for (r, m), (old, new) in diffs.items()]
    plant_floor(monkeypatch)                                          # the floor is in force for the second replay
    assert problems(diffs, []) and moved_figures([ROWS[2]])           # still differs, and fails without entries
    assert problems(diffs, entries) == []


def test_an_entry_for_a_moved_figure_is_accepted_only_whole(tmp_path):                           # A5
    exp = tmp_path / "docs" / "experiments"
    exp.mkdir(parents=True)
    (exp / "fix-x.md").write_text("why", encoding="utf-8")
    diffs = {("r", "cagr"): (0.1, 0.2)}
    good = {"row": "r", "metric": "cagr", "old": 0.1, "new": 0.2, "file": "docs/experiments/fix-x.md"}
    assert problems(diffs, [good], root=tmp_path) == []
    assert problems(diffs, [], root=tmp_path)                                                    # moved, no entry
    assert problems(diffs, [{**good, "new": 0.3}], root=tmp_path)                                # wrong new figure
    assert problems(diffs, [{**good, "file": "docs/experiments/none.md"}], root=tmp_path)        # no such file
    assert problems(diffs, [{k: v for k, v in good.items() if k != "old"}], root=tmp_path)       # incomplete
    assert problems({}, [good], root=tmp_path)                                                   # did not move
    assert problems(diffs, [good, {**good, "metric": "trades", "old": 1, "new": 2}], root=tmp_path)


def test_the_shipped_moved_list_parses_and_each_entry_is_well_formed():                           # A5
    entries = json.loads(MOVED.read_text(encoding="utf-8"))
    assert isinstance(entries, list)
    for e in entries:
        assert isinstance(e, dict) and all(f in e for f in ("row", "metric", "old", "new", "file")), e
        assert e["row"] in {r[0] for r in ROWS}, e
        assert str(e["file"]).startswith("docs/experiments/") and (ROOT / e["file"]).is_file(), e
        assert not same(e["old"], e["new"]), e
