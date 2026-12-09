import json
import os
import sys
from datetime import date

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import run_backtest as cli  # noqa: E402

from engine.ledger import Ledger
from helpers import COSTS_PATH, relaxed_limits
from synth import weekdays, write_csv


@pytest.fixture
def env(tmp_path):
    dates = weekdays(date(2019, 1, 1), 400)
    closes = [100 + i * 0.1 for i in range(400)]
    write_csv(tmp_path / "bars.csv", dates, closes)
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "exp").mkdir()
    return tmp_path


def args(env, name="r1", strategy="buyhold", *extra):
    return ["--csv", str(env / "bars.csv"), "--strategy", strategy, "--start", "2019-01-01",
            "--end", "2020-06-30", "--out", str(env / "results" / f"{name}.json"),
            "--limits", str(env / "limits.yaml"), "--costs", COSTS_PATH,
            "--experiments-dir", str(env / "exp"), *extra]


def test_refuses_unknown_experiment_and_writes_nothing(env, capsys):
    assert cli.main(args(env, "r1", "buyhold", "--experiment", "0007")) == 2
    assert "REFUSED" in capsys.readouterr().err
    assert not (env / "results").exists()


def test_refuses_template_and_malformed_ids_and_bad_status(env):
    (env / "exp" / "0000-template.md").write_text("- status: shakedown\n")
    assert cli.main(args(env, "a", "buyhold", "--experiment", "0000")) == 2
    assert cli.main(args(env, "b", "buyhold", "--experiment", "7")) == 2
    (env / "exp" / "0003-x.md").write_text("- status: draft\n")
    assert cli.main(args(env, "c", "buyhold", "--experiment", "0003")) == 2
    assert not (env / "results").exists()


def test_runs_with_registered_experiment(env, capsys):
    (env / "exp" / "0001-test.md").write_text("# Experiment 0001\n\n- id: 0001\n- status: shakedown\n")
    assert cli.main(args(env, "r1", "buyhold", "--experiment", "0001")) == 0
    out = capsys.readouterr().out
    assert "benchmark" in out and "Max drawdown" in out and "experiment 0001 (shakedown)" in out
    res = json.loads((env / "results" / "r1.json").read_text())
    assert res["experiment"] == "0001" and res["counts_as_result"] is False
    assert res["metrics"]["benchmark"]["total_return"] > 0 and res["fills"] == 1
    led = Ledger(env / "results" / "r1.ledger.jsonl")
    assert led.verify() == (True, None) and any(r["kind"] == "fill" for r in led)


def test_counts_status_is_recorded(env):
    (env / "exp" / "0002-c.md").write_text("- status: counts\n")
    assert cli.main(args(env, "r2", "trend", "--experiment", "0002")) == 0
    assert json.loads((env / "results" / "r2.json").read_text())["counts_as_result"] is True


def test_unregistered_run_is_labelled(env, capsys):
    assert cli.main(args(env, "r3")) == 0
    assert "UNREGISTERED" in capsys.readouterr().out


def test_refuses_to_overwrite_existing_results(env):
    assert cli.main(args(env, "r4")) == 0
    assert cli.main(args(env, "r4")) == 2


def test_small_order_cap_refuses_orders_and_says_so(env, capsys):
    import yaml
    lim = yaml.safe_load(open(os.path.join(os.path.dirname(COSTS_PATH), "limits.yaml")))
    lim.pop("max_order_pct", None)
    lim["max_order_usd"] = 200                      # far below a full-weight buy of the capital
    p = env / "small-cap-limits.yaml"
    p.write_text(yaml.safe_dump(lim))
    a = args(env, "r5")
    a[a.index("--limits") + 1] = str(p)
    assert cli.main(a) == 0
    res = json.loads((env / "results" / "r5.json").read_text())
    assert res["fills"] == 0 and res["refusals"] >= 1
    assert "refused" in capsys.readouterr().out


def test_head_record_left_beside_a_deleted_ledger_stops_the_run(env):
    # spec 03, complete; plan/bearings.md, chunk 03.2: a head record with no ledger file is a ledger
    # cut to nothing. The refusal list looks at the ledger file only, so the run stops
    # at its first ledger write with LedgerError, and no result file is written.
    from engine.ledger import LedgerError
    assert cli.main(args(env, "r9")) == 0
    (env / "results" / "r9.json").unlink()
    (env / "results" / "r9.ledger.jsonl").unlink()
    assert (env / "results" / "r9.ledger.jsonl.head").exists()
    with pytest.raises(LedgerError):
        cli.main(args(env, "r9"))
    assert not (env / "results" / "r9.json").exists()
    assert not (env / "results" / "r9.ledger.jsonl").exists()


