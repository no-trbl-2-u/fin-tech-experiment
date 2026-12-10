"""The evidence bar in scripts/loop_decision.py (plan/18, chunk 18.7, acceptance A7; ADR-0036).

Made-up forward files and decision lines in a temporary folder: no network, no market data, nothing in
the holdout.
"""
import json
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loop_decision as ld  # noqa: E402

from engine import loop_log, trials  # noqa: E402

HOLD = {"strategy": "buyhold", "symbol": "QQQ", "vol_target": 0.15}
WEEKLY = {"strategy": "trend_weekly", "symbol": "QQQ", "weeks": 26}
OTHERS = [{"symbol": "SPY", "strategy": "buyhold"}, {"symbol": "QQQ", "strategy": "buyhold"},
          {"symbol": "SPY", "strategy": "trend_weekly", "weeks": 26}]
HOLD_YAML = "symbol: QQQ\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-04\nreason: \"start\"\n"
WEEKLY_YAML = "symbol: QQQ\nstrategy: trend_weekly\nweeks: 26\nset_on: 2027-03-01\nreason: \"led\"\n"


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


def forward(n=80, weekly_drift=0.008, fragile=False, shadow=True, weekly=True):
    days = sessions(n)
    res = [{"rule": HOLD, "current": True, "curve": curve(days, 0.0002, 1), "fragile": None}]
    if weekly:
        res.append({"rule": WEEKLY, "current": False, "curve": curve(days, weekly_drift, 2), "fragile": fragile})
    res += [{"rule": r, "current": False, "curve": curve(days, 0.0002, 3 + i), "fragile": None}
            for i, r in enumerate(OTHERS)]
    doc = {"forward_start": days[0], "last_date": days[-1], "days": n, "benchmark": "SPY",
           "benchmark_curve": curve(days, 0.0002, 9), "results": res}
    if shadow:
        doc["shadow"] = {"rule": HOLD, "curve": res[0]["curve"]}
    return doc


COUNTED = {"n": 10, "distinct": 10, "effective": 5, "cut": 0.7}


def bar(existing=(), **kw):
    return ld.evidence(list(existing), HOLD, WEEKLY, forward(**kw), COUNTED)


def failing(ev):
    return sorted(k for k, v in ev["limbs"].items() if not v["ok"])


def changed(day):
    return {"date": day, "action": "changed", "rule_before": OTHERS[0], "rule_after": HOLD, "reason": "x",
            "forward_days": 1, "attempt_count": 1, "evidence": {"passed": True, "owner_override": False, "limbs": {}}}


# ---- each limb ----------------------------------------------------------------------------------

def test_a_strong_challenger_past_every_limb_passes():
    ev = bar()
    assert ev["passed"] is True and failing(ev) == [] and ev["owner_override"] is False
    assert list(ev["limbs"]) == list(ld.LIMBS)
    assert ev["limbs"]["deflated_sharpe"]["value"] >= 0.95 and ev["limbs"]["challenger_sessions"]["value"] == 80


def test_under_60_forward_sessions_fails():
    assert "challenger_sessions" in failing(bar(n=59))
    assert "challenger_sessions" not in failing(bar(n=60))


def test_the_rule_in_force_must_have_dwelt_20_sessions():
    days = sessions(80)
    ev = bar([changed(days[-20])])                     # 19 sessions after that close
    assert {"dwell", "change_budget"} <= set(failing(ev))
    ev = bar([changed(days[-21])])                     # 20 sessions after it
    assert "dwell" not in failing(ev) and "change_budget" not in failing(ev)


def test_at_most_one_change_in_twenty_sessions():
    ev = bar([changed(sessions(80)[-5])])
    assert ev["limbs"]["change_budget"]["value"] == 2 and "change_budget" in failing(ev)


def test_a_challenger_with_no_edge_fails_the_deflated_sharpe():
    ev = bar(weekly_drift=0.0002)
    assert "deflated_sharpe" in failing(ev) and ev["limbs"]["deflated_sharpe"]["value"] < 0.95


