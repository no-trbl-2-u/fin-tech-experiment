"""The scorer of the spread past-data test (plan 44, chunk 44.10, A10): the charter verdict at 1x and 2x, the Deflated Sharpe,
and the limits table that gates nothing. Hand-built curves; made-up SPY bars."""
import math
import random
from datetime import date

import pytest

from engine.spreadtest import score
from synth import make_bars, weekdays

DAYS = weekdays(date(2023, 1, 3), 401)


def spy_bars():
    """SPY falls 10% over the first half then recovers a little, daily noise: a benchmark with a drawdown."""
    rng = random.Random(1)
    c, x = [], 100.0
    for i in range(len(DAYS)):
        x *= 1 + (-0.0006 if i < 200 else 0.0003) + rng.gauss(0, 0.008)
        c.append(x)
    return make_bars(DAYS, c, symbol="SPY")


def curve_from(returns, start=2000.0):
    out, e = [(DAYS[0], start)], start
    for d, r in zip(DAYS[1:], returns):
        e *= 1 + r
        out.append((d, e))
    return out


def good_returns(seed=2, mu=0.0015, sd=0.0006):
    rng = random.Random(seed)
    return [mu + rng.gauss(0, sd) for _ in range(len(DAYS) - 1)]


def run(version, curve, mult=1, trades=1):
    t = [{"underlying": "SPY", "kind": "credit", "open_date": "2023-04-03", "close_date": "2023-04-10", "reason": "target",
          "contracts": 1, "pnl_usd": 12.0}] * trades
    return {"version": version, "multiplier": mult, "curve": curve, "trades": t, "skips": {"no_decision": 3}, "halt_date": None,
            "rule": {"version": version}}


def test_a_strong_smooth_curve_passes_the_gate_at_both_costs():
    spy = spy_bars()
    runs = [run("C", curve_from(good_returns(2))), run("C", curve_from(good_returns(3)), 2),
            run("D", curve_from(good_returns(4))), run("D", curve_from(good_returns(5)), 2)]
    res = score.score_experiment(runs, spy, n_attempts=2)
    assert res["n_attempts"] == 2
    for v in "CD":
        r = res["versions"][v]
        assert r["gate"]["1x"]["pass"] and r["gate"]["2x"]["pass"], r["gate"]
        assert r["deflated_sharpe"] is not None and r["deflated_sharpe"] >= score.DSR_BAR
        assert r["passes"] and r["reasons"] == []
    assert res["experiment_pass"] is True


def test_a_limb_failing_at_2x_fails_the_version():
    spy = spy_bars()
    bad = curve_from([-0.001] * (len(DAYS) - 1))
    res = score.score_experiment([run("C", curve_from(good_returns(2))), run("C", bad, 2)], spy, n_attempts=2)
    r = res["versions"]["C"]
    assert r["gate"]["1x"]["pass"] and not r["gate"]["2x"]["pass"]
    assert not r["passes"] and "a limb failed at 2x" in r["reasons"]


def test_a_missing_2x_run_fails():
    res = score.score_experiment([run("C", curve_from(good_returns(2)))], spy_bars(), n_attempts=2)
    assert not res["versions"]["C"]["passes"] and "no 2x run" in res["versions"]["C"]["reasons"]


def test_a_deflated_sharpe_under_the_bar_fails_and_n_is_the_lists():
    spy = spy_bars()
    a, b = good_returns(2, 0.001, 0.0035), good_returns(4, 0.001, 0.0035)
    runs = [run("C", curve_from(a)), run("C", curve_from(a), 2), run("D", curve_from(b)), run("D", curve_from(b), 2)]
    r2 = score.score_experiment(runs, spy, n_attempts=2)["versions"]["C"]
    r200 = score.score_experiment(runs, spy, n_attempts=200)["versions"]["C"]
    assert r200["n_attempts"] == 200 and r2["n_attempts"] == 2
    assert r2["deflated_sharpe"] >= score.DSR_BAR and r2["passes"]
    assert r200["deflated_sharpe"] < r2["deflated_sharpe"]                      # more attempts, a higher bar
    assert r200["deflated_sharpe"] < score.DSR_BAR and not r200["passes"]
    assert any("Deflated Sharpe" in x for x in r200["reasons"])


