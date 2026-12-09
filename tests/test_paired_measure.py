"""scripts/paired_measure.py (plan/21, chunk 21.3): the peeking loop with the change budget, today's bar and the
paired test on the same simulated returns, seeded.

Made-up bar files in tmp_path stand in for the tuning window; no network, no real forward data, nothing in the
holdout (ADR-0039). Small cells: a 3-rule candidates file, 2 paths, a horizon of 65 sessions.
"""
import json
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import paired_measure as pm  # noqa: E402
import paired_paths as pp  # noqa: E402
import loop_decision as ld  # noqa: E402
from test_paired_paths import _files  # noqa: E402

from engine import holdout  # noqa: E402
from engine.data import DataError  # noqa: E402
from engine.paired import paired_test  # noqa: E402

CUT = holdout.TUNING_END
INC = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
SMALL_RULES = [{"symbol": "SPY", "strategy": "buyhold"}, {"symbol": "QQQ", "strategy": "buyhold"}, INC]


def _small_inputs(tmp_path, n_before=300, n_after=0):
    spy, qqq, _ = _files(tmp_path, n_before=n_before, n_after=n_after)
    cand = tmp_path / "cand.yaml"
    cand.write_text("".join(f"- {json.dumps(r)}\n" for r in SMALL_RULES), encoding="utf-8")
    inc = tmp_path / "inc.yaml"
    inc.write_text("symbol: QQQ\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-04\nreason: \"x\"\n", encoding="utf-8")
    return dict(spy_path=spy, qqq_path=qqq, candidates_path=cand, incumbent_path=inc)


def _small(tmp_path, out, seed=7, **kw):
    args = dict(_small_inputs(tmp_path), seed=seed, paths=2, paths_noedge=2, horizons=(65,), edges=(0.10,),
                recipes=("grw",), out_path=out)
    args.update(kw)
    return pm.run_measure(**args)


# ---- the pieces -----------------------------------------------------------------------------------------

def test_wilson_interval():
    lo, hi = pm.wilson(50, 100)
    assert (lo, hi) == pytest.approx((0.4038, 0.5962), abs=2e-4)
    lo, hi = pm.wilson(0, 10)
    assert lo == 0.0 and hi == pytest.approx(0.2775, abs=2e-4)
    lo, hi = pm.wilson(10, 10)
    assert hi == pytest.approx(1.0, abs=1e-12) and lo == pytest.approx(0.7225, abs=2e-4)
    assert pm.wilson(0, 0) == (None, None)


def test_t_tail_is_exact_where_a_closed_form_exists():
    assert pm.t_sf(1.0, 1) == pytest.approx(0.25, abs=1e-12)                       # Cauchy
    for t in (0.0, 0.7, 2.5, -1.3):
        assert pm.t_sf(t, 2) == pytest.approx(0.5 - t / (2 * math.sqrt(2 + t * t)), abs=1e-12)
    assert pm.t_sf(1.959964, 10 ** 6) == pytest.approx(0.025, abs=2e-5)             # the normal in the limit
    assert pm.t_sf(2.0, 60) == pytest.approx(0.02504, abs=2e-4)


def _series(seed, n=250, mu=0.0004, sd=0.01):
    rng = random.Random(seed)
    return [rng.gauss(mu, sd) for _ in range(n)]


def test_scaled_difference_judges_like_the_spec():
    inc = _series(20261209)
    rng = random.Random(1)
    assert pm.scaled_difference(inc, inc, m=1) is None                              # a copy
    assert pm.scaled_difference([1.5 * x for x in inc], inc, m=1) is None           # a scaled copy: no spread left
    assert pm.scaled_difference([0.001] * 250, inc, m=1) is None                    # flat
    assert pm.scaled_difference(inc[:5], inc, m=1) is None                          # unequal lengths
    assert pm.scaled_difference(inc[:2], inc[:2], m=1) is None
    with pytest.raises(TypeError):
        pm.scaled_difference(inc, inc)
    ch = [x + 0.003 + rng.gauss(0, 0.004) for x in inc]                             # a clear added drift
    r = pm.scaled_difference(ch, inc, m=1)
    assert r["passed"] and r["n"] == 250 and r["basis"] == "scaled_difference_t"
    assert not pm.scaled_difference(ch, inc, m=10 ** 200)["passed"]
    assert r["p_value"] == pytest.approx(pm.t_sf(r["statistic"], 249), abs=1e-15)
    # scale-free: the challenger scaled by 3 gives the same t
    r3 = pm.scaled_difference([3 * x for x in ch], inc, m=1)
    assert r3["statistic"] == pytest.approx(r["statistic"], rel=1e-9)