def test_more_trials_lower_the_deflated_sharpe():
    f = forward(weekly_drift=0.0012)
    lo = ld.evidence([], HOLD, WEEKLY, f, {**COUNTED, "n": 5000})["limbs"]["deflated_sharpe"]["value"]
    hi = ld.evidence([], HOLD, WEEKLY, f, {**COUNTED, "n": 2})["limbs"]["deflated_sharpe"]["value"]
    assert lo < hi


def test_no_registry_means_the_deflated_sharpe_is_not_known_and_fails():
    ev = ld.evidence([], HOLD, WEEKLY, forward(), None)
    assert "deflated_sharpe" in failing(ev) and "N is not known" in ev["limbs"]["deflated_sharpe"]["note"]


def test_it_must_beat_the_never_change_shadow():
    f = forward()
    f["shadow"]["curve"] = [[d, e * (1.01 ** i)] for i, (d, e) in enumerate(f["results"][1]["curve"])]
    ev = ld.evidence([], HOLD, WEEKLY, f, COUNTED)
    assert failing(ev) == ["beats_shadow"]
    assert ev["limbs"]["beats_shadow"]["value"]["sessions"] == 80


def test_no_shadow_in_the_forward_file_fails():
    ev = bar(shadow=False)
    assert failing(ev) == ["beats_shadow"] and "no never-change shadow" in ev["limbs"]["beats_shadow"]["note"]


def test_fragile_at_double_costs_fails_and_not_known_is_not_not_fragile():
    assert failing(bar(fragile=True)) == ["not_fragile"]
    f = forward()
    del f["results"][1]["fragile"]
    assert failing(ld.evidence([], HOLD, WEEKLY, f, COUNTED)) == ["not_fragile"]


def test_no_curve_for_the_challenger_fails_every_forward_limb():
    ev = bar(weekly=False)
    assert {"challenger_sessions", "deflated_sharpe", "beats_shadow", "not_fragile"} <= set(failing(ev))


def test_no_forward_file_fails_everything():
    ev = ld.evidence([], HOLD, WEEKLY, None, COUNTED)
    assert failing(ev) == sorted(ld.LIMBS) and ev["passed"] is False


# ---- the script --------------------------------------------------------------------------------

@pytest.fixture
def box(tmp_path):
    (tmp_path / "hold.yaml").write_text(HOLD_YAML, encoding="utf-8")
    (tmp_path / "weekly.yaml").write_text(WEEKLY_YAML, encoding="utf-8")
    return tmp_path


@pytest.fixture(autouse=True)
def _clock_far_ahead(monkeypatch):
    """The script refuses a --date after today's New York date (D42); these made-up days are in 2027."""
    monkeypatch.setattr(ld, "_clock", lambda: datetime(2030, 1, 1, 12, tzinfo=timezone.utc))


def next_day(f):
    """The weekday after the forward file's last date: a day on which that file is not stale."""
    d = date.fromisoformat(f["last_date"]) + timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d.isoformat()


def run(box, f, after="weekly.yaml", extra=(), day=None, now=None):
    (box / "f.json").write_text(json.dumps(f), encoding="utf-8")
    return ld.main(["--log", str(box / "d.jsonl"), "--date", day or next_day(f), "--before", str(box / "hold.yaml"),
                    "--after", str(box / after), "--reason", "made up", "--forward", str(box / "f.json"),
                    "--trials", str(box / "trials.jsonl"), "--results-dir", str(box / "none")] + list(extra), now=now)


def test_a_refused_change_is_exit_2_and_writes_nothing(box, capsys):
    assert run(box, forward(n=30)) == 2
    err = capsys.readouterr().err
    assert "evidence bar refused" in err and "challenger_sessions" in err and "dwell" not in err.split("Failing:")[1]
    assert not (box / "d.jsonl").exists() and not (box / "trials.jsonl").exists()


def test_a_change_past_the_bar_is_logged_with_its_evidence(box, capsys):
    assert run(box, forward()) == 0
    (d,) = loop_log.read(box / "d.jsonl")
    assert d["action"] == "changed" and d["evidence"]["passed"] is True and d["evidence"]["owner_override"] is False
    assert d["evidence"]["limbs"]["deflated_sharpe"]["value"] >= 0.95
    assert d["attempt_count"] == len(trials.read(box / "trials.jsonl")) == 5
    assert "evidence bar met" in capsys.readouterr().out


