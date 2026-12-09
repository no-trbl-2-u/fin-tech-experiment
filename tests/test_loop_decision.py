"""The script the daily loop calls to log its decision (plan/08, chunk 08.3; docs/specs/loop-log.md
"Writing a line").

Made-up rules files and decision lines in a temporary folder: no network, no git, no market data,
nothing in the holdout.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loop_decision as ld  # noqa: E402

from engine import loop_log  # noqa: E402

HOLD = "symbol: QQQ\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-04\nset_by: claude\nreason: \"start\"\n"
WEEKLY = "symbol: QQQ\nstrategy: trend_weekly\nweeks: 26\nset_on: 2026-12-07\nset_by: claude\nreason: \"led\"\n"
HOLD_RULE = {"strategy": "buyhold", "symbol": "QQQ", "vol_target": 0.15}
WEEKLY_RULE = {"strategy": "trend_weekly", "symbol": "QQQ", "weeks": 26}


@pytest.fixture
def box(tmp_path):
    (tmp_path / "hold.yaml").write_text(HOLD, encoding="utf-8")
    (tmp_path / "weekly.yaml").write_text(WEEKLY, encoding="utf-8")
    return tmp_path


def run(box, day="2026-12-07", before="hold.yaml", after="hold.yaml", reason="made up", days="3", tried="0",
        first="154", extra=()):
    argv = ["--log", str(box / "log" / "decisions.jsonl"), "--date", day, "--before", str(box / before),
            "--after", str(box / after), "--reason", reason, "--new-rules-tried", tried]
    if days is not None:
        argv += ["--forward-days", days]
    if first is not None:
        argv += ["--first-count", first]
    return ld.main(argv + ["--owner-override"] + list(extra))      # the evidence bar is tests/test_evidence_bar.py's


def lines(box):
    p = box / "log" / "decisions.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else None


# ---- exit 0: a line is written ------------------------------------------------------------------

def test_kept_first_line(box, capsys):
    assert run(box, tried="2") == 0
    assert lines(box) == [{"date": "2026-12-07", "action": "kept", "rule_before": HOLD_RULE, "rule_after": HOLD_RULE,
                           "reason": "made up", "forward_days": 3, "attempt_count": 156}]
    out = capsys.readouterr().out.strip()
    assert len(out.splitlines()) == 1 and out.startswith("loop_decision: logged 2026-12-07 kept")
    assert "156" in out


def test_changed_is_derived_from_the_two_rules(box, capsys):
    assert run(box, after="weekly.yaml") == 0
    d = lines(box)[0]
    assert d["action"] == "changed" and d["rule_before"] == HOLD_RULE and d["rule_after"] == WEEKLY_RULE
    assert "changed" in capsys.readouterr().out


def test_full_rules_file_is_stored_as_trading_keys_only(box):
    assert run(box, after="weekly.yaml") == 0
    d = lines(box)[0]
    for f in ("rule_before", "rule_after"):
        assert not set(d[f]) & {"set_on", "set_by", "reason"}
    assert loop_log.read(box / "log" / "decisions.jsonl") == [d]      # the module reads it back as valid


def test_same_rule_written_differently_is_kept(box):
    (box / "spelled.yaml").write_text("strategy: buyhold\nsymbol: QQQ\nvol_target: 0.150\nmonths: 10\n"
                                      "set_on: 2026-12-07\nreason: \"same rule, new reason\"\n", encoding="utf-8")
    assert run(box, after="spelled.yaml") == 0
    assert lines(box)[0]["action"] == "kept"


def test_candidate_style_rule_without_set_on_is_accepted(box):
    (box / "bare.yaml").write_text("{symbol: QQQ, strategy: trend_weekly, weeks: 26}\n", encoding="utf-8")
    assert run(box, after="bare.yaml") == 0
    assert lines(box)[0]["rule_after"] == WEEKLY_RULE


def test_later_line_counts_from_the_line_before(box, capsys):
    assert run(box, tried="2") == 0                                   # 156
    capsys.readouterr()
    assert run(box, day="2026-12-08", after="weekly.yaml", tried="3", first=None) == 0
    assert [d["attempt_count"] for d in lines(box)] == [156, 159]
    assert "159" in capsys.readouterr().out


def test_first_count_is_ignored_and_said_so_on_a_later_line(box, capsys):
    assert run(box) == 0                                              # 154
    capsys.readouterr()
    assert run(box, day="2026-12-08", tried="1", first="999") == 0
    assert lines(box)[1]["attempt_count"] == 155
    assert "--first-count ignored" in capsys.readouterr().out


def test_forward_days_can_come_from_the_forward_file(box):
    (box / "f.json").write_text(json.dumps({"days": 7, "results": []}), encoding="utf-8")
    assert run(box, days=None, extra=["--forward", str(box / "f.json")]) == 0
    assert lines(box)[0]["forward_days"] == 7


def test_decide_is_pure(box):
    prev = {"date": "2026-12-04", "attempt_count": 160}
    d = ld.decide([prev], "2026-12-07", HOLD_RULE, WEEKLY_RULE, "why", 3, 2)
    assert d["action"] == "changed" and d["attempt_count"] == 162
    assert ld.decide([], "2026-12-07", HOLD_RULE, HOLD_RULE, "why", 0, 0, first_count=154)["attempt_count"] == 154
    assert lines(box) is None


# ---- exit 10: already logged today --------------------------------------------------------------

def test_second_line_for_a_day_is_exit_10_and_writes_nothing(box, capsys):
    assert run(box) == 0
    raw = (box / "log" / "decisions.jsonl").read_bytes()
    capsys.readouterr()
    assert run(box, after="weekly.yaml", tried="5", first=None) == ld.ALREADY_LOGGED == 10
    assert (box / "log" / "decisions.jsonl").read_bytes() == raw
    assert "already logged" in capsys.readouterr().out


# ---- exit 2: bad input, nothing written ---------------------------------------------------------

def bad(box, capsys, word, **kw):
    p = box / "log" / "decisions.jsonl"
    raw = p.read_bytes() if p.exists() else None
    assert run(box, **kw) == 2
    err = capsys.readouterr().err
    assert err.startswith("loop_decision: bad input:") and word in err and len(err.strip().splitlines()) == 1
    assert (p.read_bytes() if p.exists() else None) == raw
    assert raw is not None or not (box / "log").exists()             # no folder made on a refusal


def test_first_line_needs_first_count(box, capsys):
    bad(box, capsys, "first-count", first=None)


@pytest.mark.parametrize("kw, word", [
    ({"day": "2026-12-7"}, "date"),
    ({"reason": "  "}, "reason"),
    ({"reason": "two\nlines"}, "reason"),
    ({"tried": "-1"}, "new-rules-tried"),
    ({"days": "-1"}, "forward-days"),
    ({"first": "-1"}, "first-count"),
    ({"before": "nowhere.yaml"}, "before"),
    ({"after": "nowhere.yaml"}, "after"),
])
def test_bad_values_are_named(box, capsys, kw, word):
    bad(box, capsys, word, **kw)


def test_bad_rule_names_the_file_flag(box, capsys):
    (box / "bad.yaml").write_text("symbol: QQQ\nstrategy: martingale\n", encoding="utf-8")
    bad(box, capsys, "after", after="bad.yaml")
    (box / "list.yaml").write_text("- {symbol: QQQ, strategy: buyhold}\n", encoding="utf-8")
    bad(box, capsys, "before", before="list.yaml")
    (box / "junk.yaml").write_text("a: [1\n", encoding="utf-8")
    bad(box, capsys, "before", before="junk.yaml")


def test_bad_forward_file(box, capsys):
    bad(box, capsys, "forward", days=None, extra=["--forward", str(box / "none.json")])
    (box / "f.json").write_text(json.dumps({"days": "3"}), encoding="utf-8")
    bad(box, capsys, "forward", days=None, extra=["--forward", str(box / "f.json")])


def test_forward_days_and_forward_file_are_one_or_the_other(box):
    (box / "f.json").write_text(json.dumps({"days": 7}), encoding="utf-8")
    for days, extra in (("3", ["--forward", str(box / "f.json")]), (None, [])):
        with pytest.raises(SystemExit) as e:
            run(box, days=days, extra=extra)
        assert e.value.code == 2
    assert lines(box) is None


def test_date_before_the_last_line_is_refused(box, capsys):
    assert run(box, day="2026-12-08") == 0
    capsys.readouterr()
    bad(box, capsys, "date", day="2026-12-07")


def test_corrupt_log_reports_the_line_number_and_writes_nothing(box, capsys):
    assert run(box) == 0
    assert run(box, day="2026-12-08") == 0
    p = box / "log" / "decisions.jsonl"
    with open(p, "ab") as f:
        f.write(b"not json\n")
    capsys.readouterr()
    bad(box, capsys, "line 3", day="2026-12-09")
    bad(box, capsys, "line 3", day="2026-12-08")                      # also when the day has a line: not exit 10


def test_log_without_a_final_newline_is_refused(box, capsys):
    assert run(box) == 0
    p = box / "log" / "decisions.jsonl"
    p.write_bytes(p.read_bytes().rstrip(b"\n"))
    capsys.readouterr()
    bad(box, capsys, "newline", day="2026-12-08")


def test_command_line(box):
    import subprocess
    argv = [sys.executable, str(ROOT / "scripts" / "loop_decision.py"), "--log", str(box / "d.jsonl"),
            "--date", "2026-12-07", "--before", str(box / "hold.yaml"), "--after", str(box / "weekly.yaml"),
            "--reason", "made up", "--forward-days", "3", "--new-rules-tried", "1", "--first-count", "154",
            "--owner-override"]
    r = subprocess.run(argv, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.startswith("loop_decision: logged")
    assert subprocess.run(argv, capture_output=True, text=True).returncode == 10
    assert len((box / "d.jsonl").read_text(encoding="utf-8").splitlines()) == 1


# ---- 24.4: --before and --after go through the strict reader (A10) ----------------------------------
@pytest.mark.parametrize("text,word", [("months: 6\nmonths: 7\n", "months"), ("months: 010\n", "010")])
@pytest.mark.parametrize("flag", ["before", "after"])
def test_a_rules_file_with_a_repeated_key_or_a_leading_zero_is_refused(box, capsys, flag, text, word):
    (box / "bad.yaml").write_text("symbol: QQQ\nstrategy: trend\nset_on: 2026-12-04\nreason: x\n" + text,
                                  encoding="utf-8")
    bad(box, capsys, word, **{flag: "bad.yaml"})
    assert lines(box) is None
