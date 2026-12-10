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


def test_a45_cvar_tail_is_the_ceiling_of_five_percent_of_the_days():
    # 26.20 (PL-A, plant 4: int for ceil): the tail is ceil(5% of n) days, never fewer
    assert m.cvar([-0.10, -0.04] + [0.01] * 19) == pytest.approx(0.07)     # 21 returns: 5% is 1.05, so 2 days
    assert m.cvar([0.01] * 19 + [-0.04, -0.10] + [0.01] * 19) == pytest.approx(0.07)   # 39: 1.95, so 2 days
    assert m.cvar([-0.10] + [0.01] * 19) == pytest.approx(0.10)            # exactly 20: 1.0, so 1 day
    assert m.cvar([-0.03]) == pytest.approx(0.03)                          # one return: its own loss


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


# ---- 18.4: the CVaR95 limb of the grid verdict (acceptance A4) ----------------------------------------------

def test_verdict_fails_a_rule_whose_cvar95_is_over_three_quarters_of_the_benchmarks():
    b = {"total_return": 0.5, "max_drawdown": 0.4, "cvar95": 0.02}
    good = {"total_return": 0.6, "max_drawdown": 0.2}
    assert grid.verdict({**good, "cvar95": 0.015}, b)["gate_pass"]                 # exactly 0.75x passes
    v = grid.verdict({**good, "cvar95": 0.0151}, b)
    assert not v["gate_pass"] and v["return_ok"] and v["drawdown_ok"] and not v["cvar_ok"]
    assert v["cvar_ratio"] == pytest.approx(0.755)
    assert not grid.verdict(good, b)["gate_pass"]                                  # no CVaR: fails closed
    assert not grid.verdict({**good, "cvar95": 0.001}, {**b, "cvar95": 0.0})["gate_pass"]


def test_grid_gates_on_cvar_over_the_same_dates_as_spy(tmp_path):
    """A rule with SPY's return and a smaller drawdown but SPY-sized bad days fails on the new limb only."""
    ds = weekdays(date(2018, 1, 2), 700)
    spy, rule = [100.0], [100.0]
    for i in range(1, len(ds)):
        shock = -0.03 if i % 20 == 0 else 0.004
        spy.append(spy[-1] * (1 + shock))
        rule.append(rule[-1] * (1 + shock * (1.0 if shock < 0 else 1.02)))
    write_csv(tmp_path / "spy.csv", ds, spy)
    write_csv(tmp_path / "abc.csv", ds, rule)
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    spec = grid.load_spec({"symbols": ["ABC"], "csv": {"ABC": str(tmp_path / "abc.csv")},
                           "benchmark": {"symbol": "SPY", "csv": str(tmp_path / "spy.csv")},
                           "window": {"start": "2018-01-02", "end": ds[-1].isoformat()},
                           "strategies": [{"name": "buyhold"}], "limits": str(tmp_path / "lim.yaml"),
                           "costs": COSTS_PATH, "loss_bootstrap": {"n": 5}})
    r = grid.run_grid(spec)
    met = r["results"][0]["metrics"]
    assert met["cvar95"] == pytest.approx(r["results"][0]["loss_basket"]["strategy"]["cvar95"])
    assert met["benchmark_cvar95"] == pytest.approx(r["results"][0]["loss_basket"]["benchmark"]["cvar95"])
    assert met["cvar_ratio"] > 0.75 and met["cvar_ok"] is False and met["gate_pass"] is False
    assert "cvar_ratio <= 0.75" in r["meta"]["gate"]


def test_dashboard_pass_needs_the_cvar_limb_on_new_rows_only():
    import build_dashboard as bd
    old = {"ret": 0.6, "bret": 0.5, "ddr": 0.6}
    assert bd.passes(old)
    assert bd.passes({**old, "cvr": 0.75}) and not bd.passes({**old, "cvr": 0.76})
    assert not bd.passes({**old, "cvr": None})
    html = bd.TEMPLATE.read_text(encoding="utf-8")
    assert 'r.cvr<=.75' in html