def test_the_owner_override_passes_a_refused_change_and_the_line_says_so(box, capsys):
    assert run(box, forward(n=30), extra=["--owner-override"]) == 0
    (d,) = loop_log.read(box / "d.jsonl")
    assert d["evidence"]["passed"] is False and d["evidence"]["owner_override"] is True
    assert not d["evidence"]["limbs"]["challenger_sessions"]["ok"]
    assert "owner's override" in capsys.readouterr().out


def test_a_kept_day_has_no_bar_and_no_evidence(box):
    assert run(box, forward(n=3), after="hold.yaml") == 0
    (d,) = loop_log.read(box / "d.jsonl")
    assert d["action"] == "kept" and "evidence" not in d


def test_the_log_refuses_a_refused_change_without_the_override():
    bad = changed("2027-04-01")
    bad["evidence"] = {"passed": False, "owner_override": False, "limbs": {}}
    with pytest.raises(loop_log.LoopLogError, match="^evidence"):
        loop_log.check(bad)
    kept = {**changed("2027-04-01"), "action": "kept", "rule_before": HOLD}
    with pytest.raises(loop_log.LoopLogError, match="^evidence"):
        loop_log.check(kept)


def test_the_thresholds_are_the_adrs():
    assert (ld.MIN_CHALLENGER_SESSIONS, ld.MIN_DWELL, ld.CHANGE_WINDOW, ld.MAX_CHANGES, ld.DSR_BAR) == (60, 20, 20, 1, 0.95)


# ---- pins of today's answers (plan/25, chunk 25.7; D54) ----------------------------------------
# Each pin asserts what the bar does today. It is not an endorsement: the comment names the audit row
# and the owner question whose answer would flip it, so the later change is a deliberate one.

def test_pin_p1b_a_rule_first_scored_on_session_59_meets_limb_1_at_once():
    # P1-B. forward_sim scores a rule added to the candidates from the file's forward_start, so a rule first
    # scored today already holds 80 sessions and meets limb 1 on the day it is first seen. Flips under
    # plan/25 Q-count (a) or (c) (sessions count from first scoring); 25.8 changes this pin.
    ev = ld.evidence([], HOLD, WEEKLY, forward(n=80), COUNTED, first_scored="2027-03-31")
    L = ev["limbs"]["challenger_sessions"]
    assert L["ok"] is True and L["value"] == 80
    assert ev["passed"] is True


def test_pin_p1k_60_curve_dates_are_59_returns_and_meet_limb_1():
    # P1-K. Limb 1 counts curve dates, not returns: 60 dates are 59 returns and pass; 59 dates fail.
    # Flips under plan/25 Q-count (a) or (c) if sessions are counted as returns; 25.8 changes this pin.
    f = forward(n=60)
    L = ld.evidence([], HOLD, WEEKLY, f, COUNTED)["limbs"]["challenger_sessions"]
    assert L["ok"] is True and L["value"] == 60
    assert len(f["results"][1]["curve"]) - 1 == 59
    assert ld.evidence([], HOLD, WEEKLY, forward(n=59), COUNTED)["limbs"]["challenger_sessions"]["ok"] is False


def test_pin_p1f_a_fragile_of_null_passes_limb_6():
    # P1-F. A challenger whose fragile mark is null (not known) passes "not fragile", though
    # docs/specs/loop-log.md says not known is never a pass. Flips under plan/25 question 8 (a): null
    # fails the limb; 25.14 changes this pin.
    ev = bar(fragile=None)
    L = ev["limbs"]["not_fragile"]
    assert L["ok"] is True and L["value"] is None
    assert ev["passed"] is True


def _yesterday(f, drop=1):
    """The forward file as it stood `drop` sessions ago: the same rules, shorter curves."""
    g = json.loads(json.dumps(f))
    g["benchmark_curve"] = g["benchmark_curve"][:-drop]
    for r in g["results"]:
        r["curve"] = r["curve"][:-drop]
    g["shadow"]["curve"] = g["shadow"]["curve"][:-drop]
    g["last_date"], g["days"] = g["benchmark_curve"][-1][0], len(g["benchmark_curve"])
    return g


