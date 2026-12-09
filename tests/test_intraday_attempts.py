"""Spec 29, chunk 29.7 (A11, A12): the intraday attempt list, apart from the daily registry. Made-up data only."""
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loop_decision as ld  # noqa: E402

from engine import trials  # noqa: E402
from engine.intraday import attempts  # noqa: E402
from engine.intraday.attempts import AttemptsError  # noqa: E402

VERSIONS = [f"orb-{m}m-{t}R" for m in (5, 15, 30) for t in (1, 2)]
WINDOW = {"start": "2016-01-04", "end": "2024-12-02"}


def result(version, attempt=True, risk=0.5, **over):
    d = {"version": version, "attempt": attempt, "window": dict(WINDOW),
         "rule": {"range_minutes": int(version.split("-")[1][:-1]), "target_r": int(version[-2]),
                  "risk_pct": risk, "cost_multiplier": 1},
         "returns": [["2016-01-05", 0.001], ["2016-01-06", -0.002]],
         "costs": {"half_spread_bps": 10, "slippage_bps": 5}, "gate": {"gate_pass": False}}
    d.update(over)
    return d


def run_results():
    return [result(v) for v in VERSIONS]


@pytest.fixture
def path(tmp_path):
    return tmp_path / "results" / "intraday" / "attempts.jsonl"


def test_trials_check_refuses_an_intraday_line(path):
    """The pin: the daily registry's check refuses source 'intraday', whatever else the line holds."""
    line = attempts.line(result(VERSIONS[0]), recorded="2026-12-09")
    assert line["source"] == "intraday" and set(line) == set(trials.FIELDS)
    with pytest.raises(trials.TrialsError, match="source"):
        trials.check(line)
    with pytest.raises(trials.TrialsError):
        trials.append(path.parent / "trials.jsonl", [line])


def test_writer_appends_one_line_per_version_per_run(path):
    written = attempts.append_run(path, run_results(), recorded="2026-12-09")
    assert [d["key"] for d in written] == VERSIONS
    lines = attempts.read(path)
    assert len(lines) == 6 and attempts.count(path) == 6
    assert {d["source"] for d in lines} == {"intraday"} and {d["run"] for d in lines} == {"I-0001"}
    assert lines[0]["rule"]["risk_pct"] == 0.5
    assert attempts.read(path.parent / "none.jsonl") == []


def test_a_one_shot_generator_of_results_is_written_in_full(path):
    written = attempts.append_run(path, (result(v) for v in VERSIONS[:2]), recorded="2026-12-09")
    assert [d["key"] for d in written] == VERSIONS[:2]
    assert [d["key"] for d in attempts.read(path)] == VERSIONS[:2]


def test_a_non_iterable_results_input_is_refused(path):
    with pytest.raises(AttemptsError):
        attempts.append_run(path, None, recorded="2026-12-09")
    assert not path.exists()


def test_a_025_run_marked_not_an_attempt_writes_no_line(path):
    runs = run_results() + [result(v, attempt=False, risk=0.25) for v in VERSIONS]
    written = attempts.append_run(path, runs, recorded="2026-12-09")
    assert len(written) == 6 and attempts.count(path) == 6
    assert all(d["rule"]["risk_pct"] == 0.5 for d in attempts.read(path))


def test_not_an_attempt_alone_creates_no_file(tmp_path):
    p = tmp_path / "results" / "intraday" / "attempts.jsonl"
    assert attempts.append_run(p, [result(VERSIONS[0], attempt=False, risk=0.25)], recorded="2026-12-09") == []
    assert not p.exists()


def test_the_attempt_flag_must_be_a_boolean(path):
    bad = result(VERSIONS[0])
    del bad["attempt"]
    with pytest.raises(AttemptsError, match="attempt"):
        attempts.append_run(path, [bad], recorded="2026-12-09")
    with pytest.raises(AttemptsError, match="attempt"):
        attempts.append_run(path, [result(VERSIONS[0], attempt="yes")], recorded="2026-12-09")
    assert not path.exists()


def test_a_second_line_for_the_same_version_and_run_is_refused_and_nothing_is_written(path):
    attempts.append_run(path, run_results()[:2], recorded="2026-12-09")
    before = path.read_bytes()
    changed = result(VERSIONS[0], gate={"gate_pass": True})           # a rewrite of line 1 by another name
    with pytest.raises(AttemptsError, match="already"):
        attempts.append_run(path, [changed], recorded="2026-12-10")
    with pytest.raises(AttemptsError, match="already"):
        attempts.append_run(path, run_results()[:1], recorded="2026-12-09")     # the same line again
    with pytest.raises(AttemptsError, match="twice|already"):
        attempts.append_run(path, [result(VERSIONS[3]), result(VERSIONS[3])], recorded="2026-12-09")
    assert path.read_bytes() == before


def test_a_new_run_id_adds_lines_and_old_bytes_never_change(path):
    attempts.append_run(path, run_results(), recorded="2026-12-09")
    before = path.read_bytes()
    attempts.append_run(path, [result(VERSIONS[0])], run="I-0002", recorded="2026-12-10")
    after = path.read_bytes()
    assert after.startswith(before) and len(attempts.read(path)) == 7


def test_the_module_has_no_way_to_rewrite_or_remove():
    public = {n for n in dir(attempts) if not n.startswith("_")}
    assert not {n for n in public if any(w in n for w in ("rewrite", "remove", "delete", "truncate", "replace"))}


