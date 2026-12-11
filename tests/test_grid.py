import json
import os
import sys
from datetime import date

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import run_grid as cli  # noqa: E402

from engine import grid
from engine.data import DataError
from helpers import COSTS_PATH, relaxed_limits
from synth import weekdays, write_csv


# The grid's loss basket redraws every result's curve 200 times (the spec's `loss_bootstrap` n, default 200) and that
# is more than half the time of a run. Only the `loss_basket` key reads those draws, and no test in this file reads
# that key, so `env` (used by the tests below) asks for ONE draw. `default_env` keeps the default 200 and carries the
# one test of the whole CLI run (shape, files, the message), so the default path still runs end to end in this file.
FAST_BOOT = {"n": 1}


def _build_env(tmp_path, boot):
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
    if boot:
        spec["loss_bootstrap"] = dict(boot)
    (tmp_path / "spec.yaml").write_text(yaml.safe_dump(spec))
    (tmp_path / "exp" / "0003-grid.md").write_text("- id: 0003\n- status: shakedown\n- grid size: 12\n")
    return tmp_path, dates


@pytest.fixture
def env(tmp_path):
    return _build_env(tmp_path, FAST_BOOT)


@pytest.fixture(scope="module")
def default_env(tmp_path_factory):
    """The same data and spec with the default loss bootstrap, built once; read-only for the tests that use it."""
    return _build_env(tmp_path_factory.mktemp("grid_default_env"), None)


@pytest.fixture(scope="module")
def default_cli_run(default_env):
    """One run of the CLI on `default_env`: its return code, the text it printed, the output file's text and whether
    limits.yaml is as it was. The tests that read it parse the text afresh, so none can alter another's view."""
    import contextlib
    import io
    t, _ = default_env
    before = (t / "limits.yaml").read_text()
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.main(argv(t))
    return {"rc": rc, "stdout": out.getvalue(), "stderr": err.getvalue(), "json": (t / "g.json").read_text(),
            "limits_unchanged": (t / "limits.yaml").read_text() == before}


def argv(t, out="g.json", exp="0003"):
    return ["--spec", str(t / "spec.yaml"), "--experiment", exp, "--out", str(t / out),
            "--experiments-dir", str(t / "exp")]


def test_runs_counts_attempts_and_json_shape(default_cli_run):
    assert default_cli_run["rc"] == 0
    assert default_cli_run["limits_unchanged"]
    r = json.loads(default_cli_run["json"])
    assert set(r) - set(PINS) == {"meta", "dials", "tax_dial", "results", "best"}     # PINS: 18.9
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


def test_refuses_overwrite(default_env, default_cli_run):
    t, _ = default_env
    assert default_cli_run["rc"] == 0                    # the first run, made once for this file: it wrote g.json
    assert (t / "g.json").exists()
    assert cli.main(argv(t)) == 2                        # a second run to the same output file is refused
    assert (t / "g.json").read_text() == default_cli_run["json"]     # and the file is as the first run left it


def test_expand_and_bad_specs(env):
    t, _ = env
    spec = grid.load_spec(t / "spec.yaml")
    assert len(grid.expand(spec)) == 12
    with pytest.raises(grid.GridError):
        grid.load_spec({**yaml.safe_load((t / "spec.yaml").read_text()), "dials": {"bogus": [1]}})


def test_verdict_gate():
    b = {"total_return": 0.5, "max_drawdown": 0.4, "cvar95": 0.02}
    assert grid.verdict({"total_return": 0.5, "max_drawdown": 0.3, "cvar95": 0.015}, b)["gate_pass"]
    assert not grid.verdict({"total_return": 0.49, "max_drawdown": 0.1, "cvar95": 0.01}, b)["gate_pass"]
    assert not grid.verdict({"total_return": 0.9, "max_drawdown": 0.31, "cvar95": 0.01}, b)["gate_pass"]


def test_after_tax_column_and_tax_dial(default_cli_run):
    assert default_cli_run["rc"] == 0
    r = json.loads(default_cli_run["json"])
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


# ---- 14.4: the doubled-cost run and the fragile mark (plan/14, acceptance A2) ----------------------

# Every key the output had before chunk 14.4. The chunk adds `cost_model` to meta and `stressed`, `fragile`
# and `costs_used` to each result, and changes nothing else.
META_KEYS = ["attempt_count", "capital", "experiment", "gate", "grid_size", "holdout_starts_after",
             "holdout_untouched", "holdout_years", "note", "symbols", "tuning_end", "verdict_label",
             "window_end_full", "window_start"]
METRIC_KEYS = ["after_tax_total_return", "benchmark_cagr", "benchmark_max_drawdown", "benchmark_total_return",
               "cagr", "dd_ratio", "drawdown_ok", "end", "end_equity", "gate_pass", "max_drawdown", "realised_pnl",
               "refusals", "return_diff", "return_ok", "shortfall", "start", "start_equity", "total_return",
               "trades", "verdict_label"]
NEW_RESULT_KEYS = ["costs_used", "fragile", "stressed"]
SPEC18_META = ["loss_bootstrap"]                   # added by plan spec 18; checked in their own tests
SPEC18_RESULT = ["loss_basket"]
PINS = ["data_sha256", "engine_commit", "engine_dirty", "limits_version"]      # 18.9, the CLI file only
SPEC18_METRICS = ["benchmark_cvar95", "cvar95", "cvar_ok", "cvar_ratio"]


def old_fields(r):
    """The output as text with the keys of chunk 14.4 taken out, after checking they are the only new ones."""
    r = json.loads(json.dumps(r))
    assert sorted(r) == ["best", "dials", "meta", "results", "tax_dial"]
    for k in SPEC18_META:
        r["meta"].pop(k, None)
    assert sorted(r["meta"]) == sorted(META_KEYS + ["cost_model"])
    del r["meta"]["cost_model"]
    for x in r["results"]:
        for k in SPEC18_RESULT:
            x.pop(k, None)
        for k in SPEC18_METRICS:
            x["metrics"].pop(k, None)
        assert sorted(x["metrics"]) == METRIC_KEYS
        assert sorted(set(x) - {"montecarlo", "curve"}) == sorted(["combo", "metrics"] + NEW_RESULT_KEYS)
        for k in NEW_RESULT_KEYS:
            del x[k]
    for k in SPEC18_METRICS:
        r["best"]["metrics"].pop(k, None)
    assert sorted(r["best"]) == ["by", "combo", "metrics", "verdict_label"] and sorted(r["best"]["metrics"]) == METRIC_KEYS
    return json.dumps(r, indent=1, sort_keys=True)


