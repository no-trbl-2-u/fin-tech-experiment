"""Spec 36, chunk 36.6 (A8, D?cdt-yardstick): the scorer builds each version's curve and SPY's on the SPY file's dates with the
same money, reads the charter gate at 1x and 2x with engine.grid.verdict, corrects the Sharpe for the attempt count, and shows
BTC held and the BTC-and-ETH-only run beside without letting them gate. All numbers are made up."""
import json
import random
from collections import namedtuple
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from engine import overfit
from engine.intraday import attempts, crypto_intake, crypto_score, crypto_sim, sim

Spy = namedtuple("Spy", "date close")
ZERO = crypto_sim.CryptoCosts(Decimal(0), Decimal(0), Decimal(0), 1)
BASE = date(2024, 1, 1)                                       # a Monday


def weekdays(n, start=BASE):
    out, d = [], start
    while len(out) < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            out.append(d)
    return out


def spy(base, days, step):
    return [Spy(d, 100 * (1 + step) ** i) for i, d in enumerate([base] + days)]


def trade(day, pnl_per_unit, qty=50, entry=10.0, stop=9.5, outcome="flat", symbol="SOL/USD"):
    t = sim.Trade(time(10, 5), entry, stop, entry + 2 * (entry - stop), time(23, 55), round(entry + pnl_per_unit, 4), outcome)
    return {"date": day, "symbol": symbol, "shares": Decimal(qty), "trade": t, "equity": 2000.0}


def run(version, days, pnl, risk=0.5, mult=1, costs=ZERO, scope="all", trade_days=None, base=BASE, **extra):
    """One trade a day of 50 units; its P&L per unit is `pnl[i]` (None: no trade). `trade_days` places them elsewhere."""
    where = trade_days or days
    trades = [trade(d, p, symbol="BTC/USD" if scope == "btc_eth" else "SOL/USD") for d, p in zip(where, pnl) if p is not None]
    costs = costs._replace(multiplier=mult)
    r = {"version": version, "scope": scope,
         "rule": crypto_score.rule(60, 2, mult), "settings": crypto_sim.run_settings(2000, risk, mult), "costs": costs,
         "baseline": base, "dates": list(days), "trades": trades, "skips": {}, "max_position_pct": 25}
    r.update(extra)
    return r


def noisy(n, mu, seed):
    rng = random.Random(seed)
    return [round(rng.gauss(mu, 0.04), 4) for _ in range(n)]


DAYS = weekdays(120)
SPY_DOWN = spy(BASE, DAYS, -0.002)
SPY_UP = [Spy(d, 100 * 1.004 ** i * (0.9 if i % 10 == 5 else 1.0)) for i, d in enumerate([BASE] + DAYS)]


def six(mu=None):
    out = []
    for i in range(6):
        pnl = noisy(len(DAYS), (mu or [0.03, 0.01, 0.0, 0.02, -0.01, 0.005])[i], 10 + i)
        out.append(run(f"v{i}", DAYS, pnl))
        out.append(run(f"v{i}", DAYS, [p - 0.01 for p in pnl], mult=2))
    return out


# ---- fails first (the chunk line) ----

def test_three_limbs_pass_but_deflated_sharpe_under_bar_reads_fail():
    res = crypto_score.score_experiment(six(), SPY_DOWN, n_attempts=6)
    v0 = res["versions"]["v0"]
    assert v0["gate"]["1x"]["pass"] and v0["gate"]["2x"]["pass"]
    assert v0["deflated_sharpe"] >= 0.95 and v0["passes"]
    res = crypto_score.score_experiment(six(), SPY_DOWN, n_attempts=1000)
    v0 = res["versions"]["v0"]
    assert v0["gate"]["1x"]["pass"] and v0["gate"]["2x"]["pass"]
    assert v0["deflated_sharpe"] < 0.95 and v0["passes"] is False
    assert any("Deflated Sharpe" in r for r in v0["reasons"])


def test_a_version_with_no_trades_reads_fail_though_a_flat_curve_clears_the_limbs():
    runs = six() + [run("flat", DAYS, [None] * len(DAYS)), run("flat", DAYS, [None] * len(DAYS), mult=2)]
    v = crypto_score.score_experiment(runs, SPY_DOWN, n_attempts=6)["versions"]["flat"]
    assert v["gate"]["1x"]["pass"] is True
    assert v["passes"] is False and "no trades" in v["reasons"]


