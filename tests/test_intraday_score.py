"""Spec 29, chunk 29.8 (A13, A14, D122): the scorer reads the gate against SPY at 1x and 2x at 0.5% risk, with
the Deflated Sharpe at the intraday N, and reports every figure beside it. All numbers are made up."""
import json
import os
import random
from collections import namedtuple
from datetime import date, time, timedelta
from decimal import Decimal

import pytest

from engine import trials
from engine.intraday import score, sim

Spy = namedtuple("Spy", "date close")
ZERO = sim.CostSet(Decimal(0), Decimal(0), Decimal(0), 1)
BASE = date(2024, 1, 1)


def sessions(n, start=BASE):
    out, d = [], start
    while len(out) < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            out.append(d)
    return out


def spy(base, days, step):
    """SPY closing at 100 on the baseline and moving by `step` (a fraction) a day."""
    return [Spy(d, 100 * (1 + step) ** i) for i, d in enumerate([base] + days)]


def trade(day, pnl_per_share, shares=50, entry=10.0, stop=9.5, outcome="flat", t0=time(10, 0), t1=time(15, 55),
          equity=2000.0, symbol="AAA"):
    t = sim.Trade(t0, entry, stop, entry + 2 * (entry - stop), t1, round(entry + pnl_per_share, 4), outcome)
    return {"date": day, "symbol": symbol, "shares": shares, "trade": t, "equity": equity}


def run(version, days, daily_pnl, risk=0.5, mult=1, costs=ZERO, skips=None, base=BASE, closes=None, **extra):
    """One trade a day of 50 shares; its P&L per share is `daily_pnl[i]` (None: no trade that day)."""
    trades = [trade(d, p) for d, p in zip(days, daily_pnl) if p is not None]
    r = {"version": version, "rule": {"range_minutes": 15, "target_r": 2, "cost_multiplier": mult},
         "settings": sim.run_settings(2000, risk, mult), "costs": costs, "baseline": base,
         "session_closes": closes or {d: time(16, 0) for d in days}, "trades": trades,
         "skips": skips or {}, "max_position_pct": 25}
    r.update(extra)
    return r


def noisy(n, mu, seed):
    rng = random.Random(seed)
    return [round(rng.gauss(mu, 0.04), 4) for _ in range(n)]


DAYS = sessions(120)
SPY_DOWN = spy(BASE, DAYS, -0.002)           # SPY falls 21%: the three limbs are easy to pass
SPY_UP = [Spy(d, 100 * 1.004 ** i * (0.9 if i % 10 == 5 else 1.0)) for i, d in enumerate([BASE] + DAYS)]


def six(mu=0.03, runs_mu=None):
    """Six versions' 1x and 2x runs at 0.5%, a strong one among them."""
    out = []
    for i in range(6):
        pnl = noisy(len(DAYS), (runs_mu or [mu, 0.01, 0.0, 0.02, -0.01, 0.005])[i], 10 + i)
        out.append(run(f"v{i}", DAYS, pnl))
        out.append(run(f"v{i}", DAYS, [p - 0.01 for p in pnl], mult=2))
    return out


# --- fails first (the chunk line) -----------------------------------------------------------------------------

def test_three_limbs_pass_but_deflated_sharpe_under_bar_reads_fail():
    res = score.score_experiment(six(), SPY_DOWN, n_attempts=6)
    v0 = res["versions"]["v0"]
    assert v0["gate"]["1x"]["pass"] and v0["gate"]["2x"]["pass"]     # all three limbs, both costs
    assert v0["deflated_sharpe"] >= 0.95 and v0["passes"]            # N = 6: passes
    res = score.score_experiment(six(), SPY_DOWN, n_attempts=1000)   # the same series, a bigger count
    v0 = res["versions"]["v0"]
    assert v0["gate"]["1x"]["pass"] and v0["gate"]["2x"]["pass"]
    assert v0["deflated_sharpe"] < 0.95
    assert v0["passes"] is False
    assert any("Deflated Sharpe" in r for r in v0["reasons"])


