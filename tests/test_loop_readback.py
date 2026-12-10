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


def run(p, date="2026-12-14", now=NOW, extra=()):
    argv = ["--decisions", str(p["decisions"]), "--trials", str(p["trials"]), "--postmortem", str(p["postmortem"]),
            "--bar-watch", str(p["bar_watch"]), "--date", date, "--out", str(p["out"]), *extra]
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
    old = {"date": "2026-12-11", "label": "QQQ weekly 26", "episodes": 2, "deepest": 0.07,
           "new_episodes": 1, "deeper": False}
    assert {k: out["postmortem"][k] for k in old} == old               # 31.7 adds keys; these are as they were


def test_a60_a_missing_file_gives_a_null_and_a_note_and_the_others_are_still_read(tmp_path):
    p = paths(tmp_path)
    write_decisions(p["decisions"])
    code, out = run(p)                                    # no registry, post-mortem or bar watch
    assert code == 0
    assert out["limbs"] is None and out["limb4"] is None and out["postmortem"] is None
    assert out["rules_tried"]["registry"] is None and out["rules_tried"]["attempt_count"] == 157
    assert set(out["notes"]) == {"trials", "postmortem", "bar-watch", "forward", "digest"}
    assert out["decisions"]["days"] == 4 and "notes" in out


def test_a60_no_file_at_all_is_all_null_with_notes(tmp_path, capsys):
    p = paths(tmp_path)
    code, out = run(p)
    assert code == 0 and set(out["notes"]) == {"decisions", "trials", "postmortem", "bar-watch", "forward", "digest"}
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


# ---- 31.7: the predictions checked, the post-mortem by regime, the kept digest ---------------------------------

import loop_scorecard as sc  # noqa: E402

NEW, OLD = HOLD, WEEKLY                       # rule_after and rule_before of the made-up decisions
SPY_SERIES = {"symbol": "SPY", "feed": "iex", "adjustment": "all", "dividends": True}
CLOSES = ["2026-12-04", "2026-12-07", "2026-12-08", "2026-12-09"]


def fwd(new=(100, 101, 102, 103), old=(100, 99, 99, 98), bench=(100, 100, 101, 101), dividends=True, rules=None):
    """A forward file with only what the scorecard reads. Rules: NEW, OLD (None: left out) and the benchmark."""
    rules = [(NEW, new), (OLD, old)] if rules is None else rules
    res = [{"rule": r, "label": "x", "current": i == 0, "curve": [[d, e] for d, e in zip(CLOSES, eq)]}
           for i, (r, eq) in enumerate(rules) if eq is not None]
    series = {**SPY_SERIES, "adjustment": "all" if dividends else "raw", "dividends": dividends}
    return {"forward_start": CLOSES[0], "last_date": CLOSES[-1], "days": 4, "benchmark": "SPY", "results": res,
            "benchmark_curve": [[d, e] for d, e in zip(CLOSES, bench)], "benchmark_series": series,
            "series": {s: {**series, "symbol": s} for s in ("SPY", "QQQ")}}


def pred(day, claim, n, conf=70, action="changed"):
    d = decision(day, OLD if action == "changed" else NEW, NEW, 160, action)
    d["expected"] = {"claim": claim, "horizon_sessions": n, "confidence": conf}
    if action == "changed":
        d["evidence"] = {"passed": False, "owner_override": True, "limbs": {}}
    return d


def setup31(tmp_path, decisions, forward=None, digest=None):
    p = paths(tmp_path)
    for d in decisions:
        loop_log.append(str(p["decisions"]), d)
    extra = []
    if forward is not None:
        (tmp_path / "forward.json").write_text(json.dumps(forward), encoding="utf-8")
        extra += ["--forward", str(tmp_path / "forward.json")]
    if digest is not None:
        (tmp_path / "scorecard.jsonl").write_text("".join(json.dumps(l) + "\n" for l in digest), encoding="utf-8")
        extra += ["--digest", str(tmp_path / "scorecard.jsonl")]
    return p, extra


# Hand working for A16. Closes 12-04, 12-07, 12-08, 12-09 (curve days 0 to 3); the decision is dated 12-04, a
# trading day, so its base is curve day 0. With 3 sessions the end is curve day 3 (12-09).
#   new rule 100 -> 103 = +0.03; old rule 100 -> 98 = -0.02; benchmark 100 -> 101 = +0.01.
#   beats_before: 0.03 > -0.02 -> met.  beats_benchmark: 0.03 > 0.01 -> met.
#   4 sessions: curve day 4 does not exist (3 curve days after the base) -> not yet.
def verdict(tmp_path, d, forward):
    p, extra = setup31(tmp_path, [d], forward)
    code, out = run(p, extra=extra)
    assert code == 0
    return out["expected"]["rows"][0]