def test_run_leaves_a_head_record_that_agrees_with_its_ledger(env):
    assert cli.main(args(env, "r10")) == 0
    led = Ledger(env / "results" / "r10.ledger.jsonl")
    assert led.verify() == (True, None) and led.tail_state() == "checked"


# ---- 14.4: the doubled-cost run and the fragile mark (plan/14, acceptance A2) ----------------------

# Every key of the result file before chunk 14.4.
OLD_KEYS = ["asset_class", "benchmark_note", "capital", "costs_file", "counts_as_result", "end", "experiment",
            "experiment_status", "fills", "fractional", "limits_file", "metrics", "refusals",
            "session_close_source", "start", "strategy", "symbol", "tax_report"]
NEW_KEYS = ["cost_model", "costs_used", "fragile", "stressed"]
SPEC18_KEYS = ["loss_basket", "data_sha256", "engine_commit", "engine_dirty", "limits_version"]                      # added by plan spec 18 (18.3); checked in their own tests


LOOKBACK_KEYS = ["months"]          # 24.23: a trend run records its look-back


def old_text(path):
    full = json.loads(path.read_text())
    assert sorted(set(full) - set(SPEC18_KEYS) - set(LOOKBACK_KEYS)) == sorted(OLD_KEYS + NEW_KEYS)
    return json.dumps({k: full[k] for k in OLD_KEYS}, indent=2, sort_keys=True)


def test_result_has_the_doubled_run_the_costs_used_and_the_cost_model(env, capsys):
    from engine.broker import COST_MODEL
    assert cli.main(args(env, "s1", "trend")) == 0
    res = json.loads((env / "results" / "s1.json").read_text())
    st, m = res["stressed"], res["metrics"]
    assert sorted(st) == ["beats_return", "benchmark_return", "cost_multiplier", "max_drawdown", "total_return"]
    assert st["cost_multiplier"] == 2
    assert st["benchmark_return"] == m["benchmark"]["total_return"]       # the frictionless curve, both times
    assert st["beats_return"] is (st["total_return"] >= st["benchmark_return"])
    assert res["fills"] >= 1 and st["total_return"] < m["strategy"]["total_return"]   # twice the costs, less left
    assert res["fragile"] in (True, False, None)
    assert res["costs_used"] == yaml.safe_load(open(COSTS_PATH)) and res["cost_model"] == COST_MODEL == 1
    assert "at 2x costs" in capsys.readouterr().out


def test_doubled_run_leaves_every_older_field_and_the_ledger_as_they_were(env, monkeypatch):
    import engine.broker as broker
    assert cli.main(args(env, "s2", "trend")) == 0
    monkeypatch.setattr(cli, "STRESS_MULTIPLIER", 7)                     # another second run entirely
    assert cli.main(args(env, "s3", "trend")) == 0
    two, seven = env / "results" / "s2.json", env / "results" / "s3.json"
    assert old_text(two).replace("s2", "sX") == old_text(seven).replace("s3", "sX")
    r2, r7 = json.loads(two.read_text()), json.loads(seven.read_text())
    assert r7["stressed"]["cost_multiplier"] == 7
    assert r7["stressed"]["total_return"] < r2["stressed"]["total_return"]
    assert r2["costs_used"] == r7["costs_used"] == broker.load_costs(COSTS_PATH)      # the base costs, not doubled
    # the ledger beside the result holds the base run only, and nothing else is left in the folder
    fills = [r for r in Ledger(env / "results" / "s2.ledger.jsonl") if r["kind"] == "fill"]
    assert len(fills) == r2["fills"]
    assert sorted(p.name for p in (env / "results").iterdir()) == sorted(
        f"{n}{ext}" for n in ("s2", "s3") for ext in (".json", ".ledger.jsonl", ".ledger.jsonl.head"))