def test_a_version_with_no_trades_reads_fail_even_though_a_flat_curve_clears_the_limbs():
    runs = six()
    runs += [run("flat", DAYS, [None] * len(DAYS)), run("flat", DAYS, [None] * len(DAYS), mult=2)]
    res = score.score_experiment(runs, SPY_DOWN, n_attempts=6)
    v = res["versions"]["flat"]
    assert v["gate"]["1x"]["pass"] is True          # a flat curve beats a falling SPY on the three limbs
    assert v["passes"] is False and "no trades" in v["reasons"]


def test_experiment_passes_when_one_version_passes_and_picks_no_best():
    res = score.score_experiment(six(), SPY_DOWN, n_attempts=6)
    assert res["experiment_pass"] is True
    assert "best" not in json.dumps(score.report(res)).lower()
    assert res["n_attempts"] == 6


def test_experiment_fails_when_none_passes():
    res = score.score_experiment(six(), SPY_UP, n_attempts=6)    # SPY +61%: no version beats it
    assert res["experiment_pass"] is False
    assert not any(v["passes"] for v in res["versions"].values())


# --- A13 --------------------------------------------------------------------------------------------------------

def test_gate_is_read_by_grid_verdict_on_identical_dates():
    r = score.score_run(run("v", DAYS, noisy(len(DAYS), 0.03, 1)), SPY_DOWN)
    assert set(r["verdict"]) >= {"return_ok", "drawdown_ok", "cvar_ok", "gate_pass", "label"}
    assert r["strategy"]["start"] == BASE.isoformat() == r["benchmark"]["start"]
    assert r["strategy"]["end"] == DAYS[-1].isoformat() == r["benchmark"]["end"]
    assert r["strategy"]["start_equity"] == r["benchmark"]["start_equity"] == 2000.0


def test_each_limb_can_fail_alone():
    up = score.score_run(run("v", DAYS, noisy(len(DAYS), 0.03, 1)), SPY_UP)["verdict"]
    assert up["return_ok"] is False
    flat = score.score_run(run("v", DAYS, [None] * len(DAYS)), SPY_UP)["verdict"]
    assert flat["return_ok"] is False and flat["drawdown_ok"] and flat["cvar_ok"] is True


def test_fails_at_2x_when_1x_passes():
    runs = six()
    # v0 at 2x loses 0.5 a share a day: the return limb fails at 2x only
    runs = [r for r in runs if not (r["version"] == "v0" and r["settings"].cost_multiplier == 2)]
    runs.append(run("v0", DAYS, [-0.2] * len(DAYS), mult=2))
    res = score.score_experiment(runs, SPY_DOWN, n_attempts=6)
    v0 = res["versions"]["v0"]
    assert v0["gate"]["1x"]["pass"] and not v0["gate"]["2x"]["pass"]
    assert v0["passes"] is False


def test_missing_2x_run_is_a_fail():
    runs = [r for r in six() if not (r["version"] == "v0" and r["settings"].cost_multiplier == 2)]
    v0 = score.score_experiment(runs, SPY_DOWN, n_attempts=6)["versions"]["v0"]
    assert v0["passes"] is False and "no 2x run at 0.5%" in v0["reasons"]


def test_deflated_sharpe_not_computable_is_a_fail():
    one = [run("solo", DAYS, noisy(len(DAYS), 0.03, 1)), run("solo", DAYS, noisy(len(DAYS), 0.03, 1), mult=2)]
    v = score.score_experiment(one, SPY_DOWN, n_attempts=6)["versions"]["solo"]   # one trial: no spread of Sharpes
    assert v["deflated_sharpe"] is None and v["passes"] is False
    assert "Deflated Sharpe not computable" in v["reasons"]


