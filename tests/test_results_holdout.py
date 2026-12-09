"""CI fails a result file that ends inside the holdout (plan spec 18, chunk 18.6, acceptance A6; ADR-0039).

Every JSON file under `results/` is checked, except the two runs made before the seal (0001 and 0002),
which are not opened here: their experiment notes carry the exposure instead. `results/forward/` is local
output (ignored by git) and starts after the holdout.
"""
import json
from pathlib import Path

import pytest

from engine import holdout

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"


def _files():
    return sorted(p for p in RESULTS.rglob("*.json")
                  if p.name not in holdout.EXPOSED_RESULTS and "forward" not in p.relative_to(RESULTS).parts)


def test_there_are_result_files_to_check():
    assert len(_files()) >= 10


@pytest.mark.parametrize("path", _files(), ids=lambda p: p.relative_to(RESULTS).as_posix())
def test_no_result_file_ends_inside_the_holdout(path):
    assert holdout.holdout_hits(json.loads(path.read_text(encoding="utf-8"))) == []


def test_the_exception_list_is_exactly_0001_and_0002():
    assert holdout.EXPOSED_RESULTS == ("0001-buyhold.json", "0002-trend.json")
    for name in holdout.EXPOSED_RESULTS:
        assert (RESULTS / name).exists()


@pytest.mark.parametrize("exp", ["0001", "0002"])
def test_the_exposed_runs_carry_a_note_that_they_saw_the_holdout(exp):
    note = next((ROOT / "docs" / "experiments").glob(f"{exp}-*.md")).read_text(encoding="utf-8")
    assert "## Holdout exposure" in note and "ADR-0039" in note
    assert "2024-12-03 to 2026-12-02" in note


@pytest.mark.parametrize("obj", [
    {"start": "2016-01-04", "end": "2024-12-03"},                                  # a backtest one day in
    {"meta": {"tuning_end": {"SPY": "2024-12-02", "QQQ": "2025-06-30"}}},          # a grid, one symbol in
    {"results": [{"metrics": {"start": "2020-01-02", "end": "2026-12-02"}}]},      # a grid row, last holdout day
    {"window": ["2016-01-04", "2025-01-02"]},                                      # an analysis
    {"last_date": "2026-01-15"},
    {"start": "2016-01-04", "end": "2027-03-01"},                                  # runs straight through it
])
def test_a_file_touching_the_holdout_is_caught(obj):
    assert holdout.holdout_hits(obj)


@pytest.mark.parametrize("obj", [
    {"start": "2016-01-04", "end": "2024-12-02"},
    {"meta": {"tuning_end": {"SPY": "2015-12-31"}}, "results": [{"metrics": {"end": "2015-12-31"}}]},
    {"forward_start": "2026-12-03", "last_date": "2026-12-20", "results": [{"curve": [["2026-12-03", 2000]]}]},
    {"window": ["2016-01-04", "2024-12-02"], "note": "end of 2025 is a word here, not a date key"},
    {},
])
def test_a_file_clear_of_the_holdout_passes(obj):
    assert holdout.holdout_hits(obj) == []


@pytest.mark.parametrize("obj", [
    {"start": "2025-03-03", "end": "2027-01-05"},                                  # starts inside, ends after
    {"window": ["2025-03-03", "2027-01-05"]},                                      # the same, as a window list
    {"start": "2025-03-03"},                                                       # only a start inside
    {"first_date": "2025-03-03"},
    {"curve": [["2024-11-29", 1.0], ["2025-06-02", 1.2]]},                         # a date held in a curve
    {"results": [{"returns": [["2025-06-02", 0.01]]}]},                            # ... or a return list, nested
    {"curve": [{"date": "2025-06-02", "equity": 1.2}]},
    {"dates": ["2024-11-29", "2025-06-02"]},
    {"returns": {"2025-06-02": 0.01}},                                             # a return keyed by date
])
def test_every_span_or_date_inside_the_holdout_is_caught(obj):
    assert holdout.holdout_hits(obj)


@pytest.mark.parametrize("obj", [
    {"start": "2026-12-03", "end": "2026-12-20"},                                  # a forward record
    {"start": "2026-12-03"},
    {"curve": [["2024-11-29", 1.0], ["2024-12-02", 1.1]]},                         # tuning dates only
    {"curve": [["2026-12-03", 1.0], ["2026-12-04", 1.1]], "returns": {"2026-12-04": 0.01}},
    {"start": "2016-01-04", "end": "2024-12-02", "curve": [["2024-12-02", 1.0]]},
])
def test_forward_and_tuning_records_are_not_flagged(obj):
    assert holdout.holdout_hits(obj) == []


# ---- 26.22 (MU-M): a date written as a full time stamp is still a date ------------------------------------------

def test_mu_m_a_time_stamp_inside_the_holdout_is_caught_and_one_before_it_passes():
    for obj in (
        {"start": "2016-01-04", "end": "2024-12-03T00:00:00"},                     # the first holdout day, as a time stamp
        {"start": "2016-01-04", "end": "2025-06-02T16:00:00+00:00"},
        {"curve": [["2024-11-29T21:00:00", 1.0], ["2025-06-02T21:00:00", 1.2]]},
        {"window": ["2016-01-04T00:00:00", "2026-12-02T23:59:59"]},
    ):
        assert holdout.holdout_hits(obj), obj
    assert holdout.holdout_hits({"start": "2016-01-04T00:00:00", "end": "2024-12-02T23:59:59"}) == []
    assert holdout._iso("2024-12-03T00:00:00") == holdout._iso("2024-12-03") is not None
