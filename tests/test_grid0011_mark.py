"""Grid-0011's non-reproduction has a written cause and 0011 is marked (plan spec 18, chunk 18.10, A10)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_0011_is_marked_and_the_finding_names_its_cause():
    note = (ROOT / "docs" / "experiments" / "0011-bonds-when-out.md").read_text(encoding="utf-8")
    assert "## Reproduction (2026-12-06" in note and "Non-reproducible with today's engine; cause found" in note
    finding = (ROOT / "docs" / "experiments" / "analysis-grid-0011-2026-12-06.md").read_text(encoding="utf-8")
    assert "Cause found" in finding and "039afba" in finding


def test_the_old_engine_run_matched_every_stored_row_and_the_new_one_matches_0013():
    d = ROOT / "results" / "analysis-grid-0011-2026-12-06"
    old = json.loads((d / "r-old.json").read_text())["rows"]
    assert len(old) == 6 and all(r["match"] for r in old)
    fixed = json.loads((d / "r-039.json").read_text())["rows"]
    g13 = {json.dumps(r["combo"], sort_keys=True): r["metrics"]
           for r in json.loads((ROOT / "results" / "grid-0013.json").read_text())["results"]}
    for r in fixed:
        m = g13[json.dumps(r["combo"], sort_keys=True)]
        assert abs(m["total_return"] - r["total_return"]) < 1e-9 and abs(m["max_drawdown"] - r["max_drawdown"]) < 1e-9