def test_limb_1_note_names_when_the_challenger_was_first_scored_and_its_returns(box):
    # A14 (P1-B, part): the registry holds the challenger's first forward line from 2027-03-30, though its
    # curve in today's file has 80 dates. The note shows the gap each day.
    f = forward()
    trials.append(str(box / "trials.jsonl"), trials.from_forward(_yesterday(f, 2), recorded="2027-03-30"))
    assert run(box, f) == 0
    (d,) = loop_log.read(box / "d.jsonl")
    L = d["evidence"]["limbs"]["challenger_sessions"]
    assert L["ok"] is True and L["value"] == 80
    assert "first scored 2027-03-30" in L["note"] and "79 forward returns" in L["note"]


def test_limb_1_note_is_there_when_the_challenger_is_not_in_the_registry_yet():
    ev = ld.evidence([], HOLD, WEEKLY, forward(), COUNTED)
    note = ev["limbs"]["challenger_sessions"]["note"]
    assert "first scored: not known" in note and "79 forward returns" in note


def test_the_first_scored_date_is_the_earliest_forward_line_of_the_challenger():
    f = forward()
    lines = (trials.from_forward(_yesterday(f, 2), recorded="2027-03-30")
             + trials.from_forward(forward(n=60), recorded="2027-03-20"))
    assert ld.first_scored(lines, WEEKLY) == "2027-03-20"
    assert ld.first_scored(lines, {"symbol": "IWM", "strategy": "buyhold"}) is None
    assert ld.first_scored([{**l, "source": "grid"} for l in lines], WEEKLY) is None


# ---- P2-A pins: the challenger raises its own luck bar (plan/25, chunk 25.10; ports of the proofs
# p2-opus/t_dsr_mono.py and t_dsr_sweep.py, made-up data) --------------------------------------------
# These pin TODAY's numbers; they are not a statement that the numbers are right. The answer to spec 24's
# S3-A question (24.5, options a, b, c) flips the lone-challenger pins; (a) and (b) also flip the near-copy
# pin. engine/overfit.py pins the same cases at its own level (tests/test_overfit.py, 24.29).

CH_RULE = {"symbol": "SPY", "strategy": "buyhold"}
CROWD = [{"symbol": s, "strategy": "buyhold"} for s in ("IWM", "DIA", "VTI", "TLT", "GLD", "EFA", "XLK")]
COPIES = [{"symbol": s, "strategy": "buyhold"} for s in ("XLE", "XLF", "XLV", "XLY", "XLP", "XLU")]
N200 = {"n": 200, "distinct": 200, "effective": 200, "cut": 0.7}


def _equity(rets, start=2000.0):
    out, v = [], start
    for r in [None] + list(rets):
        v = v if r is None else v * (1 + r)
        out.append(v)
    return out


def _doc(rule_rets):
    """A forward file whose rules (a list of (rule, daily returns), all one length) have those returns."""
    n = len(rule_rets[0][1]) + 1
    days = sessions(n)
    res = [{"rule": r, "current": i == 0, "curve": [[d, e] for d, e in zip(days, _equity(x))], "fragile": False}
           for i, (r, x) in enumerate(rule_rets)]
    return {"forward_start": days[0], "last_date": days[-1], "days": n, "benchmark": "SPY",
            "benchmark_curve": [[d, e] for d, e in zip(days, _equity([0.0002] * (n - 1)))], "results": res}


def _crowd_returns():
    out = []
    for s in range(7):
        r = random.Random(1000 + s)
        out.append([r.gauss(0.0004, 0.01) for _ in range(60)])
    return out


def _challenger_returns(mu):
    base = random.Random(5)
    z = [base.gauss(0, 0.01) for _ in range(60)]
    m0 = sum(z) / 60
    return [v - m0 + mu for v in z]


def _dsr_limb(rule_rets, challenger=CH_RULE):
    f = _doc(rule_rets)
    return ld.evidence([], HOLD, challenger, f, N200)["limbs"]["deflated_sharpe"], f