def test_a_weekends_loss_lands_in_the_next_spy_dates_return():
    sat, mon = date(2024, 1, 6), date(2024, 1, 8)
    days = weekdays(10)
    fri = date(2024, 1, 5)
    pnl = [None] * 10
    r = run("w", days, [-0.4, 0.2], trade_days=[sat, fri])           # a Saturday loss of $20 and a Friday gain of $10
    r["trades"].sort(key=lambda x: x["date"])
    curve = dict(crypto_score._curve(r))
    assert curve[fri] == 2010.0                                       # Friday's own gain only
    assert curve[mon] == 1990.0                                       # Saturday's -$20 is in Monday's return
    assert curve[date(2024, 1, 4)] == 2000.0
    assert (curve[mon] / curve[fri] - 1) == pytest.approx(-20 / 2010)
    assert len(pnl) == 10


def test_the_curve_starts_with_the_pots_money_on_the_baseline_and_spys_matches():
    r = run("a", DAYS, noisy(len(DAYS), 0.02, 1))
    res = crypto_score.score_run(r, SPY_DOWN)
    curve = crypto_score._curve(r)
    assert curve[0] == (BASE, 2000.0) and len(curve) == len(DAYS) + 1
    assert res["strategy"] is not None and res["benchmark"] is not None
    assert res["verdict"]["label"]


# ---- the gate ----

def test_experiment_passes_when_one_version_passes_and_picks_no_best():
    res = crypto_score.score_experiment(six(), SPY_DOWN, n_attempts=6)
    assert res["experiment_pass"] is True and res["n_attempts"] == 6
    assert "best" not in json.dumps(crypto_score.report(res)).lower()


def test_experiment_fails_when_none_passes():
    res = crypto_score.score_experiment(six(), SPY_UP, n_attempts=6)
    assert res["experiment_pass"] is False and not any(v["passes"] for v in res["versions"].values())


def test_fails_at_2x_when_1x_passes():
    runs = six()
    pnl = noisy(len(DAYS), 0.03, 10)
    runs[1] = run("v0", DAYS, [p - 0.5 for p in pnl], mult=2)
    v0 = crypto_score.score_experiment(runs, SPY_DOWN, n_attempts=6)["versions"]["v0"]
    assert v0["gate"]["1x"]["pass"] is True and v0["gate"]["2x"]["pass"] is False
    assert v0["passes"] is False and "a limb failed at 2x" in v0["reasons"]


def test_a_missing_2x_run_is_a_fail():
    runs = [r for r in six() if not (r["version"] == "v0" and r["settings"].cost_multiplier == 2)]
    v0 = crypto_score.score_experiment(runs, SPY_DOWN, n_attempts=6)["versions"]["v0"]
    assert v0["passes"] is False and "no 2x run at 0.5%" in v0["reasons"]


def test_deflated_sharpe_not_computable_is_a_fail():
    runs = [run("v0", DAYS, noisy(len(DAYS), 0.03, 1)), run("v0", DAYS, noisy(len(DAYS), 0.03, 1), mult=2)]
    v = crypto_score.score_experiment(runs, SPY_DOWN, n_attempts=6)["versions"]["v0"]      # one trial: no spread of Sharpes
    assert v["deflated_sharpe"] is None and v["passes"] is False and "Deflated Sharpe not computable" in v["reasons"]


def test_equity_that_goes_non_positive_is_a_fail_not_a_crash():
    runs = [run("v0", DAYS, [-5.0] * len(DAYS)), run("v0", DAYS, [-5.0] * len(DAYS), mult=2)]
    v = crypto_score.score_experiment(runs, SPY_DOWN, n_attempts=6)["versions"]["v0"]
    assert v["passes"] is False


def test_dsr_uses_one_x_half_percent_all_coin_returns_and_the_given_n():
    runs = six()
    res = crypto_score.score_experiment(runs, SPY_DOWN, n_attempts=12)
    mine = res["versions"]["v2"]["runs"]["0.5%/1x"]["daily_returns"]
    trials = [res["versions"][f"v{i}"]["runs"]["0.5%/1x"]["daily_returns"] for i in range(6)]
    assert res["versions"]["v2"]["deflated_sharpe"] == pytest.approx(overfit.dsr_of(mine, trials, 12))
    assert res["n_attempts"] == 12