def test_a26_crash_day_at_the_edges_is_drawn_as_often_as_in_the_middle():
    def low_worst_21d(pos, L=120):
        rets = [0.001] * L
        rets[pos] = -0.5
        vals = [100.0]
        for r in rets:
            vals.append(vals[-1] * (1 + r))
        # blocks of 60 of 120: a day is in a redraw about half the time, so the 30% quantile sees the crash
        # when the day is drawn as often as the middle one, and does not when it is drawn rarely.
        return m.basket_intervals(curve(vals), n=300, block=60, seed=4, level=0.40)["worst_21d"][0]
    mid = low_worst_21d(60)
    assert mid < -0.3
    assert abs(low_worst_21d(0) - mid) <= 0.05
    assert abs(low_worst_21d(119) - mid) <= 0.05


# ---- 26.22 (MU-N, MU-O) -----------------------------------------------------------------------------------------

def test_mu_n_a_higher_calmar_ranks_better_when_the_other_figures_tie():
    base = {"cvar95": 0.02, "cvar95_21d": 0.05, "ulcer": 0.03, "worst_21d": -0.08, "time_under_water": 12, "calmar": 1.0}
    high, low = dict(base, calmar=2.0), dict(base, calmar=0.5)
    assert m.basket_ranks([high, low]) == pytest.approx([1.0, (5 + 2) / 6])
    assert m.basket_ranks([low, high]) == pytest.approx([(5 + 2) / 6, 1.0])
    assert m.basket_ranks([dict(base, calmar=None), low])[0] > m.basket_ranks([dict(base, calmar=None), low])[1]
    # the other directions, for the record: lower loss figures rank better, a shallower worst window ranks better
    assert m.basket_ranks([dict(base, cvar95=0.01), base])[0] < m.basket_ranks([dict(base, cvar95=0.01), base])[1]
    assert m.basket_ranks([dict(base, worst_21d=-0.02), base])[0] < m.basket_ranks([dict(base, worst_21d=-0.02), base])[1]


def test_mu_o_the_interval_bounds_are_the_5th_and_95th_ranked_draws_of_a_90_percent_level():
    import random
    vals = [100 * (1.0008 ** i) * (1 + 0.03 * math.sin(i * 1.7) + 0.02 * ((i * 7) % 5 - 2) / 2) for i in range(80)]
    pts = curve(vals)
    n, seed, block = 100, 7, 21
    # the same draws, worked out here: circular blocks of 21 days, cut to the curve's length, rebuilt into a curve
    rets = [vals[i + 1] / vals[i] - 1 for i in range(len(vals) - 1)]
    L, rng = len(rets), random.Random(seed)
    draws = {k: [] for k in m.BASKET}
    for _ in range(n):
        out = []
        while len(out) < L:
            i = rng.randrange(L)
            out.extend(rets[(i + k) % L] for k in range(block))
        v = [vals[0]]
        for r in out[:L]:
            v.append(v[-1] * (1 + r))
        years = L / m.TRADING_DAYS
        cagr = (v[-1] / v[0]) ** (1 / years) - 1
        for k, x in m._basket(v, cagr).items():
            if x is not None:
                draws[k].append(x)
    got = m.basket_intervals(pts, n=n, block=block, seed=seed, level=0.90)
    for k in m.BASKET:
        s = sorted(draws[k])
        assert len(s) == n
        assert got[k] == pytest.approx([s[4], s[94]], abs=1e-12), k          # ceil(0.05 * 100) = 5th, ceil(0.95 * 100) = 95th
    wide = m.basket_intervals(pts, n=n, block=block, seed=seed, level=0.50)  # 25th and 75th
    for k in m.BASKET:
        s = sorted(draws[k])
        assert wide[k] == pytest.approx([s[24], s[74]], abs=1e-12), k


