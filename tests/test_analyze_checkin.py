import math
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyze_checkin as ac  # noqa: E402


def test_sharpe_and_ann():
    r = [0.01, -0.01, 0.02, 0.0]
    assert ac.sharpe(r) == pytest.approx(ac.mean(r) / ac.sd(r))
    assert ac.sharpe(r, 252) == pytest.approx(ac.sharpe(r) * math.sqrt(252))
    assert ac.sharpe([0.0, 0.0]) == 0.0


def test_skew_kurt_symmetric_and_normalish():
    s, k = ac.skew_kurt([-1, 1, -1, 1])
    assert s == pytest.approx(0) and k == pytest.approx(1)
    s, _ = ac.skew_kurt([0, 0, 0, 10])
    assert s > 0


def test_psr_at_benchmark_is_half_and_monotone():
    assert ac.psr(0.1, 0.1, 500, 0, 3) == pytest.approx(0.5)
    assert ac.psr(0.1, 0.0, 500, 0, 3) > 0.9
    assert ac.psr(0.1, 0.0, 500, 0, 3) > ac.psr(0.1, 0.0, 50, 0, 3)
    # normal returns: PSR = Phi((sr-sr*)*sqrt(T-1)/sqrt(1+sr^2/2))
    expect = ac.ND.cdf(0.1 * math.sqrt(99) / math.sqrt(1 + 0.005))
    assert ac.psr(0.1, 0.0, 100, 0, 3) == pytest.approx(expect)


def test_expected_max_sharpe():
    assert ac.expected_max_sharpe(0.0, 10) == 0.0
    # known value: N=2 -> Phi^-1(0.5)=0, so only gamma term
    e = ac.expected_max_sharpe(1.0, 2)
    assert e == pytest.approx(ac.EULER * ac.ND.inv_cdf(1 - 1 / (2 * math.e)))
    assert ac.expected_max_sharpe(1.0, 100) > ac.expected_max_sharpe(1.0, 10)
    # DSR with more trials is lower
    assert ac.dsr(0.1, 0.0004, 143, 2000, 0, 3) < ac.dsr(0.1, 0.0004, 10, 2000, 0, 3)


def test_ols_exact_line():
    x = [0.01, -0.02, 0.03, 0.0]
    y = [2 * v + 0.001 for v in x]
    b, a, c = ac.ols(y, x)
    assert b == pytest.approx(2) and a == pytest.approx(0.001) and c == pytest.approx(1)
    assert ac.ols([-v for v in x], x)[2] == pytest.approx(-1)


def test_max_dd():
    assert ac.max_dd([1, 2, 1, 3, 1.5]) == pytest.approx(0.5)
    assert ac.max_dd([1, 2, 3]) == 0.0


def test_capture():
    up, dn = ac.capture([0.02, 0.01, -0.01, -0.02], [0.04, 0.02, -0.02, -0.04])
    assert up == pytest.approx(0.5) and dn == pytest.approx(0.5)
    assert ac.capture([0.0, 0.0], [0.1, -0.1]) == (0.0, 0.0)


def test_period_returns_and_window():
    ds = [date(2020, 12, 30), date(2020, 12, 31), date(2021, 1, 4), date(2021, 1, 5)]
    v = [100, 110, 121, 133.1]
    yr = ac.period_returns(ds, v, lambda d: d.year)
    assert yr[2020] == pytest.approx(0.10) and yr[2021] == pytest.approx(133.1 / 110 - 1)
    assert ac.window_return(ds, v, date(2021, 1, 1), date(2021, 1, 5)) == pytest.approx(133.1 / 110 - 1)


def test_splice_year():
    ds = [date(2020, 12, 31), date(2021, 1, 4), date(2021, 1, 5)]
    p = ac.splice_year(ds, [0.1, 0.1], [0.0, 0.5], 2021)
    assert p == pytest.approx([1.0, 1.0, 1.5])
    assert ac.splice_year(ds, [0.1, 0.1], [0.0, 0.5], 1999) == pytest.approx([1.0, 1.1, 1.21])


def test_cscv_overfit_vs_real_edge():
    import random
    rnd = random.Random(1)
    noise = [[rnd.gauss(0, 0.01) for _ in range(320)] for _ in range(12)]
    res = ac.cscv(noise, 8)
    assert res["n_combos"] == 70 and res["block_days"] == 40
    assert 0.2 < res["pbo"] < 0.9          # pure noise: no persistent winner
    edge = [[rnd.gauss(0.01, 0.01) for _ in range(320)]] + noise[1:]
    res2 = ac.cscv(edge, 8)
    assert res2["pbo"] == 0.0 and res2["median_logit"] > 1
    odd = ac.cscv([r + [0.0, 0.0, 0.0] for r in noise], 8)
    assert odd["days_dropped"] == 3


