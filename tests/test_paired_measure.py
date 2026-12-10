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
OFF30_4 = dict(ar_phi=0.0, acf_paths=0, boot_paths=0)   # chunk 30.4's readings, off in the older tests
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
                recipes=("grw",), out_path=out, size_walks=0, leads=(), worse=0, **OFF30_4)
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
    assert names == set(pm.bar_names((1, 2, 39, 168)))                  # K = 2 here; 21.3's columns are among them
    assert {"today", "paired_m1", "paired_m39", "paired_m168", "scaled_m1", "scaled_m39", "scaled_m168"} <= names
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
                   out_path=tmp_path / "o.json", size_walks=0, **OFF30_4)
    assert len(seen) == 2
    for p in seen:
        assert max(p["dates"]) <= CUT and len(p["rs"]) == len(p["dates"]) - 1 == 299
    sealed = tmp_path / "data" / "sealed" / "holdout.csv"
    sealed.parent.mkdir(parents=True)
    sealed.write_text(inputs["spy_path"].read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(DataError):
        pm.run_measure(**{**inputs, "spy_path": sealed}, seed=1, paths=1, paths_noedge=1, horizons=(62,), edges=(),
                       recipes=("grw",), out_path=tmp_path / "o2.json", size_walks=0, **OFF30_4)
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
                       out_path=tmp_path / "o.json", size_walks=0, **OFF30_4)


# =========================================================================================================
# plan/30, chunk 30.2: the corrected columns, the size check and the default-picking rule (A3, A4).
# =========================================================================================================
from engine import paired_bounds  # noqa: E402
from engine.paired import t_to_z  # noqa: E402

SEED30 = 20261209


def test_pick_default_a_statistic_at_0_08_is_not_picked_even_beside_a_bar_at_0_20():
    cells = [("grw", 60), ("grw", 126), ("block_shuffle", 60), ("block_shuffle", 126)]
    bad = {c: 0.08 for c in cells}
    todays = {c: 0.20 for c in cells}
    # the old rule ("twice today's bar") would keep 0.08 against 0.20; the absolute check does not
    assert pm.pick_default({"memmel": bad, "scaled_difference": bad}, todays=todays, cells=cells) is None
    ok = {c: 0.07 for c in cells}
    assert pm.pick_default({"memmel": ok, "scaled_difference": bad}, todays=todays, cells=cells) == "memmel"


def test_pick_default_order_edges_and_missing_cells():
    cells = [("grw", 60), ("block_shuffle", 60)]
    good = {c: 0.05 for c in cells}
    bad = {c: 0.05 for c in cells} | {("block_shuffle", 60): 0.0751}
    edge = {c: 0.075 for c in cells}                                   # at most 0.075: the limit itself passes
    assert pm.MAX_NOEDGE_RATE == 0.075
    assert pm.pick_default({"memmel": edge, "scaled_difference": good}, cells=cells) == "memmel"
    assert pm.pick_default({"memmel": bad, "scaled_difference": good}, cells=cells) == "scaled_difference"
    assert pm.pick_default({"memmel": bad, "scaled_difference": bad}, cells=cells) is None
    assert pm.pick_default({"memmel": good, "scaled_difference": good}, cells=cells) == "memmel"
    assert pm.pick_default({"memmel": {("grw", 60): 0.01}, "scaled_difference": good}, cells=cells) == "scaled_difference"
    assert pm.pick_default({}, cells=cells) is None
    assert pm.pick_default({"memmel": {}, "scaled_difference": {}}) is None
    nan = {c: None for c in cells}
    assert pm.pick_default({"memmel": nan}, cells=cells) is None


def test_no_edge_cells_run_4000_paths():
    assert pm.PATHS_NOEDGE == 4000 and pm.PATHS == 1000


def test_parse_bar_names():
    assert pm.parse_bar("today") == ("today", None, False, 0.0)
    assert pm.parse_bar("paired_m7") == ("paired", 7, False, 0.0)
    assert pm.parse_bar("paired_m168_corr_d0.2") == ("paired", 168, True, 0.2)
    assert pm.parse_bar("scaled_m39_corr") == ("scaled", 39, True, 0.0)
    assert pm.bar_names((1, 7), ds=(0.0, 0.2)) == [
        "today",
        "paired_m1", "paired_m1_d0.2", "paired_m1_corr", "paired_m1_corr_d0.2", "scaled_m1", "scaled_m1_corr",
        "paired_m7", "paired_m7_d0.2", "paired_m7_corr", "paired_m7_corr_d0.2", "scaled_m7", "scaled_m7_corr"]