def test_mu_l_the_grid_gates_each_rule_on_its_own_cvar_against_the_benchmarks(bars):
    t, ds = bars
    spec = grid.load_spec({"symbols": ["SPY"], "csv": str(t / "spy.csv"),
                           "window": {"start": "2018-01-02", "end": ds[-1].isoformat()},
                           "strategies": [{"name": "buyhold"}, {"name": "trend", "months": [3]},
                                          {"name": "trend", "months": [12]}],
                           "limits": str(t / "lim.yaml"), "costs": COSTS_PATH, "loss_bootstrap": {"n": 5}})
    r = grid.run_grid(spec)
    ratios = []
    for x in r["results"]:
        mt = x["metrics"]
        # the ratio the gate used is the rule's own CVaR over the benchmark's, as the row reports them
        assert mt["cvar_ratio"] == pytest.approx(mt["cvar95"] / mt["benchmark_cvar95"])
        assert mt["cvar95"] == pytest.approx(x["loss_basket"]["strategy"]["cvar95"])
        assert mt["benchmark_cvar95"] == pytest.approx(x["loss_basket"]["benchmark"]["cvar95"])
        assert mt["cvar_ok"] is (mt["cvar_ratio"] <= grid.CVAR_RATIO_MAX)
        assert mt["gate_pass"] is (mt["return_ok"] and mt["drawdown_ok"] and mt["cvar_ok"])
        ratios.append(mt["cvar_ratio"])
    assert any(abs(q - 1.0) > 1e-3 for q in ratios)             # a rule that is not the benchmark has its own tail



# ---- 32.1 (table 32.1: metrics#213, #72, #74, #195, #218, #128, #26, #29, #30, #164, #198, #219, #221, #222, #238, #226, #243) --

def test_mu3_metrics_213_window_returns_look_n_points_ahead_on_a_curve_longer_than_twice_the_window():
    # 8 points, window 2: r[i] = v[i + 2] / v[i] - 1 for i = 0..5
    v = [100, 102, 101, 105, 103, 110, 108, 112]
    assert m.window_returns(v, 2) == pytest.approx([101 / 100 - 1, 105 / 102 - 1, 103 / 101 - 1,
                                                    110 / 105 - 1, 108 / 103 - 1, 112 / 110 - 1], abs=1e-12)
    # the default window is 21 sessions: 25 points give 4 windows, v[21] / v[0], v[22] / v[1], v[23] / v[2], v[24] / v[3]
    w = m.window_returns([100 + i for i in range(25)])
    assert w == pytest.approx([121 / 100 - 1, 122 / 101 - 1, 123 / 102 - 1, 124 / 103 - 1], abs=1e-12)


def test_mu3_metrics_72_74_each_loss_figure_has_its_direction_and_ranks_that_way():
    assert m.LOWER_IS_BETTER == {"cvar95": True, "cvar95_21d": True, "ulcer": True, "worst_21d": False,
                                 "time_under_water": True, "calmar": False}
    base = {"cvar95": 0.02, "cvar95_21d": 0.05, "ulcer": 0.03, "worst_21d": -0.08, "time_under_water": 12, "calmar": 1.0}
    better = {"cvar95": 0.01, "cvar95_21d": 0.04, "ulcer": 0.02, "worst_21d": -0.02, "time_under_water": 5, "calmar": 2.0}
    assert set(better) == set(m.BASKET)
    for k in m.BASKET:
        # one figure better than the other basket's, the other five equal: the better basket ranks 1, the other
        # 1 + 1/6 (it is behind on one of six figures)
        got = m.basket_ranks([dict(base, **{k: better[k]}), base])
        assert got == pytest.approx([1.0, 1 + 1 / 6]), k


# A three-point curve 100 -> 110 -> 104.5: daily returns +0.10 and -0.05. Every draw of two returns in one block of
# two starts at day 0 or day 1 (circular), so it is the curve or its two returns swapped: 100, 95, 104.5. Both end
# at 104.5 (100 * 1.10 * 0.95) and both fall 5% from their peak (110 -> 104.5, and 100 -> 95), so every draw has the
# same CAGR and the same Calmar and the interval is that one figure. years = 2 / periods_per_year.
BOOT = curve([100.0, 110.0, 104.5])


