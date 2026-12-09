"""scripts/bar_sim.py: a seeded simulation of the evidence bar as coded (plan/25, chunk 25.4, acceptance A8).

The vectorised copy of `loop_decision.evidence` must give the same answer as the real function at every
(path, session) point of seeded synthetic cases. Made-up returns only: no file, no market data, no network,
nothing in the holdout. The bar is measured, not changed (D50).
"""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bar_sim as bs  # noqa: E402
import loop_decision as ld  # noqa: E402

# (name, incumbent Sharpe, candidate Sharpes, correlation). Sharpes are yearly. The edge cells are large
# enough that passes and refusals both occur inside the short horizon, so the test is not vacuous.
AGREE_CELLS = [
    ("noedge_K1", 0.7, [0.7], 0.5),
    ("edge_K1", 0.7, [4.0], 0.5),
    ("noedge_K5", 0.7, [0.7] * 5, 0.9),
    ("edge_K5", 0.7, [0.7] * 4 + [4.0], 0.5),
]
HORIZON = 130          # curve points
PATHS = 3


def _case(cell, seed_extra=0):
    name, inc, cands, rho = cell
    rng = bs.rng_for(name, seed_extra)
    return bs.gen_equity(rng, PATHS, [inc] + cands, rho, HORIZON)


@pytest.mark.parametrize("cell", AGREE_CELLS, ids=[c[0] for c in AGREE_CELLS])
def test_copy_agrees_with_real_evidence_at_every_point(cell):
    """A8: every (path, candidate, session) point, N of K+1 and 168, 0 disagreements; same first pass."""
    eq = _case(cell)
    K = len(cell[2])
    seen = set()
    for N in (K + 1, 168):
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
    if cell[0].startswith("edge"):
        assert seen == {True, False}, "an edge cell must show both passes and refusals"


def test_copy_reads_the_bar_from_the_real_module():
    """The copy's thresholds are the real module's: an edit of the bar breaks the equality test above."""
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
