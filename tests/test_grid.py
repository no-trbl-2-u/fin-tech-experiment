import json
import os
import sys
from datetime import date

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import run_grid as cli  # noqa: E402

from engine import grid
from helpers import COSTS_PATH, relaxed_limits
from synth import weekdays, write_csv


@pytest.fixture
def env(tmp_path):
    dates = weekdays(date(2018, 1, 2), 1500)           # about 6 years
    closes = [100 + (i % 200) * 0.3 + i * 0.02 for i in range(len(dates))]
    write_csv(tmp_path / "spy.csv", dates, closes)
    (tmp_path / "exp").mkdir()
    lim = relaxed_limits()
    lim.pop("daily_loss_stop_usd")
    lim["daily_loss_stop_pct"] = 50
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(lim))
    spec = {"symbols": ["SPY"], "csv": str(tmp_path / "spy.csv"),
            "window": {"start": "2018-01-02", "end": dates[-1].isoformat()},
            "strategies": [{"name": "buyhold"}, {"name": "trend", "months": [3, 6]}],
            "dials": {"max_position_pct": [25, 100], "cost_multiplier": [1, 3]},
            "limits": str(tmp_path / "limits.yaml"), "costs": COSTS_PATH}
    (tmp_path / "spec.yaml").write_text(yaml.safe_dump(spec))
    (tmp_path / "exp" / "0003-grid.md").write_text("- id: 0003\n- status: shakedown\n- grid size: 12\n")
    return tmp_path, dates


def argv(t, out="g.json", exp="0003"):
    return ["--spec", str(t / "spec.yaml"), "--experiment", exp, "--out", str(t / out),
            "--experiments-dir", str(t / "exp")]


def test_runs_counts_attempts_and_json_shape(env, capsys):
    t, dates = env
    before = open(t / 'limits.yaml').read()
    assert cli.main(argv(t)) == 0
    assert open(t / 'limits.yaml').read() == before
    r = json.loads((t / "g.json").read_text())
    assert set(r) == {"meta", "dials", "tax_dial", "results", "best"}
    assert r["meta"]["attempt_count"] == len(r["results"]) == 12
    assert r["dials"]["max_position_pct"] == [25, 100] and r["dials"]["strategy"] == ["buyhold", "trend3", "trend6"]
    for k in ("combo", "metrics"):
        assert k in r["results"][0]
    m = r["results"][0]["metrics"]
    for k in ("total_return", "cagr", "max_drawdown", "dd_ratio", "shortfall", "trades", "refusals",
              "gate_pass", "verdict_label"):
        assert k in m
    assert all(x["metrics"]["verdict_label"] == "tuning-window only, not a pass" for x in r["results"])
    assert r["best"]["by"] == "gate then return" and "combo" in r["best"]
    lo = [x for x in r["results"] if x["combo"]["strategy"] == "buyhold" and x["combo"]["max_position_pct"] == 100]
    lo.sort(key=lambda x: x["combo"]["cost_multiplier"])
    assert lo[0]["metrics"]["total_return"] > lo[1]["metrics"]["total_return"]


def test_holdout_never_touched(env):
    t, dates = env
    r = grid.run_grid(grid.load_spec(t / "spec.yaml"))
    te = date.fromisoformat(r["meta"]["tuning_end"]["SPY"])
    assert te <= date(dates[-1].year - 2, dates[-1].month, min(dates[-1].day, 28))
    assert all(date.fromisoformat(x["metrics"]["end"]) <= te for x in r["results"])
    assert te < dates[-1]


def test_holdout_years_below_two_refused(env, capsys):
    t, _ = env
    s = yaml.safe_load((t / "spec.yaml").read_text())
    s["holdout_years"] = 1
    (t / "spec.yaml").write_text(yaml.safe_dump(s))
    assert cli.main(argv(t)) == 2
    assert not (t / "g.json").exists()


def test_holdout_touch_raises(env, monkeypatch):
    t, dates = env
    monkeypatch.setattr(grid, "tuning_end_for", lambda spec, ds: ds[-1])   # simulate a bug
    monkeypatch.setattr(grid, "run", lambda *a, **k: [type("P", (), {"date": dates[-1], "equity": 1.0})()])
    spec = grid.load_spec(t / "spec.yaml")
    monkeypatch.setattr(grid, "tuning_end_for", lambda s, ds: dates[100])
    with pytest.raises(grid.HoldoutError):
        grid.run_grid(spec)