def test_peek_run_obeys_the_change_budget():
    always = lambda n, i, inc: 1.0 if i != inc else None                            # every challenger always passes
    ch = pm.run_peeks(3, 0, 140, always)
    assert [k for k, _ in ch] == [60, 80, 100, 120, 140]                            # one change per 20 sessions
    assert [i for _, i in ch] == [1, 0, 1, 0, 1]                                    # a tie goes to the lowest index
    never = lambda n, i, inc: None
    assert pm.run_peeks(3, 0, 140, never) == []
    late = lambda n, i, inc: 1.0 if (n + 1) >= 75 and i != inc else None
    assert [k for k, _ in pm.run_peeks(3, 0, 140, late)] == [75, 95, 115, 135]      # the dwell runs from the change


def test_peek_run_picks_the_best_score_and_a_horizon_is_a_prefix():
    score = lambda n, i, inc: float(i) if i != inc else None
    assert pm.run_peeks(4, 0, 70, score)[0] == (60, 3)                              # highest score, not the first
    long = pm.run_peeks(4, 0, 200, score)
    for h in (60, 99, 150):
        assert pm.run_peeks(4, 0, h, score) == [c for c in long if c[0] <= h]       # causal: a prefix of the longer run
    assert pm.run_peeks(4, 0, 59, score) == []                                      # no peek before the 60th session


def test_paired_pass_for_m_is_the_module_s_own_verdict():
    inc = _series(3)
    ch = [x + 0.0015 for x in _series(4)]
    bars = pm.PathBars([inc, ch])
    for m in (1, 39, 168):
        want = paired_test(ch, inc, m=m)
        got = bars.paired(len(inc), 1, 0, m)
        assert (got is not None) == want["passed"]
        if want["passed"]:
            assert got == pytest.approx(want["statistic"])


# ---- A3: today's bar on the same returns equals the loop's limb 4 ----------------------------------------

def _forward_doc(rets, rules):
    days, d = [], date(2026, 12, 3)
    n = len(rets[0]) + 1
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    results = []
    for rule, r in zip(rules, rets):
        v, curve = 2000.0, [[days[0], 2000.0]]
        for day, x in zip(days[1:], r):
            v *= 1 + x
            curve.append([day, v])
        results.append({"rule": rule, "current": False, "curve": curve, "fragile": None})
    return {"forward_start": days[0], "last_date": days[-1], "days": n, "benchmark": "SPY",
            "benchmark_curve": [[x, 2000.0] for x in days], "results": results}


def test_todays_limb4_equals_loop_decision_evidence_on_one_made_up_document():
    rules = [{"symbol": "SPY", "strategy": "buyhold"}, {"symbol": "QQQ", "strategy": "buyhold"}, INC,
             {"symbol": "SPY", "strategy": "buyhold", "vol_target": 0.15},
             {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}]
    rng = random.Random(5)
    rets = [[rng.gauss(0.0003 + 0.0002 * i, 0.01) for _ in range(99)] for i in range(5)]      # 100 sessions
    fdoc = _forward_doc(rets, rules)
    counted = {"n": 168, "distinct": 39, "effective": 20, "cut": 0.7}
    for challenger in (1, 4):
        ev = ld.evidence([], INC, rules[challenger], fdoc, counted)["limbs"]["deflated_sharpe"]
        mine = pm.PathBars(rets).dsr(99, challenger)
        assert mine is not None and round(mine, 4) == ev["value"]
        assert (pm.PathBars(rets).todays(99, challenger, 0) is not None) == ev["ok"]
    # at a shorter look the loop would see only the first 59 returns (60 sessions)
    short = _forward_doc([r[:59] for r in rets], rules)
    ev = ld.evidence([], INC, rules[4], short, counted)["limbs"]["deflated_sharpe"]
    assert round(pm.PathBars(rets).dsr(59, 4), 4) == ev["value"]


# ---- edge injection ---------------------------------------------------------------------------------------

