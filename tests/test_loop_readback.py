"""The weekly readback (plan/26, chunk 26.26, acceptance A60; finding TW-6, D93).

`scripts/loop_readback.py` reads the decision log, the trial registry, the post-mortem and the bar watch and writes
one JSON file. Made-up logs in a temporary folder: no network, no market data, nothing in the holdout.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loop_readback as rb  # noqa: E402  (fails first: the script does not exist)

from engine import loop_log, trials  # noqa: E402

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
HOLD = {"strategy": "buyhold", "symbol": "QQQ", "vol_target": 0.15}
WEEKLY = {"strategy": "trend_weekly", "symbol": "QQQ", "weeks": 26}
DAYS = ["2026-12-07", "2026-12-08", "2026-12-10", "2026-12-11"]      # no line for 2026-12-09 (a Wednesday session)


def decision(day, before, after, count, action):
    return {"date": day, "action": action, "rule_before": before, "rule_after": after, "reason": "r",
            "forward_days": 5, "attempt_count": count}


def write_decisions(path, evidence_free=True):
    lines = [decision(DAYS[0], HOLD, HOLD, 154, "kept"), decision(DAYS[1], HOLD, HOLD, 155, "kept"),
             decision(DAYS[2], HOLD, WEEKLY, 156, "changed"), decision(DAYS[3], WEEKLY, WEEKLY, 157, "kept")]
    for l in lines:
        if l["action"] == "changed":                                # a changed line carries its evidence
            l["evidence"] = {"passed": False, "owner_override": True, "limbs": {}}
        loop_log.append(str(path), l)


LIMBS_OK = {"challenger_sessions": 70, "dwell": 30, "change_budget": 1, "deflated_sharpe": 0.97,
            "beats_shadow": {"challenger": 0.02, "shadow": 0.01, "sessions": 70}, "not_fragile": False}


def watch_line(day, rule, **over):
    limbs = {**LIMBS_OK, **over}
    return {"date": day, "rule": rule, "limbs": limbs, "limb4_with": limbs["deflated_sharpe"],
            "limb4_without": None, "first_scored": "2026-12-03", "sessions_from_first_scored": 70,
            "stale": None, "flags": []}


def write_watch(path, lines):
    path.write_text("".join(json.dumps(l) + "\n" for l in lines), encoding="utf-8")


def paths(tmp):
    return dict(decisions=tmp / "decisions.jsonl", trials=tmp / "trials.jsonl", postmortem=tmp / "postmortem.json",
                bar_watch=tmp / "bar-watch.jsonl", out=tmp / "out" / "readback.json")


def run(p, date="2026-12-14", now=NOW):
    argv = ["--decisions", str(p["decisions"]), "--trials", str(p["trials"]), "--postmortem", str(p["postmortem"]),
            "--bar-watch", str(p["bar_watch"]), "--date", date, "--out", str(p["out"])]
    code = rb.main(argv, now=now)
    return code, (json.loads(p["out"].read_text(encoding="utf-8")) if p["out"].exists() else None)


def test_a60_the_script_counts_kept_and_changed_days_and_the_sessions_the_loop_did_not_run(tmp_path):
    p = paths(tmp_path)
    write_decisions(p["decisions"])
    code, out = run(p)
    assert code == 0
    d = out["decisions"]
    assert (d["days"], d["kept"], d["changed"]) == (4, 3, 1)
    assert d["changes"] == [{"date": "2026-12-10", "from": loop_log.rule_key(HOLD), "to": loop_log.rule_key(WEEKLY)}]
    assert out["not_run"]["days"] == ["2026-12-09"] and out["not_run"]["count"] == 1
    assert out["rules_tried"]["attempt_count"] == 157


def test_a60_a_weekend_is_not_a_day_the_loop_did_not_run(tmp_path):
    p = paths(tmp_path)
    write_decisions(p["decisions"])
    _, out = run(p, date="2026-12-14")                   # 12 and 13 December are a weekend
    assert "2026-12-12" not in out["not_run"]["days"] and "2026-12-13" not in out["not_run"]["days"]


def test_a60_each_limb_is_counted_when_it_failed_and_when_it_was_the_only_one(tmp_path):
    p = paths(tmp_path)
    write_watch(p["bar_watch"], [
        watch_line("2026-12-10", "a"),                                          # passes everything
        watch_line("2026-12-10", "b", deflated_sharpe=0.80),                    # limb 4 alone
        watch_line("2026-12-11", "a", deflated_sharpe=0.90, dwell=5),           # limbs 2 and 4
        watch_line("2026-12-11", "b", beats_shadow={"challenger": 0.0, "shadow": 0.01, "sessions": 9}),
        watch_line("2026-12-11", "c", not_fragile=True, challenger_sessions=None)])
    code, out = run(p)
    assert code == 0
    L = out["limbs"]
    assert L["lines"] == 5
    assert L["limbs"]["deflated_sharpe"] == {"failed": 2, "only_failure": 1}
    assert L["limbs"]["dwell"] == {"failed": 1, "only_failure": 0}
    assert L["limbs"]["beats_shadow"] == {"failed": 1, "only_failure": 1}
    assert L["limbs"]["not_fragile"] == {"failed": 1, "only_failure": 0}
    assert L["limbs"]["challenger_sessions"] == {"failed": 1, "only_failure": 0}    # null is "not known": fails
    assert L["limbs"]["change_budget"] == {"failed": 0, "only_failure": 0}


def test_a60_limb_4_gap_to_0_95_is_the_best_rule_of_each_of_the_last_20_sessions(tmp_path):
    p = paths(tmp_path)
    days = [f"2026-{m:02d}-{d:02d}" for m, d in [(11, i) for i in range(2, 31)]]    # 29 dated lines
    lines = []
    for i, day in enumerate(days):
        lines += [watch_line(day, "a", deflated_sharpe=0.50), watch_line(day, "b", deflated_sharpe=0.60 + i / 100)]
    write_watch(p["bar_watch"], lines)
    _, out = run(p)
    L4 = out["limb4"]
    assert len(L4["sessions"]) == 20 and L4["sessions"][0]["date"] == days[-20]
    assert L4["sessions"][-1] == {"date": days[-1], "best": 0.88, "gap": 0.07}
    assert L4["last_gap"] == 0.07 and L4["smallest_gap"] == 0.07 and L4["bar"] == 0.95
    assert L4["mean_gap"] == pytest.approx(sum(r["gap"] for r in L4["sessions"]) / 20, abs=1e-4)


def test_a60_a_past_the_bar_session_has_a_negative_gap_and_a_stale_line_is_left_out(tmp_path):
    p = paths(tmp_path)
    stale = watch_line("2026-12-11", "a")
    stale.update(stale="forward file is stale", limbs={k: None for k in LIMBS_OK})
    write_watch(p["bar_watch"], [watch_line("2026-12-10", "a", deflated_sharpe=0.97), stale])
    _, out = run(p)
    assert out["limb4"]["sessions"] == [{"date": "2026-12-10", "best": 0.97, "gap": -0.02}]
    assert out["limbs"]["stale_lines"] == 1 and out["limbs"]["lines"] == 1


def test_a60_rules_tried_reads_the_registry_and_the_post_mortem_is_summarised(tmp_path):
    p = paths(tmp_path)
    write_decisions(p["decisions"])
    trials.append(str(p["trials"]), [trials.line("forward", HOLD, {"start": "2026-12-03", "end": "2026-12-07"},
                                                returns=[["2026-12-04", 0.01], ["2026-12-07", -0.01]], recorded="2026-12-07")])
    p["postmortem"].write_text(json.dumps({"date": "2026-12-11", "label": "QQQ weekly 26",
                                           "episodes": [{"depth": 0.03}, {"depth": 0.07}],
                                           "since_last": {"new_episodes": 1, "deeper": False}}), encoding="utf-8")
    _, out = run(p)
    assert out["rules_tried"]["registry"]["n"] == 1 and out["rules_tried"]["attempt_count"] == 157
    assert out["postmortem"] == {"date": "2026-12-11", "label": "QQQ weekly 26", "episodes": 2, "deepest": 0.07,
                                 "new_episodes": 1, "deeper": False}


def test_a60_a_missing_file_gives_a_null_and_a_note_and_the_others_are_still_read(tmp_path):
    p = paths(tmp_path)
    write_decisions(p["decisions"])
    code, out = run(p)                                    # no registry, post-mortem or bar watch
    assert code == 0
    assert out["limbs"] is None and out["limb4"] is None and out["postmortem"] is None
    assert out["rules_tried"]["registry"] is None and out["rules_tried"]["attempt_count"] == 157
    assert set(out["notes"]) == {"trials", "postmortem", "bar-watch"}
    assert out["decisions"]["days"] == 4 and "notes" in out


def test_a60_no_file_at_all_is_all_null_with_four_notes(tmp_path, capsys):
    p = paths(tmp_path)
    code, out = run(p)
    assert code == 0 and set(out["notes"]) == {"decisions", "trials", "postmortem", "bar-watch"}
    assert out["decisions"] is None and out["not_run"] is None and out["rules_tried"] is None
    assert capsys.readouterr().out.count("\n") == 3


def test_a60_a_corrupt_file_or_a_bad_date_is_exit_2_and_writes_nothing(tmp_path, capsys):
    p = paths(tmp_path)
    p["bar_watch"].write_text("not json\n", encoding="utf-8")
    assert run(p)[0] == 2 and not p["out"].exists()
    assert "loop_readback: bad input: bar-watch: line 1" in capsys.readouterr().err
    p["bar_watch"].unlink()
    p["decisions"].write_text('{"date": "2026-12-07"}\n', encoding="utf-8")
    assert run(p)[0] == 2 and not p["out"].exists()
    p["decisions"].unlink()
    assert run(p, date="2026-12-4")[0] == 2
    assert run(p, date="2027-01-04")[0] == 2 and not p["out"].exists()      # a day that has not come


def test_a60_the_script_reads_only_and_writes_only_its_out_file(tmp_path):
    p = paths(tmp_path)
    write_decisions(p["decisions"])
    write_watch(p["bar_watch"], [watch_line("2026-12-10", "a")])
    before = {k: p[k].read_bytes() for k in ("decisions", "bar_watch")}
    run(p)
    assert {k: p[k].read_bytes() for k in before} == before
    assert sorted(f.name for f in tmp_path.iterdir()) == ["bar-watch.jsonl", "decisions.jsonl", "out"]
    assert [f.name for f in (tmp_path / "out").iterdir()] == ["readback.json"]


def test_a60_it_has_no_network_or_git_import():
    text = (ROOT / "scripts" / "loop_readback.py").read_text(encoding="utf-8")
    for word in ("import requests", "urllib", "subprocess", "socket", "import git"):
        assert word not in text