def test_unregistered_or_wrong_size_refused(env, capsys):
    t, _ = env
    assert cli.main(argv(t, exp="0009")) == 2
    (t / "exp" / "0004-x.md").write_text("- status: shakedown\n- grid size: 5\n")
    assert cli.main(argv(t, exp="0004")) == 2
    (t / "exp" / "0005-x.md").write_text("- status: shakedown\n")
    assert cli.main(argv(t, exp="0005")) == 2
    (t / "exp" / "0006-x.md").write_text("- status: draft\n- grid size: 12\n")
    assert cli.main(argv(t, exp="0006")) == 2
    assert "REFUSED" in capsys.readouterr().err and not (t / "g.json").exists()


def test_refuses_overwrite(env):
    t, _ = env
    assert cli.main(argv(t)) == 0
    assert cli.main(argv(t)) == 2


def test_expand_and_bad_specs(env):
    t, _ = env
    spec = grid.load_spec(t / "spec.yaml")
    assert len(grid.expand(spec)) == 12
    with pytest.raises(grid.GridError):
        grid.load_spec({**yaml.safe_load((t / "spec.yaml").read_text()), "dials": {"bogus": [1]}})


def test_verdict_gate():
    b = {"total_return": 0.5, "max_drawdown": 0.4}
    assert grid.verdict({"total_return": 0.5, "max_drawdown": 0.3}, b)["gate_pass"]
    assert not grid.verdict({"total_return": 0.49, "max_drawdown": 0.1}, b)["gate_pass"]
    assert not grid.verdict({"total_return": 0.9, "max_drawdown": 0.31}, b)["gate_pass"]


def test_grid_refuses_more_than_50_combinations():
    import pytest
    from engine import grid
    spec = {"x": 1}
    orig = grid.expand
    grid.expand = lambda s: [{}] * (grid.MAX_COMBOS + 1)
    try:
        with pytest.raises(ValueError, match="ADR-0024"):
            grid.run_grid(spec)
    finally:
        grid.expand = orig


def test_after_tax_column_and_tax_dial(env):
    t, _ = env
    assert cli.main(argv(t)) == 0
    r = json.loads((t / "g.json").read_text())
    rate = yaml.safe_load(open(COSTS_PATH))["short_term_tax_rate"]
    assert r["tax_dial"]["default"] == rate and r["tax_dial"]["min"] == 0.0
    for x in r["results"]:
        m = x["metrics"]
        expect = (m["end_equity"] - rate * max(0.0, m["realised_pnl"])) / m["start_equity"] - 1
        assert m["after_tax_total_return"] == pytest.approx(expect)
        assert m["after_tax_total_return"] <= m["total_return"] + 1e-12
    trend = [x for x in r["results"] if x["combo"]["strategy"] != "buyhold"]
    assert any(x["metrics"]["realised_pnl"] != 0 for x in trend)


def test_weekly_strategy_and_montecarlo_view(env):
    t, _ = env
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    raw["strategies"] = [{"name": "trend_weekly", "weeks": [10]}]
    raw["dials"] = {}
    raw["montecarlo"] = {"n": 50, "block": 21, "seed": 1}
    r = grid.run_grid(grid.load_spec(raw))
    assert r["dials"]["strategy"] == ["trendw10"]
    (x,) = r["results"]
    assert x["combo"]["weeks"] == 10 and x["metrics"]["trades"] > 0
    mc = x["montecarlo"]
    assert mc["n"] == 50 and 0.0 <= mc["gate_pass_rate"] <= 1.0
    again = grid.run_grid(grid.load_spec(raw))["results"][0]["montecarlo"]
    assert again == mc                                   # seeded: same output
    with pytest.raises(grid.GridError):
        grid.load_spec({**raw, "strategies": [{"name": "trend_weekly", "weeks": []}]})
    with pytest.raises(grid.GridError):
        grid.load_spec({**raw, "montecarlo": {"n": "x"}})