def test_pin_p2a_a_stronger_challenger_stays_below_0_6_among_8_rules():
    # P2-A. 7 other rules, the challenger in the spread, N=200, 60 returns. Its yearly Sharpe rises from 3 to 61
    # and the Deflated Sharpe stays under 0.6 (0.0075 to 0.5563): the challenger's own Sharpe widens the
    # spread that sets its bar. Flips under spec 24's S3-A question (24.5), options (a), (b) or (c).
    from engine import overfit
    crowd = _crowd_returns()
    shown = []
    for mu, want in ((0.002, 0.0075), (0.004, 0.0490), (0.008, 0.2067), (0.02, 0.4725), (0.04, 0.5563)):
        ch = _challenger_returns(mu)
        L, _ = _dsr_limb([(CH_RULE, ch)] + [(r, x) for r, x in zip(CROWD, crowd)])
        shown.append((round(overfit.sharpe(ch, 252), 1), L["value"]))
        assert L["value"] == pytest.approx(want, abs=2e-3) and L["ok"] is False
    assert shown[0][0] == pytest.approx(3.0, abs=0.1) and shown[-1][0] == pytest.approx(60.7, abs=0.1)
    assert [v for _, v in shown] == sorted(v for _, v in shown) and max(v for _, v in shown) < 0.6


def test_pin_p2a_the_same_challenger_passes_0_95_at_sharpe_12_when_left_out_of_the_spread():
    # P2-A. At a yearly Sharpe of 12 the challenger's DSR is 0.2067 in the spread and 0.9616 against the 7 other
    # rules alone: the bar's own spread sets the gap. evidence always counts the challenger in the spread, so
    # the left-out figure is worked out from the same file's other curves. Flips under S3-A (a), (b) or (c).
    from engine import overfit
    ch = _challenger_returns(0.008)
    L, f = _dsr_limb([(CH_RULE, ch)] + list(zip(CROWD, _crowd_returns())))
    assert L["ok"] is False and L["value"] == pytest.approx(0.2067, abs=2e-3)
    assert overfit.sharpe(ch, 252) == pytest.approx(12.15, abs=0.01)
    others = [ld._rets(ld._curve("c", r["curve"])) for r in f["results"][1:]]
    left_out = overfit.dsr_of(ld._rets(ld._curve("c", f["results"][0]["curve"])), others, 200)
    assert left_out >= 0.95 and left_out == pytest.approx(0.9616, abs=2e-3)


def _near(eq, seed, eps=0.0003):
    r = random.Random(seed)
    out = [eq[0]]
    for i in range(1, len(eq)):
        out.append(round(out[-1] * (eq[i] / eq[i - 1] + r.gauss(0, eps)), 2))
    return out


def _walk(mu, sig, seed, n=120):
    r = random.Random(seed)
    e = [2000.0]
    for _ in range(n - 1):
        e.append(round(e[-1] * (1 + r.gauss(mu, sig)), 2))
    return e


def _doc_from_curves(items):
    days = sessions(len(items[0][1]))
    res = [{"rule": r, "current": i == 0, "curve": [[d, e] for d, e in zip(days, c)], "fragile": False}
           for i, (r, c) in enumerate(items)]
    return {"forward_start": days[0], "last_date": days[-1], "days": len(days), "benchmark": "SPY",
            "benchmark_curve": [[d, e] for d, e in zip(days, _walk(0.0002, 0.001, 8, len(days)))], "results": res}


def test_pin_p2a_six_near_copies_of_the_challenger_raise_its_value_at_least_50_times():
    # P2-A. 120 curve dates, N=200. Beside two ordinary rules the challenger's DSR is 0.0023 (Sharpe 3.5); add six
    # rules that are noisy copies of it and it is 0.1249, 54 times higher: copies of the challenger shrink the
    # spread of Sharpes, so the bar falls. Flips under S3-A (a) or (b); (c) and (d) leave it.
    b, c = _walk(0.0003, 0.012, 3), _walk(0.0, 0.011, 4)
    seen = {}
    for mu in (0.002, 0.003, 0.004):
        a = _walk(mu, 0.01, 22)
        small = [(CH_RULE, a), (CROWD[0], b), (CROWD[1], c)]
        big = small + [(r, _near(a, 100 + k)) for k, r in enumerate(COPIES)]
        lo = ld.evidence([], HOLD, CH_RULE, _doc_from_curves(small), N200)["limbs"]["deflated_sharpe"]["value"]
        hi = ld.evidence([], HOLD, CH_RULE, _doc_from_curves(big), N200)["limbs"]["deflated_sharpe"]["value"]
        seen[mu] = (lo, hi)
        assert hi >= 50 * lo
    assert seen[0.002][0] == pytest.approx(0.0023, abs=1e-4) and seen[0.002][1] == pytest.approx(0.1249, abs=2e-3)