def test_look_bounds_are_the_spending_bounds_of_the_sessions_60_to_h():
    b = pm.look_bounds(7, 70)
    looks = list(range(59, 70))                                          # session k reads k - 1 returns
    assert sorted(b) == looks
    assert [b[n] for n in looks] == paired_bounds.spending_bounds(0.05 / 7, looks)
    assert pm.look_bounds(1, 60) == {59: pytest.approx(1.6448536269514722, abs=1e-9)}


def test_corrected_pass_follows_the_look_boundary_and_scaled_goes_through_t_to_z():
    inc = _series(3, n=120)
    rng = random.Random(9)
    ch = [x + 0.0012 + rng.gauss(0, 0.004) for x in inc]
    bars = pm.PathBars([inc, ch])
    n = 119
    pt = paired_test(ch[:n], inc[:n], m=1)
    assert bars.paired(n, 1, 0, 1, bound=pt["statistic"] - 1e-9) == pytest.approx(pt["statistic"])
    assert bars.paired(n, 1, 0, 1, bound=pt["statistic"] + 1e-9) is None
    assert bars.paired(n, 1, 0, 10 ** 9, bound=pt["statistic"] - 1e-9) is not None      # m does not set the bar
    pt2 = paired_test(ch[:n], inc[:n], m=1, min_lead_ann=0.2)
    assert bars.paired(n, 1, 0, 1, d=0.2, bound=pt2["statistic"] - 1e-9) == pytest.approx(pt2["statistic"])
    assert bars.paired(n, 1, 0, 1, d=0.2, bound=pt2["statistic"] + 1e-9) is None
    sd = pm.scaled_difference(ch[:n], inc[:n], m=1)
    z = t_to_z(sd["statistic"], n - 1)
    assert z == pytest.approx(-pm.overfit.ND.inv_cdf(sd["p_value"]), abs=1e-6)             # the same one-sided tail
    assert bars.scaled(n, 1, 0, 1, bound=z - 1e-9) == pytest.approx(sd["statistic"])
    assert bars.scaled(n, 1, 0, 1, bound=z + 1e-9) is None
    # uncorrected: the decision is "z at or above z_{1 - 0.05/m}", the same as p below 0.05/m
    for m in (1, 7, 39, 168):
        zm = -pm.overfit.ND.inv_cdf(0.05 / m)
        assert (bars.scaled(n, 1, 0, m) is not None) == (z >= zm - 1e-12 and sd["p_value"] < 0.05 / m)


def _reference_uncorrected(rets, inc, horizon, m, kind):
    """21.3's verdict, written out: the uncorrected test at m, on the first n returns, through run_peeks."""
    def bar(n, i, incumbent):
        if kind == "paired":
            r = paired_test(rets[i][:n], rets[incumbent][:n], m=1)
        else:
            r = pm.scaled_difference(rets[i][:n], rets[incumbent][:n], m=1)
        return r["statistic"] if r is not None and r["p_value"] < 0.05 / m else None
    return pm.run_peeks(len(rets), inc, horizon, bar)


def test_a_small_cell_has_every_reading_and_the_uncorrected_columns_equal_21_3s(tmp_path):
    out = tmp_path / "o.json"
    doc = _small(tmp_path, out, seed=SEED30, horizons=(65, 80), paths=3, paths_noedge=3, edges=(0.10,),
                 ms=(1, 39, 168), size_walks=400)
    K = 2                                                                  # three rules: two challengers
    assert doc["K"] == K and doc["ms"] == [1, 2, 39, 168] and doc["ds"] == [0.0, 0.2]
    want = set(pm.bar_names((1, 2, 39, 168), ds=(0.0, 0.2)))
    assert "paired_m2_corr" in want and "scaled_m2_corr" in want and "paired_m2_corr_d0.2" in want
    for cell in doc["cells"]:
        assert {x["bar"] for x in cell["bars"]} == want
    assert {(c["horizon"], c["edge_ann"]) for c in doc["cells"]} == {(65, 0.0), (65, 0.10), (80, 0.0), (80, 0.10)}
    # the uncorrected columns equal 21.3's: replay the same paths and the same change loop
    from engine.broker import load_costs
    from engine.governor import load_limits
    inputs = _small_inputs(tmp_path)
    params = pp.tuning_params(inputs["spy_path"], inputs["qqq_path"])
    limits, costs = load_limits(ROOT / "config" / "limits.yaml"), load_costs(ROOT / "config" / "costs.yaml")
    rules = pp.load_candidates(inputs["candidates_path"])
    inc = pm.incumbent_index(rules, inputs["incumbent_path"])
    paths = [pp.simulate_path("grw", params, 80, random.Random(f"{SEED30}/grw/{p}"), rules, limits, costs)
             for p in range(3)]
    for h in (65, 80):
        cell = next(c for c in doc["cells"] if c["horizon"] == h and c["edge_ann"] == 0.0)
        rates = {x["bar"]: x["any_change"]["k"] for x in cell["bars"]}
        for kind in ("paired", "scaled"):
            for m in (1, 2, 39, 168):
                k = sum(bool(_reference_uncorrected(r, inc, h, m, kind)) for r in paths)
                assert rates[f"{kind}_m{m}"] == k, (kind, m, h)
    # the file is the returned document
    assert json.loads(out.read_text(encoding="utf-8")) == doc