def fragile_run(tmp_path, name, second_open, half_spread_bps):
    """Buy and hold on bars that are flat at 100 except the second session's open, where the rule buys.
    The benchmark is the same closes with no costs, so the rule leads by what it saved at that open."""
    dates = weekdays(date(2019, 1, 1), 300)
    lines = ["date,open,high,low,close,volume"]
    for i, d in enumerate(dates):
        o = second_open if i == 1 else 100.0
        lines.append(f"{d.isoformat()},{o},102,90,100.0,1000")
    (tmp_path / "flat.csv").write_text("\n".join(lines) + "\n")
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "costs.yaml").write_text(yaml.safe_dump(
        {"half_spread_bps": half_spread_bps, "slippage_bps": 0.0, "commission_usd": 0.0, "short_term_tax_rate": 0.24}))
    assert cli.main(["--csv", str(tmp_path / "flat.csv"), "--strategy", "buyhold", "--start", "2019-01-01",
                     "--end", "2020-01-31", "--out", str(tmp_path / "results" / f"{name}.json"),
                     "--limits", str(tmp_path / "limits.yaml"), "--costs", str(tmp_path / "costs.yaml"),
                     "--experiments-dir", str(tmp_path)]) == 0
    return json.loads((tmp_path / "results" / f"{name}.json").read_text())


def test_fragile_is_true_when_the_lead_is_smaller_than_the_doubled_costs(tmp_path, capsys):
    r = fragile_run(tmp_path, "f1", second_open=99.0, half_spread_bps=60.0)      # saves 1%, pays 0.6% then 1.2%
    m = r["metrics"]
    assert m["strategy"]["total_return"] >= m["benchmark"]["total_return"]
    assert r["stressed"]["total_return"] < r["stressed"]["benchmark_return"]
    assert r["stressed"]["beats_return"] is False and r["fragile"] is True
    assert "FRAGILE" in capsys.readouterr().out


def test_fragile_is_false_when_the_rule_leads_at_both_cost_levels(tmp_path, capsys):
    r = fragile_run(tmp_path, "f2", second_open=99.0, half_spread_bps=10.0)      # saves 1%, pays 0.1% then 0.2%
    assert r["stressed"]["total_return"] >= r["stressed"]["benchmark_return"]
    assert r["stressed"]["beats_return"] is True and r["fragile"] is False
    assert "FRAGILE" not in capsys.readouterr().out


def test_fragile_is_null_when_the_rule_is_behind_at_the_base_costs(tmp_path, capsys):
    r = fragile_run(tmp_path, "f3", second_open=101.0, half_spread_bps=10.0)     # pays 1% more at the open
    m = r["metrics"]
    assert m["strategy"]["total_return"] < m["benchmark"]["total_return"]
    assert r["stressed"]["beats_return"] is False and r["fragile"] is None
    assert "FRAGILE" not in capsys.readouterr().out


def test_costs_that_cannot_be_doubled_stop_the_run_before_anything_is_written(env):
    from engine.broker import BrokerError
    c = yaml.safe_load(open(COSTS_PATH))
    c["crypto"]["fee_taker_bps"] = 6000                                  # doubled: over the 10,000 bps the broker takes
    (env / "big.yaml").write_text(yaml.safe_dump(c))
    a = args(env, "s9")
    a[a.index("--costs") + 1] = str(env / "big.yaml")
    with pytest.raises(BrokerError):
        cli.main(a)
    assert not (env / "results").exists()


def test_a_trend_run_records_its_lookback_and_a_buyhold_run_does_not(env):
    """24.23, A44: the result file carries `months` for a trend run, so the registry can tell 6 from 10."""
    assert cli.main(args(env, "m6", "trend", "--months", "6")) == 0
    assert cli.main(args(env, "m10", "trend")) == 0
    assert cli.main(args(env, "bh", "buyhold")) == 0
    res = {n: json.loads((env / "results" / f"{n}.json").read_text()) for n in ("m6", "m10", "bh")}
    assert res["m6"]["months"] == 6 and res["m10"]["months"] == 10
    assert "months" not in res["bh"]


