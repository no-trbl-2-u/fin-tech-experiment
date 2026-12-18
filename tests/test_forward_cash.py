"""Idle cash in a T-bill fund in the forward simulation (plan/23, chunk 23.2; ADR-0043; closes A2, A3, A4).

`--cash-symbol BIL` runs every entry of the forward file (the rule in force, each candidate, each generated rule, the
never-change shadow and the AI trader's replay) with its idle share held in BIL; the benchmark (SPY held) and the fixed
baselines are as they were. Off, the file is byte for byte what it was. Made-up bars only: no network, no data/ file,
nothing in the holdout.

The golden files in tests/fixtures/forward_cash/ were built by the code before this chunk (base 4d664d8,
`scripts/forward_sim.py` and `engine/grid.py` as they were there), from the made-up bars and config files beside them:

    python scripts/forward_sim.py --now 2026-12-17T00:10:00 --bars-dir tests/fixtures/forward_cash/bars \\
        --out tests/fixtures/forward_cash/expected_off.json --candidates tests/fixtures/forward_cash/candidates.yaml \\
        --rules tests/fixtures/forward_cash/rules.yaml --generated tests/fixtures/forward_cash/generated.yaml \\
        --ai-decisions tests/fixtures/forward_cash/ai_trader --limits tests/fixtures/forward_cash/limits.yaml \\
        --costs tests/fixtures/forward_cash/costs.yaml

and `grid_rows()` below for expected_grid_rows.json. A golden file, not a run of the old script from git: it needs no
git history (a shallow clone has none) and keeps the old answer fixed even after the script moves on. The bars, the
limits and the costs are files too, so neither the calendar package nor a change to config/ moves the answer.
"""
import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import forward_sim as fs  # noqa: E402

from engine import grid, loop_log, trials  # noqa: E402
from engine.fetch import Row, write_bars  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "forward_cash"
NOW = "2026-12-17T00:10:00"


def argv(bars, out, *extra, fix=FIX):
    return ["--now", NOW, "--bars-dir", str(bars), "--out", str(out),
            "--candidates", str(fix / "candidates.yaml"), "--rules", str(fix / "rules.yaml"),
            "--generated", str(fix / "generated.yaml"), "--ai-decisions", str(fix / "ai_trader"),
            "--limits", str(fix / "limits.yaml"), "--costs", str(fix / "costs.yaml"), *extra]


def grid_rows():
    """The rows of a grid without `cash_rate` on the made-up bars in the fixture (the text of the golden file)."""
    g = FIX / "grid"
    spec = grid.load_spec({
        "symbols": ["SPY"], "csv": str(g / "spy.csv"), "window": {"start": "2018-03-29", "end": "2021-04-10"},
        "strategies": [{"name": "buyhold"}, {"name": "buyhold", "vol_target": 0.15},
                       {"name": "trend_weekly", "weeks": [4]}],
        "dials": {"cost_multiplier": [1]},
        "limits": str(FIX / "limits.yaml"), "costs": str(FIX / "costs.yaml")})
    assert spec["cash_rate"] is None
    return json.dumps(grid.run_grid(spec)["results"], indent=1, sort_keys=True, default=str) + "\n"


# ---- A2: with the switch off, nothing moves ------------------------------------------------------

def test_a2_forward_file_without_the_switch_is_byte_identical_to_the_one_the_unchanged_code_built(tmp_path):
    assert fs.main(argv(FIX / "bars", tmp_path / "o.json")) == 0
    assert (tmp_path / "o.json").read_bytes() == (FIX / "expected_off.json").read_bytes()
    assert "cash_basis" not in json.loads((tmp_path / "o.json").read_text())


def test_a2_a_grid_without_cash_rate_gives_the_rows_it_gave_before():
    assert grid_rows() == (FIX / "expected_grid_rows.json").read_text()