def test_a_corrected_column_is_never_looser_than_the_uncorrected_one_on_the_same_paths(tmp_path):
    doc = _small(tmp_path, tmp_path / "o.json", seed=SEED30, horizons=(65,), paths=6, paths_noedge=6, edges=(),
                 ms=(1,), size_walks=0)
    cell = doc["cells"][0]
    k = {x["bar"]: x["any_change"]["k"] for x in cell["bars"]}
    assert k["paired_m1_corr"] <= k["paired_m1"] and k["scaled_m1_corr"] <= k["scaled_m1"]
    assert k["paired_m1_corr_d0.2"] <= k["paired_m1_corr"] and k["paired_m1_d0.2"] <= k["paired_m1"]


def test_boundary_size_check_is_in_the_output_and_within_four_standard_errors(tmp_path):
    doc = _small(tmp_path, tmp_path / "o.json", seed=SEED30, horizons=(60, 90), paths=1, paths_noedge=1, edges=(),
                 ms=(1, 39), size_walks=20000)
    rows = doc["size_check"]
    assert {(r["horizon"], r["m"]) for r in rows} == {(h, m) for h in (60, 90) for m in (1, 2, 39)}
    for r in rows:
        p = 0.05 / r["m"]
        assert r["walks"] == 20000 and r["alpha"] == pytest.approx(p)
        assert r["tolerance"] == pytest.approx(4 * math.sqrt(p * (1 - p) / 20000))
        assert r["share"] == pytest.approx(r["crossed"] / 20000)
        assert r["within"] is (abs(r["share"] - p) <= r["tolerance"])
        assert r["within"], r
        assert isinstance(r["seed"], int)
    again = pm.boundary_size(60, (1, 2, 39), walks=20000, seed=SEED30)
    assert again == [r for r in rows if r["horizon"] == 60]                  # a pure function of its seed
    assert doc["size_walks"] == 20000


def test_the_default_is_picked_from_the_corrected_k_columns_and_written_out(tmp_path):
    doc = _small(tmp_path, tmp_path / "o.json", seed=SEED30, horizons=(65,), paths=1, paths_noedge=4, edges=(),
                 ms=(1,), size_walks=0)
    d = doc["default"]
    assert d["read_at_m"] == doc["K"] == 2 and d["limit"] == 0.075 and d["d"] == 0.0
    assert set(d["rates"]) == {"memmel", "scaled_difference"}
    cell = doc["cells"][0]
    k = {x["bar"]: x["any_change"]["rate"] for x in cell["bars"]}
    assert d["rates"]["memmel"] == {"grw/65": k["paired_m2_corr"]}
    assert d["rates"]["scaled_difference"] == {"grw/65": k["scaled_m2_corr"]}
    want = pm.pick_default({n: {("grw", 65): r["grw/65"]} for n, r in d["rates"].items()}, cells=[("grw", 65)])
    assert d["picked"] == want
    assert doc["size_check"] == []


# =========================================================================================================
# plan/30, chunk 30.3: the lead sweep, H = 504, the smallest lead with 80% power and the worse-rule ratio (A5).
# =========================================================================================================