def test_rotate_out_and_crypto_on_benchmark_dates(env):
    from datetime import timedelta
    from synth import write_csv
    t, dates = env
    write_csv(t / "ief.csv", dates, [50 + (i % 7) * 0.1 for i in range(len(dates))])
    days = [dates[0] + timedelta(days=i) for i in range((dates[-1] - dates[0]).days + 1)]   # 7 days a week
    write_csv(t / "btc.csv", days, [1000 + (i % 300) * 2 + i * 0.5 for i in range(len(days))])
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    raw["symbols"] = ["SPY", "BTC/USD"]
    raw["csv"] = {"SPY": str(t / "spy.csv"), "IEF": str(t / "ief.csv"), "BTC/USD": str(t / "btc.csv")}
    raw["benchmark"] = {"symbol": "SPY", "csv": str(t / "spy.csv")}
    raw["strategies"] = [{"name": "trend", "months": [3], "out": "IEF"}, {"name": "buyhold"}]
    raw["dials"] = {}
    lim = yaml.safe_load((t / "limits.yaml").read_text())
    lim["crypto_exempt_symbols"] = ["BTC/USD"]
    (t / "limits.yaml").write_text(yaml.safe_dump(lim))
    with pytest.raises(grid.GridError):                    # BTC rotating into IEF mixes asset classes
        grid.run_grid(grid.load_spec(raw))
    raw["symbols"] = ["SPY"]
    r = grid.run_grid(grid.load_spec(raw))
    (rot,) = [x for x in r["results"] if x["combo"].get("out") == "IEF"]
    assert rot["metrics"]["trades"] > 0 and r["dials"]["strategy"] == ["trend3>IEF", "buyhold"]
    raw["symbols"] = ["BTC/USD"]
    raw["strategies"] = [{"name": "buyhold"}]
    r = grid.run_grid(grid.load_spec(raw))
    m = r["results"][0]["metrics"]
    assert m["trades"] == 1 and m["refusals"] == 0
    with pytest.raises(grid.GridError):
        grid.load_spec({**raw, "strategies": [{"name": "trend", "months": [3], "out": "TLT"}]})


def test_keep_curves_weekly_with_holdings(env):
    t, _ = env
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    raw["strategies"] = [{"name": "trend", "months": [3]}]
    raw["dials"] = {}
    (x,) = grid.run_grid(grid.load_spec(raw), keep_curves=True)["results"]
    c = x["curve"]
    assert c[0][3] == "cash" and {h for *_, h in c} >= {"cash", "SPY"}
    assert c[-1][1] == pytest.approx(x["metrics"]["end_equity"], abs=0.01)
    assert all(c[i][0] < c[i + 1][0] for i in range(len(c) - 1))


def test_tsmom_and_vol_target_in_grid(env):
    t, _ = env
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    raw["strategies"] = [{"name": "tsmom", "months": [3]}, {"name": "buyhold", "vol_target": 0.15},
                         {"name": "trend_weekly", "weeks": [10], "vol_target": 0.15}]
    raw["dials"] = {}
    r = grid.run_grid(grid.load_spec(raw))
    assert r["dials"]["strategy"] == ["tsmom3", "buyhold+vt15", "trendw10+vt15"]
    assert [x["combo"].get("vol_target") for x in r["results"]] == [None, 0.15, 0.15]
    assert all(x["metrics"]["refusals"] == 0 for x in r["results"])
    with pytest.raises(grid.GridError):
        grid.load_spec({**raw, "strategies": [{"name": "buyhold", "vol_target": 5}]})


def test_calendar_false_loads_saturday_bars(tmp_path):
    rows = ["date,open,high,low,close,volume"]
    import datetime as dt
    d, px = dt.date(1930, 1, 2), 100.0
    while d < dt.date(1934, 12, 31):
        if d.weekday() < 6:
            rows.append(f"{d},{px:.4f},{px*1.001:.4f},{px:.4f},{px*1.001:.4f},0"); px *= 1.001
        d += dt.timedelta(days=1)
    f = tmp_path / "m.csv"; f.write_text("\n".join(rows) + "\n")
    raw = {"symbols": ["SPY"], "csv": {"SPY": str(f)}, "benchmark": {"symbol": "SPY", "csv": str(f)},
           "window": {"start": "1930-01-02", "end": "1934-12-31"}, "holdout_years": 2,
           "strategies": [{"name": "buyhold"}], "dials": {}}
    with pytest.raises(Exception):
        grid.run_grid(grid.load_spec(raw))
    r = grid.run_grid(grid.load_spec({**raw, "calendar": False}))
    assert r["results"][0]["metrics"]["refusals"] == 0
    with pytest.raises(grid.GridError):
        grid.load_spec({**raw, "calendar": "no"})