def test_n_counts_the_whole_intraday_list_including_the_stock_test(tmp_path):
    path = tmp_path / "results" / "intraday" / "attempts.jsonl"
    res = crypto_score.score_experiment(six(), SPY_DOWN, n_attempts=6)
    first = crypto_score.attempt_results(res)
    assert len(first) == 6
    attempts.append_run(path, first, run="I-0001", recorded="2026-12-08")        # stand-ins for the stock test's six
    attempts.append_run(path, first, run="I-0002", recorded="2026-12-11")
    assert attempts.count(path) == 12
    res12 = crypto_score.score_experiment(six(), SPY_DOWN, attempts_path=path)
    assert res12["n_attempts"] == 12 and res12["versions"]["v0"]["n_attempts"] == 12
    with pytest.raises(crypto_score.ScoreError):
        crypto_score.score_experiment(six(), SPY_DOWN)
    with pytest.raises(crypto_score.ScoreError):
        crypto_score.score_experiment(six(), SPY_DOWN, n_attempts=12, attempts_path=path)


# ---- beside the gate ----

def test_the_4x_run_is_scored_beside_and_never_gates():
    runs = six()
    runs.append(run("v0", DAYS, [p - 0.2 for p in noisy(len(DAYS), 0.03, 10)], mult=4))
    v0 = crypto_score.score_experiment(runs, SPY_DOWN, n_attempts=6)["versions"]["v0"]
    assert v0["passes"] is True and "0.5%/4x" in v0["runs"] and "0.5%/4x" in v0["beside_gate"]
    assert v0["runs"]["0.5%/4x"]["attempt"] is False
    assert v0["runs"]["0.5%/4x"]["verdict"]["gate_pass"] is False


def test_a_btc_and_eth_only_run_is_beside_never_gates_and_is_not_an_attempt():
    runs = six()
    runs.append(run("v0", DAYS, [-0.2] * len(DAYS), scope="btc_eth"))                       # a terrible beside run
    runs.append(run("v1", DAYS, noisy(len(DAYS), 0.2, 3), scope="btc_eth"))                 # a great one for a failing version
    runs.append(run("v1", DAYS, noisy(len(DAYS), 0.2, 3), scope="btc_eth", mult=2))
    res = crypto_score.score_experiment(runs, SPY_DOWN, n_attempts=6)
    v0, v1 = res["versions"]["v0"], res["versions"]["v1"]
    assert v0["passes"] is True and v0["btc_eth_only"]["0.5%/1x"]["attempt"] is False
    assert v0["btc_eth_only"]["0.5%/1x"]["verdict"]["gate_pass"] is False
    assert v1["passes"] is False and "0.5%/1x" in v1["btc_eth_only"]
    assert "btc_eth/0.5%/1x" in v0["beside_gate"]
    assert len(crypto_score.attempt_results(res)) == 6 and all(r["scope"] == "all" for r in crypto_score.attempt_results(res))


def test_the_same_run_given_twice_or_on_other_dates_is_refused():
    r = six()
    with pytest.raises(crypto_score.ScoreError, match="twice"):
        crypto_score.score_experiment(r + [r[0]], SPY_DOWN, n_attempts=6)
    other = run("v9", DAYS[:50], noisy(50, 0.0, 4))
    with pytest.raises(crypto_score.ScoreError, match="same baseline"):
        crypto_score.score_experiment(r + [other], SPY_DOWN, n_attempts=6)


