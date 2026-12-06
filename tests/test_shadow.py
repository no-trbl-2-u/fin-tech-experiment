"""The never-change shadow (plan/18, chunk 18.8, acceptance A8; ADR-0036).

scripts/forward_sim.py writes a top-level `shadow`: the rule in force on the loop's day one, carried forward without
change. scripts/loop_scorecard.py compares the rule in use and each change against it. Made-up bars only.
"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import forward_sim as fs  # noqa: E402
import loop_scorecard as sc  # noqa: E402

from helpers import costs, relaxed_limits  # noqa: E402
from synth import weekdays, write_csv  # noqa: E402
from test_forward_sim import datetime_utc  # noqa: E402

QQQ_VT = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
SPY = {"symbol": "SPY", "strategy": "buyhold"}
WEEKLY = {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}


def bars(tmp_path, forward=25):
    ds = [d for d in weekdays(date(2025, 6, 2), 400) if d < fs.FORWARD_START][-300:]
    ds += [d for d in weekdays(fs.FORWARD_START, forward)]
    for sym, k in (("SPY", 1.0), ("QQQ", 1.7)):
        write_csv(tmp_path / f"{sym}.csv", ds, [100 * k + i * 0.05 * k + (i % 9) * 0.3 for i in range(len(ds))])
    return ds


def simulate(tmp_path, cands):
    return fs.simulate(cands, tmp_path, relaxed_limits(), costs(), now=datetime_utc(2027, 6, 1))


def test_the_shadow_rule_is_the_loops_day_one_rule():
    assert fs.SHADOW_RULE == QQQ_VT and fs.SHADOW_SINCE == "2026-12-05"
    import yaml
    fallback = yaml.safe_load((ROOT / "config" / "paper_rules.yaml").read_text())
    assert {k: v for k, v in fallback.items() if k in ("symbol", "strategy", "vol_target")} == QQQ_VT


def test_forward_sim_writes_the_shadow_last_whatever_the_candidates(tmp_path):
    bars(tmp_path)
    r = simulate(tmp_path, [(SPY, True)])                          # the shadow's rule is no candidate here
    assert list(r)[-1] == "shadow"
    s = r["shadow"]
    assert s["status"] == "ran" and s["rule"] == QQQ_VT and s["since"] == "2026-12-05"
    assert [d for d, _ in s["curve"]] == [d for d, _ in r["benchmark_curve"]] and s["curve"][0][1] == 2000.0
    with_qqq = simulate(tmp_path, [(QQQ_VT, True), (SPY, False)])
    assert with_qqq["shadow"]["curve"] == with_qqq["results"][0]["curve"] == s["curve"]


def test_every_other_field_is_what_it_was_without_the_shadow(tmp_path, monkeypatch):
    bars(tmp_path)
    full = simulate(tmp_path, [(SPY, True)])
    monkeypatch.setattr(fs, "score_shadow", lambda *a: None)
    bare = simulate(tmp_path, [(SPY, True)])
    assert {k: v for k, v in full.items() if k != "shadow"} == {k: v for k, v in bare.items() if k != "shadow"}


def test_no_bars_for_the_shadow_says_why_and_scores_the_rules(tmp_path):
    bars(tmp_path)
    (tmp_path / "QQQ.csv").unlink()
    r = simulate(tmp_path, [(SPY, True)])
    assert r["shadow"]["status"] == "no bars" and "QQQ" in r["shadow"]["reason"] and len(r["results"]) == 1


def test_no_forward_days_gives_a_shadow_with_no_curve(tmp_path):
    bars(tmp_path, forward=0)
    r = simulate(tmp_path, [(SPY, True)])
    assert r["shadow"]["status"] == "no bars" and r["shadow"]["reason"] == "no forward days yet"


def test_the_scorecard_compares_each_change_with_the_shadow(tmp_path):
    bars(tmp_path)
    f = json.loads(json.dumps(simulate(tmp_path, [(WEEKLY, True), (QQQ_VT, False), (SPY, False)]), default=str))
    day = f["benchmark_curve"][9][0]
    line = {"date": day, "action": "changed", "rule_before": QQQ_VT, "rule_after": WEEKLY, "reason": "x",
            "forward_days": 10, "attempt_count": 160}
    card = sc.score([line], f)
    s = card["shadow"]
    assert list(card)[-1] == "shadow" and s["tracked"] is True and s["rule_in_use"] == "QQQ weekly 26"
    w = [p[1] for p in f["results"][0]["curve"]]
    q = [p[1] for p in f["shadow"]["curve"]]
    assert s["forward_return"] == round(q[-1] / q[0] - 1, 6) and s["rule_in_use_return"] == round(w[-1] / w[0] - 1, 6)
    assert s["ahead"] is (s["rule_in_use_return"] > s["forward_return"])
    (c,) = s["changes"]
    assert c["new_rule_return"] == round(w[-1] / w[9] - 1, 6) and c["shadow_return"] == round(q[-1] / q[9] - 1, 6)
    assert c["beat_shadow"] is (c["new_rule_return"] > c["shadow_return"])


def test_a_forward_file_without_a_shadow_scores_as_before(tmp_path):
    bars(tmp_path)
    f = json.loads(json.dumps(simulate(tmp_path, [(QQQ_VT, True)]), default=str))
    del f["shadow"]
    assert "shadow" not in sc.score([], f)


def test_a_shadow_curve_on_other_dates_is_bad_input(tmp_path):
    bars(tmp_path)
    f = json.loads(json.dumps(simulate(tmp_path, [(QQQ_VT, True)]), default=str))
    f["shadow"]["curve"] = f["shadow"]["curve"][1:]
    try:
        sc.score([], f)
    except sc.ScorecardError as e:
        assert str(e).startswith("shadow.curve")
    else:
        raise AssertionError("not refused")