def test_a16_hand_case_beats_before_and_beats_benchmark_are_met_at_3_sessions(tmp_path):
    r = verdict(tmp_path / "a", pred("2026-12-04", "beats_before", 3), fwd())
    assert (r["verdict"], r["from_date"], r["to_date"], r["new_return"], r["other_return"]) == ("met", "2026-12-04", "2026-12-09", 0.03, -0.02)
    r = verdict(tmp_path / "b", pred("2026-12-04", "beats_benchmark", 3), fwd())
    assert (r["verdict"], r["new_return"], r["other_return"]) == ("met", 0.03, 0.01)


def test_a16_four_sessions_is_not_yet(tmp_path):
    assert verdict(tmp_path, pred("2026-12-04", "beats_before", 4), fwd())["verdict"] == "not yet"


def test_a16_a_forward_file_without_the_old_rules_curve_is_not_known_for_beats_before(tmp_path):
    f = fwd(rules=[(NEW, (100, 101, 102, 103)), (OLD, None)])
    r = verdict(tmp_path / "a", pred("2026-12-04", "beats_before", 3), f)
    assert r["verdict"] == "not known" and "old rule" in r["why"]
    assert verdict(tmp_path / "b", pred("2026-12-04", "beats_benchmark", 3), f)["verdict"] == "met"


def test_a16_a_benchmark_not_known_to_hold_dividends_is_not_known_for_beats_benchmark(tmp_path):
    f = fwd(dividends=False)
    assert verdict(tmp_path / "a", pred("2026-12-04", "beats_benchmark", 3), f)["verdict"] == "not known"
    assert verdict(tmp_path / "b", pred("2026-12-04", "beats_before", 3), f)["verdict"] == "met"


def test_a16_a_kept_line_with_beats_benchmark_is_checked_and_a_tie_is_missed(tmp_path):
    f = fwd(new=(100, 100, 100, 101))                                      # +0.01 against the benchmark's +0.01
    r = verdict(tmp_path, pred("2026-12-04", "beats_benchmark", 3, action="kept"), f)
    assert r["verdict"] == "missed" and r["new_return"] == r["other_return"] == 0.01


def test_a16_a_met_agrees_with_the_scorecards_helped_and_beat_benchmark_on_the_same_files(tmp_path):
    for new, old in (((100, 101, 102, 103), (100, 99, 99, 98)), ((100, 99, 98, 97), (100, 101, 101, 101))):
        f = fwd(new=new, old=old)
        card = sc.score([pred("2026-12-04", "beats_before", 3)], f)["changes"][0]
        p, extra = setup31(tmp_path / str(new[-1]), [pred("2026-12-04", "beats_before", 3)], f)
        _, out = run(p, extra=extra)
        assert (out["expected"]["rows"][0]["verdict"] == "met") is card["helped"]
        assert (out["expected"]["rows"][0]["new_return"], out["expected"]["rows"][0]["other_return"]) == (
            card["new_rule"]["return"], card["old_rule"]["return"])
        q, extra = setup31(tmp_path / ("b" + str(new[-1])), [pred("2026-12-04", "beats_benchmark", 3)], f)
        _, out = run(q, extra=extra)
        assert (out["expected"]["rows"][0]["verdict"] == "met") is card["beat_benchmark"]


def test_a16_counts_missed_list_and_no_calibration_under_10_verdicts(tmp_path):
    ds = [pred("2026-12-04", "beats_before", 3, conf=80)]
    p, extra = setup31(tmp_path, ds, fwd(new=(100, 99, 98, 97)))
    _, out = run(p, extra=extra)
    e = out["expected"]
    assert (e["checked"], e["met"], e["missed"], e["not_yet"], e["not_known"]) == (1, 0, 1, 0, 0)
    assert e["missed_list"] == [{"date": "2026-12-04", "claim": "beats_before", "confidence": 80}]
    assert e["calibration"] is None and "10" in e["calibration_note"]
    assert "missed 2026-12-04 beats_before at 80%" in "".join(run_lines(p, extra))


def run_lines(p, extra):
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        run(p, extra=extra)
    return buf.getvalue().splitlines()


