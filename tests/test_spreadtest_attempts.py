"""The attempt list of the spread past-data test (plan 44, chunk 44.10, A10): two attempts, written once, no third."""
import json
import os

import pytest

from engine import trials
from engine.spreadtest import attempts

RULE = {"version": "C", "cost_multiplier": 1}
WINDOW = {"start": "2023-03-30", "end": "2024-04-25"}


def path(tmp_path):
    return tmp_path / "results" / "spreadtest" / "attempts.jsonl"


def mk(v, run="O-0001", **kw):
    return attempts.line(v, dict(RULE, version=v), WINDOW, {"multiplier": 1}, run=run, recorded="2026-12-20", **kw)


def test_two_versions_are_written_and_counted(tmp_path):
    p = path(tmp_path)
    assert attempts.count(p) == 0 and not p.exists()
    out = attempts.append_run(p, [mk("C"), mk("D")])
    assert [d["key"] for d in out] == ["C", "D"] and attempts.count(p) == 2
    rows = attempts.read(p)
    assert all(r["source"] == "spreadtest" and r["run"] == "O-0001" and r["returns"] is None and r["gate"] is None for r in rows)
    assert p.read_bytes().endswith(b"\n")


def test_a_third_attempt_is_refused_and_nothing_is_written(tmp_path):
    p = path(tmp_path)
    attempts.append_run(p, [mk("C"), mk("D")])
    before = p.read_bytes()
    with pytest.raises(attempts.AttemptsError, match="no third"):
        attempts.append_run(p, [mk("E")])
    with pytest.raises(attempts.AttemptsError, match="no third"):
        attempts.append_run(p, [mk("C", run="O-0002")])
    assert p.read_bytes() == before


def test_three_at_once_is_refused_before_the_file_exists(tmp_path):
    p = path(tmp_path)
    with pytest.raises(attempts.AttemptsError, match="no third"):
        attempts.append_run(p, [mk("C"), mk("D"), mk("E")])
    assert not p.exists()


def test_a_version_is_named_once_per_run(tmp_path):
    p = path(tmp_path)
    attempts.append_run(p, [mk("C")])
    with pytest.raises(attempts.AttemptsError, match="already on the list"):
        attempts.append_run(p, [mk("C")])
    with pytest.raises(attempts.AttemptsError, match="already on the list"):
        attempts.append_run(path(tmp_path / "x"), [mk("C"), mk("C")])
    assert attempts.count(p) == 1


def test_the_path_must_be_the_lists_own(tmp_path):
    with pytest.raises(attempts.AttemptsError, match="path"):
        attempts.append_run(tmp_path / "results" / "intraday" / "attempts.jsonl", [mk("C")])
    with pytest.raises(attempts.AttemptsError, match="path"):
        attempts.append_run(tmp_path / "log" / "trials.jsonl", [mk("C")])


def test_a_window_after_the_last_tuning_day_is_refused():
    with pytest.raises(attempts.AttemptsError, match="after the last tuning day"):
        attempts.line("C", RULE, {"start": "2024-01-02", "end": "2024-12-03"}, None)


def test_a_bad_line_is_refused_naming_the_field():
    good = mk("C")
    for field, bad in (("source", "intraday"), ("key", " "), ("rule", {}), ("recorded", "20-12-2026"),
                       ("returns_sha256", "00" * 32)):
        d = dict(good, **{field: bad})
        with pytest.raises(attempts.AttemptsError, match=field):
            attempts.check(d)
    with pytest.raises(attempts.AttemptsError, match="unknown field"):
        attempts.check(dict(good, extra=1))
    with pytest.raises(attempts.AttemptsError, match="missing"):
        attempts.check({k: v for k, v in good.items() if k != "gate"})


def test_the_daily_registry_refuses_this_source():
    with pytest.raises(trials.TrialsError):
        trials.check(mk("C"))


def test_a_file_that_does_not_read_back_clean_stops_the_writer(tmp_path):
    p = path(tmp_path)
    os.makedirs(p.parent)
    p.write_bytes(b'{"not": "a line"}\n')
    with pytest.raises(attempts.AttemptsError, match="line 1"):
        attempts.append_run(p, [mk("C")])
    p.write_bytes(json.dumps(mk("C")).encode())                    # no final newline
    with pytest.raises(attempts.AttemptsError, match="newline"):
        attempts.count(p)