def test_attempt_results_feed_attempt_lines_with_run_i_0002():
    res = crypto_score.score_experiment(six(), SPY_DOWN, n_attempts=6)
    rs = crypto_score.attempt_results(res)
    assert [r["version"] for r in rs] == [f"v{i}" for i in range(6)]
    d = attempts.line(rs[0], run=crypto_score.RUN, recorded="2026-12-11")
    assert d["source"] == "intraday" and d["run"] == "I-0002" and d["key"] == "v0"
    assert d["rule"] == {"range_minutes": 60, "target_r": 2, "cost_multiplier": 1, "asset_class": "crypto"}
    assert d["costs"]["asset_class"] == "crypto" and d["costs"]["fee_taker_bps"] == 0.0
    assert d["window"] == {"start": DAYS[0].isoformat(), "end": DAYS[-1].isoformat()}
    assert len(d["returns"]) == len(DAYS)
    for r in res["versions"]["v0"]["runs"].values():
        if r["cost_multiplier"] == 2:
            assert r["attempt"] is False
            with pytest.raises(attempts.AttemptsError):
                attempts.line(r)                                # no attempt-line fields on a 2x result


# ---- BTC held ----

def _store(folder, rows, symbol="BTC/USD", write=True):
    """A fake store written by 36.2's own writer (`crypto_intake._write_5min`: csv, meta file with its sha256)."""
    folder.mkdir(parents=True, exist_ok=True)
    bars = [crypto_intake.Bar(datetime.strptime(t, "%Y-%m-%d %H:%M"), c, c, c, c, 1.0) for t, c in rows]
    path = crypto_intake.path_of(symbol, folder)
    crypto_intake._write_5min(bars, path, symbol, [], datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc))
    return path


def test_day_closes_take_the_last_bar_of_each_utc_day_of_the_store_36_2_writes(tmp_path):
    _store(tmp_path, [("2024-01-01 00:00", 10.0), ("2024-01-01 12:00", 11.0), ("2024-01-01 23:55", 12.0),
                      ("2024-01-02 00:00", 13.0)])
    assert crypto_score.day_closes(tmp_path) == {date(2024, 1, 1): 12.0, date(2024, 1, 2): 13.0}
    assert crypto_score.day_closes(crypto_intake.path_of("BTC/USD", tmp_path)) == crypto_score.day_closes(tmp_path)
    other = tmp_path / "second"
    _store(other, [("2024-01-02 23:55", 15.0)])
    assert crypto_score.day_closes([tmp_path, other])[date(2024, 1, 2)] == 15.0


def test_a_bar_after_the_tuning_end_is_refused(tmp_path):
    _store(tmp_path, [("2024-12-02 23:55", 10.0), ("2024-12-03 00:00", 11.0)])
    with pytest.raises(crypto_score.ScoreError, match="2024-12-03"):
        crypto_score.day_closes(tmp_path)
    _store(tmp_path / "ok", [("2024-12-02 23:55", 10.0)])
    assert crypto_score.day_closes(tmp_path / "ok") == {date(2024, 12, 2): 10.0}


def test_a_file_the_intake_would_refuse_is_refused(tmp_path):
    path = _store(tmp_path, [("2024-01-01 00:00", 10.0), ("2024-01-01 00:05", 11.0)])
    path.write_text(path.read_text().replace("11", "12"))               # edited after the meta file's hash was taken
    with pytest.raises(crypto_score.ScoreError, match="sha256"):
        crypto_score.day_closes(tmp_path)
    for rows in ([("2024-01-01 00:00", -1.0)], [("2024-01-01 00:03", 1.0)]):   # a negative price; off the 5-minute grid
        with pytest.raises(crypto_score.ScoreError):
            crypto_score.day_closes(_store(tmp_path / "bad", rows))
    with pytest.raises(crypto_score.ScoreError, match="meta file"):                # a bare csv with no meta file
        bare = tmp_path / "bare.csv"
        bare.write_text("datetime,open,high,low,close,volume\n2024-01-01 00:00,1,1,1,1,1\n")
        crypto_score.day_closes(bare)


def test_btc_held_starts_with_the_same_money_and_carries_a_missing_date():
    closes = {BASE: 100.0, DAYS[0]: 110.0, DAYS[2]: 99.0}
    curve, carried = crypto_score.held_curve(closes, BASE, DAYS[:3], 2000)
    assert curve[0] == (BASE, 2000.0) and carried == 1
    assert curve[1][1] == pytest.approx(2200.0) and curve[2][1] == pytest.approx(2200.0) and curve[3][1] == pytest.approx(1980.0)
    with pytest.raises(crypto_score.ScoreError):
        crypto_score.held_curve({DAYS[0]: 5.0}, BASE, DAYS[:3], 2000)