def test_one_look_floor_gives_bds_two_figures():
    assert pm.one_look_floor(504, 0.5, 1, 0.0) == pytest.approx(1.765, abs=0.001)
    assert pm.one_look_floor(504, 0.5, 168, 0.0) == pytest.approx(3.054, abs=0.001)


def test_one_look_floor_solves_its_own_equation_and_moves_the_right_way():
    n, rho, m, b = 252, 0.9, 7, 0.05
    f = pm.one_look_floor(n, rho, m, b) / math.sqrt(252)
    a = b + f
    v = 2 * (1 - rho) + 0.5 * (a * a + b * b - 2 * a * b * rho * rho)
    nd = pm.overfit.ND
    assert f == pytest.approx((-nd.inv_cdf(0.05 / m) + nd.inv_cdf(0.8)) * math.sqrt(v / (n - 1)), rel=1e-9)
    assert pm.one_look_floor(n, 0.9, 1, 0) < pm.one_look_floor(n, 0.5, 1, 0) < pm.one_look_floor(n, 0.0, 1, 0)
    assert pm.one_look_floor(500, 0.5, 1, 0) < pm.one_look_floor(250, 0.5, 1, 0)
    assert pm.one_look_floor(250, 0.5, 1, 0) < pm.one_look_floor(250, 0.5, 168, 0)
    assert pm.one_look_floor(2, 0.5, 1, 0) is None or pm.one_look_floor(2, 0.5, 1, 0) > 0


def test_smallest_lead_interpolates_between_the_bracketing_sweep_points():
    pts = [(0.25, 0.1), (0.5, 0.5), (0.75, 0.7), (1.0, 0.9), (1.5, 1.0)]
    assert pm.smallest_lead(pts) == pytest.approx(0.75 + 0.25 * (0.8 - 0.7) / (0.9 - 0.7))
    assert pm.smallest_lead([(0.25, 0.8), (0.5, 0.9)]) == "at most 0.25"
    assert pm.smallest_lead([(0.25, 0.95)]) == "at most 0.25"
    assert pm.smallest_lead([(0.25, 0.1), (3.0, 0.79)]) == "none up to 3.0"
    assert pm.smallest_lead([(0.25, 0.1), (0.5, 0.8)]) == pytest.approx(0.5)
    assert pm.smallest_lead([(0.25, 0.1), (0.5, 0.9), (1.0, 0.2), (2.0, 1.0)]) == pytest.approx(0.25 + 0.25 * 0.7 / 0.8)
    assert pm.smallest_lead([]) == "none up to 3.0"


def test_the_sweep_and_the_worse_rule_are_the_specs_numbers():
    assert pm.LEAD_SWEEP == (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0)
    assert pm.HORIZONS == (60, 126, 252, 504)
    assert pm.WORSE_LEAD == 0.2


def test_inject_lead_adds_lead_times_the_challengers_daily_sd_over_sqrt_252():
    rng = random.Random(4)
    rets = [[rng.gauss(0.0004, 0.01) for _ in range(200)] for _ in range(3)]
    out = pm.inject_lead(rets, 1, 1.5)
    sd1 = pm.overfit.sd(rets[1])
    assert out[1] == pytest.approx([x + 1.5 * sd1 / math.sqrt(252) for x in rets[1]], abs=1e-15)
    assert out[0] is rets[0] and out[2] is rets[2]
    worse = pm.inject_lead(rets, 1, -0.2)
    assert pm.overfit.mean(worse[1]) < pm.overfit.mean(rets[1])
    assert pm.inject_lead(rets, 1, 0.0) == rets


def _sweep_small(tmp_path, out=None, **kw):
    args = dict(horizons=(90,), edges=(0.10,), leads=(0.25, 3.0), worse=0.2, paths=24, paths_noedge=24, seed=SEED30)
    args.update(kw)
    return _small(tmp_path, out or tmp_path / "s.json", **args)