def _costs_without_sell_fees(folder):
    """The repo's costs file less its `sell_fees` section (33.2), written to `folder`: the stored rows and the old
    three-key loop were made without it. Returns the path."""
    from engine.broker import load_costs
    c = {k: v for k, v in load_costs(COSTS_PATH).items() if k != "sell_fees"}
    p = folder / "costs-no-sell-fees.yaml"
    p.write_text(yaml.safe_dump(c), encoding="utf-8")
    return str(p)


def write_variants_before_14_4(tmp, combo, spec, base_limits, base_costs):
    """engine.grid._write_variants as it was before chunk 14.4, word for word: its own three-key loop."""
    import copy
    from pathlib import Path
    lim = copy.deepcopy(base_limits)
    for k in grid.LIMIT_DIALS:
        if k in combo:
            lim[k] = combo[k]
    if "daily_loss_stop_pct" in combo:
        lim.pop("daily_loss_stop_usd", None)
    if "max_order_pct" in combo:
        lim.pop("max_order_usd", None)
    cost = dict(base_costs)
    m = combo.get("cost_multiplier", 1.0)
    for k in ("half_spread_bps", "slippage_bps", "commission_usd"):
        cost[k] = cost[k] * m
    lp, cp = Path(tmp) / "limits.yaml", Path(tmp) / "costs.yaml"
    lp.write_text(yaml.safe_dump(lim), encoding="utf-8")
    cp.write_text(yaml.safe_dump(cost), encoding="utf-8")
    return lp, cp


def test_each_result_has_the_doubled_run_and_the_output_names_its_costs(env):
    from engine.broker import COST_MODEL, load_costs, scale_costs
    t, _ = env
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    raw["dials"] = {"cost_multiplier": [1, 2]}
    r = grid.run_grid(grid.load_spec(raw))
    assert r["meta"]["cost_model"] == COST_MODEL == 2
    base = load_costs(COSTS_PATH)
    by = {(x["combo"]["strategy"], x["combo"].get("months"), x["combo"]["cost_multiplier"]): x for x in r["results"]}
    assert len(by) == 6
    for (strat, months, cm), x in by.items():
        st, m = x["stressed"], x["metrics"]
        assert list(st) == ["cost_multiplier", "total_return", "max_drawdown", "benchmark_return", "beats_return"]
        assert st["cost_multiplier"] == 2
        assert st["benchmark_return"] == m["benchmark_total_return"]     # the frictionless curve, both times
        assert st["beats_return"] is (st["total_return"] >= st["benchmark_return"])
        assert x["fragile"] is ((not st["beats_return"]) if m["return_ok"] else None)
        assert x["costs_used"] == scale_costs(base, cm)                  # after the combination's own multiplier
        assert st["total_return"] < m["total_return"]
    for strat, months in (("buyhold", None), ("trend", 3), ("trend", 6)):
        one, two = by[(strat, months, 1)], by[(strat, months, 2)]
        # the doubled run of a combination doubles that combination's own costs: 1x doubled is the 2x combination
        assert one["stressed"]["total_return"] == two["metrics"]["total_return"]
        assert one["stressed"]["max_drawdown"] == two["metrics"]["max_drawdown"]
        assert two["stressed"]["total_return"] < one["stressed"]["total_return"]      # 4x the base costs
    assert json.loads(json.dumps(r["results"][0]["costs_used"])) == base             # 1x: the file as loaded


def test_doubled_run_is_not_an_attempt_and_grid_size_is_unchanged(env, default_cli_run, monkeypatch):
    t, _ = env
    spec = grid.load_spec(t / "spec.yaml")
    calls, real = [], grid.run
    monkeypatch.setattr(grid, "run", lambda *a, **k: calls.append(1) or real(*a, **k))
    r = grid.run_grid(spec)
    assert len(calls) == 24                                              # every combination ran twice
    assert r["meta"]["attempt_count"] == r["meta"]["grid_size"] == len(r["results"]) == len(grid.expand(spec)) == 12
    assert cli.GRID_SIZE.search((t / "exp" / "0003-grid.md").read_text()).group(1) == "12"
    assert default_cli_run["rc"] == 0                                    # the registered size still matches (the CLI run
    assert json.loads(default_cli_run["json"])["meta"]["attempt_count"] == 12   # made once for this file, same data)


def test_holdout_check_runs_on_the_doubled_run_too(env, monkeypatch):
    t, dates = env
    spec = grid.load_spec(t / "spec.yaml")
    calls, real = [], grid.run

    def second_run_strays(*a, **k):
        calls.append(1)
        curve = real(*a, **k)
        if len(calls) == 2:                                              # the doubled run of the first combination
            curve = curve + [type("P", (), {"date": dates[-1], "equity": 1.0})()]
        return curve
    monkeypatch.setattr(grid, "run", second_run_strays)
    with pytest.raises(grid.HoldoutError, match="doubled"):
        grid.run_grid(spec)
    assert len(calls) == 2


def test_no_bar_after_the_tuning_end_reaches_either_run(env, monkeypatch):
    t, dates = env
    spec = grid.load_spec(t / "spec.yaml")
    te = grid.tuning_end_for(spec, dates)
    seen, real = [], grid.run

    def watch(strat, bars, *a, **k):
        seen.append(max(b.date for b in bars))
        return real(strat, bars, *a, **k)
    monkeypatch.setattr(grid, "run", watch)
    grid.run_grid(spec)
    assert len(seen) == 24 and max(seen) == te < dates[-1]


