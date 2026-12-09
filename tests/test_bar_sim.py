"""scripts/bar_sim.py: a seeded simulation of the evidence bar as coded (plan/25, chunk 25.4, acceptance A8).

The vectorised copy of `loop_decision.evidence` must give the same answer as the real function at every
(path, session) point of seeded synthetic cases. Made-up returns only: no file, no market data, no network,
nothing in the holdout. The bar is measured, not changed (D50).
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bar_sim as bs  # noqa: E402
import loop_decision as ld  # noqa: E402

# (name, incumbent Sharpe, candidate Sharpes, correlation). Sharpes are yearly and large (4 and 8): at N=168 the
# luck limb deflates by a spread of Sharpes that two near-equal rules do not have, so a pass inside the short
# horizon needs a high Sharpe. They are chosen so that EVERY (cell, N) pair shows real passes and real refusals.
AGREE_CELLS = [
    ("noedge_K1", 4.0, [4.0], 0.5),
    ("edge_K1", 4.0, [8.0], 0.5),
    ("noedge_K5", 4.0, [4.0] * 5, 0.9),
    ("edge_K5", 4.0, [4.0] * 4 + [8.0], 0.5),
]
HORIZON = 130          # curve points
PATHS = 8


def _case(cell, seed_extra=0):
    name, inc, cands, rho = cell
    rng = bs.rng_for(name, seed_extra)
    return bs.gen_equity(rng, PATHS, [inc] + cands, rho, HORIZON)


@pytest.mark.parametrize("cell", AGREE_CELLS, ids=[c[0] for c in AGREE_CELLS])
def test_copy_agrees_with_real_evidence_at_every_point(cell):
    """A8: every (path, candidate, session) point, N of K+1 and 168, 0 disagreements; same first pass. For each
    (cell, N) the real function must give both passes and refusals, so a copy that is wrong in one N alone shows."""
    eq = _case(cell)
    K = len(cell[2])
    for N in (K + 1, 168):
        seen = set()
        ok = bs.vec_pass(eq, [N])[N]                                  # (paths, K, points)
        first_copy = bs.first_pass(ok)
        for p in range(eq.shape[0]):
            real_first = None
            for j in range(1, K + 1):
                for t in range(1, HORIZON + 1):
                    real = bs.real_evidence(eq[p], t, j, N)["passed"]
                    assert bool(ok[p, j - 1, t]) == real, (cell[0], N, p, j, t)
                    seen.add(real)
                    if real and (real_first is None or t < real_first):
                        real_first = t
            assert first_copy[p] == (bs.NEVER if real_first is None else real_first), (cell[0], N, p)
        assert seen == {True, False}, (cell[0], N, "each cell and N must show both passes and refusals")


def test_copy_reads_the_bar_from_the_real_module():
    """The copy reads its thresholds from the real module, so it follows an edit to a number. The equality test above
    catches an edit to the logic; the A9 bounds test and the recorded-run test below catch an edit to the numbers."""
    assert bs.DSR_BAR is ld.DSR_BAR or bs.DSR_BAR == ld.DSR_BAR
    assert bs.MIN_SESSIONS == ld.MIN_CHALLENGER_SESSIONS and bs.MIN_DWELL == ld.MIN_DWELL


def test_generator_is_seeded_and_correlated():
    a = bs.gen_equity(bs.rng_for("x"), 4, [0.7, 0.7, 0.7], 0.5, 40)
    b = bs.gen_equity(bs.rng_for("x"), 4, [0.7, 0.7, 0.7], 0.5, 40)
    c = bs.gen_equity(bs.rng_for("y"), 4, [0.7, 0.7, 0.7], 0.5, 40)
    assert np.array_equal(a, b) and not np.array_equal(a, c)
    assert a.shape == (4, 3, 40) and np.all(a[:, :, 0] == bs.CAPITAL)
    assert np.allclose(a, np.round(a, 2))                             # cents, as forward_sim writes them
    big = bs.gen_equity(bs.rng_for("corr"), 400, [0.0, 0.0], 0.9, 200)
    r = big[:, :, 1:] / big[:, :, :-1] - 1
    assert 0.85 < np.corrcoef(r[:, 0, :].ravel(), r[:, 1, :].ravel())[0, 1] < 0.95


# SIM-C and SIM-E, through the real evidence(). These are pins: they pass on today's bar by design.

def _doc_returns(inc_r, ch_r, shadow_r=None):
    """A forward file of unrounded curves from daily returns, the incumbent first."""
    return bs.forward_doc_from_returns([inc_r, ch_r], shadow_r)


def _limb4(doc, n=2):
    ev = ld.evidence([], bs.INCUMBENT, bs.cand_rule(0), doc, {"n": n, "effective": n})
    return ev, ev["limbs"]["deflated_sharpe"]["value"]


def test_limb4_reads_the_incumbent_only_as_one_sharpe_in_the_spread():
    """SIM-C: scaling the incumbent's returns keeps its Sharpe, so limb 4 does not move; another Sharpe moves it.
    Limb 5 compares with the fixed shadow, so the challenger's return is not compared with the incumbent's."""
    rng = np.random.default_rng(7)
    T = 120
    z0, z1 = rng.standard_normal(T), rng.standard_normal(T)
    inc = 0.0004 + 0.01 * z0
    ch = 0.0012 + 0.01 * z1
    shadow = 0.0001 + 0.01 * rng.standard_normal(T)
    ev_a, v_a = _limb4(_doc_returns(inc, ch, shadow))
    inc_scaled = inc * 3.0                                           # same per-session Sharpe, other return
    ev_b, v_b = _limb4(_doc_returns(inc_scaled, ch, shadow))
    assert v_a is not None and v_a == v_b
    assert ev_a["limbs"]["beats_shadow"] == ev_b["limbs"]["beats_shadow"]
    assert ev_a["passed"] == ev_b["passed"]
    inc_other = 0.0030 + 0.01 * z0                                   # another Sharpe
    ev_c, v_c = _limb4(_doc_returns(inc_other, ch, shadow))
    assert v_c != v_a
    # no term compares the challenger's return with the incumbent's: an incumbent that earns far more or
    # far less, at the same Sharpe, leaves every limb's value alone
    for k in (0.2, 8.0):
        ev_k, _ = _limb4(_doc_returns(inc * k, ch, shadow))
        assert {n: v["value"] for n, v in ev_k["limbs"].items()} == {n: v["value"] for n, v in ev_a["limbs"].items()}


def test_near_clone_passes_on_a_seeded_path_and_an_identical_copy_never_does():
    """SIM-E: +1e-9 a day on the rule in force beats the shadow strictly, and with no spread of Sharpes the
    luck limb does not deflate. An identical copy fails the strict beat."""
    rng = np.random.default_rng(11)
    T = 250
    inc = 0.0009 + 0.0095 * rng.standard_normal(T)                   # a lucky path: yearly Sharpe above 1
    near = inc + 1e-9
    ev = ld.evidence([], bs.INCUMBENT, bs.cand_rule(0), _doc_returns(inc, near, inc), {"n": 2, "effective": 2})
    assert ev["passed"] is True, ev["limbs"]
    same = ld.evidence([], bs.INCUMBENT, bs.cand_rule(0), _doc_returns(inc, inc.copy(), inc),
                       {"n": 2, "effective": 2})
    assert same["limbs"]["beats_shadow"]["ok"] is False and same["passed"] is False


# --- SIM-F: limbs 2 and 3 flip on the same session (plan/25, chunk 25.5, acceptance A10) ----------------------------

def _limb_oks(change_date, n):
    """limbs 2 and 3 of the real evidence() with one change logged on `change_date` and `n` forward sessions."""
    rng = np.random.default_rng(3)
    doc = bs.forward_doc_from_returns([0.0004 + 0.01 * rng.standard_normal(n - 1),
                                       0.0006 + 0.01 * rng.standard_normal(n - 1)])
    ev = ld.evidence([{"date": change_date, "action": "changed"}], bs.INCUMBENT, bs.cand_rule(0), doc,
                     {"n": 2, "effective": 2})
    return ev["limbs"]["dwell"]["ok"], ev["limbs"]["change_budget"]["ok"]


def test_dwell_and_change_budget_flip_on_the_same_session():
    """SIM-F: both need the last change 20 or more sessions back, so one adds nothing. For every change on a
    session day or on the day after it (a weekend or a plain day), at 20 or more forward sessions, the two limbs
    agree; each first passes at the same session. (Under 20 sessions limb 3 reads from the first session, but
    limb 1 needs 60 then, so the cases cannot matter.)"""
    days = bs.sessions(100)
    flips = set()
    for i in range(0, 45, 3):
        for change in (days[i], (date.fromisoformat(days[i]) + timedelta(days=1)).isoformat()):
            first = {"dwell": None, "change_budget": None}
            for n in range(20, i + 30):
                if n <= i:
                    continue                                         # the change must lie inside the forward file
                d, c = _limb_oks(change, n)
                assert d == c, (change, n)
                for name, v in (("dwell", d), ("change_budget", c)):
                    if v and first[name] is None:
                        first[name] = n
            assert first["dwell"] == first["change_budget"] is not None, (change, first)
            flips.add(first["dwell"] - i)
    assert flips <= {21, 22}, flips                  # 20 whole sessions after the change's day


# --- the bar's false-change rate and power, held inside stated bounds (plan/25, chunk 25.5, A9; D51, D52) ---------------
# Reference rates: the recorded full run, 20,000 paths a cell, seed 20261208 (results/analysis-bar-sim-2026-12-09/
# ci_cells_full.json). The CI run is the first 1,500 of the same stream. A bound is the reference rate plus or minus
# the 99.9% binomial band at the CI path count, at most 4 points each side (bs.band): descriptive of today's bar,
# not a target. Rates are the share of paths on which the loop would have changed by 60, 250 and 500 sessions (any
# candidate passed, a look every session) and, "edge", the share on which the last candidate passed.
# Values are (by 60, by 250, by 500). "edge" of a null cell is the last of its identical candidates.
REF = {
    "null_K1_r05": {
        2: {"change": (0.0395, 0.2294, 0.3481), "edge": (0.0395, 0.2294, 0.3481)},
        168: {"change": (0.006, 0.1001, 0.1787), "edge": (0.006, 0.1001, 0.1787)},
    },
    "null_K5_r09": {
        6: {"change": (0.0712, 0.3389, 0.476), "edge": (0.0292, 0.1853, 0.2834)},
        168: {"change": (0.0299, 0.195, 0.3025), "edge": (0.0127, 0.1023, 0.1714)},
    },
    "edge_K1_r05": {
        2: {"change": (0.0498, 0.3116, 0.4744), "edge": (0.0498, 0.3116, 0.4744)},
        168: {"change": (0.0057, 0.1274, 0.2273), "edge": (0.0057, 0.1274, 0.2273)},
    },
    "edge_K5_r05": {
        6: {"change": (0.0428, 0.2887, 0.4472), "edge": (0.014, 0.1357, 0.252)},
        168: {"change": (0.0019, 0.0444, 0.0965), "edge": (0.0005, 0.0184, 0.0491)},
    },
    "worse_K1_r05": {
        2: {"change": (0.0345, 0.1951, 0.2791), "edge": (0.0345, 0.1951, 0.2791)},
        168: {"change": (0.0059, 0.0838, 0.1452), "edge": (0.0059, 0.0838, 0.1452)},
    },
}
RECORD = ROOT / "results" / "analysis-bar-sim-2026-12-09"


@pytest.fixture(scope="module")
def ci_rows():
    return [r for name, (i, c, rho) in bs.CI_CELLS.items() for r in bs.run_cell(name, i, c, rho, bs.CI_PATHS)]


@pytest.fixture(scope="module")
def bar090_rows():
    return [r for name, (i, c, rho) in bs.CI_CELLS.items() for r in bs.run_cell(name, i, c, rho, bs.CI_PATHS, bar=0.90)]


def _outside(row, kinds=("change", "edge"), looks=bs.LOOKS):
    """The (kind, look) pairs of `row` whose rate lies outside the stated bounds."""
    out = []
    for kind in kinds:
        for L, ref in zip(bs.LOOKS, REF[row["cell"]][row["N"]][kind]):
            if L in looks:
                b = bs.band(ref, bs.CI_PATHS)
                if not ref - b <= row[f"{kind}_by_{L}"]["rate"] <= ref + b:
                    out.append((kind, L))
    return out


def test_false_change_rate_and_power_are_inside_the_stated_bounds(ci_rows):
    """A9 (SIM-A, SIM-B): cell by cell, the bar as coded, at the CI seed. The no-edge cells give the false-change
    rate, the edge cell the power (the last candidate at Sharpe 1.0 against 0.7), the worse cell a worse rule."""
    assert {r["cell"] for r in ci_rows} == set(REF) and len(ci_rows) == 10
    for row in ci_rows:
        assert row["paths"] == bs.CI_PATHS and row["bar"] == ld.DSR_BAR
        assert _outside(row) == [], (row["cell"], row["N"], _outside(row))


def test_the_rate_rises_with_the_number_of_daily_looks(ci_rows):
    """A9 (SIM-D): 60, 250 and 500 sessions of daily looks. And the daily looks are the cause: one look on session
    250 passes under half as often as looking every session up to it."""
    for row in ci_rows:
        a, b, c = (row[f"change_by_{L}"]["rate"] for L in bs.LOOKS)
        assert a < b < c, (row["cell"], row["N"])
        if b >= 0.05:
            assert row["single_by_250"]["rate"] * 2 <= b, (row["cell"], row["N"])


def test_the_copy_with_the_bar_at_090_lands_outside_the_bounds(bar090_rows):
    """A9: the bounds are a real test of the bar. Set 0.95 to 0.90 and every cell leaves them at 250 and 500 sessions."""
    assert {r["bar"] for r in bar090_rows} == {0.90} and ld.DSR_BAR == 0.95
    for row in bar090_rows:
        assert set(_outside(row, looks=(250, 500))) == {(k, L) for k in ("change", "edge") for L in (250, 500)}, \
            (row["cell"], row["N"], _outside(row))


def test_the_reference_is_the_recorded_run():
    """The table above is the recorded full run, and the record is where engine.trials does not count it (D53)."""
    run = json.loads((RECORD / "run.json").read_text())
    assert run["seed"] == bs.SEED and run["bar"] == ld.DSR_BAR and run["run"] == "full" and run["ci_paths"] >= 20000
    rows = json.loads((RECORD / "ci_cells_full.json").read_text())
    assert len(rows) == 10
    for r in rows:
        for kind in ("change", "edge"):
            got = tuple(round(r[f"{kind}_by_{L}"]["rate"], 4) for L in bs.LOOKS)
            assert got == REF[r["cell"]][r["N"]][kind], (r["cell"], r["N"], kind)
    near = [r for r in json.loads((RECORD / "nearclone.json").read_text()) if r["kind"] == "lead_1e-9_cents"]
    assert len(near) == 4 and {r["beats_shadow_by_500"] for r in near} == {1.0}      # D?cents-rounding
    assert {(r["inc_sharpe"], round(r["change_by_500"], 3)) for r in near} == {(0.0, 0.170), (0.7, 0.446)}
    assert RECORD.is_dir() and not list((ROOT / "results").glob("analysis-bar-sim*.json"))


# --- through the real evidence() (A10): SIM-B and SIM-E -------------------------------------------------------------

def test_a_near_clone_and_a_worse_rule_pass_about_as_often_as_a_clone():
    """A10 (SIM-E, SIM-B), on 150 seeded paths asked on every 10th session from 60 to 250, through the real function
    (the copy gives the same answer on every path). A near-clone (+1e-9 a day) passes within the 99.9% band of the
    20,000-path reference; a worse challenger (yearly Sharpe 0.5 against 0.7) passes between half and all of a
    clone's rate, as often in kind as a clone (reference ratio 0.81)."""
    ref = json.loads((RECORD / "a10_reference.json").read_text())
    cells = bs.a10_cells(bs.A10_PATHS)
    got = {}
    for label, eq in cells.items():
        real = bs.strided_pass(eq, 2, real=True)
        assert np.array_equal(real, bs.strided_pass(eq, 2)), label
        assert np.array_equal(bs.strided_pass(eq, 168, real=True), bs.strided_pass(eq, 168)), (label, 168)
        got[label] = real
    for label in ("near_clone", "clone", "worse"):
        r = float(got[label].mean())
        b = bs.band(ref["rates"][label]["2"], bs.A10_PATHS, cap=1.0)
        assert abs(r - ref["rates"][label]["2"]) <= b, (label, r, ref["rates"][label]["2"], b)
    assert got["near_clone"].sum() >= 15                              # the near-clone does pass: not a vacuous bound
    assert 0.5 * got["clone"].sum() <= got["worse"].sum() <= got["clone"].sum()