def test_dsr_that_cannot_be_computed_is_a_fail():
    res = score.score_experiment([run("C", curve_from(good_returns(2))), run("C", curve_from(good_returns(2)), 2)], spy_bars(),
                                 n_attempts=2)            # one version: no spread of Sharpes
    r = res["versions"]["C"]
    assert r["deflated_sharpe"] is None and "Deflated Sharpe not computable" in r["reasons"] and not r["passes"]


def test_no_trades_fails():
    runs = [run("C", curve_from(good_returns(2)), trades=0), run("C", curve_from(good_returns(2)), 2, trades=0),
            run("D", curve_from(good_returns(4))), run("D", curve_from(good_returns(4)), 2)]
    r = score.score_experiment(runs, spy_bars(), n_attempts=2)["versions"]["C"]
    assert "no trades" in r["reasons"] and not r["passes"]


def test_a_model_priced_label_cannot_pass():
    runs = [run(v, curve_from(good_returns(s)), m) for v, s in (("C", 2), ("D", 4)) for m in (1, 2)]
    res = score.score_experiment(runs, spy_bars(), n_attempts=2, label="model-priced, not evidence")
    assert not res["experiment_pass"]
    assert all(any("cannot pass" in x for x in r["reasons"]) for r in res["versions"].values())
    assert res["label"] == "model-priced, not evidence"


def test_a_run_given_twice_or_with_a_short_or_unordered_curve_is_refused():
    c = curve_from(good_returns(2))
    with pytest.raises(score.ScoreError, match="twice"):
        score.score_experiment([run("C", c), run("C", c)], spy_bars(), 2)
    with pytest.raises(score.ScoreError, match="at least two"):
        score.score_run(run("C", c[:2]), spy_bars())
    with pytest.raises(score.ScoreError, match="ascending"):
        score.score_run(run("C", [c[0], c[2], c[1], c[3]]), spy_bars())
    with pytest.raises(score.ScoreError, match="SPY"):
        score.score_run(run("C", [(date(1999, 1, 4 + i), 2000.0 + i) for i in range(5)]), spy_bars())


def test_a_wiped_out_curve_is_scored_as_a_fail_not_a_crash():
    c = [(d, 2000.0 if i == 0 else 0.0) for i, d in enumerate(DAYS[:30])]
    s = score.score_run(run("C", c), spy_bars())
    assert s["verdict"] is None or s["verdict"]["gate_pass"] is False


def test_figures_count_trades_by_reason_and_underlying():
    r = run("C", curve_from(good_returns(2)), trades=3)
    r["trades"][0] = dict(r["trades"][0], reason="stop", pnl_usd=-5.0, underlying="QQQ")
    f = score.score_run(r, spy_bars())["figures"]
    assert f["trades"] == 3 and f["by_exit_reason"] == {"stop": 1, "target": 2}
    assert f["per_underlying"]["QQQ"] == {"trades": 1, "net_pnl_usd": -5.0}
    assert math.isclose(f["net_pnl_usd"], 19.0) and f["win_rate"] == pytest.approx(2 / 3) and f["skips"] == {"no_decision": 3}


def test_the_limits_table_is_marked_hypothetical_and_has_no_verdict():
    spy = spy_bars()
    row = score.limits_row(run("C", curve_from(good_returns(2))), spy, {"spread_max_loss_pct": 10})
    assert row["hypothetical"] is True and row["limits"] == {"spread_max_loss_pct": 10}
    assert "verdict" not in row and "gate_pass" not in row and row["trades"] == 1
    tab = score.limits_table([row])
    assert tab["gates"] is False and "hypothetical" in tab["label"] and tab["rows"] == [row]