def test_existing_fields_are_byte_for_byte_what_the_three_key_loop_gave(env, monkeypatch):
    t, _ = env
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    raw["costs"] = _costs_without_sell_fees(t)       # the old three-key loop knew no sell_fees section (plan 33)
    specs = [raw,                                                        # whole multipliers 1 and 3
             {**raw, "dials": {}},                                       # no dial: the default multiplier
             {**raw, "dials": {"cost_multiplier": [1.0, 2.5]}, "montecarlo": {"n": 20, "block": 21, "seed": 3}}]
    now = [old_fields(grid.run_grid(grid.load_spec(s), experiment="0003", keep_curves=True)) for s in specs]
    monkeypatch.setattr(grid, "_write_variants", write_variants_before_14_4)
    then = [old_fields(grid.run_grid(grid.load_spec(s), experiment="0003", keep_curves=True)) for s in specs]
    assert now == then
    monkeypatch.undo()
    monkeypatch.setattr(grid, "STRESS_MULTIPLIER", 7)                    # another second run entirely
    r7 = grid.run_grid(grid.load_spec(raw), experiment="0003", keep_curves=True)
    assert old_fields(r7) == now[0] and r7["results"][0]["stressed"]["cost_multiplier"] == 7


@pytest.mark.parametrize("combo", [{}, {"cost_multiplier": 1}, {"cost_multiplier": 3}, {"cost_multiplier": 1.0},
                                   {"cost_multiplier": 2.5}])
def test_costs_variant_has_the_values_the_three_key_loop_wrote(env, tmp_path, combo):
    from engine.broker import load_costs
    from engine.governor import load_limits
    t, _ = env
    spec = grid.load_spec(t / "spec.yaml")
    limits, base = load_limits(spec["limits"]), load_costs(COSTS_PATH)
    kept = json.dumps(base, sort_keys=True)
    (tmp_path / "new").mkdir(), (tmp_path / "old").mkdir()
    lp, cp = grid._write_variants(tmp_path / "new", combo, spec, limits, base)
    lp0, cp0 = write_variants_before_14_4(tmp_path / "old", combo, spec, limits, base)
    assert json.dumps(base, sort_keys=True) == kept                      # the loaded costs are not altered
    assert lp.read_text() == lp0.read_text()
    new, old = load_costs(cp), load_costs(cp0)
    m = combo.get("cost_multiplier", 1)
    for k in ("half_spread_bps", "slippage_bps", "commission_usd", "short_term_tax_rate"):
        assert new[k] == old[k] and type(new[k]) is type(old[k])
    assert new["crypto"] == {k: v * m for k, v in base["crypto"].items()}             # the one change: see below
    if m == 1:
        assert new == old == base
    if "cost_multiplier" not in combo:
        assert cp.read_text() == cp0.read_text() and cp.read_text() == yaml.safe_dump(base)   # the same file


def crypto_spec(t, dates, dials):
    from datetime import timedelta
    days = [dates[0] + timedelta(days=i) for i in range((dates[-1] - dates[0]).days + 1)]   # 7 days a week
    write_csv(t / "btc.csv", days, [1000 + (i % 300) * 2 + i * 0.5 for i in range(len(days))])
    lim = yaml.safe_load((t / "limits.yaml").read_text())
    lim["crypto_exempt_symbols"] = ["BTC/USD"]
    (t / "limits.yaml").write_text(yaml.safe_dump(lim))
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    raw.update(symbols=["BTC/USD"], csv={"BTC/USD": str(t / "btc.csv")},
               benchmark={"symbol": "SPY", "csv": str(t / "spy.csv")},
               strategies=[{"name": "trend", "months": [3]}], dials=dials)
    return raw


def test_cost_multiplier_now_scales_the_crypto_section(env, monkeypatch):
    from engine.broker import load_costs
    t, dates = env
    raw = crypto_spec(t, dates, {"cost_multiplier": [1, 2]})
    base = load_costs(COSTS_PATH)["crypto"]
    one, two = grid.run_grid(grid.load_spec(raw))["results"]
    assert one["costs_used"]["crypto"] == base
    assert two["costs_used"]["crypto"] == {k: v * 2 for k, v in base.items()}
    assert one["metrics"]["trades"] > 2
    assert two["metrics"]["total_return"] < one["metrics"]["total_return"]
    assert one["stressed"]["total_return"] == two["metrics"]["total_return"]
    # before 14.4 the dial left the crypto section alone, so on a crypto grid it changed nothing
    monkeypatch.setattr(grid, "_write_variants", write_variants_before_14_4)
    was1, was2 = grid.run_grid(grid.load_spec(raw))["results"]
    assert was1["metrics"]["total_return"] == was2["metrics"]["total_return"] == one["metrics"]["total_return"]


def test_crypto_costs_that_cannot_be_doubled_refuse_the_grid(env):
    t, dates = env
    with pytest.raises(grid.GridError, match="cost"):
        grid.run_grid(grid.load_spec(crypto_spec(t, dates, {"cost_multiplier": [300]})))   # taker fee 7,500 bps, 15,000 doubled