# ---- 26.16 (A38, A39): the leave-one-year-out gate has the CVaR limb; the attempt count is an argument ----

def _loo_world():
    """The audit's proof (p5-opus t4_analyze), made-up: a strategy of many -2% days, a tiny drawdown and a
    return just above SPY's, against a SPY with one crash in 2020."""
    from datetime import timedelta
    d, dates = date(2019, 1, 2), []
    while len(dates) < 520:
        if d.weekday() < 5:
            dates.append(d)
        d += timedelta(days=1)
    spy, eq = [100.0], [100.0]
    for i in range(1, len(dates)):
        spy.append(spy[-1] * (1 + (-0.035 if 200 <= i < 210 else 0.0012)))
        eq.append(eq[-1] * (1 + (-0.02 if i % 2 else 0.0215)))
    return dates, eq, spy


def test_the_leave_one_year_gate_includes_the_cvar_limb():
    from engine import grid, metrics
    dates, eq, spy = _loo_world()
    p1 = ac.part1(dates, eq, ["QQQ"] * len(dates), spy, spy)
    sr, br = ac.rets(eq), ac.rets(spy)
    years = {x["year_replaced_by_spy"]: x for x in p1["leave_one_year_out"]}
    assert set(years) == {2019, 2020}
    for y, x in years.items():
        path = ac.splice_year(dates, sr, br, y)
        want = grid.verdict({"total_return": path[-1] - 1, "max_drawdown": ac.max_dd(path),
                             "cvar95": metrics.cvar(ac.rets(path))},
                            {"total_return": spy[-1] / spy[0] - 1, "max_drawdown": ac.max_dd(spy),
                             "cvar95": metrics.cvar(br)})
        assert x["gate_pass"] == want["gate_pass"] and x["cvar_ok"] == want["cvar_ok"]
        assert x["cvar_ratio"] == pytest.approx(want["cvar_ratio"])
    # 2020 put SPY's crash back in: return and drawdown pass, the CVaR limb fails, so the year no longer passes
    y20 = years[2020]
    assert y20["return_ok"] and y20["drawdown_ok"] and not y20["cvar_ok"] and not y20["gate_pass"]


def _main_world(monkeypatch, tmp_path):
    import random
    from datetime import timedelta
    d, dates = date(2019, 1, 2), []
    while len(dates) < 1000:
        if d.weekday() < 5:
            dates.append(d)
        d += timedelta(days=1)
    rnd = random.Random(7)
    spy = [1.0]
    for _ in dates[1:]:
        spy.append(spy[-1] * (1 + rnd.gauss(0.0004, 0.01)))
    target = dict(ac.TARGET[1])
    combos = [target] + [{"symbol": "QQQ", "strategy": "trend_weekly", "weeks": w, "cost_multiplier": 1}
                         for w in (10, 20, 30, 40)]
    runs = {}
    for i, c in enumerate(combos):
        eq = [1.0]
        for _ in dates[1:]:
            eq.append(eq[-1] * (1 + rnd.gauss(0.0005, 0.008)))
        m = {"total_return": eq[-1] - 1, "benchmark_total_return": spy[-1] - 1}
        runs[i] = (c, m, dates, eq, ["QQQ"] * len(dates))
    monkeypatch.setattr(ac, "RUNS", [(ac.TARGET[0], "x.yaml")])
    monkeypatch.setattr(ac, "rerun", lambda exp, spec: list(runs.values()))
    monkeypatch.setattr(ac, "bars_close", lambda path, ds: spy)
    return tmp_path / "out.json"


def test_the_attempt_count_is_an_argument_written_in_the_output_and_has_no_default(monkeypatch, tmp_path, capsys):
    out = _main_world(monkeypatch, tmp_path)
    with pytest.raises(SystemExit) as e:
        ac.main(["--out", str(out)])
    assert e.value.code == 2 and not out.exists()
    for bad in ("0", "-3", "x"):
        with pytest.raises(SystemExit) as e:
            ac.main(["--out", str(out), "--attempts", bad])
        assert e.value.code == 2 and not out.exists()
    capsys.readouterr()
    assert ac.main(["--out", str(out), "--attempts", "143"]) == 0
    import json
    r1 = json.loads(out.read_text())
    assert r1["attempts"] == 143 and set(r1["part2"]["dsr"]) == {"N=143", "N=5"}
    out2 = tmp_path / "out2.json"
    assert ac.main(["--out", str(out2), "--attempts", "29"]) == 0
    r2 = json.loads(out2.read_text())
    assert r2["attempts"] == 29 and "N=29" in r2["part2"]["dsr"]
    assert r1["part1"] == r2["part1"]                # the count moves the DSR rows and nothing else