def test_a16_calibration_from_10_decisions_with_a_verdict(tmp_path):
    start = date_range(10)                                                 # ten kept lines, one prediction each
    ds = [pred(d, "beats_benchmark", 1, conf=60, action="kept") for d in start]
    cl = start + ["2026-12-31"]                                            # the new rule climbs, the benchmark is flat
    f = {"forward_start": cl[0], "last_date": cl[-1], "days": len(cl), "benchmark": "SPY",
         "results": [{"rule": NEW, "label": "x", "current": True, "curve": [[d, 100 + i] for i, d in enumerate(cl)]}],
         "benchmark_curve": [[d, 100] for d in cl], "benchmark_series": SPY_SERIES,
         "series": {s: {**SPY_SERIES, "symbol": s} for s in ("SPY", "QQQ")}}
    p, extra = setup31(tmp_path, ds, f)
    _, out = run(p, date="2027-01-04", now=datetime(2027, 1, 5, 12, tzinfo=timezone.utc), extra=extra)
    e = out["expected"]
    assert e["met"] == 10 and e["calibration"] == {"verdicts": 10, "met_rate": 1.0, "mean_confidence": 0.6}
    assert e["calibration_note"] is None


def date_range(n):
    from datetime import date, timedelta
    out, d = [], date(2026, 12, 4)
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def test_a16_no_forward_flag_or_file_is_null_with_a_note_and_a_corrupt_one_is_exit_2(tmp_path, capsys):
    p, extra = setup31(tmp_path, [pred("2026-12-04", "beats_before", 3)])
    _, out = run(p)
    assert out["expected"] is None and "forward" in out["notes"]
    _, out = run(p, extra=["--forward", str(tmp_path / "nope.json")])
    assert out["expected"] is None and "file missing" in out["notes"]["forward"]
    (tmp_path / "bad.json").write_text("{", encoding="utf-8")
    p["out"].unlink()
    assert run(p, extra=["--forward", str(tmp_path / "bad.json")])[0] == 2 and not p["out"].exists()
    assert "loop_readback: bad input: forward:" in capsys.readouterr().err
    (tmp_path / "bad.json").write_text('{"forward_start": "2026-12-03"}', encoding="utf-8")
    assert run(p, extra=["--forward", str(tmp_path / "bad.json")])[0] == 2 and not p["out"].exists()


def test_a16_a_decision_without_expected_is_not_checked(tmp_path):
    p, extra = setup31(tmp_path, [decision("2026-12-04", HOLD, HOLD, 160, "kept")], fwd())
    _, out = run(p, extra=extra)
    assert out["expected"]["checked"] == 0 and out["expected"]["rows"] == []


PM = {"date": "2026-12-11", "label": "QQQ hold", "episodes": [
          {"peak": "2026-12-01", "trough": "2026-12-03", "recovered": None, "depth": 0.03, "sessions_down": 2, "regime_at_trough": "down-volatile"},
          {"peak": "2026-12-04", "trough": "2026-12-09", "recovered": "2026-12-10", "depth": 0.07, "sessions_down": 5, "regime_at_trough": "up-calm"},
          {"peak": "2026-12-10", "trough": "2026-12-11", "recovered": None, "depth": 0.02, "sessions_down": 1, "regime_at_trough": "down-volatile"}],
      "worst_days": [{"date": "2026-12-02", "return": -0.03, "regime": "down-volatile"},
                     {"date": "2026-12-08", "return": -0.02, "regime": "up-calm"},
                     {"date": "2026-12-09", "return": -0.02, "regime": "down-volatile"},
                     {"date": "2026-12-10", "return": -0.01, "regime": "unknown"}],
      "regimes": [["2026-12-10", "up-calm"], ["2026-12-11", "down-volatile"]],
      "since_last": {"new_episodes": 1, "deeper": False}}


def test_a17_the_post_mortem_is_counted_by_regime_with_the_deepest_episode_and_todays_tag(tmp_path):
    p = paths(tmp_path)
    p["postmortem"].write_text(json.dumps(PM), encoding="utf-8")
    _, out = run(p)
    m = out["postmortem"]
    assert m["worst_days_by_regime"] == {"up-calm": 1, "up-volatile": 0, "down-calm": 0, "down-volatile": 2, "unknown": 1}
    assert m["episodes_by_regime"] == {"up-calm": 1, "up-volatile": 0, "down-calm": 0, "down-volatile": 2}
    assert m["deepest_episode"] == {"peak": "2026-12-04", "trough": "2026-12-09", "depth": 0.07, "sessions_down": 5,
                                    "regime_at_trough": "up-calm"}
    assert m["regime_today"] == "down-volatile" and m["deepest"] == 0.07