def test_fragile_true_false_and_null_in_one_grid(tmp_path):
    dates = weekdays(date(2018, 1, 2), 1500)
    n = len(dates)
    # buy and hold of three made-up symbols against a benchmark that gains about 9.8% over the tuning window;
    # each buy costs 0.5% at the base costs and 1% at the doubled ones
    for name, slope in (("spy", 0.0100), ("aaa", 0.0110), ("bbb", 0.0200), ("ccc", 0.0050)):
        write_csv(tmp_path / f"{name}.csv", dates, [100 + slope * i for i in range(n)])
    lim = relaxed_limits()
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(lim))
    (tmp_path / "costs.yaml").write_text(yaml.safe_dump(
        {"half_spread_bps": 50.0, "slippage_bps": 0.0, "commission_usd": 0.0, "short_term_tax_rate": 0.24}))
    spec = grid.load_spec({
        "symbols": ["AAA", "BBB", "CCC"],
        "csv": {s: str(tmp_path / f"{s.lower()}.csv") for s in ("AAA", "BBB", "CCC")},
        "benchmark": {"symbol": "SPY", "csv": str(tmp_path / "spy.csv")},
        "window": {"start": "2018-01-02", "end": dates[-1].isoformat()},
        "strategies": [{"name": "buyhold"}], "dials": {},
        "limits": str(tmp_path / "limits.yaml"), "costs": str(tmp_path / "costs.yaml")})
    r = grid.run_grid(spec)
    a, b, c = r["results"]
    assert [x["combo"]["symbol"] for x in (a, b, c)] == ["AAA", "BBB", "CCC"]
    assert all(x["metrics"]["trades"] == 1 and x["metrics"]["refusals"] == 0 for x in (a, b, c))
    bench = a["metrics"]["benchmark_total_return"]
    # AAA leads by less than its doubled costs
    assert a["metrics"]["total_return"] >= bench > a["stressed"]["total_return"]
    assert a["metrics"]["return_ok"] is True and a["stressed"]["beats_return"] is False and a["fragile"] is True
    # BBB leads at both cost levels
    assert b["stressed"]["total_return"] >= bench
    assert b["metrics"]["return_ok"] is True and b["stressed"]["beats_return"] is True and b["fragile"] is False
    # CCC is behind at the base costs: no mark
    assert c["metrics"]["total_return"] < bench
    assert c["metrics"]["return_ok"] is False and c["fragile"] is None
    assert r["meta"]["attempt_count"] == r["meta"]["grid_size"] == 3
    assert all(x["costs_used"]["half_spread_bps"] == 50.0 for x in (a, b, c))


def test_run_grid_cli_writes_the_new_keys_and_says_how_many_are_fragile(default_cli_run):
    assert default_cli_run["rc"] == 0
    r = json.loads(default_cli_run["json"])
    assert set(r) - set(PINS) == {"meta", "dials", "tax_dial", "results", "best"}     # no other new top-level key
    assert r["meta"]["cost_model"] == 2
    assert all(set(NEW_RESULT_KEYS) <= set(x) for x in r["results"])
    assert sorted(r["best"]) == ["by", "combo", "metrics", "verdict_label"]
    n = sum(1 for x in r["results"] if x["fragile"])
    assert f"at 2x costs: {n} of 12 results fragile" in default_cli_run["stdout"]


def test_no_test_bar_reaches_the_holdout():
    # the made-up bars of this file end before the holdout (2024-12-03 to 2026-12-02) begins
    assert weekdays(date(2018, 1, 2), 1500)[-1] < date(2024, 12, 3)


def test_regime_strategy_in_grid(env):
    """Plan/19, chunk 19.3: a regime rule (engine/paper_rules.py, 19.2) can be the rule in use, so the daily loop's
    step 5 can backtest it on the tuning window like any other type."""
    t, _ = env
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    raw["strategies"] = [{"name": "regime", "regimes": [["up-volatile", "up-calm"], ["up-calm"]]},
                         {"name": "regime", "regimes": [["down-calm", "up-calm"]], "vol_target": 0.15}]
    raw["dials"] = {}
    spec = grid.load_spec(raw)
    assert grid.expand(spec) == [
        {"symbol": "SPY", "strategy": "regime", "regimes": ["up-calm", "up-volatile"]},
        {"symbol": "SPY", "strategy": "regime", "regimes": ["up-calm"]},
        {"symbol": "SPY", "strategy": "regime", "regimes": ["down-calm", "up-calm"], "vol_target": 0.15}]
    r = grid.run_grid(spec)
    assert r["dials"]["strategy"] == ["regimeup-calm+up-volatile", "regimeup-calm", "regimedown-calm+up-calm+vt15"]
    assert r["meta"]["attempt_count"] == 3 and r["meta"]["holdout_untouched"] is True
    assert all(x["metrics"]["end"] <= "2024-12-02" for x in r["results"])
    from engine import loop_log, paper_rules, trials
    for x in r["results"]:                       # each combo is a paper rule, keyed as the forward file keys it
        paper_rules.check({**x["combo"], "set_on": date(2026, 12, 4), "reason": "x"})
        assert trials.distinct_key(x["combo"]) == loop_log.rule_key(x["combo"])
    # the regime filter trades: not every result is plain buy-and-hold
    assert len({round(x["metrics"]["total_return"], 6) for x in r["results"]}) > 1


@pytest.mark.parametrize("bad", [{"name": "regime"}, {"name": "regime", "regimes": []},
                                 {"name": "regime", "regimes": [[]]}, {"name": "regime", "regimes": ["up-calm"]},
                                 {"name": "regime", "regimes": [["sideways"]]},
                                 {"name": "regime", "regimes": [["up-calm", "up-calm"]]},
                                 {"name": "regime", "regimes": [["up-calm"]], "out": "SPY"}])
def test_bad_regime_entries_refused(env, bad):
    t, _ = env
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    with pytest.raises(grid.GridError):
        grid.load_spec({**raw, "strategies": [bad]})


@pytest.mark.parametrize("mc", [{"block": 0}, {"n": 0}, {"n": 30000}])
def test_a27_bad_montecarlo_setting_refused_at_load(env, mc):
    t, _ = env
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    with pytest.raises(grid.GridError):
        grid.load_spec({**raw, "montecarlo": mc})


# --- plan 22.2: vol_step and vol_rebalance per strategy item ---
def _vt_raw(env, **item):
    t, _ = env
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    raw["strategies"] = [{"name": "buyhold", **item}]
    raw["dials"] = {}
    return raw


@pytest.mark.parametrize("key,bad", [("vol_step", 0), ("vol_step", -0.1), ("vol_step", 1.5), ("vol_step", True),
                                     ("vol_step", "0.5"), ("vol_step", None),
                                     ("vol_rebalance", "daily"), ("vol_rebalance", "Monthly"),
                                     ("vol_rebalance", True), ("vol_rebalance", 1), ("vol_rebalance", None)])