# ---- D41 / D42 (plan/25, chunk 25.12; findings P1-D): a stale forward file cannot carry a change --------
# Port of p1-sonnet t_decision2.py (3, 3b, 4) and p1-opus t2_decision.py T5, made-up data.

def stale_file():
    """80 sessions, and a --date 10 sessions later: the file is 9 sessions behind the last session before it."""
    f = forward()
    return f, sessions(90)[-1]


def test_a_changed_line_on_a_stale_forward_file_is_refused_and_writes_nothing(box, capsys):
    # A20. T5 of the proof: a challenger that led to session 70 and then fell passed on the stale file of
    # session 70 and was refused on the day's own file. Now the stale file refuses on every limb.
    f, day = stale_file()
    assert run(box, f, day=day) == 2
    err = capsys.readouterr().err
    assert "evidence bar refused" in err and "forward file is stale" in err
    for limb in ld.LIMBS:
        assert limb in err
    assert not (box / "d.jsonl").exists() and not (box / "trials.jsonl").exists()


def test_every_limb_notes_that_the_forward_file_is_stale():
    ev = ld.evidence([], HOLD, WEEKLY, forward(), COUNTED, stale="2026-12-10 is the last session before 2026-12-11")
    assert ev["passed"] is False and failing(ev) == sorted(ld.LIMBS)
    for v in ev["limbs"].values():
        assert v["ok"] is False and v["value"] is None and "forward file is stale" in v["note"]
    assert ld.evidence([], HOLD, WEEKLY, forward(), COUNTED)["passed"] is True       # not stale: today's answer


def test_the_same_change_on_the_days_own_file_gives_todays_answer(box):
    f = forward()
    assert run(box, f, day=next_day(f)) == 0                     # last_date is the session before --date
    (d,) = loop_log.read(box / "d.jsonl")
    assert d["action"] == "changed" and d["evidence"]["passed"] is True
    assert "stale" not in json.dumps(d["evidence"])


def test_a_stale_file_does_not_stop_a_kept_line_and_the_output_names_the_stale_date(box, capsys):
    f, day = stale_file()
    assert run(box, f, after="hold.yaml", day=day) == 0
    (d,) = loop_log.read(box / "d.jsonl")
    assert d["action"] == "kept" and "evidence" not in d
    out = capsys.readouterr().out
    assert f"forward file is stale: last_date {f['last_date']}" in out and day in out


def test_a_forward_file_with_no_last_date_is_stale_not_known(box, capsys):
    f = forward()
    next_ok = next_day(f)
    del f["last_date"]
    assert run(box, f, day=next_ok) == 2
    assert "forward file is stale" in capsys.readouterr().err


def test_stale_reads_the_last_session_before_the_date_holidays_included():
    # 2026-12-28 is the Monday after Christmas week; Friday the 25th is closed, so the last session before it
    # is Thursday the 24th.
    assert ld._stale({"last_date": "2026-12-24"}, "2026-12-28") is None
    s = ld._stale({"last_date": "2026-12-23"}, "2026-12-28")
    assert "2026-12-23" in s and "2026-12-24" in s and "2026-12-28" in s
    assert ld._stale({"last_date": "2026-12-24"}, "2026-12-29") is not None


# ---- 28.6, MU-X: a result of kind ai_trader is not a peer of limb 4 --------------------------------