def test_btc_held_line_has_return_drop_and_cvar_and_never_gates():
    rng = random.Random(5)
    px, closes = 100.0, {BASE: 100.0}
    for d in DAYS:
        px *= 1 + rng.gauss(0.001, 0.03)
        closes[d] = px
    runs = six()
    plain = crypto_score.score_experiment(runs, SPY_DOWN, n_attempts=6)
    withheld = crypto_score.score_experiment(runs, SPY_DOWN, n_attempts=6, held_closes=closes)
    h = withheld["btc_held"]
    assert h["symbol"] == "BTC/USD" and h["gates"] is False
    assert h["total_return"] == pytest.approx(closes[DAYS[-1]] / 100.0 - 1)
    assert h["max_drawdown"] > 0 and h["cvar95"] > 0 and h["verdict_vs_spy"]["label"]
    assert {k: v["passes"] for k, v in withheld["versions"].items()} == {k: v["passes"] for k, v in plain["versions"].items()}
    assert withheld["experiment_pass"] == plain["experiment_pass"] and plain["btc_held"] is None


# ---- refusals, costs, report ----

def test_a_trade_on_the_baseline_or_after_the_last_spy_date_is_refused():
    with pytest.raises(crypto_score.ScoreError, match="baseline"):
        crypto_score.score_run(run("a", DAYS, [0.1], trade_days=[BASE]), SPY_DOWN)
    with pytest.raises(crypto_score.ScoreError, match="last SPY date"):
        crypto_score.score_run(run("a", DAYS, [0.1], trade_days=[DAYS[-1] + timedelta(days=1)]), SPY_DOWN)


def test_a_bad_quantity_or_scope_is_refused():
    r = run("a", DAYS, [0.1, 0.1])
    r["trades"][0]["shares"] = Decimal(0)
    with pytest.raises(crypto_score.ScoreError):
        crypto_score.score_run(r, SPY_DOWN)
    with pytest.raises(crypto_score.ScoreError, match="scope"):
        crypto_score.score_run(run("a", DAYS, [0.1], scope="top10"), SPY_DOWN)
    with pytest.raises(crypto_score.ScoreError, match="ascending"):
        crypto_score.score_run(run("a", DAYS[::-1], [0.1]), SPY_DOWN)


def test_fills_pay_the_crypto_costs_in_the_curve():
    c = crypto_sim.load_costs(Path(__file__).resolve().parent.parent / "config" / "costs.yaml", 1)
    r = run("a", DAYS, [0.0], costs=c, trade_days=[DAYS[0]])
    r["trades"][0]["shares"] = Decimal(5)
    r["trades"][0]["trade"] = sim.Trade(time(10, 5), 100.0, 90.0, 120.0, time(23, 55), 100.0, "flat")
    res = crypto_score.score_run(r, SPY_DOWN)
    assert crypto_score._curve(r)[1] == (DAYS[0], 2000.0 - 3.5)
    assert res["figures"]["net_pnl_usd"] == -3.5 and res["figures"]["fee_usd"] == 2.5 and res["figures"]["cost_usd"] == 3.5


def test_figures_hold_trades_outcomes_win_rate_and_average_r():
    r = run("a", DAYS, [0.5, -0.5, 1.0, None])
    f = crypto_score.score_run(r, SPY_DOWN)["figures"]
    assert f["trades"] == 3 and f["outcomes"]["flat"] == 3 and f["win_rate"] == pytest.approx(2 / 3)
    assert f["avg_r"] == pytest.approx((1 - 1 + 2) / 3) and len(f["avg_r_interval_90"]) == 2
    assert crypto_score.score_run(run("a", DAYS, [None]), SPY_DOWN)["figures"]["avg_r"] is None


def test_report_is_plain_json():
    res = crypto_score.score_experiment(six(), SPY_DOWN, n_attempts=6)
    json.dumps(crypto_score.report(res), allow_nan=False)


def test_the_module_writes_no_file_and_imports_no_order_path():
    text = Path(crypto_score.__file__).read_text()
    for bad in ("alpaca_adapter", "ledger_branch", "write_report", ".write(", "log/trials", "import alpaca", "data/sealed",
                "data/forward"):
        assert bad not in text, bad
    assert "'w'" not in text and '"w"' not in text