def test_vol_step_and_rebalance_bad_values_refused_naming_the_key(env, key, bad):
    with pytest.raises(grid.GridError, match=key):
        grid.load_spec(_vt_raw(env, vol_target=0.15, **{key: bad}))


@pytest.mark.parametrize("key,val", [("vol_step", 0.5), ("vol_rebalance", "monthly")])
def test_vol_step_and_rebalance_refused_without_vol_target(env, key, val):
    with pytest.raises(grid.GridError, match=key):
        grid.load_spec(_vt_raw(env, **{key: val}))


def test_vol_step_and_rebalance_ride_the_combination_only_when_set(env):
    t, _ = env
    raw = _vt_raw(env)
    raw["strategies"] = [{"name": "buyhold", "vol_target": 0.15},
                         {"name": "buyhold", "vol_target": 0.15, "vol_step": 0.5},
                         {"name": "buyhold", "vol_target": 0.15, "vol_rebalance": "monthly"},
                         {"name": "buyhold", "vol_target": 0.15, "vol_step": 1, "vol_rebalance": "weekly"}]
    cs = grid.expand(grid.load_spec(raw))
    base = {"symbol": "SPY", "strategy": "buyhold", "vol_target": 0.15}
    assert cs == [base, {**base, "vol_step": 0.5}, {**base, "vol_rebalance": "monthly"},
                  {**base, "vol_step": 1, "vol_rebalance": "weekly"}]


def test_expand_of_a_spec_without_the_new_keys_is_unchanged(env):
    t, _ = env
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    raw["strategies"] = [{"name": "buyhold", "vol_target": 0.15}, {"name": "trend", "months": [3], "vol_target": 0.2},
                         {"name": "tsmom", "months": [12]}]
    raw["dials"] = {"cost_multiplier": [1, 2]}
    cs = grid.expand(grid.load_spec(raw))
    assert cs == [
        {"symbol": "SPY", "strategy": "buyhold", "vol_target": 0.15, "cost_multiplier": 1},
        {"symbol": "SPY", "strategy": "buyhold", "vol_target": 0.15, "cost_multiplier": 2},
        {"symbol": "SPY", "strategy": "trend", "months": 3, "vol_target": 0.2, "cost_multiplier": 1},
        {"symbol": "SPY", "strategy": "trend", "months": 3, "vol_target": 0.2, "cost_multiplier": 2},
        {"symbol": "SPY", "strategy": "tsmom", "months": 12, "cost_multiplier": 1},
        {"symbol": "SPY", "strategy": "tsmom", "months": 12, "cost_multiplier": 2}]


def test_vol_step_and_rebalance_reach_the_strategy(env, monkeypatch):
    seen = []
    real = grid.VolTarget

    def spy(*a, **kw):
        seen.append(kw)
        return real(*a, **kw)
    monkeypatch.setattr(grid, "VolTarget", spy)
    raw = _vt_raw(env)
    raw["strategies"] = [{"name": "buyhold", "vol_target": 0.15},
                         {"name": "buyhold", "vol_target": 0.15, "vol_step": 0.5, "vol_rebalance": "monthly"}]
    r = grid.run_grid(grid.load_spec(raw))
    assert any(k.get("step") == 0.5 and k.get("rebalance") == "monthly" for k in seen)
    assert any("step" not in k and "rebalance" not in k for k in seen)
    assert r["dials"]["strategy"] == ["buyhold+vt15", "buyhold+vt15+step50+monthly"]


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_stored_grid_0014_qqq_vol_target_row_reproduces_exactly(tmp_path):
    """A2: a spec with neither new key gives the stored row, over the stored data."""
    stored = json.load(open(os.path.join(ROOT, "results", "grid-0014.json")))["results"][3]
    spec = grid.load_spec({
        "symbols": ["QQQ"], "csv": {"QQQ": "data/verified/qqq_daily.csv"},
        "benchmark": {"symbol": "SPY", "csv": "data/verified/spy_daily.csv"},
        "window": {"start": "2016-01-04", "end": "2026-12-02"}, "holdout_years": 2, "capital": 2000,
        "limits": "config/limits.yaml", "costs": _costs_without_sell_fees(tmp_path),   # row made before cost model 2
        "loss_bootstrap": FAST_BOOT,                                         # the compared figures do not read it
        "strategies": [{"name": "buyhold", "vol_target": 0.15}], "dials": {"cost_multiplier": [1]}}, root=ROOT)
    (x,) = grid.run_grid(spec)["results"]
    assert x["combo"] == stored["combo"] == {"cost_multiplier": 1, "strategy": "buyhold", "symbol": "QQQ", "vol_target": 0.15}
    for k in ("total_return", "max_drawdown", "trades", "after_tax_total_return"):
        assert x["metrics"][k] == stored["metrics"][k], k
    assert (x["metrics"]["total_return"], x["metrics"]["max_drawdown"], x["metrics"]["trades"],
            x["metrics"]["after_tax_total_return"]) == (2.2121466016380404, 0.1788737863145502, 116, 1.7317999537241713)


def test_experiment_0028_specs_and_entry_agree():
    """plan 22.3: the two registered spec files expand to the four stated rows, and the entry names them."""
    import re
    rows = [{}, {"vol_rebalance": "monthly"}, {"vol_step": 0.5}, {"vol_step": 0.5, "vol_rebalance": "monthly"}]
    base = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15, "cost_multiplier": 1}
    entry = open(os.path.join(ROOT, "docs", "experiments", "0028-turnover-dial-vol-target.md"), encoding="utf-8").read()
    for name, start in (("2026-12-09a-grid.yaml", date(2016, 1, 4)),
                                    ("2026-12-09b-grid.yaml", date(1987, 1, 2))):
        spec = grid.load_spec(os.path.join(ROOT, "docs", "checkins", name), root=ROOT)
        assert spec["start"] == start and spec["holdout_years"] == 2
        assert grid.expand(spec) == [{**base, **r} for r in rows]
        assert f"docs/checkins/{name}" in entry
    m = re.search(r"grid size:\s*(\d+)", entry)
    assert m and int(m.group(1)) == 4
    for needle in ("V1", "V2", "V3", "attempt count so far: 171", "Kill line", "confidence 50", "ADR-0025"):
        assert needle in entry
    assert re.search(r"^- status: (shakedown|counts)\b", entry, re.M)