def test_edge_goes_to_one_challenger_as_a_daily_excess():
    rets = [[0.001 * i + 0.0001 * j for j in range(30)] for i in range(4)]
    out = pm.inject_edge(rets, 2, 0.05)
    assert out is not rets and rets[2][0] == 0.002
    assert out[2] == pytest.approx([x + 0.05 / 252 for x in rets[2]], abs=1e-15)
    assert [out[i] for i in (0, 1, 3)] == [rets[i] for i in (0, 1, 3)]
    assert pm.inject_edge(rets, 2, 0.0) == rets


# ---- A2: the seeded run, the clamp ------------------------------------------------------------------------

def test_the_same_seed_writes_identical_bytes(tmp_path):
    a, b, c = tmp_path / "a.json", tmp_path / "b.json", tmp_path / "c.json"
    ra = _small(tmp_path, a)
    _small(tmp_path, b)
    _small(tmp_path, c, seed=8)
    assert a.read_bytes() == b.read_bytes() and a.stat().st_size > 200
    assert a.read_bytes() != c.read_bytes()
    doc = json.loads(a.read_text(encoding="utf-8"))
    assert doc["seed"] == 7 and doc == ra
    names = {x["bar"] for cell in doc["cells"] for x in cell["bars"]}
    assert names == {"today", "paired_m1", "paired_m39", "paired_m168", "scaled_m1", "scaled_m39", "scaled_m168"}
    for cell in doc["cells"]:
        assert cell["paths"] == 2 and cell["horizon"] == 65
        for x in cell["bars"]:
            assert 0 <= x["any_change"]["k"] <= 2 and x["any_change"]["n"] == 2
            lo, hi = x["any_change"]["wilson95"]
            assert 0 <= lo <= hi <= 1
    assert {c["edge_ann"] for c in doc["cells"]} == {0.0, 0.10}


def test_no_bar_after_the_cut_reaches_a_generator_and_the_sealed_file_is_refused(tmp_path, monkeypatch):
    inputs = _small_inputs(tmp_path, n_before=300, n_after=40)
    seen = []
    for name in ("grw", "block_shuffle"):
        real = getattr(pp, name)
        monkeypatch.setattr(pp, name, lambda params, n, rng, _r=real: (seen.append(params), _r(params, n, rng))[1])
    pm.run_measure(**inputs, seed=1, paths=1, paths_noedge=1, horizons=(62,), edges=(), recipes=("grw", "block_shuffle"),
                   out_path=tmp_path / "o.json")
    assert len(seen) == 2
    for p in seen:
        assert max(p["dates"]) <= CUT and len(p["rs"]) == len(p["dates"]) - 1 == 299
    sealed = tmp_path / "data" / "sealed" / "holdout.csv"
    sealed.parent.mkdir(parents=True)
    sealed.write_text(inputs["spy_path"].read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(DataError):
        pm.run_measure(**{**inputs, "spy_path": sealed}, seed=1, paths=1, paths_noedge=1, horizons=(62,), edges=(),
                       recipes=("grw",), out_path=tmp_path / "o2.json")
    assert not (tmp_path / "o2.json").exists()


def test_a_horizon_of_a_long_simulation_is_the_prefix_of_a_longer_one(tmp_path):
    """The script simulates once at the longest horizon and reads shorter ones off it: that needs the engine's
    returns to be causal. A pin of a property of the engine, not a new rule."""
    from engine.broker import load_costs
    from engine.governor import load_limits
    inputs = _small_inputs(tmp_path)
    params = pp.tuning_params(inputs["spy_path"], inputs["qqq_path"])
    limits, costs = load_limits(ROOT / "config" / "limits.yaml"), load_costs(ROOT / "config" / "costs.yaml")
    rules = pp.load_candidates(inputs["candidates_path"])
    long = pp.simulate_path("grw", params, 90, random.Random(3), rules, limits, costs)
    short = pp.simulate_path("grw", params, 70, random.Random(3), rules, limits, costs)
    assert [r[:69] for r in long] == short


def test_incumbent_not_in_the_candidates_is_refused(tmp_path):
    inputs = _small_inputs(tmp_path)
    inputs["incumbent_path"].write_text("symbol: SPY\nstrategy: tsmom\nmonths: 6\nset_on: 2026-12-04\nreason: \"x\"\n",
                                        encoding="utf-8")
    with pytest.raises(ValueError):
        pm.run_measure(**inputs, seed=1, paths=1, paths_noedge=1, horizons=(62,), edges=(), recipes=("grw",),
                       out_path=tmp_path / "o.json")
