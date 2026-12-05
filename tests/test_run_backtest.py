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