# ---- 26.23 (A53, D87): a repeated strategy entry or dial value is refused at load, not counted twice ----

def _dup_raw(t, **kw):
    return {**yaml.safe_load((t / "spec.yaml").read_text()), **kw}


@pytest.mark.parametrize("strategies, named", [
    ([{"name": "buyhold"}, {"name": "buyhold"}], "buyhold"),                                    # the audit's c07
    ([{"name": "trend", "months": [6, 6]}], "trend"),
    ([{"name": "trend", "months": [3, 6]}, {"name": "trend", "months": [6, 9]}], "trend"),
    ([{"name": "trend_weekly", "weeks": [26, 26]}], "trend_weekly"),
    ([{"name": "tsmom", "months": [12]}, {"name": "tsmom", "months": [12]}], "tsmom"),
    ([{"name": "buyhold", "vol_target": 0.15}, {"name": "buyhold", "vol_target": 0.15}], "buyhold"),
    ([{"name": "regime", "regimes": [["up-calm", "down-calm"], ["down-calm", "up-calm"]]}], "regime"),
])
def test_a_repeated_strategy_entry_is_refused_at_load_and_named(env, strategies, named):
    t, _ = env
    with pytest.raises(grid.GridError) as e:
        grid.load_spec(_dup_raw(t, strategies=strategies))
    assert named in str(e.value) and "more than once" in str(e.value)


def test_a_repeated_dial_value_or_symbol_is_refused_at_load(env):
    t, _ = env
    for dials in ({"max_position_pct": [25, 25]}, {"cost_multiplier": [1, 1.0]}):
        with pytest.raises(grid.GridError) as e:
            grid.load_spec(_dup_raw(t, dials=dials))
        assert "duplicate" in str(e.value) and list(dials)[0] in str(e.value)
    with pytest.raises(grid.GridError) as e:
        grid.load_spec(_dup_raw(t, symbols=["SPY", "SPY"], csv={"SPY": str(t / "spy.csv")}))
    assert "SPY" in str(e.value) and "more than once" in str(e.value)


def test_a_spec_without_a_repeat_expands_to_the_same_combinations_in_the_same_order(env):
    t, _ = env
    spec = grid.load_spec(t / "spec.yaml")
    combos = grid.expand(spec)
    assert len(combos) == 12
    assert [(c["strategy"], c.get("months")) for c in combos[:4]] == [
        ("buyhold", None)] * 4
    assert len({json.dumps(c, sort_keys=True) for c in combos}) == 12
    again = grid.expand(grid.load_spec(_dup_raw(t)))
    assert again == combos


# ---- 26.19: a grid that mixes two known, different bar adjustments is refused (A43) -------------------

def adjusted_spec(env, adjustments):
    """The env's SPY file plus QQQ, IEF and a benchmark file, each given an adjustment (None: no meta)."""
    t, dates = env
    raw = yaml.safe_load((t / "spec.yaml").read_text())
    raw["symbols"] = ["SPY", "QQQ"]
    write_csv(t / "qqq.csv", dates, [200 + (i % 50) * 0.2 for i in range(len(dates))])
    write_csv(t / "ief.csv", dates, [50 + (i % 7) * 0.1 for i in range(len(dates))])
    write_csv(t / "bench.csv", dates, [100 + i * 0.02 for i in range(len(dates))])
    raw["csv"] = {"SPY": str(t / "spy.csv"), "QQQ": str(t / "qqq.csv"), "IEF": str(t / "ief.csv")}
    raw["benchmark"] = {"symbol": "SPY", "csv": str(t / "bench.csv")}
    raw["strategies"] = [{"name": "trend", "months": [3], "out": "IEF"}]
    raw["dials"] = {}
    for name, adj in adjustments.items():
        if adj is not None:
            (t / f"{name}.meta.json").write_text(json.dumps({"adjustment": adj}))
    return grid.load_spec(raw)


@pytest.mark.parametrize("who", [("spy", "qqq"), ("spy", "bench"), ("qqq", "ief")])
def test_a43_a_grid_mixing_all_and_raw_is_refused_naming_the_files(env, who):
    spec = adjusted_spec(env, {who[0]: "all", who[1]: "raw"})
    t, _ = env
    with pytest.raises(DataError) as e:
        grid.run_grid(spec)
    msg = str(e.value)
    assert str(t / f"{who[0]}.csv") in msg and str(t / f"{who[1]}.csv") in msg


def test_a43_one_adjustment_and_files_with_no_meta_run(env):
    spec = adjusted_spec(env, {"spy": "all", "qqq": "all", "ief": None, "bench": None})
    assert grid.run_grid(spec)["results"]
    t, _ = env
    for name in ("qqq", "spy"):
        (t / f"{name}.meta.json").unlink()
    spec = adjusted_spec(env, {"spy": "raw"})                               # one known, the rest unknown
    assert grid.run_grid(spec)["results"]


# ---- 32.3 (table 32.3, rows grid#231 ... #228): made-up bars, a small window, no real file ---------------------

MU3_START = date(2018, 1, 2)