def test_the_writer_refuses_a_path_other_than_results_intraday_attempts(tmp_path):
    for p in (tmp_path / "log" / "trials.jsonl", tmp_path / "results" / "attempts.jsonl",
              tmp_path / "results" / "intraday" / "other.jsonl", tmp_path / "data" / "intraday" / "attempts.jsonl"):
        with pytest.raises(AttemptsError, match="path"):
            attempts.append_run(p, run_results()[:1], recorded="2026-12-09")
        assert not p.exists()


def test_a_line_past_the_last_tuning_day_is_refused(path):
    with pytest.raises(AttemptsError, match="2024-12-02"):
        attempts.append_run(path, [result(VERSIONS[0], window={"start": "2016-01-04", "end": "2024-12-03"})],
                            recorded="2026-12-09")
    assert not path.exists()


@pytest.mark.parametrize("field,value,word", [
    ("returns", [["2016-01-06", 0.1], ["2016-01-05", 0.1]], "returns"),
    ("rule", {}, "rule"),
    ("rule", {"cost_multiplier": 1, "x": float("nan")}, "rule"),
    ("version", "", "key"),
    ("window", {"start": "2016-01-04"}, "window"),
    ("gate", [1], "gate"),
])
def test_a_bad_field_is_refused_and_names_it(path, field, value, word):
    bad = result(VERSIONS[0])
    bad[field] = value
    with pytest.raises(AttemptsError, match=word):
        attempts.append_run(path, [bad], recorded="2026-12-09")
    assert not path.exists()


def test_read_refuses_a_hand_edited_file(path):
    attempts.append_run(path, run_results()[:1], recorded="2026-12-09")
    raw = path.read_bytes()
    path.write_bytes(raw.rstrip(b"\n"))                                  # last line lost its newline
    with pytest.raises(AttemptsError, match="newline"):
        attempts.read(path)
    d = json.loads(raw)
    d["source"] = "grid"
    path.write_bytes((json.dumps(d) + "\n").encode())
    with pytest.raises(AttemptsError, match="line 1"):
        attempts.read(path)


def test_a_held_lock_stops_the_writer(path):
    path.parent.mkdir(parents=True)
    Path(str(path) + ".lock").write_text("pid 1 token x\n")
    with pytest.raises(trials.TrialsError, match="lock"):
        attempts.append_run(path, run_results()[:1], recorded="2026-12-09")
    assert not path.exists()


# ---- A12: the daily registry does not move ----

def daily_tree(tmp_path):
    res = tmp_path / "results"
    res.mkdir()
    (res / "grid-0009.json").write_text(json.dumps({"meta": {"experiment": "0009"}, "results": [
        {"combo": {"symbol": "SPY", "strategy": "buyhold", "cost_multiplier": 1}, "fragile": None,
         "metrics": {"start": "2016-01-04", "end": "2024-12-02", "total_return": 1.0, "gate_pass": False}}]}))
    (res / "0002-trend.json").write_text(json.dumps({
        "experiment": "0002", "symbol": "SPY", "strategy": "trend", "months": 10, "start": "2016-01-04",
        "end": "2024-12-02", "metrics": {"strategy": {"total_return": 1.5}}}))
    reg = tmp_path / "log" / "trials.jsonl"
    trials.append(reg, trials.from_results_dir(res, recorded="2026-12-09"))
    return res, reg


def snapshot(res, reg, forward_doc=None):
    return (reg.read_bytes(), trials.counts(trials.read(reg)),
            ld.registry_lines(forward_doc, res, "2026-12-09"), trials.from_results_dir(res, recorded="2026-12-09"))


def test_a12_six_attempt_lines_and_result_files_leave_the_daily_registry_unchanged(tmp_path):
    res, reg = daily_tree(tmp_path)
    before = snapshot(res, reg)
    assert before[1]["n"] == 2
    copy_before = copy.deepcopy(before)

    intraday = res / "intraday"
    attempts.append_run(intraday / "attempts.jsonl", run_results(), recorded="2026-12-09")
    for v in VERSIONS:                                                   # result files, grid- and NNNN- named too
        (intraday / f"{v}.json").write_text(json.dumps({"version": v, "end": "2024-12-02"}))
    (intraday / "grid-0099.json").write_text(json.dumps({"results": [{"combo": {"symbol": "ZZZ", "strategy": "buyhold"},
                                                                      "metrics": {"start": "2016-01-04", "end": "2024-12-02"}}]}))
    (intraday / "0003-orb.json").write_text("{}")
    (intraday / "manifest.json").write_text("{}")

    after = snapshot(res, reg)
    assert after[0] == before[0] == copy_before[0]                       # byte for byte
    assert after[1] == before[1]                                         # trials.counts
    assert after[2] == before[2]                                         # loop_decision.registry_lines
    assert after[3] == before[3]                                         # trials.from_results_dir
    assert len(attempts.read(intraday / "attempts.jsonl")) == 6


def test_a12_the_daily_append_does_not_pick_the_intraday_lines_up(tmp_path):
    res, reg = daily_tree(tmp_path)
    attempts.append_run(res / "intraday" / "attempts.jsonl", run_results(), recorded="2026-12-09")
    before = reg.read_bytes()
    assert trials.append(reg, ld.registry_lines(None, res, "2026-12-09")) == []
    assert reg.read_bytes() == before
