"""The script the daily loop calls to log its decision (plan/08, chunk 08.3; docs/specs/loop-log.md
"Writing a line").

Made-up rules files and decision lines in a temporary folder: no network, no git, no market data,
nothing in the holdout.
"""
import json
import sys
from datetime import datetime, timezone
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


@pytest.fixture(autouse=True)
def _clock_far_ahead(monkeypatch):
    """The script refuses a --date after today's New York date (D42); the days below are made up."""
    monkeypatch.setattr(ld, "_clock", lambda: datetime(2030, 1, 1, 12, tzinfo=timezone.utc))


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
    (box / "spelled.yaml").write_text("strategy: buyhold\nsymbol: QQQ\nvol_target: 0.150\n"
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
    assert run(box, tried="5", first=None) == ld.ALREADY_LOGGED == 10
    assert (box / "log" / "decisions.jsonl").read_bytes() == raw
    assert "already logged" in capsys.readouterr().out


def test_second_run_on_a_logged_day_with_a_different_rule_is_exit_2(box, capsys):
    """A1 (P1-A, D38): a rule change cannot slip through as 'already logged'."""
    assert run(box) == 0
    p = box / "log" / "decisions.jsonl"
    raw = p.read_bytes()
    capsys.readouterr()
    assert run(box, after="weekly.yaml", tried="5", first=None) == 2
    cap = capsys.readouterr()
    err = cap.err.strip()
    assert err.startswith("loop_decision: already logged today") and len(err.splitlines()) == 1
    assert "buyhold" in err and "trend_weekly" in err or ("hold" in err and "weekly" in err)
    assert cap.out == "" and p.read_bytes() == raw


def test_second_run_on_a_logged_day_with_the_same_rule_written_differently_is_exit_10(box):
    assert run(box) == 0
    (box / "spelled.yaml").write_text("strategy: buyhold\nsymbol: QQQ\nvol_target: 0.150\nset_on: 2026-12-07\n"
                                      "reason: \"new reason\"\n", encoding="utf-8")
    assert run(box, after="spelled.yaml", first=None) == 10


def test_second_run_compares_with_the_last_lines_rule_after_not_before(box, capsys):
    assert run(box, after="weekly.yaml") == 0                        # logged: hold -> weekly
    capsys.readouterr()
    assert run(box, before="hold.yaml", after="weekly.yaml", first=None) == 10
    assert run(box, before="weekly.yaml", after="hold.yaml", first=None) == 2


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


def test_log_without_a_final_newline_writes_no_registry_line(box, capsys):
    """A2 (P1-I): the registry is byte-identical after a refused run."""
    assert run(box) == 0
    p = box / "log" / "decisions.jsonl"
    p.write_bytes(p.read_bytes().rstrip(b"\n"))
    reg = box / "log" / "trials.jsonl"
    (box / "f.json").write_text(json.dumps({"days": 7, "forward_start": "2026-12-03", "results": [
        {"rule": WEEKLY_RULE, "kind": "rule", "curve": [["2026-12-03", 100.0], ["2026-12-04", 101.0]]}]}),
        encoding="utf-8")
    capsys.readouterr()
    for day in ("2026-12-08", "2026-12-07"):                          # a new day, and the logged day
        assert run(box, day=day, days=None, first=None,
                   extra=["--forward", str(box / "f.json"), "--trials", str(reg),
                          "--results-dir", str(box / "none")]) == 2
        err = capsys.readouterr().err
        assert "newline" in err and not reg.exists()
    reg.write_text("", encoding="utf-8")
    assert run(box, day="2026-12-08", days=None, first=None,
               extra=["--forward", str(box / "f.json"), "--trials", str(reg), "--results-dir", str(box / "none")]) == 2
    assert reg.read_bytes() == b""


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


# ---- --check-rules (25.2, A3: P1-A, P1-C) ---------------------------------------------------------

def check(box, capsys, rules="hold.yaml", day="2026-12-07"):
    capsys.readouterr()
    rc = ld.main(["--check-rules", str(box / rules), "--log", str(box / "log" / "decisions.jsonl"), "--date", day])
    cap = capsys.readouterr()
    return rc, cap.out, cap.err


def test_check_rules_exit_0_when_the_file_is_the_logged_rule_of_that_day(box, capsys):
    assert run(box) == 0
    before = (box / "log" / "decisions.jsonl").read_bytes()
    rc, out, err = check(box, capsys)
    assert rc == 0 and "loop_decision" in out and err == ""
    (box / "hold2.yaml").write_text(HOLD.replace("2026-12-04", "2026-12-09").replace('"start"', '"again"'), encoding="utf-8")
    assert check(box, capsys, rules="hold2.yaml")[0] == 0              # same rule_key, other set_on and reason
    assert (box / "log" / "decisions.jsonl").read_bytes() == before     # reads only


def test_check_rules_refused_change_not_put_back_exits_2_naming_both_rules(box, capsys):
    """The proof's sequence (p1-opus t1_decision T2, p1-sonnet t_decision2 case 5): the bar refuses a change,
    the rules file is left changed, the check must exit 2."""
    assert run(box) == 0
    p = box / "log" / "decisions.jsonl"
    capsys.readouterr()
    argv = ["--log", str(p), "--date", "2026-12-08", "--before", str(box / "hold.yaml"),
            "--after", str(box / "weekly.yaml"), "--reason", "r", "--forward-days", "3", "--new-rules-tried", "0"]
    assert ld.main(argv) == 2                                           # the bar refuses (no forward file)
    assert "evidence bar refused" in capsys.readouterr().err
    rc, out, err = check(box, capsys, rules="weekly.yaml", day="2026-12-08")
    assert rc == 2 and "QQQ hold" in err and "QQQ weekly" in err and out == ""


def test_check_rules_exit_2_when_the_last_line_is_another_day_even_with_the_same_rule(box, capsys):
    assert run(box) == 0
    rc, out, err = check(box, capsys, day="2026-12-08")
    assert rc == 2 and "2026-12-07" in err and "2026-12-08" in err


def test_check_rules_exit_2_naming_both_rules_when_the_file_differs_on_the_logged_day(box, capsys):
    assert run(box) == 0
    rc, out, err = check(box, capsys, rules="weekly.yaml")
    assert rc == 2 and "QQQ hold" in err and "QQQ weekly" in err


def test_check_rules_empty_or_missing_log_exits_2_no_logged_day(box, capsys):
    rc, out, err = check(box, capsys)                                   # no file at all
    assert rc == 2 and "no logged day" in err
    (box / "log").mkdir()
    (box / "log" / "decisions.jsonl").write_text("", encoding="utf-8")
    rc, out, err = check(box, capsys)
    assert rc == 2 and "no logged day" in err


def test_check_rules_corrupt_log_exits_2(box, capsys):
    """p1-opus t7_decision T8: a corrupt decisions file, then the check."""
    assert run(box) == 0
    p = box / "log" / "decisions.jsonl"
    with open(p, "ab") as f:
        f.write(b"not json\n")
    rc, out, err = check(box, capsys)
    assert rc == 2 and "line 2" in err


def test_check_rules_log_without_a_final_newline_exits_2(box, capsys):
    assert run(box) == 0
    p = box / "log" / "decisions.jsonl"
    p.write_bytes(p.read_bytes().rstrip(b"\n"))
    rc, out, err = check(box, capsys)
    assert rc == 2 and "newline" in err


def test_check_rules_bad_rules_file_or_missing_flag_exits_2(box, capsys):
    assert run(box) == 0
    (box / "bad.yaml").write_text("symbol: QQQ\nstrategy: nope\n", encoding="utf-8")
    rc, out, err = check(box, capsys, rules="bad.yaml")
    assert rc == 2 and "check-rules" in err
    assert check(box, capsys, rules="missing.yaml")[0] == 2
    with pytest.raises(SystemExit) as e:                                # --log and --date are needed
        ld.main(["--check-rules", str(box / "hold.yaml")])
    assert e.value.code == 2


# ---- 24.4 fix: the strict key check (A6, A10) holds for --before, --after and --check-rules ---------------
UNREAD = "symbol: QQQ\nstrategy: buyhold\nmonths: 6\nset_on: 2026-12-04\nset_by: claude\nreason: x\n"


@pytest.mark.parametrize("flag", ["before", "after"])
def test_an_unread_key_in_before_or_after_is_refused_naming_key_and_strategy(box, capsys, flag):
    (box / "unread.yaml").write_text(UNREAD, encoding="utf-8")
    bad(box, capsys, "months: strategy buyhold does not read it", **{flag: "unread.yaml"})
    assert lines(box) is None


def test_an_unread_key_in_a_candidate_style_rule_without_set_on_is_refused(box, capsys):
    (box / "unread.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nmonths: 6\n", encoding="utf-8")
    bad(box, capsys, "months: strategy buyhold does not read it", after="unread.yaml")


def test_check_rules_refuses_an_unread_key(box, capsys):
    (box / "unread.yaml").write_text(UNREAD, encoding="utf-8")
    assert run(box) == 0
    rc, _, err = check(box, capsys, rules="unread.yaml")
    assert rc == 2 and "months: strategy buyhold does not read it" in err


# ---- plan/20, chunk 20.5: the decision gate refuses a crypto pair in the rules file ---------------------------
PAIRFILE = "symbol: BTC/USD\nstrategy: trend_weekly\nweeks: 26\nset_on: 2026-12-07\nset_by: claude\nreason: \"x\"\n"


def test_20_5_after_a_crypto_pair_is_refused_and_nothing_is_logged(box, capsys):
    (box / "pair.yaml").write_text(PAIRFILE, encoding="utf-8")
    capsys.readouterr()
    assert run(box, after="pair.yaml") == 2
    assert "simulate only" in capsys.readouterr().err
    assert lines(box) is None


def test_20_5_check_rules_refuses_a_crypto_pair(box, capsys):
    assert run(box) == 0
    (box / "pair.yaml").write_text(PAIRFILE, encoding="utf-8")
    rc, out, err = check(box, capsys, rules="pair.yaml")
    assert rc == 2 and "simulate only" in err


def test_20_5_before_may_still_read_a_pair(box):
    (box / "pair.yaml").write_text(PAIRFILE, encoding="utf-8")
    assert run(box, before="pair.yaml", after="hold.yaml") == 0


# ---- D42 (plan/25, chunk 25.12, A19; finding P1-D): a --date after today's New York date is refused ---------
# Port of p1-sonnet t_decision2.py (3, 3b): one future line wedged every later real day.

def run_at(box, day, now, **kw):
    argv = ["--log", str(box / "log" / "decisions.jsonl"), "--date", day, "--before", str(box / "hold.yaml"),
            "--after", str(box / "hold.yaml"), "--reason", "made up", "--forward-days", "3",
            "--new-rules-tried", "0", "--first-count", "154"]
    return ld.main(argv, now=now)


def at(y, mo, d, h=12, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=timezone.utc)


def test_a_date_after_todays_new_york_date_is_exit_2_and_writes_nothing(box, capsys):
    assert run_at(box, "2027-06-01", at(2026, 12, 9, 22)) == 2
    err = capsys.readouterr().err
    assert "after today" in err and "2027-06-01" in err and "2026-12-09" in err
    assert lines(box) is None


def test_the_next_real_day_logs_normally_after_a_refused_future_date(box):
    assert run_at(box, "2027-06-01", at(2026, 12, 9, 22)) == 2
    assert run_at(box, "2026-12-10", at(2026, 12, 10, 22)) == 0
    assert [d["date"] for d in lines(box)] == ["2026-12-10"]


def test_the_new_york_date_decides_not_the_utc_date(box):
    # 02:00 UTC on the 10th is 21:00 on the 9th in New York: the 10th is still tomorrow there.
    assert run_at(box, "2026-12-10", at(2026, 12, 10, 2)) == 2
    assert run_at(box, "2026-12-09", at(2026, 12, 10, 2)) == 0          # today's New York date is allowed


def test_a_past_date_is_still_logged(box):
    assert run_at(box, "2026-12-01", at(2026, 12, 9, 22)) == 0


# ---- 32.5 (severity 3 pin; green on today's code) ----------------------------------------------------

def test_mu3_loop_decision_55_an_unreadable_forward_file_stops_the_decision_saying_it_cannot_read_it(box, capsys):
    # Each of the three ways a forward file can fail to load is named "forward: cannot read", before any days are
    # taken from it (a loader that returned nothing would only fail later, with "cannot take days").
    (box / "notobj.json").write_text("[1, 2]", encoding="utf-8")
    (box / "junk.json").write_text("{not json", encoding="utf-8")
    for name in ("none.json", "notobj.json", "junk.json"):
        assert run(box, days=None, extra=["--forward", str(box / name)]) == 2
        err = capsys.readouterr().err
        assert err.startswith("loop_decision: bad input: forward: cannot read ") and "cannot take days" not in err
        assert lines(box) is None


# ---- 26.21 (A50): the line names the commit the scripts ran from --------------------------------

def test_26_21_scripts_commit_is_stored_in_the_line(box):
    assert run(box, extra=["--scripts-commit", "ba97809"]) == 0
    assert lines(box)[0]["scripts_commit"] == "ba97809"
    assert loop_log.read(str(box / "log" / "decisions.jsonl"))[0]["scripts_commit"] == "ba97809"


def test_26_21_checkout_is_accepted_and_no_flag_leaves_the_line_as_before(box):
    assert run(box, extra=["--scripts-commit", "checkout"]) == 0
    assert lines(box)[0]["scripts_commit"] == "checkout"
    assert run(box, day="2026-12-08") == 0
    assert "scripts_commit" not in lines(box)[1]


@pytest.mark.parametrize("bad", ["main", "BA97809", "abc12", "", "ba97809 ", "g" * 8, "a" * 41])
def test_26_21_a_bad_scripts_commit_is_exit_2_and_writes_nothing(box, capsys, bad):
    assert run(box, extra=["--scripts-commit", bad]) == 2
    assert "scripts_commit" in capsys.readouterr().err
    assert lines(box) is None


# ---- 31.6 (A14): the three prediction flags --------------------------------------------------------

EXPECT = ["--expect", "beats_benchmark", "--expect-sessions", "20", "--expect-confidence", "40"]


def test_31_6_a14_the_three_flags_write_expected_after_the_other_fields_and_it_reads_back(box):
    assert run(box, extra=EXPECT) == 0
    line = lines(box)[0]
    assert line["expected"] == {"claim": "beats_benchmark", "horizon_sessions": 20, "confidence": 40}
    assert list(line)[-1] == "expected"
    assert loop_log.read(str(box / "log" / "decisions.jsonl"))[0]["expected"] == line["expected"]


def test_31_6_a14_no_flag_leaves_the_line_as_before(box):
    assert run(box) == 0
    assert "expected" not in lines(box)[0]


def test_31_6_a14_beats_before_on_a_changed_line(box):
    assert run(box, after="weekly.yaml", extra=["--expect", "beats_before", "--expect-sessions", "5",
                                                "--expect-confidence", "60"]) == 0
    assert lines(box)[0]["action"] == "changed" and lines(box)[0]["expected"]["claim"] == "beats_before"


@pytest.mark.parametrize("two", [EXPECT[:4], EXPECT[:2] + EXPECT[4:], EXPECT[2:], EXPECT[:2], EXPECT[4:]])
def test_31_6_a14_some_but_not_all_three_flags_is_exit_2_and_writes_nothing(box, capsys, two):
    assert run(box, extra=two) == 2
    err = capsys.readouterr().err
    assert "expect" in err and "all three" in err
    assert lines(box) is None


@pytest.mark.parametrize("flags,word", [
    (["--expect", "beats_before", "--expect-sessions", "20", "--expect-confidence", "40"], "expected"),   # kept line
    (["--expect", "beats_benchmark", "--expect-sessions", "0", "--expect-confidence", "40"], "expected"),
    (["--expect", "beats_benchmark", "--expect-sessions", "253", "--expect-confidence", "40"], "expected"),
    (["--expect", "beats_benchmark", "--expect-sessions", "20", "--expect-confidence", "101"], "expected"),
    (["--expect", "beats_benchmark", "--expect-sessions", "20", "--expect-confidence", "-1"], "expected"),
    (["--expect", "wins", "--expect-sessions", "20", "--expect-confidence", "40"], "expected"),
])
def test_31_6_a14_a_bad_prediction_is_exit_2_naming_the_field_and_writes_nothing(box, capsys, flags, word):
    assert run(box, extra=flags) == 2
    assert "expected" in capsys.readouterr().err
    assert lines(box) is None


def test_31_6_a14_a_non_integer_flag_value_is_exit_2(box):
    with pytest.raises(SystemExit) as e:
        run(box, extra=["--expect", "beats_benchmark", "--expect-sessions", "20.5", "--expect-confidence", "40"])
    assert e.value.code == 2
    assert lines(box) is None


def test_31_6_a14_a_refused_change_still_writes_no_line_with_the_prediction(box):
    # the bar's own refusal is exit 2 as before: the prediction changes nothing about it
    argv = ["--log", str(box / "log" / "decisions.jsonl"), "--date", "2026-12-07", "--before", str(box / "hold.yaml"),
            "--after", str(box / "weekly.yaml"), "--reason", "made up", "--new-rules-tried", "0",
            "--forward-days", "3", "--first-count", "154"] + EXPECT[:2] + ["--expect-sessions", "5",
                                                                           "--expect-confidence", "60"]
    assert ld.main(argv) == 2
    assert lines(box) is None