@pytest.fixture
def mu3(tmp_path):
    """Three made-up symbols over the same 90 sessions: SPY (the benchmark), UP (it rises twice as fast) and DOWN (it
    falls), a limits file and a spec builder. The window ends in 2020, so the tuning window runs to 2018-12-31 and
    holds all 90 sessions."""
    ds = weekdays(MU3_START, 90)
    write_csv(tmp_path / "spy.csv", ds, [100 + i * 0.5 for i in range(90)])
    write_csv(tmp_path / "up.csv", ds, [100 + i * 1.0 for i in range(90)])
    write_csv(tmp_path / "down.csv", ds, [100 - i * 0.4 for i in range(90)])
    lim = relaxed_limits()
    lim.pop("daily_loss_stop_usd")
    lim["daily_loss_stop_pct"] = 50
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(lim))

    def raw(**kw):
        base = {"symbols": ["UP"], "csv": {"UP": str(tmp_path / "up.csv"), "DOWN": str(tmp_path / "down.csv")},
                "benchmark": {"symbol": "SPY", "csv": str(tmp_path / "spy.csv")},
                "window": {"start": "2018-01-02", "end": "2020-12-31"}, "strategies": [{"name": "buyhold"}],
                "limits": str(tmp_path / "limits.yaml"), "costs": COSTS_PATH}
        base.update(kw)
        return base
    return tmp_path, ds, raw


def test_mu3_grid_231_a_window_ending_on_a_leap_day_stops_two_years_earlier(mu3):
    _, _, raw = mu3
    bars = weekdays(date(2020, 1, 2), 1300)                                  # to about the end of 2024
    spec = grid.load_spec(raw(window={"start": "2020-01-02", "end": "2024-02-29"}))
    # 2024-02-29 minus two years has no 02-29, so the 28th: 2022-02-28, a Monday and a session. The mutant
    # adds the years (2026-02-28), and the cut is then the last tuning day, 2024-12-02.
    assert grid.tuning_end_for(spec, bars) == date(2022, 2, 28)
    spec = grid.load_spec(raw(window={"start": "2020-01-02", "end": "2024-03-01"}))
    assert grid.tuning_end_for(spec, bars) == date(2022, 3, 1)               # an ordinary date: the same day, two years back
    spec = grid.load_spec(raw(window={"start": "2020-01-02", "end": "2024-02-29"}, holdout_years=3))
    assert grid.tuning_end_for(spec, bars) == date(2021, 2, 26)              # three years back is 2021-02-28, a Sunday: Friday


def test_mu3_grid_51_a_date_object_in_a_spec_is_kept_as_the_date(mu3):
    _, _, raw = mu3
    spec = grid.load_spec(raw(window={"start": date(2018, 1, 2), "end": date(2020, 12, 31)}))
    assert spec["start"] == date(2018, 1, 2) and spec["end"] == date(2020, 12, 31)
    spec = grid.load_spec(raw(window={"start": "2018-01-02", "end": "2020-12-31"}))
    assert spec["start"] == date(2018, 1, 2) and spec["end"] == date(2020, 12, 31)
    with pytest.raises(grid.GridError, match="not an ISO date"):
        grid.load_spec(raw(window={"start": "2018-13-02", "end": "2020-12-31"}))


@pytest.mark.parametrize("bad", [-1, -0.5, float("nan"), True, False, "25", None, [25]])
def test_mu3_grid_55_105_106_a_bad_dial_value_is_refused_naming_the_dial(mu3, bad):
    _, _, raw = mu3
    with pytest.raises(grid.GridError, match="dial max_position_pct: bad value"):
        grid.load_spec(raw(dials={"max_position_pct": [50, bad]}))
    grid.load_spec(raw(dials={"max_position_pct": [0, 50, 100.0]}))          # zero, an int and a float are fine


def test_mu3_grid_27_57_a_repeated_dial_value_is_refused_and_not_counted_as_two_attempts(mu3):
    _, _, raw = mu3
    for vals in ([25, 25], [1, 1.0], [10, 20, 10]):
        with pytest.raises(grid.GridError, match="dial max_position_pct: duplicate values"):
            grid.load_spec(raw(dials={"max_position_pct": vals}))
    spec = grid.load_spec(raw(dials={"max_position_pct": [25, 50]}))
    assert len(grid.expand(spec)) == 2                                       # one attempt per value


def test_mu3_grid_30_61_an_unknown_spec_key_is_refused_and_named(mu3):
    _, _, raw = mu3
    with pytest.raises(grid.GridError, match=r"unknown spec keys: \['holdout_year'\]"):
        grid.load_spec(raw(holdout_year=3))
    with pytest.raises(grid.GridError, match=r"unknown spec keys: \['dail', 'extra'\]"):
        grid.load_spec(raw(extra=1, dail={}))


@pytest.mark.parametrize("entry", [{"name": "tsmon", "months": [3]}, {"name": "Trend", "months": [3]}, {"months": [3]},
                                   {"name": None}, "buyhold", ["buyhold"], 3])
def test_mu3_grid_75_119_120_an_unknown_strategy_name_or_a_non_mapping_entry_is_refused(mu3, entry):
    _, _, raw = mu3
    with pytest.raises(grid.GridError, match="strategies: entries are"):
        grid.load_spec(raw(strategies=[entry]))
    grid.load_spec(raw(strategies=[{"name": "tsmom", "months": [3]}]))       # the spelling it was mistaken for is accepted


def test_mu3_grid_38_158_82_a_cost_multiplier_of_zero_or_less_is_refused(mu3):
    _, _, raw = mu3
    for vals in ([0], [1, 0], [0.0, 2], [-1], [1, -2.5]):
        with pytest.raises(grid.GridError):
            grid.load_spec(raw(dials={"cost_multiplier": vals}))
    with pytest.raises(grid.GridError, match="cost_multiplier must be > 0"):
        grid.load_spec(raw(dials={"cost_multiplier": [0]}))                  # zero passes the dial check; this refuses it
    grid.load_spec(raw(dials={"cost_multiplier": [0.5, 1, 3]}))


def test_mu3_grid_130_213_the_defaults_are_the_calendar_and_two_thousand_dollars(mu3):
    _, _, raw = mu3
    spec = grid.load_spec(raw())
    assert spec["calendar"] is True                                           # not written in docs/specs/grid.md; pinned as is
    assert spec["capital"] == 2000.0                                          # CHARTER s3 "Paper size" (ADR-0024)
    spec = grid.load_spec(raw(calendar=False, capital=5000))
    assert spec["calendar"] is False and spec["capital"] == 5000.0


