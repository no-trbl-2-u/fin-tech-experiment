"""Loss spikes are reported as a basket (plan spec 18, chunk 18.3, acceptance A3; ADR-0035). Made-up curves only."""
import json
import math
import os
import sys
from datetime import date, timedelta

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import run_backtest as rb  # noqa: E402

from engine import grid  # noqa: E402
from engine import metrics as m  # noqa: E402
from helpers import COSTS_PATH, relaxed_limits  # noqa: E402
from synth import weekdays, write_csv  # noqa: E402


def curve(vals, start=date(2020, 1, 1)):
    return [(start + timedelta(days=i), v) for i, v in enumerate(vals)]


def test_cvar_is_the_mean_of_the_worst_five_percent_as_a_loss():
    rets = [0.01] * 38 + [-0.05, -0.03]                 # 40 days: the worst 5% is 2 days
    assert m.cvar(rets) == pytest.approx(0.04)
    assert m.cvar([0.01] * 19 + [-0.02]) == pytest.approx(0.02)   # 20 days: one day
    assert m.cvar([0.02, 0.03]) == pytest.approx(-0.02)            # no loss at all: a negative number
    with pytest.raises(m.MetricsError):
        m.cvar([])


def test_ulcer_time_under_water_and_worst_window_by_hand():
    v = [100, 110, 99, 88, 110, 121]                    # drawdowns 0, 0, .1, .2, 0, 0
    assert m.ulcer_index(v) == pytest.approx(math.sqrt((0.01 + 0.04) / 6))
    assert m.time_under_water(v) == 2
    assert m.time_under_water([1, 2, 3]) == 0
    assert m.window_returns([100, 110, 99, 88], n=2) == pytest.approx([-0.01, -0.2])


def test_basket_has_the_six_figures_and_short_curves_leave_the_21_day_ones_out():
    vals = [100 * (1.001 ** i) * (0.9 if 30 <= i < 40 else 1) for i in range(60)]
    b = m.loss_basket(curve(vals))
    assert list(b) == list(m.BASKET)
    assert b["cvar95"] > 0 and b["cvar95_21d"] > 0 and b["worst_21d"] < 0 and b["time_under_water"] >= 9
    pts = curve(vals)
    cagr = m.compute(pts)["cagr"]
    assert b["calmar"] == pytest.approx(cagr / m.compute(pts)["max_drawdown"])
    short = m.loss_basket(curve(vals[:21]))
    assert short["cvar95_21d"] is None and short["worst_21d"] is None
    assert m.loss_basket(curve([1, 2, 3]))["calmar"] is None           # no drawdown


def test_intervals_are_seeded_and_bracket_a_stable_figure():
    vals = [100.0]
    for i in range(400):
        vals.append(vals[-1] * (1 + (0.01 if i % 3 else -0.012)))
    c = curve(vals)
    a, b = m.basket_intervals(c, n=50, seed=3), m.basket_intervals(c, n=50, seed=3)
    assert a == b and set(a) == set(m.BASKET)
    lo, hi = a["cvar95"]
    assert lo <= hi and lo <= m.loss_basket(c)["cvar95"] + 1e-12


def test_report_compares_like_dates_and_ranks_lower_loss_first():
    up = curve([100 * 1.001 ** i for i in range(80)])
    rough = curve([100 * 1.001 ** i * (0.95 if i % 7 == 0 else 1) for i in range(80)])
    r = m.basket_report(rough, up, n=20)
    assert set(r) >= {"strategy", "benchmark", "ratio_to_benchmark", "intervals", "bootstrap"}
    assert r["ratio_to_benchmark"]["cvar95"] is None or r["ratio_to_benchmark"]["cvar95"] != 1
    with pytest.raises(m.MetricsError):
        m.basket_report(rough, up[:-1])
    ranks = m.basket_ranks([m.loss_basket(rough), m.loss_basket(up)])
    assert ranks[1] < ranks[0]