def test_mu_x_an_ai_trader_result_does_not_change_the_deflated_sharpe_peers():
    f = forward()
    before = ld.evidence([], HOLD, WEEKLY, f, COUNTED)["limbs"]["deflated_sharpe"]["value"]
    assert before is not None                          # the figure is worked out, so a change would show
    days = [d for d, _ in f["benchmark_curve"]]
    f["results"].append({"kind": "ai_trader", "label": "AI trader", "curve": curve(days, 0.01, 77, sd=0.02)})
    after = ld.evidence([], HOLD, WEEKLY, f, COUNTED)["limbs"]["deflated_sharpe"]["value"]
    assert after == before


# ---- 26.22 (MU-B): limb 5 reads the challenger's and the shadow's own first and last session --------------

def _shadow_doc(shadow_last_delta):
    """A forward file whose challenger runs 2000 -> 2200 over 80 sessions (+10%) on a zig-zag, and whose shadow
    starts at 2000 and ends at the challenger's end plus `shadow_last_delta` on its own zig-zag."""
    f = forward()
    days = [d for d, _ in f["results"][1]["curve"]]
    ch = [2000.0 + 200.0 * i / 79 + (7.0 if i % 3 == 1 else -5.0 if i % 3 == 2 else 0.0) for i in range(80)]
    ch[-1] = 2200.0
    sh = [2000.0 + 150.0 * i / 79 + (11.0 if i % 4 == 1 else -9.0 if i % 4 == 3 else 0.0) for i in range(80)]
    sh[-1] = 2200.0 + shadow_last_delta
    f["results"][1]["curve"] = [[d, v] for d, v in zip(days, ch)]
    f["shadow"]["curve"] = [[d, v] for d, v in zip(days, sh)]
    return f


def _limb5(shadow_last_delta):
    return ld.evidence([], HOLD, WEEKLY, _shadow_doc(shadow_last_delta), COUNTED)["limbs"]["beats_shadow"]


def test_mu_b_limb_5_reports_the_two_returns_from_first_to_last_session():
    v = _limb5(-22.0)["value"]
    assert v["challenger"] == 0.1                                       # 2200 / 2000 - 1, not 2200 / 2000
    assert v["shadow"] == pytest.approx(2178.0 / 2000.0 - 1, abs=1e-6)  # 0.089
    assert v["sessions"] == 80


def test_mu_b_a_challenger_one_cent_ahead_of_the_shadow_passes_and_one_cent_behind_fails():
    # the shadow's last value is the challenger's end, less / plus a cent (a return of 0.1 +- 0.000005)
    ahead, level, behind = _limb5(-0.01), _limb5(0.0), _limb5(0.01)
    assert ahead["ok"] is True
    assert level["ok"] is False                                         # a tie is not above
    assert behind["ok"] is False
    assert ahead["value"]["shadow"] < ahead["value"]["challenger"] < behind["value"]["shadow"]


# ---- 32.5 (severity 3 pins; green on today's code) ---------------------------------------------------

@pytest.mark.parametrize("v, ok", [(0.95, True), (0.9499, False), (0.9501, True)])
def test_mu3_loop_decision_109_a_deflated_sharpe_of_exactly_the_bar_passes_limb_4(monkeypatch, v, ok):
    # ADR-0036: "at least 0.95". The Deflated Sharpe is made up here (the figure itself is overfit's, pinned there).
    monkeypatch.setattr(ld.overfit, "dsr_of", lambda *a, **k: v)
    L = ld.evidence([], HOLD, WEEKLY, forward(), COUNTED)["limbs"]["deflated_sharpe"]
    assert L["value"] == v and L["bar"] == 0.95 and L["ok"] is ok


def test_mu3_loop_decision_100_an_unreadable_trial_registry_stops_the_run_and_writes_nothing(box, capsys):
    f = forward()
    (box / "trials.jsonl").write_text("this is not a registry line\n", encoding="utf-8")
    assert run(box, f, after="hold.yaml") == 2                    # a kept day: no evidence bar in the way
    err = capsys.readouterr().err
    assert "bad input: trials:" in err and "evidence bar" not in err
    assert not (box / "d.jsonl").exists()
    assert (box / "trials.jsonl").read_text(encoding="utf-8") == "this is not a registry line\n"