def test_mu3_grid_136_a_drawdown_ratio_of_exactly_three_quarters_passes():
    # ADR-0035 and docs/specs/grid.md: dd_ratio <= 0.75. 0.375 / 0.5 is exactly 0.75 in binary.
    b = {"total_return": 0.5, "max_drawdown": 0.5, "cvar95": 0.02}
    at = grid.verdict({"total_return": 0.5, "max_drawdown": 0.375, "cvar95": 0.01}, b)
    assert at["dd_ratio"] == 0.75 and at["drawdown_ok"] is True and at["gate_pass"] is True
    over = grid.verdict({"total_return": 0.5, "max_drawdown": 0.376, "cvar95": 0.01}, b)
    assert over["dd_ratio"] == pytest.approx(0.752) and over["drawdown_ok"] is False and over["gate_pass"] is False


def test_mu3_grid_181_an_unreadable_cash_rate_file_refuses_the_grid(mu3):
    t, _, raw = mu3
    with pytest.raises(grid.GridError, match="cash_rate: "):
        grid.run_grid(grid.load_spec(raw(cash_rate=str(t / "no-such-rf.csv"))))
    (t / "bad-rf.csv").write_text("date,rf\n2018-01-02,0.05\n")               # five percent a day: not a daily rate
    with pytest.raises(grid.GridError, match="cash_rate: .*not a daily rate"):
        grid.run_grid(grid.load_spec(raw(cash_rate=str(t / "bad-rf.csv"))))


def test_mu3_grid_227_a_benchmark_that_does_not_cover_a_symbols_dates_is_refused_not_reused(mu3):
    t, ds, raw = mu3
    short = [d for d in ds if d != ds[40]]                                    # the benchmark lacks one session
    write_csv(t / "spy-gap.csv", short, [100 + i * 0.5 for i in range(len(short))])
    write_csv(t / "up-gap.csv", short, [100 + i for i in range(len(short))])   # UP trades on the benchmark's dates
    csv = {"UP": str(t / "up-gap.csv"), "DOWN": str(t / "down.csv")}          # DOWN trades on the session it lacks
    bench = {"symbol": "SPY", "csv": str(t / "spy-gap.csv")}
    spec = grid.load_spec(raw(symbols=["UP", "DOWN"], csv=csv, benchmark=bench))
    with pytest.raises(grid.GridError, match="benchmark does not cover DOWN dates"):
        grid.run_grid(spec)                                                   # the first symbol ran; the second is refused
    # the benchmark's gap is the first symbol's problem when it is listed first
    spec = grid.load_spec(raw(symbols=["DOWN", "UP"], csv=csv, benchmark=bench))
    with pytest.raises(grid.GridError, match="benchmark does not cover DOWN dates"):
        grid.run_grid(spec)


def test_mu3_grid_267_275_276_return_diff_and_shortfall_on_a_beating_and_a_trailing_rule(mu3):
    t, _, raw = mu3
    r = grid.run_grid(grid.load_spec(raw(symbols=["UP", "DOWN"])))
    up, down = (x["metrics"] for x in r["results"])
    assert r["results"][0]["combo"]["symbol"] == "UP" and r["results"][1]["combo"]["symbol"] == "DOWN"
    # the benchmark rose from 100 to 144.5 over the 90 sessions (no costs on it): the same return stands against both
    # rules; UP (100 -> 189) beats it by a wide margin and DOWN (100 -> 64.4) trails it
    assert up["benchmark_total_return"] == pytest.approx(down["benchmark_total_return"], abs=1e-12)
    assert 0.3 < up["benchmark_total_return"] < 0.5
    assert up["total_return"] > 0.6 and down["total_return"] < -0.2
    # beating: the difference is strategy minus benchmark, and nothing is short
    assert up["return_diff"] == pytest.approx(up["total_return"] - up["benchmark_total_return"], abs=1e-12)
    assert up["return_diff"] > 0.2 and up["shortfall"] == 0.0
    # trailing: the difference is negative, the shortfall is the benchmark minus the strategy, and positive
    assert down["return_diff"] == pytest.approx(down["total_return"] - down["benchmark_total_return"], abs=1e-12)
    assert down["return_diff"] < -0.5
    assert down["shortfall"] == pytest.approx(down["benchmark_total_return"] - down["total_return"], abs=1e-12)
    assert down["shortfall"] == pytest.approx(-down["return_diff"], abs=1e-12) and down["shortfall"] > 0.5


def test_mu3_grid_277_interest_is_added_to_the_pre_tax_figure(mu3):
    t, ds, raw = mu3
    (t / "rf.csv").write_text("date,rf\n" + "".join(f"{d.isoformat()},0.0004\n" for d in ds))      # 0.04% a day
    r = grid.run_grid(grid.load_spec(raw(cash_rate=str(t / "rf.csv"))))
    m = r["results"][0]["metrics"]
    # buy and hold sells nothing, so the realised P&L is 0 and the whole pre-tax figure is the interest on the
    # cash left over from whole-share buys; the 24% rate (config/costs.yaml) is charged on it: (end - 0.24 * interest) / start - 1.
    assert m["realised_pnl"] == 0 and m["cash_interest"] > 0
    expect = (m["end_equity"] - 0.24 * m["cash_interest"]) / m["start_equity"] - 1
    assert m["after_tax_total_return"] == pytest.approx(expect, abs=1e-12)
    assert m["after_tax_total_return"] < m["total_return"]                     # interest is taxed, so it is under the pre-tax figure


def test_mu3_grid_228_a_doubled_cost_run_on_other_dates_than_the_benchmark_is_refused(mu3, monkeypatch):
    _, _, raw = mu3
    spec = grid.load_spec(raw())
    calls, real = [], grid.run

    def second_run_is_short(*a, **k):
        calls.append(1)
        curve = real(*a, **k)
        return curve[:-1] if len(calls) == 2 else curve                       # the doubled run drops its last session
    monkeypatch.setattr(grid, "run", second_run_is_short)
    with pytest.raises(grid.GridError, match="the doubled-cost run of .* does not match the benchmark dates"):
        grid.run_grid(spec)