@pytest.fixture
def bars(tmp_path):
    ds = weekdays(date(2018, 1, 2), 900)
    write_csv(tmp_path / "spy.csv", ds, [100 + i * 0.03 + (i % 50) * 0.4 for i in range(len(ds))])
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    return tmp_path, ds


def test_grid_reports_the_basket_with_intervals_and_a_rank(bars):
    t, ds = bars
    spec = grid.load_spec({"symbols": ["SPY"], "csv": str(t / "spy.csv"),
                           "window": {"start": "2018-01-02", "end": ds[-1].isoformat()},
                           "strategies": [{"name": "buyhold"}, {"name": "trend", "months": [3]}],
                           "limits": str(t / "lim.yaml"), "costs": COSTS_PATH, "loss_bootstrap": {"n": 20}})
    r = grid.run_grid(spec)
    assert r["meta"]["loss_bootstrap"] == {"n": 20, "block": 21, "seed": 0}
    for x in r["results"]:
        lb = x["loss_basket"]
        assert set(lb["strategy"]) == set(lb["benchmark"]) == set(m.BASKET)
        assert set(lb["intervals"]["strategy"]) == set(m.BASKET) and lb["bootstrap"]["n"] == 20
        assert 1 <= lb["rank"] <= len(r["results"])
    with pytest.raises(grid.GridError):
        grid.load_spec({**{"symbols": ["SPY"], "csv": "x", "window": {"start": "2018-01-02", "end": "2020-01-01"},
                           "strategies": [{"name": "buyhold"}]}, "loss_bootstrap": {"n": 0}})


def test_backtest_reports_the_basket(bars, capsys):
    t, ds = bars
    out = t / "res" / "b.json"
    assert rb.main(["--csv", str(t / "spy.csv"), "--strategy", "trend", "--months", "3", "--start", "2018-01-02",
                    "--end", "2020-12-31", "--out", str(out), "--limits", str(t / "lim.yaml"),
                    "--costs", COSTS_PATH]) == 0
    r = json.loads(out.read_text())
    assert set(r["loss_basket"]["strategy"]) == set(m.BASKET)
    assert r["loss_basket"]["intervals"]["benchmark"]["cvar95"][0] <= r["loss_basket"]["intervals"]["benchmark"]["cvar95"][1]
    assert "loss spikes: CVaR95" in capsys.readouterr().out


def test_dashboard_rows_carry_the_basket_when_the_result_has_one(tmp_path):
    import build_dashboard as bd
    met = {"total_return": 0.6, "cagr": 0.1, "max_drawdown": 0.2, "dd_ratio": 0.6, "start_equity": 2000.0,
           "end_equity": 3200.0, "realised_pnl": 100.0, "trades": 4, "refusals": 0, "benchmark_total_return": 0.5,
           "benchmark_max_drawdown": 0.3, "start": "2016-01-04", "end": "2020-12-31"}
    up = curve([100 * 1.001 ** i * (0.97 if i % 9 == 0 else 1) for i in range(60)])
    lb = m.basket_report(up, curve([100 * 1.001 ** i for i in range(60)]), n=10)
    lb["rank"] = 1.0
    old = {"combo": {"symbol": "SPY", "strategy": "buyhold", "cost_multiplier": 1}, "metrics": met}
    new = {**old, "combo": {"symbol": "QQQ", "strategy": "buyhold", "cost_multiplier": 1}, "loss_basket": lb}
    (tmp_path / "grid-9001.json").write_text(json.dumps({"results": [old, new]}))
    rows = bd.rows_for("9001", tmp_path)
    assert "cv" not in rows[0]
    assert rows[1]["cv"] == round(lb["strategy"]["cvar95"], 5) and rows[1]["lr"] == 1.0
    assert set(rows[1]) >= {"cv", "bcv", "cvi", "c21", "ul", "w21", "tuw", "cal"}
    html = (bd.TEMPLATE).read_text(encoding="utf-8")
    assert "function loss(r)" in html and "Bad-day loss" in html