def test_trials_adds_one_registry_line_for_the_run_and_none_without_the_flag(env):
    """26.9, A24 (P5-C): `--trials <registry>` adds one line; without it none is written and the file is as before."""
    from engine import trials
    reg = env / "log" / "trials.jsonl"
    (env / "exp" / "0001-x.md").write_text("- id: 0001\n- status: shakedown\n")
    assert cli.main(args(env, "plain", "trend", "--experiment", "0001")) == 0
    assert not reg.exists()
    assert cli.main(args(env, "withreg", "trend", "--experiment", "0001", "--trials", str(reg))) == 0
    lines = trials.read(reg)
    assert len(lines) == 1
    d = lines[0]
    assert d["source"] == "backtest" and d["run"] == "0001"
    assert d["rule"] == {"symbol": "SPY", "strategy": "trend", "months": 10}
    assert d["window"] == {"start": "2019-01-01", "end": "2020-06-30"}
    a = json.loads((env / "results" / "plain.json").read_text())
    b = json.loads((env / "results" / "withreg.json").read_text())
    assert a == b                                           # the output file is as without the flag
    assert cli.main(args(env, "again", "trend", "--experiment", "0001", "--trials", str(reg))) == 0
    assert len(trials.read(reg)) == 1                       # the same evaluation is not counted twice
    assert cli.main(args(env, "m6", "trend", "--experiment", "0001", "--months", "6", "--trials", str(reg))) == 0
    assert len(trials.read(reg)) == 2


def test_a_backtest_whose_registry_cannot_be_appended_leaves_no_result_and_no_ledger(env, capsys):
    from engine import trials
    reg = env / "trials.jsonl"
    (env / "trials.jsonl.lock").write_text("pid 1 token x\n")
    assert cli.main(args(env, "r", "buyhold", "--trials", str(reg))) == 2
    assert "lock" in capsys.readouterr().err
    left = sorted(p.name for p in (env / "results").glob("*")) if (env / "results").exists() else []
    assert left == [] and not reg.exists()
    (env / "trials.jsonl.lock").unlink()
    assert cli.main(args(env, "r", "buyhold", "--trials", str(reg))) == 0       # the same --out name works again
    assert len(trials.read(reg)) == 1


# -- 26.20 (A48, PL-C): the periods a year the runner hands to compare and basket_report ------------------------
def _closes_with_noise(n):
    return [100 * (1 + 0.01 * ((i * 7) % 5 - 2) / 2) * (1.0005 ** i) for i in range(n)]


@pytest.mark.parametrize("asset_class,ppy", [("us_equity", 252), ("crypto", 365)])
def test_a48_periods_a_year_is_252_for_equity_and_365_for_crypto(tmp_path, monkeypatch, asset_class, ppy):
    import statistics
    from datetime import timedelta
    n = 60
    if asset_class == "crypto":
        dates = [date(2024, 1, 1) + timedelta(days=i) for i in range(n)]
    else:
        dates = weekdays(date(2024, 1, 1), n)
    closes = _closes_with_noise(n)
    write_csv(tmp_path / "bars.csv", dates, closes)
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "exp").mkdir()
    seen = {"compare": [], "basket_report": []}
    for name in seen:
        real = getattr(cli, name)

        def spy(*a, _real=real, _name=name, **kw):
            seen[_name].append(kw.get("periods_per_year", a[2] if len(a) > 2 else None))
            return _real(*a, **kw)
        monkeypatch.setattr(cli, name, spy)
    argv = ["--csv", str(tmp_path / "bars.csv"), "--strategy", "buyhold", "--asset-class", asset_class,
            "--start", dates[0].isoformat(), "--end", dates[-1].isoformat(), "--out", str(tmp_path / "r.json"),
            "--limits", str(tmp_path / "limits.yaml"), "--costs", COSTS_PATH, "--experiments-dir", str(tmp_path / "exp")]
    assert cli.main(argv) == 0
    assert seen["compare"] == [ppy, ppy]                  # the base run and the doubled-cost run
    assert seen["basket_report"] == [ppy]
    res = json.loads((tmp_path / "r.json").read_text())
    rets = [closes[i + 1] / closes[i] - 1 for i in range(n - 1)]       # the benchmark holds the closes
    want = statistics.stdev(rets) * ppy ** 0.5
    assert res["metrics"]["benchmark"]["volatility"] == pytest.approx(want, rel=1e-9)
    other = (365 if ppy == 252 else 252)
    assert res["metrics"]["benchmark"]["volatility"] != pytest.approx(statistics.stdev(rets) * other ** 0.5, rel=1e-3)