def test_equity_that_goes_non_positive_is_a_fail_not_a_crash():
    r = score.score_run(run("v", DAYS, [-9.0] * len(DAYS)), SPY_DOWN)
    assert r["verdict"] is None
    runs = six() + [run("bust", DAYS, [-9.0] * len(DAYS)), run("bust", DAYS, [-9.0] * len(DAYS), mult=2)]
    assert score.score_experiment(runs, SPY_DOWN, n_attempts=6)["versions"]["bust"]["passes"] is False


def test_dsr_uses_one_x_half_percent_returns_and_the_given_n(tmp_path):
    runs = six()
    res = score.score_experiment(runs, SPY_DOWN, n_attempts=6)
    from engine import overfit
    mine = score.score_run(runs[0], SPY_DOWN)["daily_returns"]
    trials_ = [score.score_run(r, SPY_DOWN)["daily_returns"] for r in runs if r["settings"].cost_multiplier == 1]
    assert res["versions"]["v0"]["deflated_sharpe"] == pytest.approx(overfit.dsr_of(mine, trials_, 6))


def test_n_is_counted_from_the_intraday_attempt_list(tmp_path):
    path = tmp_path / "results" / "intraday" / "attempts.jsonl"
    from engine.intraday import attempts
    scored = [score.score_run(r, SPY_DOWN) for r in six() if r["settings"].cost_multiplier == 1]
    attempts.append_run(path, scored, recorded="2026-12-10")
    res = score.score_experiment(six(), SPY_DOWN, attempts_path=path)
    assert res["n_attempts"] == 6
    with pytest.raises(score.ScoreError):
        score.score_experiment(six(), SPY_DOWN, n_attempts=6, attempts_path=path)
    with pytest.raises(score.ScoreError):
        score.score_experiment(six(), SPY_DOWN)


def test_quarter_percent_runs_are_scored_beside_and_never_gate():
    runs = six() + [run("v0", DAYS, [-0.2] * len(DAYS), risk=0.25)]
    res = score.score_experiment(runs, SPY_DOWN, n_attempts=6)
    v0 = res["versions"]["v0"]
    assert v0["passes"] is True                                   # the failing 0.25% run changes nothing
    assert v0["beside_gate"] == ["0.25%/1x"]
    q = v0["runs"]["0.25%/1x"]
    assert q["verdict"]["gate_pass"] is False and q["attempt"] is False
    assert not set(q) & set(trials.FIELDS)                        # no attempt-line field on a 0.25% run
    assert v0["runs"]["0.5%/1x"]["attempt"] is True


def test_a_quarter_percent_run_alone_cannot_pass_a_version():
    runs = [r for r in six() if r["version"] != "v0"] + [run("v0", DAYS, noisy(len(DAYS), 0.03, 1), risk=0.25)]
    v0 = score.score_experiment(runs, SPY_DOWN, n_attempts=6)["versions"]["v0"]
    assert v0["passes"] is False


def test_attempt_result_feeds_an_attempt_line():
    from engine.intraday import attempts
    r = score.score_run(run("v0", DAYS, noisy(len(DAYS), 0.03, 1)), SPY_DOWN)
    d = attempts.line(r, recorded="2026-12-10")
    assert d["key"] == "v0" and d["window"] == {"start": DAYS[0].isoformat(), "end": DAYS[-1].isoformat()}


def test_trade_on_baseline_or_off_session_is_refused():
    bad = run("v", DAYS, [0.1] * len(DAYS))
    bad["trades"].append(trade(BASE, 0.1))
    with pytest.raises(score.ScoreError):
        score.score_run(bad, SPY_DOWN)


def test_cash_earns_nothing_in_the_gated_run_and_tbill_variant_is_beside():
    r = run("v", DAYS, [None] * len(DAYS))
    rf = {d: 0.0002 for d in [BASE] + DAYS}
    out = score.score_run(r, SPY_DOWN, rf=rf)
    assert out["strategy"]["total_return"] == 0.0                 # D122
    assert out["tbill"]["metrics"]["total_return"] == pytest.approx(1.0002 ** len(DAYS) - 1)
    assert score.score_run(r, SPY_DOWN)["tbill"] is None
