"""The bar watch (plan/26, chunk 26.12, acceptance A29 and A30; finding TW-1, D90).

`scripts/bar_watch.py` dry-runs every forward rule through the evidence bar as if it were the challenger and
appends one line per rule per day to a log. It reports only. Made-up forward files and registries in a
temporary folder: no network, no market data, nothing in the holdout.
"""
import json
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bar_watch as bw  # noqa: E402  (fails first: the script does not exist)
import loop_decision as ld  # noqa: E402

from engine import loop_log, trials  # noqa: E402

# eight rules of one kind: the same symbol and strategy, a different weekly window each
RULES = [{"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 10 + 2 * i} for i in range(8)]
NOW = datetime(2027, 3, 20, 12, 0, tzinfo=timezone.utc)


def sessions(n):
    out, d = [], date(2026, 12, 3)
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def curve(days, drift, seed, sd=0.004):
    rnd, v, out = random.Random(seed), 2000.0, []
    for x in days:
        out.append([x, round(v, 4)])
        v *= 1 + drift + rnd.gauss(0, sd)
    return out


def forward(n=70, drifts=None, rules=RULES):
    days = sessions(n)
    drifts = drifts or {}
    res = [{"rule": r, "current": i == 0, "curve": curve(days, drifts.get(i, 0.0002), i), "fragile": False}
           for i, r in enumerate(rules)]
    return {"forward_start": days[0], "last_date": days[-1], "days": n, "benchmark": "SPY",
            "benchmark_curve": curve(days, 0.0002, 99), "results": res,
            "shadow": {"rule": rules[0], "curve": res[0]["curve"]}}


def put(tmp_path, doc, added=None, filler=42):
    """Write the forward file and a registry whose forward lines are `recorded` on the forward start, or on
    `added[i]` for rule i (the date it was first scored), plus `filler` backtest lines of other rules on the tuning
    window, so that N is 50: the bar's Deflated Sharpe moves most at such an N."""
    fwd, reg = tmp_path / "forward.json", tmp_path / "trials.jsonl"
    fwd.write_text(json.dumps(doc), encoding="utf-8")
    lines = []
    for i, r in enumerate(doc["results"]):
        sub = {"forward_start": doc["forward_start"], "results": [r]}
        lines += trials.from_forward(sub, recorded=(added or {}).get(i, doc["forward_start"]))
    lines += [trials.line("grid", {"symbol": "IWM", "strategy": "trend_weekly", "weeks": 100 + w},
                          ("2020-01-02", "2024-12-02"), run="filler", recorded=doc["forward_start"])
              for w in range(filler)]
    trials.append(str(reg), lines)
    return fwd, reg


def run(tmp_path, fwd, reg, day=None, extra=()):
    log = tmp_path / "bar-watch.jsonl"
    day = day or json.loads(fwd.read_text())["last_date"]
    code = bw.main(["--forward", str(fwd), "--trials", str(reg), "--log", str(log), "--date", day, *extra], now=NOW)
    lines = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    return code, lines, log


def by_rule(lines):
    return {l["rule"]: l for l in lines}


# ---- A29: one line per rule per day ----------------------------------------------------------------

def test_a29_one_line_per_forward_rule_with_the_fields_the_spec_names(tmp_path):
    fwd, reg = put(tmp_path, forward())
    code, lines, log = run(tmp_path, fwd, reg)
    assert code == 0 and len(lines) == 8
    assert [l["rule"] for l in lines] == [loop_log.rule_key(r) for r in RULES]
    l = lines[3]
    assert l["date"] == sessions(70)[-1]
    assert list(l["limbs"]) == list(ld.LIMBS)                 # each limb's value, in the bar's order
    assert l["limb4_with"] == l["limbs"]["deflated_sharpe"] and l["limb4_without"] is not None
    assert l["first_scored"] == sessions(70)[0] and l["sessions_from_first_scored"] == 70
    assert isinstance(l["flags"], list)
    assert log.read_bytes().endswith(b"\n")


def test_a29_the_limb_values_are_the_bars_own_for_that_rule_as_challenger(tmp_path):
    doc = forward()
    fwd, reg = put(tmp_path, doc)
    _, lines, _ = run(tmp_path, fwd, reg)
    counted = loop_log.trial_counts(str(reg), [])
    for i in (0, 5):
        ev = ld.evidence([], RULES[i], RULES[i], doc, counted, first_scored=doc["forward_start"])
        got = lines[i]["limbs"]
        assert got == {k: v["value"] for k, v in ev["limbs"].items()}


def test_a29_limb_4_is_worked_out_again_with_the_rule_left_out_of_the_spread(tmp_path):
    from engine import overfit
    doc = forward(drifts={3: 0.004})
    fwd, reg = put(tmp_path, doc)
    _, lines, _ = run(tmp_path, fwd, reg)
    rets = [[b / a - 1 for (_, a), (_, b) in zip(r["curve"], r["curve"][1:])] for r in doc["results"]]
    n = loop_log.trial_counts(str(reg), [])["n"]
    want_with = overfit.dsr_of(rets[3], rets, n)
    want_without = overfit.dsr_of(rets[3], rets[:3] + rets[4:], n)
    assert lines[3]["limb4_with"] == pytest.approx(want_with, abs=1e-4)
    assert lines[3]["limb4_without"] == pytest.approx(want_without, abs=1e-4)
    assert lines[3]["limb4_with"] != lines[3]["limb4_without"]


def test_a29_twice_on_one_day_gives_one_line_per_rule(tmp_path):
    fwd, reg = put(tmp_path, forward())
    run(tmp_path, fwd, reg)
    first = (tmp_path / "bar-watch.jsonl").read_bytes()
    code, lines, _ = run(tmp_path, fwd, reg)
    assert code == 0 and len(lines) == 8
    assert (tmp_path / "bar-watch.jsonl").read_bytes() == first


def test_a29_a_later_day_adds_a_line_per_rule_and_keeps_the_old_ones(tmp_path):
    fwd, reg = put(tmp_path, forward(n=70))
    run(tmp_path, fwd, reg)
    first = (tmp_path / "bar-watch.jsonl").read_bytes()
    fwd2, reg = put(tmp_path, forward(n=71))
    code, lines, _ = run(tmp_path, fwd2, reg)
    assert code == 0 and len(lines) == 16
    assert (tmp_path / "bar-watch.jsonl").read_bytes().startswith(first)
    assert sorted({l["date"] for l in lines}) == [sessions(70)[-1], sessions(71)[-1]]


def test_a29_it_writes_nothing_but_the_log(tmp_path):
    fwd, reg = put(tmp_path, forward())
    dec = tmp_path / "decisions.jsonl"
    dec.write_text("", encoding="utf-8")
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    run(tmp_path, fwd, reg, extra=("--decisions", str(dec)))
    after = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert set(after) - set(before) == {"bar-watch.jsonl"}
    assert all(after[k] == before[k] for k in before)         # the registry, the forward file, the decisions


def test_a29_a_rule_not_yet_in_the_registry_is_counted_as_first_scored_today_and_the_registry_is_not_written(tmp_path):
    doc = forward()
    fwd, reg = put(tmp_path, doc)
    reg.write_text("", encoding="utf-8")                      # an empty registry: every rule is new today
    code, lines, _ = run(tmp_path, fwd, reg)
    assert code == 0 and reg.read_text() == ""
    assert all(l["first_scored"] == doc["last_date"] and l["sessions_from_first_scored"] == 1 for l in lines)
    assert all("limb1_from_before_added" in l["flags"] for l in lines)


def test_a29_the_ai_trader_is_not_a_rule(tmp_path):
    doc = forward()
    doc["results"].append({"kind": "ai_trader", "label": "AI trader", "curve": curve(sessions(70), 0.001, 77)})
    fwd, reg = put(tmp_path, doc)
    _, lines, _ = run(tmp_path, fwd, reg)
    assert len(lines) == 8


def test_a29_a_stale_forward_file_gets_lines_with_no_values_and_no_flags(tmp_path):
    fwd, reg = put(tmp_path, forward())
    code, lines, _ = run(tmp_path, fwd, reg, day="2027-03-19")
    assert code == 0 and len(lines) == 8
    assert all(l["flags"] == [] and l["limb4_with"] is None and l["stale"] for l in lines)


def test_a29_bad_input_is_exit_2_with_nothing_written(tmp_path, capsys):
    fwd, reg = put(tmp_path, forward())
    log = tmp_path / "bar-watch.jsonl"
    log.write_text('{"date": "2027-03-01"\n', encoding="utf-8")        # a corrupt line
    before = log.read_bytes()
    assert bw.main(["--forward", str(fwd), "--trials", str(reg), "--log", str(log), "--date", "2027-03-19"], now=NOW) == 2
    assert log.read_bytes() == before
    log.unlink()
    for argv in (["--forward", str(tmp_path / "nope.json")], ["--date", "2027-3-19"], ["--date", "2027-03-25"]):
        args = {"--forward": str(fwd), "--date": "2027-03-19"}
        args.update(dict(zip(argv[::2], argv[1::2])))
        flat = [x for kv in args.items() for x in kv]
        assert bw.main([*flat, "--trials", str(reg), "--log", str(log)], now=NOW) == 2, argv
        assert not log.exists()
    assert "bar_watch:" in capsys.readouterr().err


# ---- A30: the two flags, on seeded made-up files --------------------------------------------------

def test_a30_a_rule_added_on_session_20_of_70_flags_limb1_from_before_it_was_added(tmp_path):
    days = sessions(70)
    doc = forward()
    fwd, reg = put(tmp_path, doc, added={4: days[19]})        # rule 4 first scored on session 20
    _, lines, _ = run(tmp_path, fwd, reg)
    got = by_rule(lines)
    late = got[loop_log.rule_key(RULES[4])]
    assert late["limbs"]["challenger_sessions"] == 70         # its curve meets the 60-session limb ...
    assert late["first_scored"] == days[19] and late["sessions_from_first_scored"] == 51   # ... only from before
    assert late["flags"] == ["limb1_from_before_added"]
    assert [l["flags"] for l in lines if l is not late] == [[]] * 7


def test_a30_a_lone_strong_rule_among_like_rules_flags_dsr_moves(tmp_path):
    fwd, reg = put(tmp_path, forward(drifts={2: 0.004}))
    _, lines, _ = run(tmp_path, fwd, reg)
    strong = lines[2]
    assert abs(strong["limb4_with"] - strong["limb4_without"]) > 0.2
    assert strong["flags"] == ["dsr_moves"]
    assert [l["flags"] for l in lines if l is not strong] == [[]] * 7


def test_a30_eight_like_rules_flag_neither(tmp_path):
    fwd, reg = put(tmp_path, forward())
    _, lines, _ = run(tmp_path, fwd, reg)
    assert len(lines) == 8 and all(l["flags"] == [] for l in lines)
    assert all(abs(l["limb4_with"] - l["limb4_without"]) <= 0.2 for l in lines)


def test_a30_the_flag_is_the_value_not_its_neighbours():
    f = bw.flags
    # limb 1: meets 60 on the whole curve, fewer than 60 from the first scored date
    assert f(limbs={"challenger_sessions": 60}, sessions_from=59, with_=None, without=None) == ["limb1_from_before_added"]
    assert f(limbs={"challenger_sessions": 60}, sessions_from=60, with_=None, without=None) == []
    assert f(limbs={"challenger_sessions": 59}, sessions_from=10, with_=None, without=None) == []
    assert f(limbs={"challenger_sessions": 70}, sessions_from=None, with_=None, without=None) == []
    # limb 4: more than 0.2 apart, either way, and not when either is not known
    assert f(limbs={"challenger_sessions": 70}, sessions_from=70, with_=0.5, without=0.71) == ["dsr_moves"]
    assert f(limbs={"challenger_sessions": 70}, sessions_from=70, with_=0.71, without=0.5) == ["dsr_moves"]
    assert f(limbs={"challenger_sessions": 70}, sessions_from=70, with_=0.5, without=0.7) == []
    assert f(limbs={"challenger_sessions": 70}, sessions_from=70, with_=None, without=0.1) == []
    assert f(limbs={"challenger_sessions": 70}, sessions_from=70, with_=0.1, without=None) == []


def test_it_reports_only_the_script_names_no_rules_file_and_no_config():
    src = (ROOT / "scripts" / "bar_watch.py").read_text(encoding="utf-8")
    for word in ("paper_rules.yaml", "config/", "limits.yaml", "candidates.yaml", "shutil", "os.remove", "unlink"):
        assert word not in src, word
    assert src.count('"a"') + src.count("'a'") == 1           # one open for appending, no other write mode
    assert '"w"' not in src and "'w'" not in src and "write_text" not in src