def test_small_cell_has_the_sweep_the_worse_rule_the_clone_and_smallest_lead_80(tmp_path):
    out = tmp_path / "s.json"
    doc = _sweep_small(tmp_path, out, ms=(1,))
    kinds = {c["kind"] for c in doc["cells"]}
    assert kinds == {"noedge", "edge", "lead", "worse", "clone"}
    leads = sorted(c["sharpe_lead"] for c in doc["cells"] if c["kind"] == "lead")
    assert leads == [0.25, 3.0]
    assert [c["sharpe_lead"] for c in doc["cells"] if c["kind"] == "worse"] == [-0.2]
    assert doc["leads"] == [0.25, 3.0] and doc["worse_lead"] == 0.2
    names = set(pm.bar_names(doc["ms"]))
    rows = doc["sweep"]
    assert {r["bar"] for r in rows} == names
    for r in rows:
        assert r["horizon"] == 90 and r["recipe"] == "grw"
        assert [p[0] for p in r["powers"]] == [0.25, 3.0]
        assert "smallest_lead_80" in r and "smallest_lead_80_text" in r
        if r["bar"] == "today":
            assert r["one_look_floor"] is None
        else:
            assert r["one_look_floor"]["floor_ann"] > 0 and 0 < r["one_look_floor"]["n"] <= 90
            assert r["m"] in doc["ms"] and r["correction"] in ("corrected", "uncorrected")
    ws = doc["worse_rule"]
    assert {(w["bar"]) for w in ws} == names
    for w in ws:
        assert w["ratio"] is None if not w["clone_rate"] else w["ratio"] == pytest.approx(w["worse_rate"] / w["clone_rate"])
    assert "edge_reach" in doc and isinstance(doc["edge_reach_note"], str)
    assert json.loads(out.read_text(encoding="utf-8")) == doc


def test_power_at_lead_3_is_above_power_at_lead_0_25_and_at_no_edge(tmp_path):
    doc = _sweep_small(tmp_path, ms=(1,))
    def power(kind, lead=None, bar="paired_m1"):
        c = next(c for c in doc["cells"] if c["kind"] == kind and c.get("sharpe_lead") == lead)
        x = next(b for b in c["bars"] if b["bar"] == bar)
        return (x.get("power") or x["chosen_adopted"])["rate"]
    hi, lo, none = power("lead", 3.0), power("lead", 0.25), power("noedge")
    assert hi > lo and hi > none, (hi, lo, none)


def test_a_horizon_of_504_runs_and_is_reported(tmp_path):
    doc = _small(tmp_path, tmp_path / "o.json", seed=SEED30, horizons=(504,), paths=2, paths_noedge=2, edges=(),
                 leads=(3.0,), worse=0, ms=(1,), size_walks=500)
    assert {c["horizon"] for c in doc["cells"]} == {504}
    assert {r["horizon"] for r in doc["size_check"]} == {504}
    lk = pm.look_bounds(1, 504)
    assert len(lk) == 445 and min(lk) == 59 and max(lk) == 503


def test_edges_below_the_smallest_lead_are_named(tmp_path):
    doc = _sweep_small(tmp_path, ms=(1,), leads=(0.25, 3.0), edges=(0.02, 0.10))
    for e in doc["edge_reach"]:
        assert set(e) >= {"recipe", "horizon", "bar", "edge_ann", "edge_sharpe", "smallest_lead_80", "below"}
        assert e["below"] in (True, False, None) and e["edge_sharpe"] > 0
    assert any(e["below"] for e in doc["edge_reach"])           # 2% a year is a small Sharpe: below a lead of 0.25 to 3
    assert "2% a year" in doc["edge_reach_note"] and "10% a year" in doc["edge_reach_note"]


# =========================================================================================================
# plan/30, chunk 30.4: autocorrelation of the data and of the rule differences, the AR(1) cell and the
# bootstrap check (A6). Seed 20261209 throughout; small counts so each test runs well under 2 s.
# =========================================================================================================

def _ar1(n, phi, seed=SEED30):
    return pm.ar1_series(n, phi, random.Random(seed))


