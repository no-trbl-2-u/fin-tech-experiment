"""scripts/export_curves.py stops when a combination cannot be checked (26.14, A35, D72, finding P3-I).

Made-up stored grids and a stand-in for the grid run: no bars, no network.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import export_curves as ec  # noqa: E402

HOLD = {"symbol": "SPY", "strategy": "buyhold"}
TREND = {"symbol": "SPY", "strategy": "trend", "months": 6}


def stored(*rows):
    return {"results": [{"combo": c, "metrics": {"total_return": r, "max_drawdown": d}} for c, r, d in rows]}


@pytest.fixture
def world(tmp_path, monkeypatch):
    (tmp_path / "results").mkdir()
    monkeypatch.setattr(ec, "ROOT", tmp_path)
    monkeypatch.setattr(ec.grid, "load_spec", lambda p, root=None: {"dials": {}, "montecarlo": None})

    def put(doc, rerun):
        """Store `doc` as grid-9001 and make the re-run give `rerun`: [(combo-without-cost, ret, dd)]."""
        (tmp_path / "results" / "grid-9001.json").write_text(json.dumps(doc))
        monkeypatch.setattr(ec.grid, "run_grid", lambda spec, keep_curves=False: {"results": [
            {"combo": {**c, "cost_multiplier": spec["dials"]["cost_multiplier"][0]},
             "metrics": {"total_return": r, "max_drawdown": d}, "curve": [["2020-01-01", 1], ["2020-01-08", 1.1]]}
            for c, r, d in rerun]})
        return tmp_path / "o.json"
    return put


def run(out, capsys):
    rc = ec.main(["--out", str(out), "9001:x.yaml"])
    c = capsys.readouterr()
    return rc, c.out, c.err


def test_every_combination_matching_writes_the_curves_and_says_how_many(world, capsys):
    out = world(stored(({**HOLD, "cost_multiplier": 1}, 0.5, 0.2), ({**HOLD, "cost_multiplier": 3}, 0.4, 0.2),
                       ({**TREND, "cost_multiplier": 1}, 0.3, 0.1)),
                [(HOLD, 0.5, 0.2), (TREND, 0.3, 0.1)])
    rc, so, _ = run(out, capsys)
    assert rc == 0 and len(json.loads(out.read_text())) == 2
    assert "2 curves" in so and "2 matched stored results" in so


def test_a_rerun_combination_with_no_stored_match_stops_and_names_it_and_writes_nothing(world, capsys):
    """The audit's proof: a stored grid whose combos carry no cost dial gave `[]` and 'all match'."""
    out = world(stored((HOLD, 0.5, 0.2)), [(HOLD, 0.1, 0.05)])
    rc, so, err = run(out, capsys)
    assert rc == 1 and not out.exists() and "all match" not in so
    assert "buyhold" in err and "no stored" in err


def test_a_stored_cost_1x_result_that_gets_no_curve_stops_and_names_it(world, capsys):
    out = world(stored(({**HOLD, "cost_multiplier": 1}, 0.5, 0.2), ({**TREND, "cost_multiplier": 1}, 0.3, 0.1)),
                [(HOLD, 0.5, 0.2)])
    rc, so, err = run(out, capsys)
    assert rc == 1 and not out.exists() and "trend" in err and "no curve" in err


def test_no_curve_at_all_is_a_stop_not_an_empty_list(world, capsys):
    out = world(stored(({**HOLD, "cost_multiplier": 3}, 0.5, 0.2)), [])
    rc, so, err = run(out, capsys)
    assert rc == 1 and not out.exists() and "wrote" not in so


def test_a_figure_that_differs_still_stops(world, capsys):
    out = world(stored(({**HOLD, "cost_multiplier": 1}, 0.5, 0.2)), [(HOLD, 0.6, 0.2)])
    rc, _, err = run(out, capsys)
    assert rc == 1 and not out.exists() and "0.6" in err
