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


# --- A14: every figure beside the gate, on a hand-made run ------------------------------------------------------

D0 = date(2024, 1, 5)                                   # a Friday: the baseline
S1, S2, S3 = date(2024, 1, 8), date(2024, 1, 9), date(2024, 1, 10)
FLATSPY = [Spy(D0, 100.0), Spy(S1, 101.0), Spy(S2, 100.0), Spy(S3, 102.0)]


def hand(costs=ZERO, risk=0.5, mult=1, **extra):
    t = [
        {"date": S1, "symbol": "AAA", "shares": 100, "equity": 2000.0,
         "trade": sim.Trade(time(10, 0), 10.0, 9.5, 11.0, time(10, 30), 11.0, "target")},
        {"date": S2, "symbol": "BBB", "shares": 100, "equity": 2100.0,
         "trade": sim.Trade(time(10, 0), 10.0, 9.5, 11.0, time(11, 0), 9.5, "stop")},
        {"date": S2, "symbol": "CCC", "shares": 100, "equity": 2100.0,
         "trade": sim.Trade(time(10, 30), 10.0, 9.5, 11.0, time(11, 30), 10.5, "flat")},
    ]
    r = {"version": "h", "rule": {"range_minutes": 5, "target_r": 1}, "settings": sim.run_settings(2000, risk, mult),
         "costs": costs, "baseline": D0, "session_closes": {S1: time(16, 0), S2: time(16, 0), S3: time(16, 0)},
         "trades": t, "skips": {"no_open_bar": 4, "zero_shares": 2, "governor_refused": 1, "halt": 0},
         "max_position_pct": 25}
    r.update(extra)
    return r


def fig(**kw):
    return score.score_run(hand(**kw), FLATSPY, rf=kw.get("rf"))["figures"]


def test_a14_trades_by_outcome_and_win_rate():
    f = fig()
    assert f["trades"] == 3
    assert f["outcomes"] == {"target": 1, "stop": 1, "gap_stop": 0, "flat": 1, "flat_missing_bar": 0}
    assert f["win_rate"] == pytest.approx(2 / 3)


def test_a14_average_r_and_its_90_percent_interval():
    f = fig()
    assert f["avg_r"] == pytest.approx((2 - 1 + 1) / 3)
    lo, hi = f["avg_r_interval_90"]
    assert -1 <= lo <= f["avg_r"] <= hi <= 2
    assert f == fig()                                    # seeded: the same twice


def test_a14_exposure_is_session_minutes_with_any_position_open():
    # 30 min on day 1, 10:00 to 11:30 (the two overlap) on day 2, none on day 3, of 3 x 390
    assert fig()["exposure"] == pytest.approx((30 + 90) / (3 * 390))


def test_a14_exposure_uses_the_early_close_length():
    r = hand(session_closes={S1: time(13, 0), S2: time(13, 0), S3: time(13, 0)})
    assert score.score_run(r, FLATSPY)["figures"]["exposure"] == pytest.approx(120 / (3 * 210))


def test_a14_turnover_is_dollars_traded_over_average_equity_per_year():
    traded = 100 * (10 + 11) + 100 * (10 + 9.5) + 100 * (10 + 10.5)
    assert fig()["turnover_per_year"] == pytest.approx(traded / 2100.0 / (5 / 365.25))


def test_a14_cost_share_is_costs_over_gross_profit_and_loss():
    f = fig()
    assert f["cost_share"] == 0.0
    c = sim.CostSet(Decimal(10), Decimal(5), Decimal(0), 1)
    f = fig(costs=c)
    cost = 100 * (10 * 0.0015 + 11 * 0.0015) + 100 * (10 * 0.0015 + 9.5 * 0.0015) + 100 * (10 * 0.0015 + 10.5 * 0.0015)
    assert f["cost_usd"] == pytest.approx(cost)
    assert f["cost_share"] == pytest.approx(cost / (100 + 50 + 50))


def test_a14_fills_pay_the_costs_in_the_curve():
    c = sim.CostSet(Decimal(10), Decimal(5), Decimal(1), 1)
    r = score.score_run(hand(costs=c), FLATSPY)
    zero = score.score_run(hand(), FLATSPY)
    assert zero["strategy"]["end_equity"] - r["strategy"]["end_equity"] == pytest.approx(
        r["figures"]["cost_usd"])
    assert r["figures"]["cost_usd"] > 3 * 2                      # the commissions are in


def test_a14_year_table_has_return_spy_drawdown_trades():
    (row,) = fig()["years"]
    assert row["year"] == 2024 and row["trades"] == 3
    assert row["return"] == pytest.approx(2100 / 2000 - 1) and row["spy_return"] == pytest.approx(0.02)
    assert row["max_drawdown"] == 0.0