def test_a17_a_post_mortem_with_no_episodes_has_no_deepest_episode_and_no_tag(tmp_path):
    p = paths(tmp_path)
    p["postmortem"].write_text(json.dumps({"date": "2026-12-11", "label": "x"}), encoding="utf-8")
    _, out = run(p)
    assert out["postmortem"]["deepest_episode"] is None and out["postmortem"]["regime_today"] is None
    assert out["postmortem"]["worst_days_by_regime"]["up-calm"] == 0


def dg(day, fd, tried, months, gap):
    return {"date": day, "schema": 1, "forward_days": fd, "luck": {"rules_tried": tried, "months_needed": months,
                                                                     "gap_per_year": gap}}


def test_a17_the_digest_shows_the_first_and_last_of_the_last_20_lines_and_counts_missing_lines(tmp_path):
    # decision log lines on DAYS (07, 08, 10, 11); the digest began on 08 and has 08 and 11: 10 is missing
    p, extra = setup31(tmp_path, [], digest=[dg("2026-12-08", 4, 155, 30, 1.5), dg("2026-12-11", 7, 157, 24, 1.2)])
    write_decisions(p["decisions"])
    _, out = run(p, extra=extra)
    g = out["digest"]
    assert g["lines"] == 2 and g["window"] == 2
    assert g["first"] == {"date": "2026-12-08", "forward_days": 4, "rules_tried": 155, "months_needed": 30, "gap_per_year": 1.5}
    assert g["last"]["date"] == "2026-12-11" and g["last"]["months_needed"] == 24
    assert g["missing"] == {"count": 1, "days": ["2026-12-10"], "from": "2026-12-08"}


def test_a17_only_the_last_20_digest_lines_are_read(tmp_path):
    ds = date_range(25)
    p, extra = setup31(tmp_path, [], digest=[dg(d, i, 150 + i, 10, 0.1) for i, d in enumerate(ds)])
    _, out = run(p, date="2027-01-04", now=datetime(2027, 1, 5, 12, tzinfo=timezone.utc), extra=extra)
    g = out["digest"]
    assert g["lines"] == 25 and g["window"] == 20 and g["first"]["date"] == ds[5] and g["last"]["date"] == ds[24]
    assert g["missing"] is None                                           # no decision log: not known


def test_a17_a_missing_digest_is_null_with_a_note_an_empty_one_has_no_lines_and_a_corrupt_one_is_exit_2(tmp_path):
    p, _ = setup31(tmp_path, [])
    _, out = run(p, extra=["--digest", str(tmp_path / "nope.jsonl")])
    assert out["digest"] is None and "file missing" in out["notes"]["digest"]
    (tmp_path / "e.jsonl").write_text("", encoding="utf-8")
    _, out = run(p, extra=["--digest", str(tmp_path / "e.jsonl")])
    assert out["digest"]["last"] is None and out["digest"]["missing"] is None and "empty" in out["notes"]["digest"]
    (tmp_path / "c.jsonl").write_text('{"date": "2026-12-08"}\nnot json\n', encoding="utf-8")
    p["out"].unlink()
    assert run(p, extra=["--digest", str(tmp_path / "c.jsonl")])[0] == 2 and not p["out"].exists()


def test_the_page_still_gets_three_lines_and_names_predictions_post_mortem_and_digest(tmp_path):
    p, extra = setup31(tmp_path, [pred("2026-12-04", "beats_before", 3)], fwd(), digest=[dg("2026-12-04", 1, 160, 30, 1.0)])
    p["postmortem"].write_text(json.dumps(PM), encoding="utf-8")
    lines = run_lines(p, extra)
    assert len(lines) == 3
    assert "predictions: 1 checked, 1 met, 0 missed, 0 not yet, 0 not known" in lines[0]
    assert "regime today down-volatile" in lines[2] and "digest: 1 lines 2026-12-04 to 2026-12-04" in lines[2]


def test_the_readback_imports_the_scorecards_functions_and_defines_none_of_its_own():
    text = (ROOT / "scripts" / "loop_readback.py").read_text(encoding="utf-8")
    assert "sc.base_index" in text and "sc._ret" in text and "sc._beat" in text
    assert "bisect" not in text and "round(eq" not in text