def test_mu3_metrics_calmar_interval_is_the_point_figure_when_every_draw_is_the_curve_one_year():
    # periods_per_year 2: years = 1; CAGR = 1.045 ** 1 - 1 = 0.045; Calmar = 0.045 / 0.05 = 0.9
    got = m.basket_intervals(BOOT, n=30, block=2, seed=5, periods_per_year=2)
    assert got["calmar"] == pytest.approx([0.9, 0.9], abs=1e-12)
    assert got["time_under_water"] == [1, 1]            # one session under the peak in both rotations (110 -> 104.5; 100 -> 95 -> 104.5 is 1)
    assert got["cvar95"] == pytest.approx([0.05, 0.05], abs=1e-12)    # k = 1: the worst day, -(-0.05)


def test_mu3_metrics_calmar_interval_of_a_curve_that_stays_under_one_unit_of_equity():
    # the same curve at one two-hundredth the size (0.5, 0.55, 0.5225): the figures do not depend on the scale, and
    # an end value under 1 is still a value: Calmar 0.9 as above
    got = m.basket_intervals(curve([0.5, 0.55, 0.5225]), n=30, block=2, seed=5, periods_per_year=2)
    assert got["calmar"] == pytest.approx([0.9, 0.9], abs=1e-9)


def test_mu3_metrics_calmar_interval_two_years_uses_the_square_root():
    # periods_per_year 1: years = 2; CAGR = 1.045 ** (1 / 2) - 1 = 0.022252415013043647; Calmar = CAGR / 0.05
    got = m.basket_intervals(BOOT, n=30, block=2, seed=5, periods_per_year=1)
    assert got["calmar"] == pytest.approx([0.44504830026087294] * 2, abs=1e-12)


def test_mu3_metrics_calmar_interval_four_years_is_not_the_years_times_the_periods():
    # periods_per_year 8: years = 2 / 8 = 0.25; CAGR = 1.045 ** 4 - 1 = 0.192518600625 (1.045^2 = 1.092025, squared 1.192518600625)
    # Calmar = 0.192518600625 / 0.05 = 3.8503720125
    got = m.basket_intervals(BOOT, n=30, block=2, seed=5, periods_per_year=8)
    assert got["calmar"] == pytest.approx([3.8503720125] * 2, abs=1e-9)


def test_mu3_metrics_calmar_of_a_losing_curve_is_negative_and_uses_the_start_and_the_last_value():
    # 100 -> 90 -> 85.5 (returns -0.10, -0.05): both draws end at 85.5 = 100 * 0.9 * 0.95; periods_per_year 2: years 1,
    # CAGR = 0.855 - 1 = -0.145; the drawdown is 14.5% from 100 in both rotations; Calmar = -0.145 / 0.145 = -1.0
    got = m.basket_intervals(curve([100.0, 90.0, 85.5]), n=30, block=2, seed=1, periods_per_year=2)
    assert got["calmar"] == pytest.approx([-1.0, -1.0], abs=1e-12)


def test_mu3_metrics_quantile_index_is_ceil_of_p_times_the_draw_count_minus_one():
    import random
    # five returns -1%..-5%; block 1; the scripted draws are all-j for j in 2, 0, 4, 1, 3 so draw j is the curve of
    # five equal returns -(j+1)%. cvar95 of a draw (k = 1) = (j+1)% : sorted draws 0.01 0.02 0.03 0.04 0.05.
    # level 0.5: p = 0.25 -> ceil(1.25) - 1 = index 1 -> 0.02; p = 0.75 -> ceil(3.75) - 1 = index 3 -> 0.04.
    vals = [100.0]
    for r in (-0.01, -0.02, -0.03, -0.04, -0.05):
        vals.append(vals[-1] * (1 + r))
    starts = iter([j for j in (2, 0, 4, 1, 3) for _ in range(5)])

    class Scripted:
        def __init__(self, seed):
            pass

        def randrange(self, n):
            assert n == 5
            return next(starts)

    real = random.Random
    random.Random = Scripted
    try:
        got = m.basket_intervals(curve(vals), n=5, block=1, seed=0, level=0.5)
    finally:
        random.Random = real
    assert got["cvar95"] == pytest.approx([0.02, 0.04], abs=1e-12)