def test_reader_never_sees_a_row_after_the_cut_and_the_sealed_file_is_refused(tmp_path, monkeypatch):
    inputs = _small_inputs(tmp_path, n_before=300, n_after=40)
    seen = []
    real = pm.acf
    monkeypatch.setattr(pm, "acf", lambda x, lags=pm.LAGS: (seen.append(len(x)), real(x, lags))[1])
    got = pm.return_autocorrelations(inputs["spy_path"], inputs["qqq_path"])
    assert seen == [299, 299]                                   # 300 bars before the cut, 299 returns, none after
    assert got["last_date"] <= CUT.isoformat() and got["n"] == 299
    for f in (inputs["spy_path"], inputs["qqq_path"]):         # the same numbers as from files cut by hand
        rows = f.read_text(encoding="utf-8").splitlines()
        f.write_text("\n".join(r for r in rows if r.startswith("date") or r[:10] <= CUT.isoformat()) + "\n", encoding="utf-8")
    assert pm.return_autocorrelations(inputs["spy_path"], inputs["qqq_path"]) == got
    sealed = tmp_path / "data" / "sealed" / "holdout.csv"
    sealed.parent.mkdir(parents=True)
    sealed.write_text(inputs["spy_path"].read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(DataError):
        pm.return_autocorrelations(sealed, inputs["qqq_path"])


def test_the_reader_gives_lags_1_to_21_and_the_band():
    r = pm.acf(_ar1(500, 0.0), pm.LAGS)
    assert len(r) == 21 and all(abs(v) < 1 for v in r)
    rho = pm.acf([1.0, -1.0] * 50, 3)                           # alternating: lag 1 near -1, lag 2 near +1
    assert rho[0] < -0.95 and rho[1] > 0.95
    assert pm.band(400) == pytest.approx(1.96 / 20)


def test_an_ar1_series_of_phi_0_1_has_a_lag_1_estimate_near_0_1():
    x = _ar1(20_000, 0.1)
    assert abs(pm.acf(x, 1)[0] - 0.1) < 0.03
    assert abs(pm.acf(_ar1(20_000, 0.0), 1)[0]) < 0.03


def test_block_length_is_within_1_and_n_over_3_and_longer_under_dependence():
    n = 600
    iid, dep = _ar1(n, 0.0), _ar1(n, 0.5)
    b0, b5 = pm.block_length(iid), pm.block_length(dep)
    assert 1 <= b0 <= n / 3 and 1 <= b5 <= n / 3
    assert isinstance(b0, int) and isinstance(b5, int)
    assert b5 > b0, (b0, b5)
    assert pm.block_length([0.01] * 50) == 1                    # no spread: the shortest block
    assert pm.block_length([0.01, -0.02, 0.03]) == 1             # too few points for a lag window
    for m in (59, 60, 100):                                     # the cap n/3 binds on a very persistent series
        walk = [sum(_ar1(m, 0.0)[:i + 1]) for i in range(m)]
        assert 1 <= pm.block_length(walk) <= m / 3


def test_politis_white_constants_on_a_known_autocovariance():
    # Politis and White (2004) p. 56 to 59: G = sum lam(k/M) |k| R(k), g(0) = sum lam(k/M) R(k), D_CB = 4/3 g(0)^2,
    # b = (2 G^2 / D_CB)^(1/3) n^(1/3); flat-top lam = 1 up to 1/2, 2 (1 - |t|) from 1/2 to 1.
    assert [pm.flat_top(t) for t in (0, 0.25, 0.5, 0.75, 1.0, 1.5)] == [1.0, 1.0, 1.0, 0.5, 0.0, 0.0]
    phi, M, n = 0.5, 4, 1000
    R = [phi ** k / (1 - phi ** 2) for k in range(M + 1)]
    lam = [pm.flat_top(k / M) for k in range(M + 1)]
    G = 2 * sum(lam[k] * k * R[k] for k in range(1, M + 1))
    g0 = R[0] + 2 * sum(lam[k] * R[k] for k in range(1, M + 1))
    want = (2 * G * G / (4 / 3 * g0 * g0)) ** (1 / 3) * n ** (1 / 3)
    assert pm.cb_length_from_autocov(R, M, n) == pytest.approx(want, rel=1e-12)
    assert pm.cb_length_from_autocov([1.0, 0.0, 0.0], 2, 100) == pytest.approx(0.0, abs=1e-12)   # no dependence: G = 0


def test_a_bootstrap_with_one_seed_gives_one_answer():
    rng = random.Random(SEED30)
    c = [rng.gauss(0.0005, 0.01) for _ in range(80)]
    i = [rng.gauss(0.0004, 0.01) for _ in range(80)]
    a = pm.bootstrap_z(c, i, np_rng(1), resamples=60)
    b = pm.bootstrap_z(c, i, np_rng(1), resamples=60)
    d = pm.bootstrap_z(c, i, np_rng(2), resamples=60)
    assert a == b and a != d
    z, blk = a
    assert math.isfinite(z) and 1 <= blk <= 80 / 3
    assert pm.bootstrap_z([0.01] * 80, i, np_rng(1), resamples=60) is None      # no spread: cannot judge


def np_rng(k):
    import numpy as np
    return np.random.default_rng(k)


def test_the_ar1_cell_is_asset_returns_with_phi_0_1_and_the_windows_scale(tmp_path):
    spy, qqq = _files_for_ar(tmp_path)
    params = pp.tuning_params(spy, qqq)
    a, b = pm.grw_ar1(params, 20_000, random.Random(SEED30), 0.1)
    assert abs(pm.acf(a, 1)[0] - 0.1) < 0.03 and abs(pm.acf(b, 1)[0] - 0.1) < 0.03
    g, _ = pp.grw(params, 20_000, random.Random(SEED30))
    assert abs(pm.overfit.sd(a) / pm.overfit.sd(g) - 1) < 0.05                # same marginal volatility as the plain walk
    assert pm.grw_ar1(params, 5, random.Random(1), 0.0)[0] == pp.grw(params, 5, random.Random(1))[0]


def _files_for_ar(tmp_path):
    from test_paired_paths import _files
    return _files(tmp_path, n_before=400, n_after=0)[:2]


def _extra(tmp_path, out, **kw):
    args = dict(horizons=(65,), paths=2, paths_noedge=3, edges=(), recipes=("grw", "block_shuffle"), seed=SEED30,
                ar_phi=0.1, acf_paths=3, boot_paths=2, boot_resamples=40)
    args.update(kw)
    return _small(tmp_path, out, **args)


def test_the_run_reports_autocorrelations_the_ar_cell_and_the_bootstrap_check(tmp_path):
    out = tmp_path / "o.json"
    doc = _extra(tmp_path, out)
    ac = doc["autocorrelation"]
    assert ac["lags"] == 21 and len(ac["tuning"]["spy"]) == len(ac["tuning"]["qqq"]) == 21
    assert ac["tuning"]["band"] == pytest.approx(1.96 / math.sqrt(ac["tuning"]["n"])) and ac["tuning"]["last_date"] <= CUT.isoformat()
    diffs = {d["recipe"]: d for d in ac["differences"]}
    assert set(diffs) == {"block_shuffle", pm.AR_RECIPE}
    for d in diffs.values():
        assert d["paths"] == 3 and d["series"] == 3 * 2 and d["n_returns"] == 64      # 2 challengers a path
        for k in ("median", "min", "max"):
            assert len(d[k]) == 21
        assert all(lo <= md <= hi for lo, md, hi in zip(d["min"], d["median"], d["max"]))
    # the AR cell: a no-edge cell of its own recipe, with every bar, and outside the default's absolute check
    ar = [c for c in doc["cells"] if c["recipe"] == pm.AR_RECIPE]
    assert len(ar) == 1 and ar[0]["kind"] == "noedge" and ar[0]["paths"] == 3
    assert doc["ar_phi"] == 0.1
    assert all(pm.AR_RECIPE not in k for r in doc["default"]["rates"].values() for k in r)
    # the bootstrap check
    bc = doc["bootstrap_check"]
    assert bc["m"] == doc["K"] == 2 and bc["d"] == 0.0 and bc["paths"] == 2 and bc["resamples"] == 40
    cells = {(c["recipe"], c["horizon"]): c for c in bc["cells"]}
    assert set(cells) == {(r, 65) for r in ("grw", "block_shuffle", pm.AR_RECIPE)}
    for c in cells.values():
        assert c["looks"] == [60, 65] and c["paths"] == 2
        assert [x["bar"] for x in c["bars"]] == ["bootstrap", "bootstrap_corr", "paired_m2_looks", "paired_m2_looks_corr"]
        for x in c["bars"]:
            assert x["any_change"]["n"] == 2 and 0 <= x["any_change"]["k"] <= 2
        bl = c["block_length"]
        assert 1 <= bl["min"] <= bl["median"] <= bl["max"] <= 64 / 3
    assert json.loads(out.read_text(encoding="utf-8")) == doc


def test_two_runs_with_one_seed_write_the_same_bytes_with_the_new_readings(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    _extra(tmp_path, a)
    _extra(tmp_path, b)
    assert a.read_bytes() == b.read_bytes()


def test_bootstrap_looks_are_every_20_sessions_from_60_and_the_horizon():
    assert pm.boot_looks(60) == [60] and pm.boot_looks(65) == [60, 65]
    assert pm.boot_looks(126) == [60, 80, 100, 120, 126] and pm.boot_looks(120) == [60, 80, 100, 120]
    assert pm.boot_looks(504)[-3:] == [480, 500, 504] and len(pm.boot_looks(504)) == 24