def test_a14_year_table_splits_at_the_new_year():
    days = [date(2024, 12, 30), date(2024, 12, 31), date(2025, 1, 2)]
    bars = [Spy(date(2024, 12, 27), 100.0), Spy(days[0], 100.0), Spy(days[1], 110.0), Spy(days[2], 99.0)]
    r = hand(baseline=date(2024, 12, 27), session_closes={d: time(16, 0) for d in days})
    for rec, d in zip(r["trades"], (days[0], days[1], days[2])):
        rec["date"] = d
    rows = score.score_run(r, bars)["figures"]["years"]
    assert [x["year"] for x in rows] == [2024, 2025]
    assert rows[0]["trades"] == 2 and rows[1]["trades"] == 1
    assert rows[0]["spy_return"] == pytest.approx(0.10) and rows[1]["spy_return"] == pytest.approx(99 / 110 - 1)
    assert rows[0]["return"] == pytest.approx(2050 / 2000 - 1) and rows[1]["return"] == pytest.approx(2100 / 2050 - 1)


def test_a14_intraday_drawdown_from_the_marks_else_not_known():
    marks = [(S1, 2000.0), (S1, 2100.0), (S1, 1890.0), (S2, 2000.0)]
    assert fig(marks=marks)["intraday_max_drawdown"] == pytest.approx(0.1)
    assert fig()["intraday_max_drawdown"] is None


def test_a14_after_tax_return_at_24_percent_on_net_realised_gain():
    assert fig()["after_tax_return"] == pytest.approx((2100 - 0.24 * 100) / 2000 - 1)


def test_a14_tbill_variant_credits_cash_beside_the_gate():
    rf = {D0: 0.001, S1: 0.001, S2: 0.001, S3: 0.001}
    r = score.score_run(hand(), FLATSPY, rf=rf)
    assert r["strategy"]["end_equity"] == 2100.0                 # the gated curve earns nothing on cash
    eq = 2000.0
    for pnl in (100, 0, 0):
        eq = eq * 1.001 + pnl
    assert r["tbill"]["metrics"]["end_equity"] == pytest.approx(eq)
    assert set(r["tbill"]["verdict"]) >= {"gate_pass"}


def test_a14_skip_counts_listed_by_the_entry_are_carried():
    sk = fig()["skips"]
    assert sk["no_open_bar"] == 4 and sk["zero_shares"] == 2 and sk["governor_refused"] == 1 and sk["halt"] == 0
    assert set(sk) >= {"no_open_bar", "range_bar_missing", "stop_too_tight", "entry_at_or_below_stop",
                       "zero_shares", "governor_refused", "daily_stop", "halt"}
    assert sk["daily_stop"] is None                              # not counted: shown as not known, never as 0


def test_a14_share_of_trades_sized_by_the_position_cap():
    r = hand()
    for rec in r["trades"]:
        rec["shares"] = 50
    assert score.score_run(r, FLATSPY)["figures"]["cap_sized_share"] == 0.0     # risk sets 20 shares, cap 50
    r["trades"][0]["trade"] = r["trades"][0]["trade"]._replace(stop=9.9)         # risk would set 100, cap 50
    assert score.score_run(r, FLATSPY)["figures"]["cap_sized_share"] == pytest.approx(1 / 3)
    r["settings"] = sim.run_settings(2000, 0.25, 1)                             # 0.25%: risk sets 50 on the 9.9 stop
    assert score.score_run(r, FLATSPY)["figures"]["cap_sized_share"] == pytest.approx(1 / 3)


def test_a14_a_run_with_no_trades_reports_none_not_zero_division():
    f = score.score_run(run("v", DAYS, [None] * len(DAYS)), SPY_DOWN)["figures"]
    assert f["trades"] == 0 and f["win_rate"] is None and f["avg_r"] is None and f["avg_r_interval_90"] is None
    assert f["cost_share"] is None and f["turnover_per_year"] is None and f["exposure"] == 0.0


def test_report_is_plain_json_and_written_only_under_results_intraday(tmp_path):
    res = score.score_experiment(six(), SPY_DOWN, n_attempts=6, rf={BASE: 0.0001})
    out = tmp_path / "results" / "intraday" / "score.json"
    score.write_report(out, res)
    back = json.loads(out.read_text())
    assert back["experiment_pass"] is True and back["versions"]["v0"]["runs"]["0.5%/1x"]["figures"]["trades"] == len(DAYS)
    with pytest.raises(score.ScoreError):
        score.write_report(tmp_path / "log" / "score.json", res)
    with pytest.raises(score.ScoreError):
        score.write_report(tmp_path / "results" / "score.json", res)
